#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""nb_perf: performance mode. Plans, runs and checks AIPerf runs against one endpoint.

A plan has a family (nb_families.py). Chat NIMs (llm, vlm) and the retrievers (embedding,
reranking) run through AIPerf; a BioNeMo NIM runs through the closed-loop client of nb_loadgen.py.

It builds the plan, starts AIPerf in a client (this host, a Docker container or a Kubernetes pod
you name), and reads each run's export file. It trusts the file, never the exit code: a missing,
short, cancelled or failed export is refused. A run counts only with every request answered,
and a load counts only when every planned repeat (at least three) is counted. Seeds are 100 x load + repeat, and every run
gets a fresh cache salt so one run cannot reuse another run's cached prompts.
Run it to print the defaults: python3 scripts/nb_perf.py --defaults.
Exit codes: 0 ok, 2 bad input. Never prompts. Logs go to stderr. Stdlib only.
"""

from __future__ import annotations

import secrets
import shlex
import statistics
import subprocess
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import nb_common
import nb_families
import nb_loadgen
from nb_common import (
    AIPERF_VERSION,
    DEFAULT_CLIENT_IMAGE,
    MIN_REPEATS,
    ContractParser,
    emit,
    error,
)

DEFAULT_LOADS = (8, 32, 128)
DEFAULT_ISL, DEFAULT_OSL = 1024, 256
DEFAULT_IMAGE_SIDE = 512
DEFAULT_IMAGE_FORMAT = "jpeg"
IMAGE_FORMATS = ("jpeg", "png")
# AIPerf makes a new random-noise image for every request, so a server's image cache cannot
# make a repeated image look fast. This is its own default, written out so it is in the plan.
IMAGE_SOURCE = "noise"
EXPORT_NAME = "profile_export_aiperf.json"
LOG_NAME = "aiperf.log"
# AIPerf files that hold the raw prompts and answers; they are removed after each run
RAW_FILES = ("inputs.json", "profile_export.jsonl")
SUPPORTED_SCHEMA_MAJOR = "1"
RETRIES = 1  # one more try for a run that had failed requests
# AIPerf export key -> (our key, lower is better), for the chat families
METRICS = nb_families.CHAT_METRICS
LATENCY_KEYS = ("time_to_first_token", "inter_token_latency", "request_latency")
# fields that must match for two runs to be compared; an absent one compares as its legacy value
# (nb_families.MATCH_DEFAULTS), so a run written before the families existed still matches
MATCH_FIELDS = (
    "aiperf_version",
    "client_target",
    "client_image",
    "family",
    "endpoint_type",
    "isl",
    "osl",
    "loads",
    "repeats",
    "seeds",
    "tokenizer",
    "requests_per_load",
    "extra_inputs",
    "images_per_request",
    "image_width",
    "image_height",
    "image_format",
    "image_source",
    "shape",
    "items_per_request",
    "input_type",
    "truncate",
    "passages",
    "passage_tokens",
    "query_tokens",
    "nim",
    "request_set_sha256",
    "request_timeout_s",
    "gpus",
    "warmup_requests",
)
LOADGEN_EXPORT = "loadgen_export.json"
# verdicts of the closed-loop client that are reported under their own error code
LOADGEN_CODES = ("loadgen_bad_response", "loadgen_payload_rejected", "endpoint_unreachable", "not_approved")


def seed_for(load: int, repeat: int) -> int:
    return 100 * load + repeat


def requests_for(load: int, family: str = "llm") -> int:
    """Requests per run: ten per concurrent slot and never fewer than 40; BioNeMo is slow: 4 and 8."""
    return nb_families.requests_for(load, family)


def build_plan(
    *,
    endpoint: str,
    model: str,
    tokenizer: str | None,
    loads: list[int],
    repeats: int,
    isl: int | None,
    osl: int | None,
    key_env: str | None,
    target: str,
    image: str | None,
    namespace: str | None,
    pod: str | None,
    images: int = 0,
    image_width: int | None = None,
    image_height: int | None = None,
    image_format: str = DEFAULT_IMAGE_FORMAT,
    family: str = "llm",
    shape: str | None = None,
    items_per_request: int | None = None,
    input_type: str | None = None,
    truncate: str | None = None,
    passages: int | None = None,
    passage_tokens: int | None = None,
    query_tokens: int | None = None,
    gpus: int | None = None,
    nim: str | None = None,
    request_set_sha256: str | None = None,
    request_timeout_s: int | None = None,
    requests: int | None = None,
) -> dict[str, Any]:
    """Everything a performance run will do. Its hash is the plan id the user approves.

    The family decides the endpoint type and which workload fields exist; a field that does not
    belong to the family is left out, so it cannot differ between two plans of one family.
    With images above 0 the model is a vision-language model: every request carries that many
    synthetic images of one size.
    """
    if images > 0 and family == "llm":
        family = "vlm"
    spec = nb_families.row(family)
    common: dict[str, Any] = {
        "mode": "perf",
        "family": family,
        "endpoint_type": spec["endpoint_type"],
        "endpoint": endpoint,
        "model": model,
        "loads": loads,
        "repeats": repeats,
        "seeds": [seed_for(load, r) for load in loads for r in range(1, repeats + 1)],
        "requests_per_load": {
            str(load): requests if requests else requests_for(load, family) for load in loads
        },
        "aiperf_version": AIPERF_VERSION if spec["aiperf"] else None,
        "client_target": target,
        "client_image": image if target == "docker" and spec["aiperf"] else None,
        "namespace": namespace,
        "pod": pod,
        "key_env": key_env,
    }
    if family == "bionemo":
        return {
            **common,
            "nim": nim,
            "request_set_sha256": request_set_sha256,
            "request_timeout_s": request_timeout_s,
            "gpus": gpus,
            "warmup_requests": spec["warmup_requests"],
        }
    plan: dict[str, Any] = {**common, "tokenizer": tokenizer}
    if family == "embedding":
        plan.update(
            {
                "shape": shape,
                "items_per_request": items_per_request,
                "isl": isl,
                "input_type": input_type,
                "truncate": truncate,
                "extra_inputs": {"input_type": input_type, "truncate": truncate},
            }
        )
        return plan
    if family == "reranking":
        plan.update(
            {
                "passages": passages,
                "passage_tokens": passage_tokens,
                "query_tokens": query_tokens,
                "truncate": truncate,
                "extra_inputs": {"truncate": truncate},
            }
        )
        return plan
    vision = images > 0
    plan.update(
        {
            "isl": isl,
            "osl": osl,
            "extra_inputs": {"ignore_eos": True},
            "images_per_request": images,
            "image_width": (image_width or DEFAULT_IMAGE_SIDE) if vision else None,
            "image_height": (image_height or DEFAULT_IMAGE_SIDE) if vision else None,
            "image_format": image_format if vision else None,
            "image_source": IMAGE_SOURCE if vision else None,
        }
    )
    return plan


def load_summary(plan: dict[str, Any], sides: int = 1) -> dict[str, int]:
    """The request count and peak concurrency the plan shows. A baseline endpoint doubles the count."""
    per_side = sum(plan["requests_per_load"].values()) * plan["repeats"]
    return {"total_requests": per_side * sides, "peak_concurrency": max(plan["loads"])}


def aiperf_args(
    plan: dict[str, Any], load: int, repeat: int, artifact_dir: str, salt: str | None
) -> list[str]:
    """The AIPerf command line for one load and repeat. It holds no secret.

    A chat plan streams and fixes the output length. A retriever plan has neither: no
    `--streaming`, no `--osl`, no `ignore_eos` and no `cache_salt`, because the NIM's schema
    refuses fields it does not know (a 422 on every request).
    """
    family = plan.get("family", "llm")
    chat = nb_families.is_chat(family)
    args = [
        "aiperf",
        "profile",
        "--model",
        plan["model"],
        "--url",
        plan["endpoint"],
        "--endpoint-type",
        plan.get("endpoint_type", "chat"),
    ]
    if chat:
        args.append("--streaming")
    args += [
        "--tokenizer",
        plan["tokenizer"],
        "--concurrency",
        str(load),
        "--request-count",
        str(plan["requests_per_load"][str(load)]),
        "--random-seed",
        str(seed_for(load, repeat)),
    ]
    if family == "embedding":
        args += ["--isl", str(plan["isl"]), "--isl-stddev", "0"]
        args += ["--batch-size-text", str(plan["items_per_request"])]
    elif family == "reranking":
        args += [
            "--rankings-passages-mean",
            str(plan["passages"]),
            "--rankings-passages-stddev",
            "0",
            "--rankings-passages-prompt-token-mean",
            str(plan["passage_tokens"]),
            "--rankings-passages-prompt-token-stddev",
            "0",
            "--rankings-query-prompt-token-mean",
            str(plan["query_tokens"]),
            "--rankings-query-prompt-token-stddev",
            "0",
        ]
    else:
        args += ["--isl", str(plan["isl"]), "--osl", str(plan["osl"]), "--osl-stddev", "0"]
    args += ["--artifact-dir", artifact_dir]
    for key, value in plan.get("extra_inputs", {}).items():
        args += ["--extra-inputs", f"{key}:{str(value).lower() if isinstance(value, bool) else value}"]
    if plan.get("images_per_request"):
        args += [
            "--image-batch-size",
            str(plan["images_per_request"]),
            "--image-width-mean",
            str(plan["image_width"]),
            "--image-width-stddev",
            "0",
            "--image-height-mean",
            str(plan["image_height"]),
            "--image-height-stddev",
            "0",
            "--image-format",
            plan["image_format"],
            "--image-source",
            plan["image_source"],
        ]
    if salt and nb_families.row(family)["uses_salt"]:
        args += ["--extra-inputs", f"cache_salt:{salt}"]
    return args


# AIPerf 0.13.0's profile CLI constructs a plan, then invokes this same runner.
# Resolve all CLI options before reading the key so config errors cannot include its value.
KEYED_AIPERF_PROFILE = """
import os
import sys

from aiperf.cli import app
from aiperf.cli_runner import run_benchmark
from aiperf.config.flags.resolver import resolve_config
from aiperf.config.loader import build_benchmark_plan

# An empty argument list is the compatibility check. It does not use a key or send load.
if len(sys.argv) == 1:
    sys.exit(0)
_, parsed, _ = app.parse_args(sys.argv[1:])
cli = parsed.arguments["cli_config"]
plan = build_benchmark_plan(resolve_config(cli, cli.config_file))
key = os.environ.pop("NIM_BENCHMARK_AIPERF_KEY")
for config in plan.configs:
    config.endpoint.api_key = key
run_benchmark(plan)
""".strip()


# AIPerf may have been installed in a different virtual environment than this skill.
AIPERF_PYTHON_LAUNCHER = """
import os
from pathlib import Path
import shlex
import shutil
import sys

def console_python():
    entry = shutil.which("aiperf")
    if not entry:
        sys.exit("AIPerf is not on the client PATH")
    with open(entry, "rb") as executable:
        shebang = os.fsdecode(executable.readline(4096)).strip()
        trampoline = os.fsdecode(executable.readline(4096)).strip()
    try:
        interpreter = shlex.split(shebang[2:]) if shebang.startswith("#!") else []
        if interpreter and Path(interpreter[0]).name in {"sh", "bash"}:
            # pip's distlib embeds the Python command in this shell trampoline.
            prefix = "'" * 3 + "exec' "
            words = shlex.split(trampoline[len(prefix):]) if trampoline.startswith(prefix) else []
            if words[-2:] == ["$0", "$@"]:
                interpreter = words[:-2]
            else:
                python = Path(entry).resolve().with_name("python3")
                interpreter = [str(python)] if python.is_file() and os.access(python, os.X_OK) else []
    except ValueError:
        interpreter = []
    if not interpreter or not any(
        Path(word).name.startswith(("python", "pypy")) for word in interpreter
    ):
        sys.exit("Cannot find the Python interpreter for this AIPerf launcher")
    return interpreter

profile_code, key_name, mode, *profile_args = sys.argv[1:]
interpreter = ["python3"] if mode == "installed" else console_python()
if key_name:
    key = os.environ[key_name]
    os.environ["NIM_BENCHMARK_AIPERF_KEY"] = key
os.environ.pop("PYTHONPATH", None)
os.environ.pop("PYTHONHOME", None)
os.environ["PYTHONSAFEPATH"] = "1"  # applies to Python processes spawned by AIPerf
os.execvp(interpreter[0], [*interpreter, "-E", "-P", "-c", profile_code, *profile_args])
""".strip()


def keyed_profile_argv(
    args: list[str], key_env: str = "", *, installed: bool = False,
) -> list[str]:
    """With no AIPerf arguments or key, check the launcher and imports only."""
    mode = "installed" if installed else "console"
    return [
        "python3", "-I", "-c", AIPERF_PYTHON_LAUNCHER, KEYED_AIPERF_PROFILE, key_env, mode, *args,
    ]


def shell_line(args: list[str], key_env: str | None, *, installed: bool = False) -> str:
    """Give the pinned AIPerf runner the credential inside its Python process."""
    if key_env:
        args = keyed_profile_argv(args[1:], key_env, installed=installed)
    return " ".join(shlex.quote(arg) for arg in args)


def client_argv(plan: dict[str, Any], line: str, out: Path, name: str) -> list[str]:
    """The program that runs one AIPerf line in the chosen client."""
    target = plan["client_target"]
    if target == "local":
        return ["sh", "-c", f"cd {shlex.quote(str(out.resolve()))} && {line}"]
    if target == "kubernetes":
        return ["kubectl", "exec", "-n", plan["namespace"], plan["pod"], "--", "sh", "-c", line]
    argv = ["docker", "run", "--rm", "--name", name]
    argv += ["--network", plan.get("docker_network", "bridge")]
    argv += ["-v", f"{out.resolve()}:/out", "-e", "HF_TOKEN"]
    pip = "pip"
    if plan["key_env"]:
        argv += ["-e", plan["key_env"]]
        # The keyed profile uses the same Python that installs the pinned package.
        pip = "python3 -E -P -m pip"
    inner = f"{pip} install -q aiperf=={plan['aiperf_version']} && {line}"
    return [*argv, plan["client_image"], "sh", "-c", inner]


def artifact_dir_for(plan: dict[str, Any], out: Path, rel: str) -> str:
    """Where AIPerf writes, as the client sees it.

    In a pod the folder is named after the local run folder, so the candidate and the baseline
    endpoint never share a pod folder.
    """
    target = plan["client_target"]
    if target == "docker":
        return f"/out/{rel}"
    if target == "kubernetes":
        tag = nb_common.sha256_text(str(out.resolve()))[:12]
        # A path inside the client pod, not on this machine; the hash keeps runs apart.
        return f"/tmp/nim-benchmark/{tag}/{rel}"  # nosec B108
    return rel  # local: relative to the run folder, which is the working directory


def pod_exec(plan: dict[str, Any], *command: str) -> subprocess.CompletedProcess[str]:
    """Run one short command in the Kubernetes pod."""
    argv = ["kubectl", "exec", "-n", plan["namespace"], plan["pod"], "--", *command]
    return nb_common.run_command(argv, timeout=300)


def read_remote_export(plan: dict[str, Any], artifact_dir: str) -> str | None:
    """Fetch an export file from a Kubernetes pod. Other targets write to the run folder."""
    if plan["client_target"] != "kubernetes":
        return None
    path = f"{artifact_dir}/{EXPORT_NAME}"
    done = pod_exec(plan, "cat", path)
    if done.returncode:
        stderr = done.stderr or ""
        if done.returncode == 1 and path in stderr and "No such file or directory" in stderr:
            return None
        raise subprocess.CalledProcessError(done.returncode, done.args)
    return done.stdout


def drop_remote_raw_files(plan: dict[str, Any], artifact_dir: str) -> None:
    """Delete the raw prompt and answer files in the pod. Other targets keep none there."""
    if plan["client_target"] == "kubernetes":
        done = pod_exec(plan, "rm", "-f", *(f"{artifact_dir}/{name}" for name in RAW_FILES))
        if done.returncode:
            raise OSError("Kubernetes artifact cleanup failed")


def stop_client(plan: dict[str, Any], name: str, artifact_dir: str) -> bool:
    """Stop an AIPerf run that timed out. False when it may still be running.

    Local runs need nothing here: run_command kills the whole process group on a timeout.
    """
    target = plan["client_target"]
    if target == "docker":
        done = nb_common.run_command(["docker", "rm", "-f", name], timeout=60)
        return done.returncode == 0
    elif target == "kubernetes":
        # killing `kubectl exec` leaves aiperf running in the pod; match this run's folder only.
        # Python, not pkill: every pod that runs aiperf has Python, slim images lack procps.
        done = pod_exec(plan, "python3", "-c", POD_STOP_SCRIPT, f"artifact-dir {artifact_dir}")
        return done.returncode == 0
    return True


# Signal the selected run and its workers, then confirm their exit within five seconds.
# PID start times prevent a reused PID from being signalled or mistaken for the old process.
POD_STOP_SCRIPT = """
import os, signal, sys, time
from pathlib import Path
snapshot = {}
selected = set()
for pid in filter(str.isdigit, os.listdir("/proc")):
    pid = int(pid)
    if pid == os.getpid():
        continue
    try:
        fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
        line = Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\\0", b" ").decode(errors="replace")
        snapshot[pid] = (int(fields[1]), fields[19])
        if sys.argv[1] + " " in line + " ":
            selected.add(pid)
    except (FileNotFoundError, ProcessLookupError):
        pass
while True:
    children = {pid for pid, (parent, _) in snapshot.items() if parent in selected} - selected
    if not children:
        break
    selected.update(children)
for pid in tuple(selected):
    try:
        fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
        if fields[19] == snapshot[pid][1]:
            os.kill(pid, signal.SIGTERM)
    except (FileNotFoundError, ProcessLookupError):
        pass
deadline = time.monotonic() + 5
while selected:
    for pid in tuple(selected):
        try:
            fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
            if fields[19] != snapshot[pid][1] or fields[0] in ("Z", "X"):
                selected.remove(pid)
        except (FileNotFoundError, ProcessLookupError):
            selected.remove(pid)
    if selected and time.monotonic() >= deadline:
        sys.exit(1)
    if selected:
        time.sleep(0.05)
"""


def drop_raw_files(folder: Path) -> None:
    """Delete raw prompts and answers; let callers report deletion failures."""
    failures = []
    for name in RAW_FILES:
        try:
            (folder / name).unlink(missing_ok=True)
        except OSError as exc:
            failures.append(exc)
    if failures:
        raise failures[0]


def metric(doc: dict[str, Any], key: str) -> dict[str, Any] | None:
    value = doc.get(key)
    return value if isinstance(value, dict) and "avg" in value else None


def check_export(doc: Any, requested: int, family: str = "llm") -> tuple[str, str]:
    """Judge one export file: ('ok' | 'request_errors' | 'tool_failed', why).

    It trusts the file's own numbers: the schema version, a finished run, the number of answered
    requests, the error rate and the metrics the family needs. The exit code of AIPerf is never
    used. The export must also say it ran the plan's endpoint type: a chat export counted as an
    embedding run would have the wrong metrics.
    """
    spec = nb_families.row(family)
    if not spec["aiperf"]:
        verdict, why = nb_loadgen.check_export(doc, requested)
        return verdict, why
    if not isinstance(doc, dict):
        return "tool_failed", "the export is not a JSON object"
    if doc.get("aiperf_version") != AIPERF_VERSION:
        return "tool_failed", f"aiperf_version must be {AIPERF_VERSION}"
    version = str(doc.get("schema_version", ""))
    if version.split(".")[0] != SUPPORTED_SCHEMA_MAJOR:
        return "tool_failed", f"unsupported schema_version {version or 'missing'}"
    if doc.get("was_cancelled") or doc.get("is_complete") is False:
        return "tool_failed", "the run was cancelled or did not finish"
    config = doc.get("input_config")
    endpoint = config.get("endpoint") if isinstance(config, dict) else None
    ran = endpoint.get("type") if isinstance(endpoint, dict) else None
    if ran is not None and ran != spec["endpoint_type"]:
        return "tool_failed", f"the export is not from the {family} family: it ran endpoint type {ran}"
    if ran is None and not nb_families.is_chat(family):
        return "tool_failed", "the export does not say which endpoint type it ran"
    if not nb_families.is_chat(family) and any(
        key in (endpoint.get("extra") or {}) for key in ("ignore_eos", "cache_salt")
    ):
        return "tool_failed", f"the export is not from the {family} family: it sent chat-only fields"
    wanted = [k for k in spec["metrics"] if k not in spec["optional_metrics"]]
    missing = [key for key in wanted if metric(doc, key) is None]
    if missing:
        return "tool_failed", f"the export has no {', '.join(missing)}"
    if any("p99" not in doc[key] for key in spec["latency_keys"]):
        return "tool_failed", "the export has no p99 for a latency"
    answered = (metric(doc, "request_count") or {}).get("avg")
    if answered is None or int(answered) != requested:
        return "tool_failed", f"{answered} of {requested} requests are in the export"
    failed = (metric(doc, "request_error_rate") or {}).get("avg", 0)
    if failed or doc.get("error_summary"):
        return "request_errors", "some requests failed"
    return "ok", ""


def summarize_run(doc: dict[str, Any], plan: dict[str, Any] | None = None) -> dict[str, float]:
    """The numbers one counted run contributes.

    Retrievers add `ips`, inputs per second: requests per second times the inputs in a request
    (the texts of an embedding batch, the passages of a ranking). A vision-language run adds the
    prompt tokens the server counted, which is where the image cost shows (when AIPerf reports them).
    """
    family = (plan or {}).get("family", "llm")
    spec = nb_families.row(family)
    out: dict[str, float] = {}
    if not spec["aiperf"]:
        latency = doc["request_latency"]
        out.update(
            {
                "e2e_avg": float(latency["avg"]),
                "e2e_p50": float(latency["p50"]),
                "e2e_max": float(latency["max"]),
                "rps_avg": float(doc["request_throughput"]["avg"]),
                "shed_avg": float(doc["shed_count"]["avg"]),
            }
        )
        return out
    for key, (short, _lower) in spec["metrics"].items():
        entry = metric(doc, key)
        if entry is None:  # an optional metric the export does not have
            continue
        out[f"{short}_avg"] = float(entry["avg"])
        if key in spec["latency_keys"]:
            out[f"{short}_p99"] = float(entry["p99"])
    inputs = {"embedding": "items_per_request", "reranking": "passages"}.get(family)
    if inputs and plan:
        out["ips_avg"] = out["rps_avg"] * float(plan[inputs])
    server = metric(doc, "usage_prompt_tokens")
    if family == "vlm" and server is not None:
        out["prompt_tokens_server_avg"] = float(server["avg"])
    return out


def aggregate(runs: list[dict[str, float]]) -> dict[str, dict[str, Any]]:
    """Mean, min and max of every number across the counted repeats of one load."""
    keys = sorted(set.intersection(*(set(r) for r in runs))) if runs else []
    return {
        k: {
            "mean": round(statistics.fmean(r[k] for r in runs), 4),
            "min": round(min(r[k] for r in runs), 4),
            "max": round(max(r[k] for r in runs), 4),
            "values": [r[k] for r in runs],
        }
        for k in keys
    }


def run_loadgen_once(
    plan: dict[str, Any], out: Path, load: int, repeat: int, pool: nb_loadgen.Pool | None
) -> tuple[str, str, dict[str, Any] | None]:
    """Run the closed-loop client once. It needs no AIPerf, no Docker and no pod."""
    local = out / f"perf/c{load}-r{repeat}"
    try:
        local.mkdir(parents=True, exist_ok=True)
        (local / LOADGEN_EXPORT).unlink(missing_ok=True)  # an old export must never pass for this run's
    except OSError as exc:
        return "tool_failed", f"the run folder could not be prepared ({type(exc).__name__})", None
    try:
        doc = nb_loadgen.run_load(
            plan, plan.get("plan_id"), load, repeat, seed_for(load, repeat), pool=pool
        )
    except nb_loadgen.LoadgenError as exc:
        return exc.code, f"{exc.message}. {exc.fix}", None
    try:
        nb_common.write_json(local / LOADGEN_EXPORT, doc)
        counts = ", ".join(f"{k}: {v}" for k, v in sorted(doc["status_counts"].items()))
        nb_common.write_text(local / nb_loadgen.LOG_NAME, f"answers by status: {counts}\n")
    except OSError as exc:
        return "tool_failed", f"the loadgen output could not be saved ({type(exc).__name__})", None
    verdict, why = check_export(doc, plan["requests_per_load"][str(load)], "bionemo")
    return verdict, why, doc


def run_once(
    plan: dict[str, Any],
    out: Path,
    load: int,
    repeat: int,
    salt: str | None,
    pool: nb_loadgen.Pool | None = None,
) -> tuple[str, str, dict[str, Any] | None]:
    """Run AIPerf once; an internal client_not_stopped verdict prevents further load."""
    if plan.get("endpoint_type") == "loadgen":
        return run_loadgen_once(plan, out, load, repeat, pool)
    rel = f"perf/c{load}-r{repeat}"
    local = out / rel
    export = local / EXPORT_NAME
    try:
        local.mkdir(parents=True, exist_ok=True)
        export.unlink(missing_ok=True)  # an old export must never pass for this run's
    except OSError as exc:
        return "tool_failed", f"AIPerf output could not be prepared ({type(exc).__name__})", None
    adir = artifact_dir_for(plan, out, rel)
    line = shell_line(
        aiperf_args(plan, load, repeat, adir, salt),
        plan["key_env"],
        installed=plan["client_target"] == "docker",
    )
    if plan["client_target"] == "kubernetes":
        line = f"rm -f {shlex.quote(f'{adir}/{EXPORT_NAME}')} && {line}"
    name = f"nim-benchmark-{plan.get('plan_id', 'run')}-c{load}-r{repeat}"
    argv = client_argv(plan, line, out, name)
    failures: list[str] = []
    stopped = True
    finished = False
    console = ""
    text = None
    try:
        done = nb_common.run_command(argv, timeout=3600)
        finished = True
        console = done.stdout + done.stderr
        nb_common.write_text(local / LOG_NAME, console)
        text = read_remote_export(plan, adir)
    except subprocess.TimeoutExpired:
        try:
            stopped = stop_client(plan, name, adir)
        except (OSError, subprocess.TimeoutExpired):
            stopped = False
        where = "pod" if plan["client_target"] == "kubernetes" else "container"
        failures.append(
            "AIPerf timed out" if stopped
            else f"AIPerf timed out and may still run in the {where}; stop it"
        )
    except subprocess.CalledProcessError as exc:
        failures.append(f"Pod export read failed (exit status {exc.returncode})")
    except OSError as exc:
        reason = "AIPerf output could not be saved or read" if finished else "AIPerf could not start"
        failures.append(f"{reason} ({type(exc).__name__})")
    finally:
        try:
            drop_raw_files(local)
        except OSError:
            failures.append("local artifact cleanup failed")
        try:
            drop_remote_raw_files(plan, adir)
        except (OSError, subprocess.TimeoutExpired):
            failures.append("Kubernetes artifact cleanup failed")
    if failures:
        verdict = "tool_failed" if stopped else "client_not_stopped"
        return verdict, "; ".join(failures), None
    try:
        if text is not None:
            nb_common.write_text(export, text)
        if not export.exists():
            if salt and "cache_salt" in console:
                return "salt_rejected", "the server rejected cache_salt", None
            return "tool_failed", "AIPerf wrote no export file", None
        try:
            doc = nb_common.read_json(export)
        except ValueError:
            return "tool_failed", "the export is not valid JSON", None
    except OSError as exc:
        return "tool_failed", f"AIPerf output could not be saved or read ({type(exc).__name__})", None
    verdict, why = check_export(
        doc, plan["requests_per_load"][str(load)], plan.get("family", "llm")
    )
    if verdict == "request_errors" and "cache_salt" in console:
        return "salt_rejected", "the server rejected cache_salt", doc
    return verdict, why, doc


def traffic_limits(plan: dict[str, Any], sides: int = 1) -> dict[str, int]:
    """What a performance plan can send, for the approval text. It is not part of the plan id.

    `total_requests` of the plan counts the measured requests only. A run that sends warm-up
    requests (BioNeMo) sends them again in every load and repeat, and a run that had failed requests
    is tried again (RETRIES more times), a whole run each time. `upper_limit` is what every run
    sending its retry too would send, over all sides, plus one run again when a refused cache salt
    makes a run start over without it.
    """
    warmup = int(plan.get("warmup_requests") or 0)
    repeats = int(plan["repeats"])
    runs = [int(n) + warmup for n in plan["requests_per_load"].values()]
    per_side = sum(runs) * repeats
    salted = bool(nb_families.row(plan.get("family", "llm"))["uses_salt"])
    upper = per_side * (RETRIES + 1) + (max(runs) if salted else 0)
    return {
        "measured_requests": sum(plan["requests_per_load"].values()) * repeats * sides,
        "warmup_requests": warmup * len(plan["requests_per_load"]) * repeats * sides,
        "requests_without_retry": per_side * sides,
        "upper_limit_with_retries": upper * sides,
    }


def run_plan(
    plan: dict[str, Any], out: Path, *, pool: nb_loadgen.Pool | None = None
) -> dict[str, Any]:
    """Run every load and repeat. Returns the summary, the incomplete loads and the problems."""
    uses_salt = bool(nb_families.row(plan.get("family", "llm"))["uses_salt"])
    salt_ok = True
    client_not_stopped = False
    rejected = False  # the NIM refused the request body: every other run would send the same one
    loads: dict[str, Any] = {}
    incomplete: list[dict[str, Any]] = []
    problems: list[dict[str, str]] = []
    error_runs: list[str] = []
    nb_common.SCRUBBER.add_env(plan["key_env"])
    # every side runs the same plan, so a complete load has the same count on both sides
    needed = max(plan["repeats"], MIN_REPEATS)
    for load in plan["loads"]:
        counted: list[dict[str, float]] = []
        for repeat in range(1, plan["repeats"] + 1):
            if client_not_stopped or rejected:
                break
            for _attempt in range(RETRIES + 1):
                salt = secrets.token_hex(6) if salt_ok and uses_salt else None
                if pool is None:
                    verdict, why, doc = run_once(plan, out, load, repeat, salt)
                else:
                    verdict, why, doc = run_once(plan, out, load, repeat, salt, pool)
                if verdict == "salt_rejected":
                    salt_ok = False  # the server refuses cache_salt: run without it from now on
                    verdict, why, doc = run_once(plan, out, load, repeat, None)
                if verdict == "client_not_stopped":
                    client_not_stopped = True
                if verdict == "loadgen_payload_rejected":
                    rejected = True
                if verdict == "ok" and doc is not None:
                    counted.append(summarize_run(doc, plan))
                    break
                if verdict == "request_errors":
                    error_runs.append(f"c{load}-r{repeat}")
                    continue
                folder = out / f"perf/c{load}-r{repeat}"
                fixes: list[str] = []
                if client_not_stopped:
                    if plan["client_target"] == "kubernetes":
                        client = f"AIPerf in pod {plan['namespace']}/{plan['pod']}"
                    else:
                        client = (
                            f"benchmark container nim-benchmark-{plan.get('plan_id', 'run')}"
                            f"-c{load}-r{repeat}"
                        )
                    fixes.append(f"Stop {client} before any rerun.")
                if "local artifact cleanup failed" in why:
                    fixes.append(
                        f"Restore write/delete access to {folder} and remove remaining raw "
                        "prompt and answer files before rerunning."
                    )
                if "Kubernetes artifact cleanup failed" in why:
                    remote = artifact_dir_for(plan, out, f"perf/c{load}-r{repeat}")
                    fixes.append(
                        f"Restore exec and file-delete access in pod {plan['namespace']}/"
                        f"{plan['pod']}; remove remaining raw prompt and answer files from "
                        f"{remote} before rerunning."
                    )
                if "Pod export read failed" in why:
                    remote = artifact_dir_for(plan, out, f"perf/c{load}-r{repeat}")
                    fixes.append(
                        f"Restore pod exec and export read access in pod {plan['namespace']}/"
                        f"{plan['pod']} for {remote}/{EXPORT_NAME} before rerunning."
                    )
                if "AIPerf could not start" in why:
                    executable = {"local": "aiperf", "docker": "docker", "kubernetes": "kubectl"}[
                        plan["client_target"]
                    ]
                    fixes.append(
                        f"Check the {executable} executable on PATH, execution permissions, "
                        "and access to the selected client before rerunning."
                    )
                if "AIPerf output could not" in why:
                    fixes.append(f"Check output-folder permissions and client export access for {folder}.")
                if not fixes and plan.get("endpoint_type") == "loadgen":
                    fixes.append(f"Read {folder}/{nb_loadgen.LOG_NAME}, check the NIM, then run again.")
                if not fixes:
                    fixes.append(
                        "Investigate the client timeout and endpoint health before rerunning."
                        if "timed out" in why else f"Read {folder}/{LOG_NAME}"
                    )
                problems.append(
                    error(
                        verdict if verdict in LOADGEN_CODES else "tool_failed",
                        f"load {load} repeat {repeat}: {why}",
                        " ".join(fixes),
                    )
                )
                break
        if len(counted) >= needed:
            loads[str(load)] = {"repeats": len(counted), "metrics": aggregate(counted)}
        else:
            incomplete.append({"load": load, "counted": len(counted), "needed": needed})
    return {
        "loads": loads,
        "incomplete": incomplete,
        "run_had_request_errors": error_runs,
        "cache_salt": ("used" if salt_ok else "dropped") if uses_salt else "not_applicable",
        "problems": problems,
        "client_not_stopped": client_not_stopped,
    }


def main(argv: list[str] | None = None) -> None:
    parser = ContractParser(
        description="Performance mode helpers for nim-benchmark. Run it to print the defaults.",
        epilog="Example: python3 scripts/nb_perf.py --defaults",
    )
    parser.add_argument("--defaults", action="store_true", help="print the default workload")
    parser.parse_args(argv)
    emit(
        True,
        "defaults",
        "done",
        {
            "loads": list(DEFAULT_LOADS),
            "isl": DEFAULT_ISL,
            "osl": DEFAULT_OSL,
            "repeats": MIN_REPEATS,
            "aiperf": AIPERF_VERSION,
            "client_image": DEFAULT_CLIENT_IMAGE,
        },
    )


if __name__ == "__main__":
    main()
