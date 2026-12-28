#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What to run next for a run: the command for each state and the approval summary.

Used by nimdeploy.py, validate.py and verify.py. The docker target's start, stop, endpoint and
container come from its runner (runners/__init__.py); Kubernetes targets use kubectl and helm
forms built from the approved inputs. `python3 scripts/nextstep.py RUN` prints the same JSON as
`nimdeploy.py status RUN`. Prints one JSON object. Exit codes: 0 ok, 2 bad input.
"""

from __future__ import annotations

import argparse
import hashlib
import math
import re
import shlex
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engineargs
import families
import handoff
import modelsource
import nd_common as nd
import nd_contract
import render_k8s
import runners

RENDERERS = {
    "docker": "render_docker.py --run {run}",
    "helm": "render_k8s.py --run {run} --kind helm",
    "nim-operator": "render_k8s.py --run {run} --kind nim-operator",
}
PORT_FORWARD_URL = "http://localhost:8000"
INSTRUCTION = (
    "Show this summary to the user. Run approve only after the user replies with the token."
)
APPLY_NOTE = (
    "Run apply_command alone in its own Bash call, exactly as printed; "
    "the guard denies anything else."
)


def script(command: str) -> str:
    """`python3 <absolute, shell-quoted path of the script> ARGS`: runs from any folder, from any
    install location, even when the path has a space."""
    name, _, args = command.partition(" ")
    return f"{nd.script_command(name)} {args}".rstrip()


def artifact_path(state: dict[str, Any], key: str) -> Path:
    path = Path(key)
    if path.is_absolute():
        return path
    in_run = nd.run_dir(state["run_id"]) / path
    return in_run if in_run.exists() else path.resolve()


def current_artifacts(state: dict[str, Any]) -> dict[str, str]:
    """Re-hash every recorded artifact from disk; FileNotFoundError when one is gone."""
    keys = sorted(state.get("artifacts", {}))
    return {key: nd.sha256_file(artifact_path(state, key)) for key in keys}


def docs_signature(state: dict[str, Any]) -> str:
    """The docs check and, for a run made with --from, the result files: the token binds both."""
    check = state.get("docs_check") or {}
    text = f"docs:{check.get('mode')}:{check.get('doc_version')}:{','.join(check.get('urls', []))}"
    files = (state.get("handoff") or {}).get("files") or []
    return text + "".join(f":{entry['kind']}={entry['sha256']}" for entry in files)


def approval_token(artifacts: dict[str, str], context: str, namespace: str, docs: str = "") -> str:
    lines = sorted(f"{sha}:{path}" for path, sha in artifacts.items())
    return hashlib.sha256("\n".join([*lines, context, namespace, docs]).encode()).hexdigest()[:8]


def version_check(image: str, doc_version: str) -> str:
    """Compare the version in the image tag with the docs version; say if they differ."""
    tag = image.rsplit("/", 1)[-1].partition(":")[2]
    found = re.match(r"v?(\d+)\.(\d+)(?:\.(\d+))?", tag)
    docs = re.match(r"v?(\d+)\.(\d+)(?:\.(\d+|x))?", doc_version.strip().lower())
    if not image:
        return "not compared: the run names no image (the tool picks it)"
    if not found:
        return f"the image tag has no version, so it cannot be compared with docs {doc_version}"
    if not docs:
        return (
            f"docs version {doc_version!r} is not numeric; it cannot be compared with image {tag}"
        )
    image_v = (int(found[1]), int(found[2]), int(found[3] or 0))
    docs_v = (int(docs[1]), int(docs[2]), int(docs[3]) if (docs[3] or "x").isdigit() else None)
    relation = None
    if image_v[:2] != docs_v[:2]:
        relation = "newer" if image_v[:2] > docs_v[:2] else "older"
    elif docs_v[2] is not None and image_v[2] != docs_v[2]:
        relation = "newer" if image_v[2] > docs_v[2] else "older"
    if relation:
        return f"image {relation} than docs: image {tag} vs docs {doc_version}"
    if re.search(r"-(rc|alpha|beta|dev)", tag):
        return f"image {tag} is a pre-release of docs {doc_version}; docs describe the release"
    return f"image {tag} matches docs {doc_version}"


def docs_summary(state: dict[str, Any]) -> dict[str, Any]:
    check = state.get("docs_check") or {}
    image = str(nd.input_value(state, "image") or "")
    if check.get("mode") == "offline":
        warning = f"DOCS NOT CHECKED (offline): {check.get('reason')}"
        basis = "documented default (offline): references/docker.md; DOCS NOT CHECKED"
        return {
            **check,
            "version_check": "not compared (offline)",
            "warning": warning,
            "run_basis": basis,
        }
    compare = version_check(image, str(check.get("doc_version", "")))
    warning = (
        compare
        if re.match(
            r"image (newer|older) than docs|image .* is a pre-release|the image tag|docs version",
            compare,
        )
        else ""
    )
    if is_model_free(state) and not any("model-free" in str(url) for url in check.get("urls", [])):
        missed = "the docs check did not read the model-free page (deployment/model-free-nim.html)"
        warning = f"{warning}; {missed}" if warning else missed
    page = families.spec(family_of(state), nd.run_inputs(state))["docs"]
    if page and not is_model_free(state) and not any(page in str(url) for url in check.get("urls", [])):
        missed = f"the docs check did not read the {page} page (references/docs-sources.md)"
        warning = f"{warning}; {missed}" if warning else missed
    urls = ", ".join(check.get("urls", []))
    read = f"{check.get('doc_version')} read {check.get('fetched_at')}"
    basis = f"NIM docs {read} from {urls}: {check.get('note')}"
    return {**check, "version_check": compare, "warning": warning, "run_basis": basis}


def container_name(state: dict[str, Any]) -> str:
    return str(runners.runner_of(state).container_name(nd.run_inputs(state)))


def scope(state: dict[str, Any]) -> tuple[str, str]:
    """(context, namespace) of a Kubernetes run."""
    return str(nd.input_value(state, "context")), str(nd.input_value(state, "namespace"))


def kube_flags(state: dict[str, Any]) -> list[str]:
    context, namespace = scope(state)
    return ["--context", context, "-n", namespace]


def helm_argv(folder: Path) -> list[str]:
    """helm-cmd.txt with its relative -f path made absolute, so it runs from any folder."""
    argv = shlex.split((folder / "helm-cmd.txt").read_text())
    for index in range(1, len(argv)):
        if argv[index - 1] in ("-f", "--values") and not Path(argv[index]).is_absolute():
            argv[index] = str(folder / argv[index])
    return argv


def apply_command(state: dict[str, Any]) -> str:
    """One plain command; the guard allows only this exact form, alone in its Bash call."""
    target, folder = state["target"], nd.run_dir(state["run_id"])
    if target in nd.MANIFESTS:
        manifest = str(folder / nd.MANIFESTS[target])
        return shlex.join(["kubectl", "apply", "-f", manifest, *kube_flags(state)])
    if target == "helm":
        if not (folder / "helm-cmd.txt").exists():
            return "<render first: helm-cmd.txt missing>"
        return shlex.join(helm_argv(folder))
    return shlex.join(runners.runner_of(state).apply_command(state))


def rollback_command(state: dict[str, Any]) -> str:
    target, folder = state["target"], nd.run_dir(state["run_id"])
    if target in nd.MANIFESTS:
        manifest = str(folder / nd.MANIFESTS[target])
        return shlex.join(["kubectl", "delete", "-f", manifest, *kube_flags(state)])
    if target == "helm":
        context, namespace = scope(state)
        name = str(nd.input_value(state, "name"))
        return shlex.join(["helm", "uninstall", name, "-n", namespace, "--kube-context", context])
    return shlex.join(runners.runner_of(state).rollback_command(state))


def port_forward(state: dict[str, Any]) -> str | None:
    """Kubernetes only: the background command that makes the service reachable on localhost."""
    name, target = str(nd.input_value(state, "name")), state["target"]
    service = {
        "helm": f"svc/{name}-nim-llm",
        "nim-operator": f"svc/{name}",
    }
    if target not in service:
        return None
    port = nd.input_value(state, "service_port") or nd.input_value(state, "http_port") or 8000
    return shlex.join(
        ["kubectl", "port-forward", service[target], f"8000:{port}", *kube_flags(state)]
    )


def endpoint_url(state: dict[str, Any]) -> str:
    if nd.input_value(state, "url"):
        return str(nd.input_value(state, "url"))
    if state["target"] == "docker":
        return str(runners.runner_of(state).ready_url(nd.run_inputs(state)))
    return PORT_FORWARD_URL  # Kubernetes: reached through port_forward


def triage_command(state: dict[str, Any]) -> str:
    run = state["run_id"]
    if state["target"] == "docker":
        return script(f"verify.py triage --docker {shlex.quote(container_name(state))} --run {run}")
    context, namespace = (shlex.quote(value) for value in scope(state))
    return script(
        f"verify.py triage --k8s {namespace}/POD --context {context} --run {run}"
        f"  # POD from: kubectl get pods --context {context} -n {namespace}"
    )


def is_model_free(state: dict[str, Any]) -> bool:
    inputs = nd.run_inputs(state)
    return modelsource.is_model_free(inputs.get("image"), inputs)


def family_of(state: dict[str, Any]) -> str:
    return nd_contract.family_of(nd.run_inputs(state))


def served_name(state: dict[str, Any]) -> str | None:
    """The served model name of a model-free run: the input, else the default of its source."""
    inputs = nd.run_inputs(state)
    if inputs.get("served_model_name"):
        return str(inputs["served_model_name"])
    try:
        return modelsource.served_name_default(modelsource.parse_source(inputs.get("model_path")))
    except ValueError:
        return None


def ready_command(state: dict[str, Any], now: datetime | None = None) -> str:
    """`verify.py ready ...`; a run with a startup budget (a model-free run) prints one chunk of it:
    `--timeout S --interval 5`, S = max(1, min(480, seconds left)), so one call stays below the
    600 s hard limit of an agent tool call."""
    url = shlex.quote(endpoint_url(state))
    command = f"verify.py ready --url {url} --run {state['run_id']}"
    left = nd_contract.budget_left_seconds(state, now or nd.utc_now())
    if left is not None:
        command += f" --timeout {nd_contract.chunk_seconds(left)} --interval 5"
    return script(command)


def smoke_model_flag(state: dict[str, Any]) -> str:
    model = nd.input_value(state, "model")
    if model:
        return f" --model {shlex.quote(str(model))}"  # else: the one served id
    served = served_name(state) if is_model_free(state) else None
    if state.get("target") != "docker" and not nd.run_inputs(state).get("served_model_name"):
        served = None  # Helm and the Operator only render a served name that was set: smoke reads the one served id
    return f" --model={shlex.quote(served)}" if served else ""


def budget_facts(state: dict[str, Any], now: datetime | None = None) -> dict[str, Any]:
    """What the agent needs to wait out a long first start (empty for a run without a budget)."""
    left = nd_contract.budget_left_seconds(state, now or nd.utc_now())
    if left is None:
        return {}
    facts: dict[str, Any] = {"startup_budget_left_min": math.ceil(left / 60)}
    if state["state"] == "wait_ready":
        chunk = nd_contract.chunk_seconds(left)
        facts["tool_timeout_ms"] = (chunk + 60) * 1000
        facts["tool_timeout_note"] = (
            "run the ready command with this tool timeout, or in the background and read the "
            "output when it exits; exit 4 with startup_budget_left_min above 0 means keep "
            "waiting, not failure"
        )
    return facts


def next_step(state: dict[str, Any]) -> tuple[str, str]:
    """(next, next_command) for the run's current state."""
    run, current = state["run_id"], state["state"]
    missing = nd.missing_inputs(state)
    if current in ("validate", "approve") and nd.docs_problem(state):
        hint = f"nimdeploy.py docs-check {run} --url URL --doc-version V --note TEXT"
        return "docs_check", script(f"{hint}  # see references/docs-sources.md")
    if current in ("intake", "plan") and missing:
        keys = " ".join(f"{key}=<ask user>" for key in missing)
        return "ask_user", script(f"nimdeploy.py set {run} {keys}")
    if current in ("intake", "plan"):
        return "render", script(f"nimdeploy.py advance {run} --to render")
    if current == "render":
        return "render", script(RENDERERS[state["target"]].format(run=run))
    url = shlex.quote(endpoint_url(state))
    model_flag = smoke_model_flag(state)
    table = {
        "validate": ("validate", script(f"validate.py --run {run}")),
        "approve": ("ask_user", script(f"nimdeploy.py approval-summary {run}")),
        "apply": ("apply", apply_command(state)),
        "wait_ready": ("wait_ready", ready_command(state)),
        "verify": ("verify", script(f"verify.py smoke --url {url}{model_flag} --run {run}")),
        "diagnose": ("diagnose", triage_command(state)),
        "rollback": ("rollback", rollback_command(state)),
        "record": ("record", script(f"nimdeploy.py record {run} --result ok")),
    }
    if nd.record_pending(state):
        return table["record"]
    if current == "done" and state.get("record_handoff"):
        endpoint_file = nd.run_dir(run) / nd.ENDPOINT_FILE
        if not endpoint_file.is_file():
            attempts = state.get("attempts", {})
            if any(attempts.get(step, 0) >= nd.visit_cap(state, step) for step in ("verify", "record", "done")):
                return "ask_user", ""
            checks = state.get("verify") or {}
            ready = checks.get("ready") or {}
            previously_checked = ready.get("url")
            base = shlex.quote(previously_checked or endpoint_url(state))
            if attempts.get("wait_ready", 0) < nd.visit_cap(state, "wait_ready"):  # a model-free run waits in chunks
                return "wait_ready", script(f"verify.py ready --url {base} --run {run}")
            if previously_checked and ready.get("ready") is True:
                smoke_model = (checks.get("smoke") or {}).get("model")
                smoke_flag = f" --model {shlex.quote(str(smoke_model))}" if smoke_model else model_flag
                return "verify", script(f"verify.py smoke --url {base}{smoke_flag} --run {run}")
            return "ask_user", ""
    return table.get(current, ("done", ""))


def defaulted(state: dict[str, Any]) -> dict[str, Any]:
    """Inputs the skill chose (source "default"), for the user to see and change."""
    return {
        key: entry["value"]
        for key, entry in state.get("inputs", {}).items()
        if entry.get("source") == "default"
    }


def status_facts(state: dict[str, Any]) -> dict[str, Any]:
    next_, next_command = next_step(state)
    facts: dict[str, Any] = {
        "run_id": state["run_id"],
        "state": state["state"],
        "target": state["target"],
        "next_command": next_command,
        "inputs": {key: entry["value"] for key, entry in state.get("inputs", {}).items()},
        "attempts": state.get("attempts", {}),
        "artifacts": state.get("artifacts", {}),
        "missing": nd.missing_inputs(state),
        "defaulted": sorted(defaulted(state)),
        **({"handoff": handoff.summary(state)} if state.get("handoff") else {}),
        **({"questions": nd.handoff_pending(state)} if nd.handoff_pending(state) else {}),
        "docs_check": {
            k: (state.get("docs_check") or {}).get(k) for k in ("mode", "doc_version", "fetched_at")
        },
    }
    then = {"apply": "wait_ready", "rollback": "record"}.get(state["state"])
    if then:  # a separate command, never chained with &&
        facts["then_command"] = script(f"nimdeploy.py advance {state['run_id']} --to {then}")
    forward = port_forward(state)
    if forward and (state["state"] in ("wait_ready", "verify") or next_ in ("wait_ready", "verify")):
        facts["port_forward"] = forward
    if state["state"] in ("wait_ready", "diagnose"):
        facts.update(budget_facts(state))
    if state["state"] == "diagnose" and "startup_budget_left_min" in facts:
        last = (state.get("verify") or {}).get("ready") or {}
        waiting = last.get("ready") is False and not last.get("port_mismatch")
        if waiting and not last.get("container") and facts["startup_budget_left_min"] > 0:
            facts["then_command"] = ready_command(state)  # the way back: diagnose -> wait_ready
    if state["state"] == "done" and (state.get("record_outcome") or {}).get("result") == "ok":
        endpoint_file = nd.run_dir(state["run_id"]) / nd.ENDPOINT_FILE
        if endpoint_file.is_file():
            facts["endpoint_file"] = str(endpoint_file)
        elif state.get("endpoint_file_skipped"):
            facts["endpoint_file_skipped"] = state["endpoint_file_skipped"]
    return facts


def describe_objects(state: dict[str, Any], artifacts: dict[str, str]) -> list[dict[str, Any]]:
    if state["target"] == "docker":
        return [{"kind": "container", "name": container_name(state)}]
    objects: list[dict[str, Any]] = []
    for key in artifacts:
        path = artifact_path(state, key)
        if path.name == "helm-cmd.txt":
            objects.append({"kind": "helm release", "name": nd.input_value(state, "name")})
        elif path.suffix == ".yaml" and path.name != "values.yaml":
            for doc in re.split(r"^---\s*$", path.read_text(), flags=re.M):
                kind = re.search(r"^kind:\s*(\S+)", doc, re.M)
                name = re.search(
                    r"^metadata:\n(?:[ \t]+.*\n)*?[ \t]+name:\s*\"?([^\s\"]+)", doc, re.M
                )
                if kind:
                    objects.append({"kind": kind.group(1), "name": name.group(1) if name else None})
    return objects


def instruction(state: dict[str, Any], rolling_back: bool = False) -> str:
    if rolling_back:
        return (
            "This approves the ROLLBACK: apply_command removes the deployment. Show it. "
            "Run approve only after the user replies with the token."
        )
    text = f"{INSTRUCTION} Show `run_basis`, and `docs_warning` first when it is not empty."
    if is_model_free(state):
        text += (
            " For a model-free run show model_source, mounts, engine_args, pin, fit, warnings, "
            "env_unreviewed and the credentials by name."
        )
    if families.ignored_inputs(nd.run_inputs(state)):
        text += " Show `warnings`: an input the user set is not used by this run."
    if family_of(state) != "llm":
        text += (
            " For a non-LLM NIM show family_spec and every warnings line; a health_only smoke "
            "is not tested."
        )
    if state.get("handoff"):
        text += (
            " Show `handoff`: the profile id and name, chosen in nim-select, and how it is "
            "pinned; `tuning`; every value from select or tune and each user override in "
            "`sources`; and each of `handoff.warnings`."
        )
    if not defaulted(state):
        return text
    return (
        f"{text} Say which values are defaults ({', '.join(sorted(defaulted(state)))}, listed in "
        "`defaults`) and that the user can change them before approving."
    )


def placement_summary(state: dict[str, Any]) -> dict[str, Any]:
    """Where the pod may run and what the cluster said about it (validate and approve look)."""
    inputs = nd.run_inputs(state)
    check = state.get("placement_check") or {}
    status = check.get("status") or "not checked"
    summary: dict[str, Any] = {
        "node_selector": render_k8s.node_selector(inputs),
        "node_hostnames": render_k8s.node_hostnames(inputs),
        "source": (state.get("inputs", {}).get("node_selector") or {}).get("source")
        or (state.get("inputs", {}).get("node_hostnames") or {}).get("source"),
        "found_by": inputs.get("placement_source"),
        "verification": status,
        "nodes_matched": check.get("nodes_matched"),
        "gpu_name": inputs.get("placement_gpu_name"),
        "gpu_memory_mib": inputs.get("placement_gpu_memory_mib"),
    }
    notes = {
        "none": "The user chose to deploy without placement: any node may be used.",
        "unverified": "The nodes could not be listed on this cluster, so the labels are "
        "UNVERIFIED: ask the user to confirm them before approving.",
        "skipped": "The selector was not checked (offline or kubectl unavailable); approval "
        "requires a live check.",
        "nodes_only": "The selector matches nodes, but the recorded identity or current GPU "
        "labels do not establish the selected GPU configuration.",
    }
    summary["note"] = notes.get(status)
    return summary


FAMILY_NOT_DETECTED = (
    "Family not detected from the name; tell me if it reads images, or is an embedding, "
    "reranking or BioNeMo NIM."
)


def family_summary(state: dict[str, Any]) -> dict[str, str]:
    """{value, source}: the family and where it came from (user, select, checkpoint, label, name,
    default). The detection is `families.detect`; a family given as an input is `user` or, from a
    select file, the source that file reported. A run whose source is `default` (and which is not
    model-free) also carries `note`: the NIM was not recognised, so the agent says so."""
    inputs = nd.run_inputs(state)
    value, how = families.detect(inputs)
    if how == "input":
        entry = state.get("inputs", {}).get("family") or {}
        origin = entry.get("source")
        if origin == "select":
            reported = (state.get("handoff") or {}).get("family_source")
            source = reported if reported in FAMILY_SOURCES else "select"
        else:
            source = "user" if origin == "user" else "default"
    else:
        source = how
    found = {"value": value, "source": source}
    if source == "default" and not is_model_free(state):
        found["note"] = FAMILY_NOT_DETECTED
    return found


FAMILY_SOURCES = (
    "user", "select", "record", "checkpoint", "backend", "name", "label", "probe", "default",
)  # fmt: skip


def approved_mount_host(state: dict[str, Any], entry: dict[str, str]) -> str | None:
    """The host folder the approved script mounts for a `model` entry, read from the recorded
    script itself (the file the approval token hashes), or None when no script names that mount.

    A link in the model path is resolved when the script is rendered. It may point elsewhere when
    the summary is made, and the summary must show what the script mounts."""
    tail = f":{entry['container']}:{entry['mode']}"
    image = str(nd.input_value(state, "image") or "")
    for key in sorted(state.get("artifacts", {})):
        try:
            words = shlex.split(artifact_path(state, key).read_text(), comments=True)
        except (OSError, ValueError):
            continue
        if image and image in words:  # what follows the image is for the engine, not for Docker
            words = words[: words.index(image)]
        for flag, spec in zip(words, words[1:]):
            if flag == "-v" and spec.endswith(tail) and spec != tail:
                return spec[: -len(tail)]
    return None


def mounts_summary(state: dict[str, Any]) -> list[dict[str, Any]]:
    """The host folders the container mounts (Docker), with the expanded cache path and, for a
    model folder, what the container can read there. The model folder is the one the approved
    script mounts; when its path now resolves to another folder, the note says so."""
    make = getattr(runners.runner_of(state), "mounts", None) if state["target"] == "docker" else None
    if make is None:
        return []
    shown = []
    for entry in make(nd.run_inputs(state)):
        item = dict(entry)
        if entry["role"] == "cache":
            item["host_path"] = str(Path(entry["host"]).expanduser())
        elif entry["role"] == "model":
            mounted = approved_mount_host(state, entry) or entry["host"]
            item["host"] = mounted
            item["note"] = modelsource.folder_note(mounted)
            if mounted != entry["host"]:
                item["note"] += (
                    f"; {entry['container']} resolves to {entry['host']} now, but the approved "
                    f"script mounts {mounted}: render and validate again to mount the new folder"
                )
        elif entry["role"] == "weights":
            item["note"] = "the NIM reads its model files here"
        shown.append(item)
    return shown


def credentials_summary(state: dict[str, Any]) -> dict[str, list]:
    """Credential NAMES the run needs (never values)."""
    inputs = nd.run_inputs(state)
    if state["target"] == "docker":
        return nd_contract.required_keys(inputs)
    optional = ["HF_TOKEN"] if inputs.get("hf_token_secret") else []
    return {"required": ["NGC_API_KEY"], "any_of": [], "optional": optional}


def startup_summary(state: dict[str, Any]) -> dict[str, Any]:
    minutes, source = nd_contract.startup_minutes(nd.run_inputs(state))
    chunk = nd_contract.CHUNK_SECONDS if minutes is not None else None
    return {"timeout_min": minutes, "source": source, "chunk_s": chunk}


USER_TEXT = {
    "host_uid_gid0": 'your user and group 0 (-u "$(id -u):0")',
    "host_uid": 'your user id only (-u "$(id -u)")',
    "image": "the image's own user (no -u)",
}
PUBLIC_PAGE_WARNING = "taken from the NIM's public page, not run by the skill authors"


def not_passed(runner: str, flag: str) -> str:
    """What the summary says for a start flag that the runner of the run does not pass."""
    return f"not set by this run ({families.runner_label(runner)} passes no {flag})"


def restart_summary(state: dict[str, Any], inputs: dict[str, Any], plan: Any, row: dict[str, Any]) -> str:
    """The restart policy of the run. On Docker it comes from the function that renders the
    script (a model-free run has its own default), so it equals the script's `--restart`."""
    make = getattr(runners.runner_of(state), "restart_for", None) if state["target"] == "docker" else None
    if make is not None:
        try:
            return make(inputs)
        except ValueError:  # RenderError: the render step refuses this input before approval
            pass
    return inputs.get("restart") or (plan["restart"] if plan else row["restart"])


def family_spec(state: dict[str, Any]) -> dict[str, Any]:
    """The `family_spec` block of the approval summary for a NIM that is not a catalog LLM: what
    this family needs, so the user sees every flag that differs from an LLM start before the
    token. Names only for credentials; every warning line must be shown to the user."""
    inputs = nd.run_inputs(state)
    summary = family_summary(state)
    family, how = families.detect(inputs)
    row = families.spec(family, inputs)
    # only the docker runner renders the family plan; the nim CLI runner ("bare") passes none of the
    # start flags and publishes on every address, whatever bind_address says
    runner = runners.name_of(state) if state["target"] == "docker" else ""
    bare = bool(runner) and runner != families.PLAN_RUNNER
    plan = families.docker_plan(inputs) if runner == families.PLAN_RUNNER else None
    port = inputs.get("port") or inputs.get("container_port") or 8000
    bind = plan["bind"] if plan else None
    legacy = state["target"] == "docker" and not plan  # a catalog VLM or model-free run: the script's own start
    if legacy and not bare:
        try:
            bind = families.legacy_bind(inputs)  # None: every interface, unless the user set bind_address
        except ValueError:  # RenderError: the render step refuses this input before approval
            bind = None
    publish = f"{bind}:{port} (this machine only)" if bind == "127.0.0.1" else (
        f"every interface, port {port}" if bind or legacy else f"port {port}")  # fmt: skip
    native = family in ("embedding", "reranking") and row["protocol"] == families.NATIVE_PROTOCOL
    model = inputs.get("engine_model_name") or (
        "NIM default (not pinned): it may download a larger model" if native else "not applicable")  # fmt: skip
    folder = str(inputs.get("weights_dir") or "").strip()
    mount = next((role for role in (plan or {}).get("roles", []) if role["role"] == "weights"), None)
    if folder and mount:  # only the weights mount of the plan is real
        weights = f"folder {folder}, {'read-write' if mount['mode'] == 'rw' else 'read-only'}"
    elif folder:
        weights = f"weights_dir {folder} is ignored: this run does not mount it"
    elif native:
        weights = "download inside the container with HF_TOKEN or NGC_API_KEY (by name)"
    else:
        weights = "not applicable"
    keys = credentials_summary(state)
    names = [name for group in keys["any_of"] for name in group]
    credentials = {**keys, "passed": (
        f"the first of {', '.join(names)} that is set when the script runs" if names else "by name only")}  # fmt: skip
    warnings = list(plan["warnings"]) if plan else []
    if legacy and bind != "127.0.0.1":
        warnings.append("published on every interface: this API has no authentication")
    if bare:
        warnings.append(families.runner_note(runner))
        if str(inputs.get("bind_address") or "").strip():
            warnings.append(f"bind_address is ignored by {families.runner_label(runner)}: nim run publishes on every address")
    if plan:
        warnings += families.cache_warnings(inputs, plan)
        if folder and row["profile"] == "none":
            warnings += families.weights_problem(folder, row["weights_subdir"])[1]
    guess = families.guess_warning(family, how)
    if guess:
        warnings.append(guess)
    if row["verified"] == "docs" and family == "bionemo":
        warnings.append(f"the start flags and the request of this NIM are {PUBLIC_PAGE_WARNING}")
    elif row.get("request_verified") == "docs":
        warnings.append(f"the smoke request is {PUBLIC_PAGE_WARNING}")
    elif row["verified"] == "docs" and family in ("embedding", "reranking"):
        warnings.append(f"this protocol's start flags are {PUBLIC_PAGE_WARNING}")
    if family in ("embedding", "reranking") and row["protocol"] and row["protocol_how"] == "default":
        warnings.append("the protocol (native or Triton) was guessed from the image name")
    if family in ("embedding", "reranking") and native and not inputs.get("engine_model_name"):
        warnings.append("no model chosen: the NIM default runs and may download a larger model")
    if summary["source"] == "default" and not is_model_free(state):
        warnings.append(FAMILY_NOT_DETECTED)
    smoke_note = row["smoke_text"]
    if row["level_expected"] == "health_only":
        smoke_note += (
            "; after ready the result asks whether to record it as ready but not tested "
            "(give --request-file to test a request)"
        )
    minutes, source = nd_contract.startup_minutes(inputs)
    startup = {"timeout_min": minutes, "source": source, "text": f"up to {minutes} minutes" if minutes else "900 s"}
    if row.get("row") == "openfold/openfold2":
        startup["note"] = "provisional: the first start was not measured on an idle GPU"
    user = USER_TEXT[plan["user"] if plan else row["user"]]
    shm = plan["shm"] if plan else row["shm"]
    restart = restart_summary(state, inputs, plan, row)
    if bare:  # the script of the runner has none of these flags
        user, shm, restart = (not_passed(runner, flag) for flag in ("-u", "--shm-size", "--restart"))
    return {
        "family": family,
        "family_source": summary["source"],
        "protocol": row["protocol"],
        "protocol_source": row["protocol_how"] if row["protocol"] else None,
        "api": row["api"],
        "ready": "GET /v1/health/ready (HTTP 200 decides)"
        + (", then /v1/models" if row["models"] == "required" else ""),
        "smoke": {"request": smoke_note, "level_expected": row["level_expected"]},
        "model": model,
        "profile": "none to pin: this NIM chooses its own build" if row["profile"] == "none" else row["profile"],
        "user": user,
        "cache": f"{mounts_summary(state)[0].get('host_path', '')} -> {mounts_summary(state)[0]['container']}"
        if plan and mounts_summary(state) else None,
        "mounts": mounts_summary(state),
        "credentials": credentials,
        "startup": startup,
        "target": row["target"],
        "shm": shm,
        "ulimits": plan["ulimits"] if plan else [],
        "restart": restart,
        "publish": publish,
        "weights_source": weights,
        "verified": row["verified"],
        "warnings": warnings,
    }


def pin_summary(state: dict[str, Any]) -> dict[str, Any]:
    inputs = nd.run_inputs(state)
    pin = engineargs.engine_pin(inputs)
    mode = nd_contract.profile_mode(state)
    via, tp, pp = pin.via, pin.tp, pin.pp
    if pin.mode == "automatic":
        if nd.gpu_count(state) == 1:
            via, tp, pp = "implicit_single_gpu", 1, 1
        else:
            via = "none"
    return {"mode": mode, "profile": pin.profile, "via": via, "tp": tp, "pp": pp, "lora": pin.lora}


def model_free_summary(state: dict[str, Any]) -> dict[str, Any]:
    """The `model_free` block of the approval summary (the model-free run only)."""
    inputs = nd.run_inputs(state)
    source = None
    try:
        source = modelsource.parse_source(inputs.get("model_path"))
    except ValueError:
        pass
    entry = state.get("inputs", {}).get("served_model_name") or {}
    revision = "not pinned (main)"
    if source is not None and source.kind in ("hf", "ngc", "modelscope"):
        if source.revision:
            revision = f"revision {source.revision}"
    elif source is not None:
        revision = "not applicable"
    args = nd.parse_extra_args(inputs.get("extra_args")) if inputs.get("extra_args") else []
    pin = pin_summary(state)
    fit = nd_contract.fit_view(state)
    remote = bool(source and source.kind != "local")
    first = (
        "downloads the model into the cache folder, then builds profiles; ready can take many minutes"
        if remote
        else "reads the model from the mounted folder, then builds profiles; ready can take several minutes"
    )
    block = {
        "image": inputs.get("image"),
        "engine": modelsource.engine_of(inputs.get("image")),
        "model_source": inputs.get("model_path"),
        "model_source_kind": source.kind if source else None,
        "revision": revision,
        "served_model_name": served_name(state),
        "served_model_name_source": entry.get("source", "default") if entry else "default",
        "engine_args": args,
        "pin": pin,
        "first_start": first,
        "trust_remote_code": _trust_flag(args) or _trust_env(inputs),
        "skip_fit_listing": fit["status"] == "skipped",
        "fit": fit,
        "env_unreviewed": engineargs.env_unreviewed(inputs.get("env")),
    }
    block["warnings"] = model_free_warnings(state, inputs, args, pin, fit)
    return block


def _trust_flag(args: list[str]) -> bool:
    """True for every spelling of the flag (`--trust-remote-code=true`, `--TRUST_REMOTE_CODE`)."""
    return any(engineargs.normalise_flag(token) == "--trust-remote-code" for token in args)


def _trust_env(inputs: dict[str, Any]) -> bool:
    env = inputs.get("env") if isinstance(inputs.get("env"), dict) else {}
    return str(env.get(engineargs.CODE_LOADING_ENV, "")).lower() in engineargs.TRUE_TEXT


def model_free_warnings(
    state: dict[str, Any], inputs: dict[str, Any], args: list[str], pin: dict[str, Any],
    fit: dict[str, Any],
) -> list[str]:  # fmt: skip
    """Red-line text the user must see before approving."""
    found: list[str] = []
    if _trust_flag(args) or _trust_env(inputs):
        keys = nd_contract.required_keys(inputs)
        held = ["HF_TOKEN"] if "HF_TOKEN" in keys["optional"] else []
        held += ["NGC_API_KEY"] if "NGC_API_KEY" in keys["required"] else []
        who = f" that holds {' and '.join(held)}" if held else ""
        found.append(f"runs code from the model repository inside a container{who}")
    found += [f"unreviewed engine argument: {name}" for name in engineargs.unreviewed_args(args)]
    proxies = engineargs.proxy_names(inputs.get("env"))
    if proxies:
        found.append(f"proxy variables set ({', '.join(proxies)}): the model download goes through them")
    if (inputs.get("gpus") == "all") and pin.get("tp"):
        found.append(f"gpus=all: the container sees every GPU, the pin uses {pin['tp']}")
    if modelsource.engine_of(inputs.get("image")) == "sglang":
        found.append(handoff.SGLANG_WARNING)
    if modelsource.is_end_of_support(inputs.get("image")):
        found.append("the model-free repository model-free-nim is End of Support")
    named = nd.gpu_count(state)
    seen = fit.get("gpu_count_seen")
    if seen is not None and named is not None and seen != named:
        found.append(f"the listing saw {seen} GPU(s), the run names {named}")
    if fit.get("status") == "low_memory" and fit.get("suggested_max_model_len"):
        found.append(
            f"the NIM lists this profile as low memory: it suggests --max-model-len="
            f"{fit['suggested_max_model_len']}"
        )
    if fit.get("status") == "unparsed":
        found.append("the listing could not be matched to the pin: fit not confirmed")
    if fit.get("status") == "skipped":
        found.append("fit check skipped by the user")
    return found


def approval_summary(state: dict[str, Any]) -> dict[str, Any]:
    """What the agent shows the user before asking for the token."""
    artifacts = current_artifacts(state)
    context = nd.input_value(state, "context") or ""
    namespace = nd.input_value(state, "namespace") or ""
    rolling_back = state["state"] == "rollback"
    token = approval_token(artifacts, context, namespace, docs_signature(state))
    docs = docs_summary(state)
    port_entry = state.get("inputs", {}).get("container_port") or {}
    why = port_entry.get("note") or "given by the user or the docs"
    port_source = f"{port_entry.get('source')}: {why}" if port_entry else None
    return {
        "run_id": state["run_id"],
        "target": state["target"],
        "model": nd.input_value(state, "model"),
        "image": nd.input_value(state, "image"),
        "namespace": namespace,
        "context": context,
        "gpus": nd.input_value(state, "gpus"),
        "placement": placement_summary(state)
        if state["target"] in ("helm", "nim-operator") else None,
        "name": nd.input_value(state, "name"),
        "port": nd.input_value(state, "port"),
        "defaults": defaulted(state),
        "container_port": nd.input_value(state, "container_port"),
        "port_source": port_source,
        "docs": {
            k: docs.get(k)
            for k in (
                "mode",
                "urls",
                "doc_version",
                "fetched_at",
                "note",
                "reason",
                "version_check",
            )
        },
        "docs_warning": docs["warning"],
        "run_basis": docs["run_basis"],
        "model_profile": nd.input_value(state, "model_profile"),
        "extra_args": nd.input_value(state, "extra_args"),
        "env": nd.input_value(state, "env"),
        "family": family_summary(state),
        "profile_mode": nd_contract.profile_mode(state),
        **(
            {"profile_note": "no profile is pinned: the NIM chooses"}
            if nd_contract.profile_mode(state) == "automatic" and not is_model_free(state)
            else {}
        ),
        "mounts": mounts_summary(state),
        "credentials": credentials_summary(state),
        "startup": startup_summary(state),
        **({"model_free": model_free_summary(state)} if is_model_free(state) else {}),
        **({"family_spec": family_spec(state)} if family_of(state) != "llm" else {}),
        **({"warnings": ignored} if (ignored := families.ignored_inputs(nd.run_inputs(state))) else {}),
        "handoff": handoff.summary(state),
        "objects": describe_objects(state, artifacts),
        "artifacts": [
            {"path": str(artifact_path(state, k)), "sha256": s} for k, s in artifacts.items()
        ],
        "apply_command": rollback_command(state) if rolling_back else apply_command(state),
        "token": token,
        "approve_command": script(f"nimdeploy.py approve {state['run_id']} --token {token}"),
        "instruction": instruction(state, rolling_back),
        "apply_note": APPLY_NOTE,
    }


def main(argv: list[str] | None = None) -> None:
    parser = nd.JsonArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Example: python3 scripts/nextstep.py 20260101T000000-helm-qwen",
    )
    parser.add_argument("run", help="run id")
    args = parser.parse_args(argv)
    try:
        state = nd.load_state(args.run)
    except (FileNotFoundError, ValueError) as exc:
        fix = f"List runs with: {script('nimdeploy.py list')}"
        nd.emit(False, "unknown", "ask_user", errors=[nd.error("run_not_found", str(exc), fix)])
    nd.emit(True, state["state"], next_step(state)[0], status_facts(state))


if __name__ == "__main__":
    main()
