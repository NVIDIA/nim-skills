# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Read Kubernetes controller and model storage facts before approval."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from typing import Any

import nd_common as nd
import placement

_VERSION = re.compile(r"v?(\d+)\.(\d+)\.(\d+)(?:[-+][\w.+-]+)?")
_DEFAULT_CLASS_ANNOTATIONS = (
    "storageclass.kubernetes.io/is-default-class",
    "storageclass.beta.kubernetes.io/is-default-class",
)
_STORAGE_FIX = (
    "Choose a reachable storage class or GPU placement, then render and validate again. "
    "For a temporary test, the user can choose storage_mode=ephemeral."
)


def read(
    inputs: dict[str, Any], *resource: str, scope: tuple[str, ...] = ()
) -> dict[str, Any] | None:
    argv = [
        "kubectl",
        "get",
        *resource,
        "-o",
        "json",
        "--context",
        inputs["context"],
        *scope,
    ]
    try:
        proc = placement.run_kubectl(argv)
        if proc.returncode == 0:
            document = json.loads(proc.stdout)
            if isinstance(document, dict):
                return document
    except (OSError, subprocess.TimeoutExpired, ValueError):
        pass
    return None


def items(document: dict[str, Any] | None) -> list[dict[str, Any]] | None:
    rows = (document or {}).get("items")
    if isinstance(rows, list) and all(isinstance(row, dict) for row in rows):
        return rows
    return None


def operator_version(inputs: dict[str, Any]) -> tuple[str | None, str | None]:
    deployments = items(read(inputs, "deployments", scope=("-A",)))
    if deployments is None:
        return (
            None,
            "Could not list deployments across namespaces to find the installed NIM Operator version.",
        )
    images = []
    for deployment in deployments:
        pod = deployment.get("spec", {}).get("template", {}).get("spec", {})
        for container in pod.get("containers", []):
            repository, _, tag = (
                container.get("image", "")
                .split("@", 1)[0]
                .rsplit("/", 1)[-1]
                .partition(":")
            )
            if repository == "k8s-nim-operator":
                images.append(tag)
    if len(images) == 1 and _VERSION.fullmatch(images[0]):
        return images[0], None
    if len(images) > 1:
        return (
            None,
            "Found multiple NIM Operator containers. The active Operator version is unclear.",
        )
    return None, "Could not identify a versioned k8s-nim-operator image in the cluster."


def storage_class(
    classes: list[dict[str, Any]], explicit: str
) -> dict[str, Any] | None:
    if explicit:
        return next((sc for sc in classes if sc["metadata"]["name"] == explicit), None)
    defaults = [
        sc
        for sc in classes
        if any(
            sc["metadata"].get("annotations", {}).get(key) == "true"
            for key in _DEFAULT_CLASS_ANNOTATIONS
        )
    ]
    # Match Kubernetes: choose the newest default, using the name as the tie breaker.
    defaults.sort(key=lambda sc: sc["metadata"]["name"])
    return max(
        defaults,
        key=lambda sc: sc["metadata"].get("creationTimestamp") or "",
        default=None,
    )


def matches(selector: dict[str, Any], values: dict[str, str]) -> bool:
    key, op, choices = (
        selector["key"],
        selector.get("operator", "In"),
        selector.get("values", []),
    )
    value = values.get(key)
    if op == "In":
        return value in choices
    if op == "NotIn":
        return value not in choices
    if op == "Exists":
        return key in values
    if op == "DoesNotExist":
        return key not in values
    if op in ("Gt", "Lt") and value is not None:
        try:
            left, right = int(value), int(choices[0])
            return left > right if op == "Gt" else left < right
        except (ValueError, IndexError):
            return False
    return False


def reaches(term: dict[str, Any], node: str, labels: dict[str, str]) -> bool:
    expressions = term.get("matchExpressions", []) + term.get(
        "matchLabelExpressions", []
    )
    fields = term.get("matchFields", [])
    return (
        bool(expressions or fields)
        and all(matches(expr, labels) for expr in expressions)
        and all(matches(field, {"metadata.name": node}) for field in fields)
    )


def verify_topology(
    terms: list[dict[str, Any]],
    nodes: dict[str, dict[str, str]],
    resource: str,
    warnings: list[str],
    errors: list[dict[str, str]],
) -> None:
    if not nodes:
        warnings.append(
            f"Cannot verify {resource} topology without the selected GPU node labels."
        )
        return
    eligible = sorted(
        node
        for node, labels in nodes.items()
        if any(reaches(term, node, labels) for term in terms)
    )
    if not eligible:
        message = f"{resource} cannot reach any selected GPU node ({', '.join(sorted(nodes))})."
        errors.append(nd.error("storage_topology_conflict", message, _STORAGE_FIX))
    elif len(eligible) < len(nodes):
        warnings.append(
            f"{resource} can reach only these selected GPU nodes: {', '.join(eligible)}."
        )


def model_claims(
    target: str, inputs: dict[str, Any], claims: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    name = inputs["name"]
    if target == "nim-operator":
        suffix = (
            "pvc"
            if nd.flag_input(inputs, "use_nimcache", not inputs.get("model_path"))
            else "model-store"
        )
        return [pvc for pvc in claims if pvc["metadata"]["name"] == f"{name}-{suffix}"]
    # The chart uses its fullname for a standalone PVC, or model-store-<fullname>-<ordinal>
    # for StatefulSets. The release label distinguishes this run's claims from other releases.
    fullname = name if "nim-llm" in name else f"{name}-nim-llm"
    fullnames = {fullname[:length].rstrip("-") for length in (51, 63)}
    replicas = nd.whole_number(inputs, "replicas", 1)
    found = []
    for pvc in claims:
        meta = pvc["metadata"]
        if meta.get("labels", {}).get("app.kubernetes.io/instance") != name:
            continue
        claim_name = meta["name"]
        base, _, ordinal = claim_name.rpartition("-")
        templated = base.removeprefix("model-store-") in fullnames and base.startswith(
            "model-store-"
        )
        if claim_name in fullnames or (
            templated
            and ordinal.isascii()
            and ordinal.isdigit()
            and int(ordinal) < replicas
        ):
            found.append(pvc)
    return found


def inspect_storage(
    target: str,
    inputs: dict[str, Any],
    nodes: dict[str, dict[str, str]],
    live: bool,
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    if inputs.get("storage_mode") == "ephemeral":
        return {
            "mode": "ephemeral",
            "storage_class": None,
            "size_limit": inputs.get("empty_dir_size_limit") or None,
            "warnings": [
                "Temporary test storage. A replacement pod downloads the model again."
            ],
        }, []
    explicit = str(inputs.get("storage_class") or "")
    result: dict[str, Any] = {
        "mode": "persistent",
        "storage_class": explicit or "cluster default: unknown",
        "binding_mode": None,
        "bound_volumes": [],
        "warnings": [],
    }
    warnings: list[str] = result["warnings"]
    if not live:
        warnings.append(
            "Persistent storage reachability was not checked (offline or kubectl unavailable)."
        )
        return result, []
    errors: list[dict[str, str]] = []
    classes = items(read(inputs, "storageclasses"))
    selected = storage_class(classes, explicit) if classes is not None else None
    if classes is None:
        warnings.append(
            "Could not read StorageClasses. The class and its topology could not be verified."
        )
    elif selected is None:
        if explicit:
            errors.append(
                nd.error(
                    "storage_class_missing",
                    f"StorageClass {explicit} does not exist.",
                    _STORAGE_FIX,
                )
            )
        else:
            result["storage_class"] = "cluster default: none"
            warnings.append(
                "The cluster has no default StorageClass. A new claim needs compatible storage."
            )
    else:
        if not explicit:
            result["storage_class"] = f"cluster default: {selected['metadata']['name']}"
        result["binding_mode"] = selected.get("volumeBindingMode") or "Immediate"

    claims = items(read(inputs, "pvc", scope=("-n", inputs["namespace"])))
    if claims is None:
        warnings.append(
            "Could not list model PVCs. Bound volume affinity could not be verified."
        )
    planned_claims = model_claims(target, inputs, claims or [])
    bound = []
    for claim in planned_claims:
        spec = claim.get("spec", {})
        volume = spec.get("volumeName")
        if not volume:
            continue
        bound.append(volume)
        result["bound_volumes"].append(
            {"name": volume, "storage_class": spec.get("storageClassName")}
        )
        if not isinstance(volume, str) or not nd.OBJECT_NAME.fullmatch(volume):
            warnings.append(
                "A model PVC has an unreadable volume name. Its affinity could not be verified."
            )
            continue
        pv = read(inputs, "pv", volume)
        if pv is None:
            warnings.append(
                f"Could not read bound PV {volume}. Its node affinity could not be verified."
            )
            continue
        required = (pv.get("spec", {}).get("nodeAffinity") or {}).get("required")
        if required is not None:
            verify_topology(
                required["nodeSelectorTerms"],
                nodes,
                f"bound PV {volume}",
                warnings,
                errors,
            )
    result["bound_volumes"].sort(key=lambda entry: str(entry["name"]))
    expected = 1 if target == "nim-operator" else nd.whole_number(inputs, "replicas", 1)
    if selected is not None and len(bound) < expected:
        allowed = selected.get("allowedTopologies") or []
        if allowed:
            verify_topology(
                allowed,
                nodes,
                f"StorageClass {result['storage_class']}",
                warnings,
                errors,
            )
        if (
            result["binding_mode"] == "Immediate"
            and selected.get("provisioner") != "kubernetes.io/no-provisioner"
        ):
            warnings.append(
                "Immediate binding can provision a volume before a pod selects a node. "
                "The volume's CSI topology is unknown until binding, so access from the selected GPU nodes is not guaranteed."
            )
    return result, errors


def check(
    state: dict[str, Any],
    checked_placement: dict[str, Any],
    offline: bool = False,
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    inputs = nd.run_inputs(state)
    live = not offline and bool(shutil.which("kubectl"))
    target = state["target"]
    storage, errors = inspect_storage(
        target, inputs, checked_placement.get("node_labels", {}), live
    )
    result = {"storage": storage, "live": live}
    if target == "nim-operator" and live:
        version, warning = operator_version(inputs)
        result.update(operator_version=version, operator_warning=warning)
        if storage["mode"] == "ephemeral" and version:
            match = _VERSION.fullmatch(version)
            assert match is not None
            if tuple(map(int, match.groups())) < (3, 0, 2):
                errors.append(
                    nd.error(
                        "operator_ephemeral_unsupported",
                        f"Installed NIM Operator {version} needs to be upgraded for ephemeral storage.",
                        "Use NIM Operator 3.0.2 or later, or choose persistent storage.",
                    )
                )
    return result, errors
