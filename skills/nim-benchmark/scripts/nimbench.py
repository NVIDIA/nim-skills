#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""nimbench: measure a running NIM endpoint for speed (AIPerf) and accuracy (NeMo Gym or native suites).

Commands:
  check     read /v1/models of the endpoint (and the baseline endpoint); send no load.
  perf      plan, then run, a speed benchmark. --dry-run prints the plan and its plan id.
  accuracy  plan, then run, accuracy test sets. --dry-run prints the plan and its plan id.
  compare   compare a run folder with a baseline run folder and write the verdict.

--family says what the NIM is: llm (text, the default), vlm (reads images), embedding, reranking or
bionemo. The family decides the load: AIPerf chat, AIPerf embeddings or rankings, or a small
closed-loop client for a BioNeMo NIM (no AIPerf and no Docker). Quality checks of the last four
families are native suites that run from this machine (no Gym image).

A live perf or accuracy run needs --approved PLAN_ID, the value --dry-run printed. The plan id
covers the endpoint and the baseline endpoint, so load on either one is approved. A baseline
is optional: with one the run gives a verdict, without one it reports numbers only.

Prints one JSON object: {"ok", "state", "next", "facts", "errors": [{"code", "message", "fix"}]}.
Exit codes: 0 ok, 2 bad input, 3 precondition failed, 4 external tool failed, 5 refused.
Never prompts. Logs go to stderr. Stdlib only.
"""

from __future__ import annotations

import argparse
import ipaddress
import json
import shutil
import socket
import subprocess
import sys
import urllib.parse
from pathlib import Path
from typing import Any, NoReturn

sys.path.insert(0, str(Path(__file__).resolve().parent))

import nb_accuracy
import nb_common
import nb_compare
import nb_families
import nb_loadgen
import nb_native
import nb_perf
import nb_stats
import nb_suites
import nb_tokenizer
from nb_common import (
    EXIT_EXTERNAL,
    EXIT_INPUT,
    EXIT_PRECONDITION,
    EXIT_REFUSED,
    ContractParser,
    emit,
    error,
)

Errors = list[dict[str, str]]
DEPLOY_SCHEMA = "nim-deploy/endpoint-v1"  # what nim-deploy record writes for --from


def is_url(text: str) -> bool:
    return text.startswith(("http://", "https://"))


def split_ints(text: str, name: str) -> list[int]:
    try:
        values = [int(part) for part in text.split(",") if part.strip()]
    except ValueError:
        values = []
    if not values or any(v < 1 for v in values):
        raise ValueError(f"{name} must be positive whole numbers, comma separated")
    return values


def input_errors(args: argparse.Namespace, argv: list[str]) -> Errors:
    """Validate shared client flags and refuse credentials given as flag values."""
    errors: Errors = []
    for flag in ("api_key_env", "baseline_api_key_env", "judge_api_key_env"):
        name = getattr(args, flag, None)
        if name and not nb_common.VARIABLE_NAME.match(name):
            errors.append(
                error(
                    "literal_secret",
                    f"--{flag.replace('_', '-')} must be a variable name",
                    "Put the key in an environment variable and give its name",
                )
            )
    if any(nb_common.TOKEN_SHAPES.search(text) for text in argv) and not errors:
        errors.append(
            error(
                "literal_secret",
                "a flag value looks like a credential",
                "Pass the name of an environment variable, never the value",
            )
        )
    if getattr(args, "client", None) == "kubernetes" and not (args.namespace and args.pod):
        errors.append(
            error(
                "bad_input",
                "--client kubernetes needs --namespace and --pod",
                "Name the client pod",
            )
        )
    return errors


def update_manifest(
    out: Path,
    args: argparse.Namespace,
    names: list[str],
    section: str,
    data: dict[str, Any],
    pid: str,
) -> dict[str, Any]:
    """Add one mode's section to the run's manifest.json and return the manifest."""
    path = out / "manifest.json"
    manifest: dict[str, Any] = nb_common.read_json(path) if path.exists() else {}
    for mode in nb_compare.MODES:
        previous = manifest.get(mode)
        if isinstance(previous, dict):
            for field in ("endpoint", "model"):
                if field in manifest:
                    previous.setdefault(field, manifest[field])
    endpoint = nb_common.split_endpoint(args.endpoint)[0]
    manifest.update(
        {
            "schema": "nim-benchmark/manifest-v1",
            "skill_version": nb_common.VERSION,
            "endpoint": endpoint,
            "model": args.model,
            "family": data.get("family", "llm"),
            "endpoint_models": names,
        }
    )
    manifest.setdefault("plan_ids", {})[section] = pid
    manifest[section] = {
        k: v for k, v in data.items() if k not in ("key_env", "judge_key_env", "endpoint", "model")
    }
    manifest[section].update(endpoint=endpoint, model=args.model)
    # Each section names the deployment its own numbers came from, and only when this run was
    # given --from: a later run never credits older numbers to its deployment, or the reverse.
    if getattr(args, "deploy_handoff", None):
        manifest[section]["deployment"] = args.deploy_handoff
    nb_common.write_json(path, manifest)
    return manifest


def baseline_spec(args: argparse.Namespace) -> dict[str, Any] | None:
    """What the user gave as a baseline, in a form the plan id can cover."""
    if not args.baseline:
        return None
    if is_url(args.baseline):
        return {
            "kind": "endpoint",
            "endpoint": nb_common.split_endpoint(args.baseline)[0],
            "model": args.baseline_model or args.model,
            "key_env": args.baseline_api_key_env,
        }
    manifest = Path(args.baseline) / "manifest.json"
    digest = nb_common.sha256_text(manifest.read_text()) if manifest.exists() else "missing"
    return {"kind": "run", "path": str(Path(args.baseline).resolve()), "manifest": digest}


def check_endpoint(
    args: argparse.Namespace,
    base: str,
    model: str,
    key_env: str | None = None,
    family: str | None = None,
) -> tuple[list[str], Errors]:
    """Probe from the Kubernetes client pod, or from this host for other clients.

    A family that is not a chat one also needs its readiness route; the chat families probe as
    before, so the call stays what it was for them.
    """
    family = family or getattr(args, "family_resolved", "llm")
    extra = {} if nb_families.is_chat(family) else {"family": family}
    if getattr(args, "client", None) == "kubernetes":
        return nb_common.check_endpoint(base, model, key_env, pod=(args.namespace, args.pod), **extra)
    return nb_common.check_endpoint(base, model, key_env, **extra)


def client_pod_status(args: argparse.Namespace) -> tuple[bool, Errors]:
    """The client pod's own state (it exists, aiperf runs in it), looked at once per command."""
    status = getattr(args, "client_pod_status", None)
    if status is None:
        status = nb_common.check_client_pod(args.namespace, args.pod)
        args.client_pod_status = status
    return status  # type: ignore[no-any-return]


def precondition_errors(
    args: argparse.Namespace,
    spec: dict[str, Any] | None,
    need_docker: bool,
    plan: dict[str, Any] | None = None,
) -> Errors:
    """Check the endpoints and the client before any load. Sends no load.

    A plan that needs no AIPerf (a BioNeMo load, a native quality suite) needs no `aiperf` on the
    PATH, no version check and no Docker either: its requests are sent from this process. The
    endpoint health probe of its family stays.
    """
    client = getattr(args, "client", "none")
    family = (plan or {}).get("family") or getattr(args, "family_resolved", "llm")
    in_process = (plan or {}).get("endpoint_type") in ("loadgen", "native") or (
        plan is None and not nb_families.uses_aiperf(family)
    )
    if client == "kubernetes" and not shutil.which("kubectl"):
        return [error("client_missing", "kubectl is not on the PATH", "Install kubectl")]
    errors: Errors = []
    if client == "kubernetes":
        _ok, errors = client_pod_status(args)
        if errors:  # no probe can work through a pod that is missing or has no aiperf
            return list(errors)
    base, _ = nb_common.split_endpoint(args.endpoint)
    _names, found = check_endpoint(args, base, args.model, args.api_key_env, family)
    errors += found
    if spec and spec["kind"] == "endpoint":
        _n, found = check_endpoint(args, spec["endpoint"], spec["model"], spec["key_env"], family)
        errors += [{**e, "message": "baseline: " + e["message"]} for e in found]
    info = plan or {}
    judge = info.get("judge")
    if judge:
        judge_base, _ = nb_common.split_endpoint(judge["endpoint"])
        _j, found = check_endpoint(args, judge_base, judge["model"], info.get("judge_key_env"), "llm")
        errors += [{**e, "message": "judge: " + e["message"]} for e in found]
    if spec and spec["kind"] == "run" and spec["manifest"] == "missing":
        errors.append(
            error("bad_input", f"{spec['path']} has no manifest.json", "Give a finished run folder")
        )
    if in_process:
        return errors
    if (need_docker or client == "docker") and not shutil.which("docker"):
        errors.append(
            error(
                "docker_missing",
                "docker is not on the PATH",
                "Install Docker, or run performance mode with --client local",
            )
        )
    if client == "local" and not shutil.which("aiperf"):
        errors.append(
            error(
                "client_missing",
                "aiperf is not on the PATH",
                "pip install aiperf==" + nb_common.AIPERF_VERSION,
            )
        )
    if client == "local" and args.command == "perf" and shutil.which("aiperf"):
        try:
            done = nb_common.run_command(["aiperf", "--version"], timeout=60)
            valid = done.returncode == 0 and nb_common.aiperf_version_ok(done.stdout + done.stderr)
        except (OSError, subprocess.TimeoutExpired):
            valid = False
        if not valid:
            errors.append(
                error(
                    "client_version_mismatch",
                    f"the local client must run AIPerf {nb_common.AIPERF_VERSION}",
                    "Install aiperf==" + nb_common.AIPERF_VERSION + " on this host",
                )
            )
    baseline_key = spec.get("key_env") if spec and spec["kind"] == "endpoint" else None
    if not errors and args.command == "perf" and (args.api_key_env or baseline_key):
        if client in ("local", "kubernetes"):
            argv = nb_perf.keyed_profile_argv([])
            if client == "kubernetes":
                argv = ["kubectl", "exec", "-n", args.namespace, args.pod, "--", *argv]
            try:
                ready = nb_common.run_command(argv, timeout=60).returncode == 0
            except (OSError, subprocess.TimeoutExpired):
                ready = False
            if not ready:
                errors.append(error(
                    "client_missing", "the AIPerf launcher cannot run a keyed benchmark",
                    f"Install AIPerf {nb_common.AIPERF_VERSION} with a standard Python launcher "
                    "in the selected client",
                ))
    return errors


def finish_plan(args: argparse.Namespace, plan: dict[str, Any], need_docker: bool) -> str:
    """Handle --dry-run and the approval gate. Returns the plan id when the run may start."""
    spec = plan["baseline"]
    docker_client = need_docker or plan.get("client_target") == "docker"
    if args.allow_host_network and not docker_client:
        emit(False, "bad_arguments", "fix_errors", errors=[error(
            "bad_input", "--allow-host-network applies only to Docker clients",
            "Remove --allow-host-network or use a Docker client",
        )], code=EXIT_INPUT)
    network_errors: Errors = []
    if docker_client:
        plan["docker_network"] = "host" if args.allow_host_network else "bridge"
        endpoints = [plan["endpoint"]]
        if spec and spec["kind"] == "endpoint":
            endpoints.append(spec["endpoint"])
        if judge := plan.get("judge"):
            endpoints.append(judge["endpoint"])
        if plan["docker_network"] == "bridge" and any(map(is_loopback, endpoints)):
            network_errors.append(error(
                "docker_endpoint_unreachable",
                "A Docker bridge client cannot reach a loopback address on the host",
                "Give an endpoint reachable from Docker, use --client local for performance, "
                "or ask the user to authorize --allow-host-network",
            ))
    pid = nb_common.plan_id(plan)
    errors = network_errors or precondition_errors(args, spec, need_docker, plan)
    if args.dry_run:
        emit(
            not errors,
            "planned",
            "ask_user_to_approve" if not errors else "fix_errors",
            {"plan_id": pid, "plan": plan},
            errors,
            EXIT_PRECONDITION if errors else 0,
        )
    if args.approved != pid:
        emit(
            False,
            "not_approved",
            "dry_run_again",
            {"plan_id": pid, "approved": args.approved or ""},
            [
                error(
                    "not_approved",
                    "the plan id was not approved, or the plan changed",
                    "Run with --dry-run, show the plan, and use the plan id the user approves",
                )
            ],
            EXIT_REFUSED,
        )
    if errors:
        emit(
            False, "precondition_failed", "fix_errors", {"plan_id": pid}, errors, EXIT_PRECONDITION
        )
    return pid


def with_endpoint(plan: dict[str, Any], spec: dict[str, Any]) -> dict[str, Any]:
    """The same plan pointed at the baseline endpoint."""
    return {
        **plan,
        "endpoint": spec["endpoint"],
        "model": spec["model"],
        "key_env": spec["key_env"],
    }


def baseline_side(run_plan: dict[str, Any], spec: dict[str, Any]) -> dict[str, Any]:
    """The run plan pointed at the baseline endpoint, with the endpoint the plan id was made with.

    The closed-loop client and the native suites check that a plan hashes to the approved id; the
    baseline side of the same approved plan names its candidate so that check can still be made.
    """
    candidate = {k: run_plan[k] for k in ("endpoint", "model", "key_env")}
    return {**with_endpoint(run_plan, spec), "candidate": candidate}


def verdicts_path(out: Path) -> Path:
    return out / "compare.json"


def result_fingerprint(folder: Path, mode: str) -> str | None:
    """Bind a verdict to its mode's manifest, summary, and item scores."""
    try:
        manifest = nb_common.read_json(folder / "manifest.json")
        if not isinstance(manifest, dict) or not isinstance(manifest.get(mode), dict):
            return None
        plans = manifest.get("plan_ids", {})
        if not isinstance(plans, dict):
            return None
        paths = sorted((folder / mode).rglob("scores.json")) if mode == "accuracy" else []
        paths.append(folder / mode / "summary.json")
        evidence = {str(p.relative_to(folder)): p.read_text() for p in paths}
        section = manifest[mode]
        evidence["manifest"] = nb_common.canonical_json(
            {
                "mode": {k: v for k, v in section.items() if k not in ("endpoint", "model")},
                "plan_id": plans.get(mode),
                "endpoint": section.get("endpoint", manifest.get("endpoint")),
                "model": section.get("model", manifest.get("model")),
            }
        )
        return nb_common.sha256_text(nb_common.canonical_json(evidence))
    except (OSError, ValueError, KeyError):
        return None



def finish_run(
    out: Path,
    args: argparse.Namespace,
    manifest: dict[str, Any],
    verdicts: dict[str, Any],
    problems: Errors,
    facts: dict[str, Any],
    modes: tuple[str, ...],
) -> None:
    """Save the verdicts, write the report and print the result.

    The verdicts of `modes` replace the saved ones, so a rerun with no baseline, or a refused
    one, never shows an earlier run's verdict. Other modes keep theirs only while both
    candidate and baseline evidence still match.
    """
    saved = nb_common.read_json(verdicts_path(out)) if verdicts_path(out).exists() else {}
    if not isinstance(saved, dict):
        saved = {}
    previous = saved.pop("_provenance", {})
    if not isinstance(previous, dict):
        previous = {}
    preserved: dict[str, Any] = {}
    provenance: dict[str, Any] = {}
    for mode, value in saved.items():
        proof = previous.get(mode, {})
        if mode not in nb_compare.MODES or mode in modes or not isinstance(proof, dict):
            continue
        baseline = proof.get("baseline")
        if not isinstance(baseline, str) or not baseline:
            continue
        candidate_hash = result_fingerprint(out, mode)
        baseline_hash = result_fingerprint(Path(baseline), mode)
        if (
            candidate_hash
            and baseline_hash
            and proof.get("candidate_hash") == candidate_hash
            and proof.get("baseline_hash") == baseline_hash
        ):
            preserved[mode] = value
            provenance[mode] = proof
    preserved.update(verdicts)
    for mode in verdicts:
        baseline = out / "baseline" if is_url(args.baseline) else Path(args.baseline)
        provenance[mode] = {
            "candidate_hash": result_fingerprint(out, mode),
            "baseline": str(baseline.resolve()),
            "baseline_hash": result_fingerprint(baseline, mode),
        }
    saved = {**preserved, **({"_provenance": provenance} if provenance else {})}
    nb_common.write_json(verdicts_path(out), saved)
    nb_common.write_text(out / "report.md", nb_compare.report_md(manifest, out, saved))
    facts = {**facts, "report": str(out / "report.md"), "verdicts": verdicts}
    refused = [p for p in problems if p["code"] == "baseline_mismatch"]
    if refused:
        emit(False, "baseline_mismatch", "report_without_verdict", facts, problems, EXIT_REFUSED)
    if problems:
        emit(False, "tool_failed", "fix_errors", facts, problems, EXIT_EXTERNAL)
    emit(True, "done", "report_to_user", facts)


def run_baseline(
    out: Path, spec: dict[str, Any] | None, margin: float, mode: str
) -> tuple[dict[str, Any], Errors]:
    """Compare one mode with the baseline. An endpoint baseline was already run into out/baseline."""
    if spec is None:
        return {}, []
    base_dir = out / "baseline" if spec["kind"] == "endpoint" else Path(spec["path"])
    return nb_compare.compare_dirs(out, base_dir, margin, (mode,))


# Options that belong to some families only. A value the user typed for another family is refused
# (`family_option_mismatch`); a value at its default is not an option the user typed.
FAMILY_OPTIONS = (
    ("osl", "--osl", ("llm", "vlm")),
    ("isl", "--isl", ("llm", "vlm", "embedding")),
    ("images_per_request", "--images-per-request", ("vlm",)),
    # a text run that is given image sizes is told to add --images-per-request (bad_input)
    ("image_width", "--image-width", ("llm", "vlm")),
    ("image_height", "--image-height", ("llm", "vlm")),
    ("image_format", "--image-format", ("llm", "vlm")),
    ("shape", "--shape", ("embedding",)),
    ("batch_size", "--batch-size", ("embedding",)),
    ("passages", "--passages", ("reranking",)),
    ("passage_tokens", "--passage-tokens", ("reranking",)),
    ("query_tokens", "--query-tokens", ("reranking",)),
    ("gpus", "--gpus", ("bionemo",)),
    ("request_file", "--request-file", ("bionemo",)),
    ("request_timeout", "--request-timeout", ("bionemo",)),
    ("tokenizer", "--tokenizer", ("llm", "vlm", "embedding", "reranking")),
)
# a refusal that is about the situation, not about a typo: exit 3 like the other preconditions
PRECONDITION_CODES = ("family_client_unsupported",)


def fail_arguments(errors: Errors) -> NoReturn:
    """Print the argument errors and exit: 3 when every one is a precondition, else 2."""
    code = EXIT_PRECONDITION if all(e["code"] in PRECONDITION_CODES for e in errors) else EXIT_INPUT
    emit(False, "bad_arguments", "fix_errors", errors=errors, code=code)


def resolve_family(args: argparse.Namespace, need_flag: bool) -> tuple[str, str, Errors]:
    """The family of this run, how it was decided, and the errors: a plan never guesses silently.

    The user's --family wins. Images, or --vlm, say the NIM reads images. A served name that
    plainly belongs to another family (an embedding model, a reranker, a biology NIM) is refused
    for a plan until the user says --family: a chat plan would call it with the wrong kind of request.
    """
    explicit = getattr(args, "family", None)
    images = getattr(args, "images_per_request", 0) or 0
    vision = bool(getattr(args, "vlm", False)) or images > 0
    errors: Errors = []
    if explicit:
        family, source = explicit, "user"
        if vision and explicit != "vlm":
            flag = "--vlm" if getattr(args, "vlm", False) else "--images-per-request"
            errors.append(mismatch_error(flag, ("vlm",), explicit))
    elif vision:
        family, source = "vlm", "user"
    else:
        family, source = "llm", "default"
        guessed = nb_families.guess(args.model)
        if need_flag and guessed in nb_families.NON_CHAT:
            errors.append(
                error(
                    "family_required",
                    f"the served name {args.model} looks like {article(guessed)} {guessed} NIM, and no --family was given",
                    f"Say --family {guessed} (or --family llm to plan a chat run anyway)",
                )
            )
    if family in nb_families.NON_CHAT and nb_common.is_hosted(args.endpoint):
        errors.append(
            error(
                "bad_input",
                "the hosted API is not measured for this family: its routes are not verified there",
                "Use the URL of a NIM you run, or --family llm for a chat model",
            )
        )
    for name, flag, families in FAMILY_OPTIONS:
        value = vars(args).get(name)
        typed = (value or 0) > 0 if name == "images_per_request" else value is not None
        if typed and family not in families:
            errors.append(mismatch_error(flag, families, family))
    args.family_resolved = family
    unique = [e for i, e in enumerate(errors) if e not in errors[:i]]
    return family, source, unique


def mismatch_error(flag: str, families: tuple[str, ...], family: str) -> dict[str, str]:
    return error(
        "family_option_mismatch",
        f"{flag} belongs to {' or '.join(families)} runs, and this run is {family}",
        "Drop it, or set the right --family",
    )


def positive(args: argparse.Namespace, names: tuple[tuple[str, str], ...]) -> Errors:
    """Refuse a count option that is zero or negative."""
    return [
        error("bad_input", f"{flag} must be 1 or more", f"Fix {flag}")
        for attr, flag in names
        if vars(args).get(attr) is not None and vars(args)[attr] < 1
    ]


def perf_settings(
    args: argparse.Namespace, family: str
) -> tuple[dict[str, Any], list[int] | None, Errors]:
    """The workload of a perf plan: what the user typed, else the family's defaults."""
    errors = positive(
        args,
        (
            ("batch_size", "--batch-size"),
            ("passages", "--passages"),
            ("passage_tokens", "--passage-tokens"),
            ("query_tokens", "--query-tokens"),
            ("gpus", "--gpus"),
            ("requests", "--requests"),
            ("request_timeout", "--request-timeout"),
            ("isl", "--isl"),
            ("osl", "--osl"),
        ),
    )
    defaults = nb_families.defaults_for(family, shape=args.shape, gpus=args.gpus)
    loads: list[int] | None = None
    try:
        loads = split_ints(args.loads, "--loads") if args.loads else list(defaults["loads"])
    except ValueError as exc:
        errors.append(error("bad_input", str(exc), "Fix --loads"))
    images = args.images_per_request or defaults.get("images_per_request", 0)
    sides = tuple(v for v in (args.image_width, args.image_height) if v is not None)
    errors += nb_families.cap_errors(
        loads=loads,
        requests=args.requests,
        repeats=None if family in nb_families.CHAT else args.repeats,
        items_per_request=args.batch_size,
        passages=args.passages,
        request_timeout=args.request_timeout,
        image_sides=sides,
    )
    settings: dict[str, Any] = {"images": images}
    if family in nb_families.CHAT:
        settings["isl"] = args.isl or defaults["isl"]
        settings["osl"] = args.osl or defaults["osl"]
        if (args.image_width is not None or args.image_height is not None) and not images:
            errors.append(
                error(
                    "bad_input",
                    "--image-width and --image-height need --images-per-request",
                    "Give the number of images per request, or drop the image flags for a text model",
                )
            )
        if any(v is not None and v < 1 for v in sides):
            errors.append(
                error(
                    "bad_input",
                    "image sizes must be 1 or more",
                    "Fix --image-width and --image-height",
                )
            )
    elif family == "embedding":
        settings.update(
            shape=defaults["shape"],
            items_per_request=args.batch_size or defaults["items_per_request"],
            isl=args.isl or defaults["isl"],
            input_type=defaults["input_type"],
            truncate=defaults["truncate"],
        )
    elif family == "reranking":
        settings.update(
            passages=args.passages or defaults["passages"],
            passage_tokens=args.passage_tokens or defaults["passage_tokens"],
            query_tokens=args.query_tokens or defaults["query_tokens"],
            truncate=defaults["truncate"],
        )
    else:
        settings.update(
            gpus=defaults["gpus"],
            request_timeout_s=args.request_timeout or defaults["request_timeout_s"],
        )
    return settings, loads, errors


def bionemo_pool(args: argparse.Namespace) -> tuple[nb_loadgen.Pool | None, Errors]:
    """The requests a BioNeMo run sends: a request file, else the authored pool of the NIM."""
    request_file = getattr(args, "request_file", None)  # only perf has the flag
    if request_file:
        try:
            return nb_loadgen.load_request_file(request_file), []
        except nb_loadgen.RequestFileError as exc:
            return None, [
                error(
                    "request_file_invalid",
                    f"the request file cannot be used: {exc}",
                    "Fix the file; its content is never printed",
                )
            ]
    pool = nb_loadgen.pool_for(args.model)
    if pool is None:
        return None, [
            error(
                "family_unknown_nim",
                f"--model {args.model} names no BioNeMo NIM with a request set "
                f"({', '.join(sorted(nb_loadgen.POOL_TABLE))})",
                "Name one of them, or give --request-file",
            )
        ]
    return pool, []


def cmd_perf(args: argparse.Namespace) -> None:
    family, _source, errors = resolve_family(args, need_flag=True)
    if args.repeats < nb_common.MIN_REPEATS:
        errors.append(
            error(
                "bad_input",
                f"--repeats {args.repeats} is below {nb_common.MIN_REPEATS}",
                "Use at least 3 repeats",
            )
        )
    if args.images_per_request < 0:
        errors.append(
            error("bad_input", "--images-per-request must be 0 or more", "Use 0 for a text model")
        )
    settings, loads, more = perf_settings(args, family)
    errors += more
    client = args.client
    if family == "bionemo":
        # these requests are sent from this process: AIPerf, Docker and a pod have no part in it
        if client not in (None, "local"):
            errors.append(
                error(
                    "family_client_unsupported",
                    f"--client {client} cannot run a BioNeMo load: its requests are sent from this machine",
                    "Omit --client",
                )
            )
        client = "local"
    else:
        client = client or "docker"
        if nb_families.row(family)["needs_tokenizer"]:
            if not args.tokenizer:
                errors.append(
                    error(
                        "bad_input",
                        f"--tokenizer is needed for a {family} run",
                        "Give the Hugging Face id that matches the model, or builtin "
                        "(lengths are then approximate)",
                    )
                )
            else:
                errors += nb_tokenizer.tokenizer_errors(args.tokenizer, client, family=family)
    pool: nb_loadgen.Pool | None = None
    if family == "bionemo":
        pool, more = bionemo_pool(args)
        errors += more
    if errors:
        fail_arguments(errors)
    args.client = client  # the resolved client: the preconditions and the probes read it
    base, _ = nb_common.split_endpoint(args.endpoint)
    plan = nb_perf.build_plan(
        endpoint=base,
        model=args.model,
        tokenizer=args.tokenizer if nb_families.row(family)["needs_tokenizer"] else None,
        loads=loads or [],
        repeats=args.repeats,
        isl=settings.get("isl"),
        osl=settings.get("osl"),
        key_env=args.api_key_env,
        target=client,
        image=args.client_image,
        namespace=args.namespace,
        pod=args.pod,
        images=settings["images"],
        image_width=args.image_width,
        image_height=args.image_height,
        image_format=args.image_format or nb_perf.DEFAULT_IMAGE_FORMAT,
        family=family,
        shape=settings.get("shape"),
        items_per_request=settings.get("items_per_request"),
        input_type=settings.get("input_type"),
        truncate=settings.get("truncate"),
        passages=settings.get("passages"),
        passage_tokens=settings.get("passage_tokens"),
        query_tokens=settings.get("query_tokens"),
        gpus=settings.get("gpus"),
        nim=pool.nim if pool else None,
        request_set_sha256=pool.sha256 if pool else None,
        request_timeout_s=settings.get("request_timeout_s"),
        requests=args.requests,
    )
    plan["baseline"] = baseline_spec(args)
    sides = 2 if plan["baseline"] and plan["baseline"]["kind"] == "endpoint" else 1
    plan.update(nb_perf.load_summary(plan, sides))
    pid = finish_plan(args, plan, need_docker=False)
    out = Path(args.out)
    run_plan = {**plan, "plan_id": pid}
    names, _ = check_endpoint(args, base, args.model, args.api_key_env)
    result = nb_perf.run_plan(run_plan, out, pool=pool) if pool else nb_perf.run_plan(run_plan, out)
    summary = {k: result[k] for k in ("loads", "incomplete", "cache_salt")}
    if args.deploy_handoff:
        summary["deployment"] = args.deploy_handoff["sha256"]
    nb_common.write_json(
        out / "perf" / "summary.json", summary
    )
    manifest = update_manifest(out, args, names, "perf", plan, pid)
    spec = plan["baseline"]
    problems: Errors = list(result["problems"])
    client_not_stopped = result["client_not_stopped"]
    if spec and spec["kind"] == "endpoint" and not client_not_stopped:
        side = out / "baseline"
        base_plan = baseline_side(run_plan, spec)
        base_result = (
            nb_perf.run_plan(base_plan, side, pool=pool) if pool else nb_perf.run_plan(base_plan, side)
        )
        nb_common.write_json(
            side / "perf" / "summary.json",
            {k: base_result[k] for k in ("loads", "incomplete", "cache_salt")},
        )
        base_names, _ = check_endpoint(args, spec["endpoint"], spec["model"], spec["key_env"])
        side_args = argparse.Namespace(endpoint=spec["endpoint"], model=spec["model"])
        update_manifest(side, side_args, base_names, "perf", {**with_endpoint(plan, spec)}, pid)
        problems += base_result["problems"]
        client_not_stopped = base_result["client_not_stopped"]
    verdicts, refused = (
        ({}, []) if client_not_stopped
        else run_baseline(out, spec, nb_stats.DEFAULT_MARGIN_POINTS, "perf")
    )
    finish_run(
        out,
        args,
        manifest,
        verdicts,
        problems + refused,
        {
            "plan_id": pid,
            "loads": result["loads"],
            "incomplete": result["incomplete"],
            "run_had_request_errors": result["run_had_request_errors"],
            "cache_salt": result["cache_salt"],
        },
        ("perf",),
    )


def judge_errors(args: argparse.Namespace, sets: list[str]) -> Errors:
    """The judge rules. A judged test set needs a named judge that is not a model under test."""
    judged = [s for s in sets if s in nb_accuracy.JUDGED_SETS]
    given = bool(args.judge_endpoint or args.judge_model)
    if judged and not (args.judge_endpoint and args.judge_model):
        return [
            error(
                "judge_required",
                f"{', '.join(judged)} is graded by an LLM judge",
                "Give --judge-endpoint and --judge-model: a model that is not the one measured",
            )
        ]
    if given and not judged:
        return [
            error(
                "bad_input",
                "no selected test set uses a judge, so the judge flags would do nothing",
                "Drop the judge flags, or select a vision test set",
            )
        ]
    if not judged:
        return []
    judge = (nb_common.split_endpoint(args.judge_endpoint)[0], args.judge_model)
    measured = [(nb_common.split_endpoint(args.endpoint)[0], args.model)]
    if args.baseline and is_url(args.baseline):
        measured.append(
            (nb_common.split_endpoint(args.baseline)[0], args.baseline_model or args.model)
        )
    if judge in measured:
        return [
            error(
                "self_judging",
                "the judge is the same endpoint and model as one being measured",
                "Use a different judge model: a model must not grade its own answers",
            )
        ]
    return []


def accuracy_sets(args: argparse.Namespace, family: str) -> tuple[list[str], Errors]:
    """The test sets of an accuracy plan, and the errors for a set that does not fit the family.

    Gym sets (text, and vision with a judge) belong to llm and vlm. A native suite belongs to one
    family. With no --sets a family runs its own suites; --vlm keeps its meaning of the Gym vision sets.
    """
    if args.sets:
        sets = [x.strip() for x in args.sets.split(",") if x.strip()]
    elif args.vlm:
        sets = list(nb_accuracy.VISION_SETS)
    else:
        sets = list(nb_accuracy.FAMILY_SETS.get(family, nb_accuracy.TEXT_SETS))
    errors: Errors = []
    unknown = [x for x in sets if x not in nb_accuracy.SETS]
    if not sets or unknown:
        errors.append(
            error(
                "bad_input",
                f"unknown test set: {', '.join(unknown) or '(none)'}",
                "Use: " + ", ".join(nb_accuracy.SETS),
            )
        )
    for name in sets:
        if name in nb_accuracy.NATIVE_SETS and name not in nb_accuracy.FAMILY_SETS.get(family, ()):
            errors.append(
                error(
                    "family_option_mismatch",
                    f"the test set {name} belongs to a different family than {family}",
                    "Drop it, or set the right --family",
                )
            )
        if name in nb_accuracy.GYM_SETS and family not in nb_families.CHAT:
            errors.append(
                error(
                    "family_option_mismatch",
                    f"the Gym test set {name} runs chat requests, and this run is {family}",
                    f"Use the native suite of the family: {', '.join(nb_accuracy.FAMILY_SETS.get(family, ()))}",
                )
            )
    if any(x in nb_accuracy.NATIVE_SETS for x in sets) and any(x in nb_accuracy.GYM_SETS for x in sets):
        errors.append(
            error(
                "bad_input",
                "a Gym test set and a native suite cannot share one plan: they have different margins "
                "and run in different places",
                "Plan them separately, into the same --out if you want one report",
            )
        )
    return sets, errors


def article(word: str) -> str:
    """"a" or "an" for the family name in a message."""
    return "an" if word[:1] in "aeiou" else "a"


def native_errors(args: argparse.Namespace, sets: list[str]) -> Errors:
    """The options that need, or cannot be used with, the native suites."""
    native = [x for x in sets if x in nb_accuracy.NATIVE_SETS]
    gym = [x for x in sets if x in nb_accuracy.GYM_SETS]
    errors: Errors = []
    if args.items is not None:
        if not native:
            errors.append(error("bad_input", "--items is for the native suites", "Drop --items, or use --limit for a Gym set"))
        for name in native:
            low, top = nb_accuracy.MIN_ITEMS[name], nb_accuracy.MAX_ITEMS[name]
            if not low <= args.items <= top:
                errors.append(
                    error(
                        "bad_input",
                        f"--items {args.items} is outside {low} to {top} for {name}",
                        f"Use --items from {low} to {top}",
                    )
                )
    if args.floor is not None:
        if not native:
            errors.append(error("bad_input", "--floor is for the native suites", "Drop --floor"))
        if not 0 <= args.floor <= 100:
            errors.append(error("bad_input", "--floor is a percent from 0 to 100", "Fix --floor"))
    if args.limit is not None and not gym:
        errors.append(error("bad_input", "--limit is for the Gym sets", "Use --items for a native suite"))
    if gym and not nb_accuracy.is_pinned(args.gym_image or ""):
        errors.append(
            error(
                "image_not_pinned",
                "--gym-image must end in @sha256:<64 hex>",
                "Pin the NeMo Gym image by digest",
            )
        )
    if args.gym_image and not gym:
        errors.append(
            error(
                "bad_input",
                "no selected test set runs in Gym, so --gym-image would do nothing",
                "Drop --gym-image, or select a Gym test set",
            )
        )
    return errors


def cmd_accuracy(args: argparse.Namespace) -> None:
    if args.vlm and args.family not in (None, "vlm"):
        fail_arguments([mismatch_error("--vlm", ("vlm",), args.family)])
    family, _source, errors = resolve_family(args, need_flag=True)
    sets, found = accuracy_sets(args, family)
    errors += found
    errors += native_errors(args, sets)
    if args.limit is not None and args.limit < 1:
        errors.append(error("bad_input", "--limit must be 1 or more", "Fix --limit"))
    errors += judge_errors(args, sets)
    pool: nb_loadgen.Pool | None = None
    if "bio_golden" in sets:
        pool, found = bionemo_pool(args)
        errors += found
    if errors:
        fail_arguments(errors)
    all_native = all(x in nb_accuracy.NATIVE_SETS for x in sets)
    _, v1 = nb_common.split_endpoint(args.endpoint)
    judge = None
    if args.judge_endpoint:
        judge = {
            "endpoint": nb_common.split_endpoint(args.judge_endpoint)[1],
            "model": args.judge_model,
        }
    max_tokens = args.max_tokens or (
        nb_native.VLM_MAX_TOKENS if all_native else nb_accuracy.DEFAULT_MAX_TOKENS
    )
    plan = nb_accuracy.build_plan(
        endpoint_v1=v1,
        model=args.model,
        sets=sets,
        limit=args.limit,
        full=args.full,
        repeats=args.repeats,
        temperature=args.temperature,
        max_tokens=max_tokens,
        key_env=args.api_key_env,
        image=args.gym_image,
        judge=judge,
        judge_key_env=args.judge_api_key_env,
        family=family,
        items=args.items,
        nim=pool.nim if pool else None,
        request_set_sha256=pool.sha256 if pool else None,
        request_timeout_s=nb_families.row("bionemo")["default_request_timeout_s"] if pool else None,
    )
    plan["baseline"] = baseline_spec(args)
    margin = args.margin
    if margin is None:
        margin = nb_accuracy.NATIVE_MARGIN_POINTS if all_native else nb_stats.DEFAULT_MARGIN_POINTS
    plan["margin"] = margin  # it changes the verdict, so the approval covers it
    if args.floor is not None:
        plan["floor"] = args.floor  # so does a floor
    pid = finish_plan(args, plan, need_docker=not all_native)
    out = Path(args.out)
    run_plan = {**plan, "plan_id": pid}
    if args.deploy_handoff:  # not in the plan id: resume only sets measured on this deployment
        run_plan["deployment"] = args.deploy_handoff["sha256"]
    names, _ = check_endpoint(
        args, nb_common.split_endpoint(args.endpoint)[0], args.model, args.api_key_env
    )
    result = nb_accuracy.run_plan(run_plan, out)
    summary = {"sets": result["sets"]}
    if args.deploy_handoff:
        summary["deployment"] = args.deploy_handoff["sha256"]
    nb_common.write_json(out / "accuracy" / "summary.json", summary)
    manifest = update_manifest(out, args, names, "accuracy", plan, pid)
    spec = plan["baseline"]
    problems: Errors = list(result["problems"])
    client_not_stopped = result["client_not_stopped"]
    if spec and spec["kind"] == "endpoint" and not client_not_stopped:
        side = out / "baseline"
        base_plan = baseline_side(run_plan, spec)
        base_plan.pop("deployment", None)  # the baseline endpoint is not the handed-off one
        base_plan["endpoint"] = nb_common.split_endpoint(spec["endpoint"])[1]
        base_result = nb_accuracy.run_plan(base_plan, side)
        nb_common.write_json(side / "accuracy" / "summary.json", {"sets": base_result["sets"]})
        side_args = argparse.Namespace(endpoint=spec["endpoint"], model=spec["model"])
        side_plan = {k: v for k, v in base_plan.items() if k != "candidate"}
        update_manifest(side, side_args, [], "accuracy", side_plan, pid)
        problems += base_result["problems"]
        client_not_stopped = base_result["client_not_stopped"]
    verdicts, refused = (
        ({}, []) if client_not_stopped
        else run_baseline(out, spec, margin, "accuracy")
    )
    finish_run(
        out,
        args,
        manifest,
        verdicts,
        problems + refused,
        {"plan_id": pid, "sets": result["sets"]},
        ("accuracy",),
    )


def cmd_compare(args: argparse.Namespace) -> None:
    if is_url(args.baseline):
        emit(
            False,
            "bad_arguments",
            "fix_errors",
            errors=[
                error(
                    "bad_input",
                    "compare reads run folders",
                    "To compare with an endpoint, use perf or accuracy with --baseline URL",
                )
            ],
            code=EXIT_INPUT,
        )
    out = Path(args.run)
    verdicts, problems = nb_compare.compare_dirs(out, Path(args.baseline), args.margin)
    manifest = (
        nb_common.read_json(out / "manifest.json") if (out / "manifest.json").exists() else {}
    )
    finish_run(out, args, manifest, verdicts, problems, {}, nb_compare.MODES)


def cmd_check(args: argparse.Namespace) -> None:
    family, source, found = resolve_family(args, need_flag=False)
    if found:
        fail_arguments(found)
    spec = baseline_spec(args)
    args.client = args.client or "docker"  # the default of perf: test the client perf would use
    errors = precondition_errors(args, spec, need_docker=False)
    base, _ = nb_common.split_endpoint(args.endpoint)
    in_pod = getattr(args, "client", None) == "kubernetes"
    pod_ready = False
    if in_pod and shutil.which("kubectl"):
        pod_ready = client_pod_status(args)[0]
    names: list[str] = []
    if not in_pod or pod_ready:
        names, _ = check_endpoint(args, base, args.model, args.api_key_env)
    facts: dict[str, Any] = {
        "served_models": names,
        "family": family,
        "family_source": source,
        "docker": bool(shutil.which("docker")),
        # With a Kubernetes client the pod runs AIPerf, so that is the fact that matters.
        "aiperf": pod_ready if in_pod else bool(shutil.which("aiperf")),
        "aiperf_in": f"pod {args.namespace}/{args.pod}" if in_pod else "this machine",
        "deployment": args.deploy_handoff,
    }
    guessed = nb_families.guess(args.model)
    if source == "default" and guessed in nb_families.NON_CHAT:
        facts["family_hint"] = f"the served name looks like {article(guessed)} {guessed} NIM: say --family {guessed}"
    if not nb_families.is_chat(family) and not in_pod:
        facts["health"] = nb_common.health_status(base, args.api_key_env) == 200
    emit(
        not errors,
        "checked",
        "ask_user" if not errors else "fix_errors",
        facts,
        errors,
        EXIT_PRECONDITION if errors else 0,
    )


def add_endpoint_flags(p: argparse.ArgumentParser, with_run: bool) -> None:
    p.add_argument("--endpoint", help="OpenAI-compatible URL, for example http://host:8000/v1")
    p.add_argument("--model", help="served model name, as /v1/models lists it")
    p.add_argument(
        "--from",
        dest="from_file",
        metavar="FILE",
        help="endpoint.json that nim-deploy wrote for a verified run; gives --endpoint and --model",
    )
    p.add_argument("--api-key-env", help="NAME of the variable that holds the endpoint key")
    p.add_argument("--baseline", help="a baseline endpoint URL, or a finished run folder")
    p.add_argument("--baseline-model", help="served model name at the baseline endpoint")
    p.add_argument(
        "--baseline-api-key-env", help="NAME of the variable that holds the baseline key"
    )
    if with_run:
        p.add_argument("--out", required=True, help="run folder to write")
        p.add_argument(
            "--dry-run", action="store_true", help="print the plan and its plan id; send no load"
        )
        p.add_argument("--approved", help="the plan id the user approved")


def add_family_flag(p: argparse.ArgumentParser) -> None:
    p.add_argument(
        "--family",
        choices=nb_families.FAMILIES,
        help="what the NIM is: llm (text, the default), vlm (reads images), embedding, "
        "reranking or bionemo",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = ContractParser(
        description="Measure a running NIM endpoint for speed and accuracy.",
        epilog="Example: python3 scripts/nimbench.py perf --endpoint http://gpu-01:8000/v1 "
        "--model qwen7b --tokenizer Qwen/Qwen2.5-7B-Instruct --out runs/a --dry-run",
    )
    sub = parser.add_subparsers(dest="command", required=True, parser_class=ContractParser)
    check = sub.add_parser("check", help="read /v1/models; send no load")
    add_endpoint_flags(check, with_run=False)
    add_family_flag(check)
    check.add_argument(
        "--client",
        choices=("docker", "local", "kubernetes"),
        help="where AIPerf would run, as for perf (default docker); only that client is tested",
    )
    check.add_argument("--namespace", help="namespace of the client pod")
    check.add_argument("--pod", help="client pod with python3 installed")
    perf = sub.add_parser("perf", help="speed benchmark: AIPerf, or a small client for BioNeMo")
    add_endpoint_flags(perf, with_run=True)
    add_family_flag(perf)
    perf.add_argument(
        "--tokenizer",
        help="Hugging Face tokenizer id of the model, or builtin (lengths are then approximate); "
        "not used for bionemo",
    )
    perf.add_argument(
        "--loads", help="concurrency levels, comma separated; the default depends on the family"
    )
    perf.add_argument(
        "--repeats", type=int, default=nb_common.MIN_REPEATS, help="repeats per load, at least 3"
    )
    perf.add_argument("--isl", type=int, help="input tokens (llm, vlm; embedding per input)")
    perf.add_argument("--osl", type=int, help="output tokens (llm, vlm)")
    perf.add_argument(
        "--shape",
        choices=("query", "passage"),
        help="embedding: short queries, or long passages in batches (default passage)",
    )
    perf.add_argument("--batch-size", type=int, help="embedding: inputs per request")
    perf.add_argument("--passages", type=int, help="reranking: passages per query")
    perf.add_argument("--passage-tokens", type=int, help="reranking: tokens per passage")
    perf.add_argument("--query-tokens", type=int, help="reranking: tokens per query")
    perf.add_argument("--gpus", type=int, help="bionemo: GPUs behind the NIM (loads are this and one more)")
    perf.add_argument(
        "--request-file",
        help='bionemo: a JSON file {"path": "/route", "requests": [body, ...]} for a NIM with no built-in set',
    )
    perf.add_argument("--requests", type=int, help="requests per run (default depends on the family)")
    perf.add_argument(
        "--request-timeout", type=int, help="bionemo: seconds to wait for one request (default 600)"
    )
    perf.add_argument(
        "--client",
        choices=("docker", "local", "kubernetes"),
        help="where AIPerf runs (default docker); bionemo needs none",
    )
    perf.add_argument(
        "--client-image", default=nb_common.DEFAULT_CLIENT_IMAGE, help="image for --client docker"
    )
    perf.add_argument(
        "--images-per-request",
        type=int,
        default=0,
        help="images in every request, for a vision-language model; 0 means a text model",
    )
    perf.add_argument("--image-width", type=int, help="image width in pixels, default 512")
    perf.add_argument("--image-height", type=int, help="image height in pixels, default 512")
    perf.add_argument(
        "--image-format",
        choices=nb_perf.IMAGE_FORMATS,
        help="image file format (default jpeg)",
    )
    perf.add_argument("--namespace", help="namespace of the client pod, for --client kubernetes")
    perf.add_argument("--pod", help="client pod that has aiperf installed, for --client kubernetes")
    acc = sub.add_parser("accuracy", help="accuracy test sets: NeMo Gym in Docker, or native suites")
    add_endpoint_flags(acc, with_run=True)
    add_family_flag(acc)
    for benchmark in (perf, acc):
        benchmark.add_argument(
            "--allow-host-network",
            action="store_true",
            help="give the Docker client host network access in the approved plan",
        )
    acc.add_argument(
        "--gym-image", help="NeMo Gym image pinned by digest, name@sha256:...; Gym sets only"
    )
    acc.add_argument(
        "--sets",
        help="test sets, comma separated; default is the text sets, the family's native suites, "
        "or the vision sets with --vlm",
    )
    acc.add_argument(
        "--vlm",
        action="store_true",
        help="the model reads images: default to the Gym vision sets labbench2_vlm and gdp_pdf",
    )
    acc.add_argument("--judge-endpoint", help="OpenAI-compatible URL of the judge, for vision sets")
    acc.add_argument("--judge-model", help="served model name of the judge")
    acc.add_argument("--judge-api-key-env", help="NAME of the variable that holds the judge key")
    acc.add_argument(
        "--limit", type=int, help="items per Gym test set; default is every item, MMLU-Pro 2000"
    )
    acc.add_argument("--items", type=int, help="items per native suite (bio_golden: requests)")
    acc.add_argument(
        "--floor",
        type=float,
        help="native suites: a floor in percent; the verdict is against it when there is no baseline",
    )
    acc.add_argument("--full", action="store_true", help="run every item of every Gym test set")
    acc.add_argument(
        "--repeats", type=int, default=1, help="answers per item; use more with temperature above 0"
    )
    acc.add_argument(
        "--temperature",
        type=float,
        default=nb_accuracy.DEFAULT_TEMPERATURE,
        help="sampling temperature",
    )
    acc.add_argument(
        "--max-tokens",
        type=int,
        help="output token limit (default 4096 for Gym sets, 64 for the vision suite)",
    )
    acc.add_argument(
        "--margin",
        type=float,
        help="pass margin in points (default 1 for Gym sets, 5 for native suites)",
    )
    cmp_ = sub.add_parser("compare", help="compare a run folder with a baseline run folder")
    cmp_.add_argument("run", help="the run folder")
    cmp_.add_argument("--baseline", required=True, help="the baseline run folder")
    cmp_.add_argument(
        "--margin",
        type=float,
        help="pass margin in points (default 1 for Gym sets, 5 for native suites)",
    )
    return parser


def valid_handoff_url(url: str) -> bool:
    if any(char in "?#" or ord(char) < 32 or ord(char) == 127 for char in url):
        return False
    try:
        parts = urllib.parse.urlsplit(url)
        parts.port  # noqa: B018 - raises on a bad port
    except ValueError:
        return False
    return (
        parts.scheme in ("http", "https")
        and bool(parts.hostname)
        and parts.username is None
        and not parts.path.rstrip("/").endswith("/v1")
    )


def is_loopback(url: str) -> bool:
    """True when the URL names this machine (localhost, 127.0.0.0/8, ::1 in any spelling)."""
    try:
        host = (urllib.parse.urlsplit(url).hostname or "").lower().removesuffix(".")
    except ValueError:
        return False  # The endpoint probe reports malformed URLs without credentials.
    if host == "localhost" or host.endswith(".localhost"):
        return True
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        try:  # accept the same alternate numeric IPv4 forms as the system resolver, without DNS
            address = ipaddress.IPv4Address(socket.inet_aton(host))
        except (OSError, ValueError):
            return False
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None:
        address = address.ipv4_mapped
    return address.is_loopback or address.is_unspecified


def deploy_handoff(args: argparse.Namespace) -> tuple[Errors, int]:
    """Fill --endpoint and --model from nim-deploy's endpoint.json, or require both flags.

    The file must be a verified nim-deploy run. A flag the user also gave must agree with it:
    a different endpoint or model is refused, never silently preferred."""
    args.deploy_handoff = None
    if not args.from_file:
        if args.endpoint and args.model:
            return [], 0
        fix = "Give --endpoint and --model, or --from the endpoint.json that nim-deploy wrote"
        return [error("bad_input", "--endpoint and --model are required", fix)], EXIT_INPUT
    path = Path(args.from_file)
    fix = "Pass the endpoint.json from `nimdeploy.py record RUN --result ok` (facts.endpoint_file)"
    try:
        path = path.expanduser()  # RuntimeError for ~user of an unknown account
        text = path.read_text(encoding="utf-8")
        data = json.loads(text)
    except (OSError, ValueError, RuntimeError) as exc:
        return [error("bad_handoff", f"cannot read {path}: {exc}", fix)], EXIT_INPUT
    if not isinstance(data, dict) or data.get("schema") != DEPLOY_SCHEMA:
        message = f"{path} is not a nim-deploy endpoint file ({DEPLOY_SCHEMA})"
        return [error("bad_handoff", message, fix)], EXIT_INPUT
    endpoint, model = data.get("endpoint"), data.get("model")
    if not (isinstance(endpoint, str) and valid_handoff_url(endpoint)) or not (
        isinstance(model, str) and model
    ):
        message = (
            f"{path} needs a model and an endpoint base URL without credentials, query, fragment, "
            "or trailing /v1"
        )
        return [error("bad_handoff", message, fix)], EXIT_INPUT
    if data.get("result") != "ok":
        run_id, result = data.get("run_id"), data.get("result")
        message = f"nim-deploy run {run_id} was not verified (result {result!r})"
        fix = "Finish the deployment with nim-deploy first, or give --endpoint and --model"
        return [error("handoff_not_verified", message, fix)], EXIT_PRECONDITION
    if args.api_key_env and not args.endpoint:
        message = "--from with --api-key-env needs an explicit --endpoint"
        fix = "Give the trusted endpoint URL for this key with --endpoint"
        return [error("handoff_endpoint_required", message, fix)], EXIT_INPUT
    errors: Errors = []
    deployed = nb_common.split_endpoint(endpoint)[0]
    if args.endpoint and nb_common.split_endpoint(args.endpoint)[0] != deployed:
        errors.append(
            error(
                "handoff_mismatch",
                f"--endpoint does not match the endpoint in {path}",
                "Use a handoff for the expected endpoint, or drop --from and give --model",
            )
        )
    if args.model and args.model != model:
        errors.append(
            error(
                "handoff_mismatch",
                f"--model {args.model} is not {model} from {path}",
                "Drop --model to use the deployed one, or drop --from",
            )
        )
    loopback = is_loopback(endpoint)
    if getattr(args, "client", None) == "kubernetes" and (data.get("port_forward") or loopback):
        # The deployed URL is on this machine (a port-forward, or a local container): a pod
        # cannot reach it, so its probes and load would hit the pod itself.
        errors.append(
            error(
                "handoff_unreachable_from_pod",
                f"{endpoint} is reached on this machine, not from a pod",
                "Drop --from and give --endpoint with the in-cluster Service URL and --model "
                f"{model}, or use --client local with the port-forward running",
            )
        )
    if errors:
        return errors, EXIT_PRECONDITION
    args.endpoint, args.model = endpoint, model
    args.deploy_handoff = {
        "file": str(path.resolve()),
        "sha256": nb_common.sha256_text(text),
        "deploy_run": data.get("run_id"),
        "target": data.get("target"),
        "image": data.get("image"),
        "model_profile": data.get("model_profile"),
        "profile_check": data.get("profile_check"),
        "port_forward": data.get("port_forward"),
    }
    return [], 0


def main(argv: list[str] | None = None) -> None:
    raw = sys.argv[1:] if argv is None else argv
    args = build_parser().parse_args(raw)
    errors = input_errors(args, raw)
    if errors:
        emit(False, "bad_arguments", "fix_errors", errors=errors, code=EXIT_INPUT)
    if args.command != "compare":
        errors, code = deploy_handoff(args)
        if errors:
            emit(False, "bad_arguments", "fix_errors", errors=errors, code=code)
    {"check": cmd_check, "perf": cmd_perf, "accuracy": cmd_accuracy, "compare": cmd_compare}[
        args.command
    ](args)


if __name__ == "__main__":
    main()
