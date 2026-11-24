#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""run_campaign: deploy, verify and benchmark NIM candidates one at a time on the NIM Operator.

Reads a campaign file (JSON, see references/campaign.md). For each candidate, baseline first:
render a NIMService from the base manifest, apply it, wait for every replica, classify a failed
start (config or intermittent; intermittent is retried once), prove the settings reached the
engine with check_nim_engagement.py (next to this script), smoke-test the Service,
run AIPerf from a CPU-only client pod at every load and repeat, optionally search for the highest
concurrency that meets the latency target, record per-replica engine counters, then remove the
candidate. Finally it runs compare_aiperf.py and writes OUT/final/before_after.md.

Results land in OUT/CASE/cCONC-rREPEAT/ (aiperf.log always, profile_export_aiperf.csv when it
can be read back) with OUT/CASE/manifest.json. State in OUT/campaign_state.json makes a rerun
resume: finished runs are skipped and a candidate that failed on its configuration is not retried.
Stop gates: --max-hours (active time, kept across resumes) and --max-consecutive-failures.

It creates only NIMServices named PREFIX-ID labelled nim-tune/campaign=NAME, plus the client pod,
and deletes only those. It never creates or reads secrets. --dry-run renders every manifest and
checks it with a server-side dry run without changing the cluster.

Prints one JSON object: {"ok", "state", "next", "facts", "errors": [{"code", "message", "fix"}]}.
Exit codes: 0 ok, 2 bad input, 3 precondition failed, 4 external tool failed, 5 refused.
Never prompts. Progress goes to stderr and OUT/campaign.log. Stdlib only. Set NIM_TUNE_KUBECTL
to use another kubectl binary.
"""

from __future__ import annotations

import argparse
import atexit
import fcntl
import hashlib
import json
import math
import os
import re
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, NoReturn

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compare_aiperf
import targets
from targets import ClientLostError, KubeError, make_target

EXIT_OK, EXIT_INPUT, EXIT_PRECONDITION, EXIT_EXTERNAL, EXIT_REFUSED = 0, 2, 3, 4, 5
HERE = Path(__file__).resolve().parent
ENGAGEMENT = HERE / "check_nim_engagement.py"
LABEL = targets.LABEL
ID_RE = re.compile(r"^[a-z0-9]([-a-z0-9]*[a-z0-9])?$")
SLA_METRICS = {f"{m}_{s}" for m in ("ttft", "itl", "e2e") for s in ("avg", "p99")}
# Startup-log evidence that the configuration itself cannot run; anything else is intermittent.
FATAL = re.compile(
    r"CUDA out of memory|OutOfMemoryError|EngineDeadError|NCCL error|illegal memory access|"
    r"unrecognized arguments|error: argument|ValueError: .*(memory|cache|max_model_len)|"
    r"not enough memory|"
    r"No available memory for the cache blocks|"
    r"Engine core initialization failed|WorkerProc initialization failed",
    re.IGNORECASE,
)
CONFIG_REASONS = {"OOMKilled", "CreateContainerConfigError", "InvalidImageName"}
INTERMITTENT_REASONS = {"ImagePullBackOff", "ErrImagePull"}
# Runs in the client pod: stops the AIPerf run recorded in PIDFILE (an earlier attempt, a run left
# behind by a killed runner, or one that timed out), then, unless only stopping, starts the command
# in its own session so it outlives the exec stream, writing its console output to OUT and its exit
# code to EXIT when it ends. Usage: python -c LAUNCH PIDFILE [OUT EXIT CMD...]
LAUNCH = """
import os, signal, subprocess, sys
pidfile = sys.argv[1]
try:
    os.killpg(int(open(pidfile).read()), signal.SIGKILL)
except (OSError, ValueError):
    pass
if len(sys.argv) > 2:
    out, ex, cmd = sys.argv[2], sys.argv[3], sys.argv[4:]
    for f in (out, ex, pidfile):
        os.makedirs(os.path.dirname(f) or ".", exist_ok=True)
    if os.path.exists(ex):
        os.remove(ex)
    wrap = 'x=$1; shift; "$@" > "$0" 2>&1; echo $? > "$x.tmp"; mv "$x.tmp" "$x"'
    quiet = subprocess.DEVNULL
    p = subprocess.Popen(["sh", "-c", wrap, out, ex, *cmd], start_new_session=True,
                         stdin=quiet, stdout=quiet, stderr=quiet)
    open(pidfile, "w").write(str(p.pid))
"""
# per campaign: two campaigns sharing a client never stop each other's AIPerf
PIDFILE = "/work/{name}/aiperf.pid"
POLL_SECONDS = 15
TARGETS = ("nim-operator", "docker")
# every byte the runner writes (results, logs, state, its JSON output) goes through this
SCRUB = targets.Scrubber()


class ContractParser(argparse.ArgumentParser):
    """Argument parser that reports a usage error as the contract JSON, not as text."""

    def error(self, message: str) -> NoReturn:
        """Print the usage error in the contract JSON format and exit."""
        emit(
            False,
            "error",
            "fix_errors",
            errors=[err("bad_usage", message, "Run with --help and fix the arguments.")],
            code=EXIT_INPUT,
        )


def err(code: str, message: str, fix: str) -> dict[str, str]:
    """One contract error: a code, what is wrong, and how to fix it."""
    return {"code": code, "message": message, "fix": fix}


def emit(
    ok: bool,
    state: str,
    next_: str,
    facts: dict[str, Any] | None = None,
    errors: list[dict[str, str]] | None = None,
    code: int | None = None,
) -> NoReturn:
    """Print the contract JSON (ok, state, next, facts, errors) with secrets masked, then exit."""
    payload = {
        "ok": ok,
        "state": state,
        "next": next_,
        "facts": facts or {},
        "errors": errors or [],
    }
    sys.stdout.write(SCRUB.dumps(payload, sort_keys=True, default=str) + "\n")
    raise SystemExit(code if code is not None else (EXIT_OK if ok else EXIT_INPUT))


# ---------------------------------------------------------------- campaign file


# Kubernetes label value (the campaign name labels everything it creates and names client paths)
NAME_RE = re.compile(r"^[A-Za-z0-9]([-A-Za-z0-9_.]{0,61}[A-Za-z0-9])?$")
ENV_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
IMAGE_DIGEST = re.compile(r"^sha256:[a-f0-9]{64}$")
# never a leading "-": ssh would read the destination as an option (-Fevil.conf)
SSH_RE = re.compile(r"^(?!-)[A-Za-z0-9._-]+@(?!-)[A-Za-z0-9._:-]+$|^(?!-)[A-Za-z0-9._:-]+$")
# docker run options the runner owns: GPUs, network, names, labels, restarts, env and removal
RESERVED_RUN_ARGS = (
    "--gpus", "--rm", "--network", "--net", "--name", "--label", "-l", "--restart",
    "-e", "--env", "--env-file", "--runtime", "--privileged", "--device", "--cap-add",
)  # fmt: skip


def owned_run_arg(arg: str) -> bool:
    """True if a docker run argument sets an option the runner owns.

    Long options match by name (`--env=A=b`). A short option can carry its value attached
    (`-eNGC_API_KEY=x`) or sit in a bundle (`-ie X`), so every letter before the first
    value-taking one is checked.
    """
    if arg.startswith("--"):
        return arg.split("=", 1)[0] in RESERVED_RUN_ARGS
    if not arg.startswith("-"):
        return False
    for letter in arg[1:]:
        if f"-{letter}" in RESERVED_RUN_ARGS:
            return True
        if letter in "achmpuvw":  # takes a value: the rest of the word is that value
            return False
    return False


def load_campaign(path: Path) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """Read and validate the campaign file; return it with defaults filled in, and any errors.

    Every field is type-checked before it is used, so a malformed file is refused here with a
    contract error instead of crashing (or wasting GPU time) later.
    """
    errors: list[dict[str, str]] = []

    def bad(code: str, message: str, fix: str = "See campaign.md.") -> None:
        """Record one validation error for the campaign file."""
        errors.append(err(code, message, fix))

    if not path.is_file():
        return {}, [
            err(
                "campaign_missing",
                f"{path.resolve()} does not exist",
                "Pass the campaign file's full path, or cd to its folder first.",
            )
        ]
    try:
        c = json.loads(targets.read_input(path).decode("utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        return {}, [err("campaign_unreadable", f"{path}: {exc}", "Pass a valid JSON file.")]
    if not isinstance(c, dict):
        return {}, [err("campaign_shape", f"{path} is not an object", "See campaign.md.")]
    c.setdefault("target", "nim-operator")
    if c["target"] not in TARGETS:
        bad("bad_target", f"target {c['target']!r}", f"Use one of {TARGETS}.")
    keys = ["name", "baseline"]
    if c["target"] == "nim-operator":
        keys += ["context", "namespace", "base_manifest", "client_manifest"]
    for key in keys:
        if not isinstance(c.get(key), str) or not c[key]:
            bad("campaign_field", f"missing string field {key!r}")
    if isinstance(c.get("name"), str) and c["name"] and not NAME_RE.match(c["name"]):
        bad("bad_name", f"name {c['name']!r}", "Use letters, digits, - _ . (63 max).")
    c.setdefault("name_prefix", "nimtune")
    if not isinstance(c["name_prefix"], str) or not ID_RE.match(c["name_prefix"]):
        bad("bad_name_prefix", f"name_prefix {c['name_prefix']!r}", "Use [a-z0-9-].")
    elif len(c["name_prefix"]) + 21 > 63:
        bad("prefix_too_long", "name_prefix is too long", "Use 40 chars or fewer.")
    if not positive_int(c.get("gpu_budget")):
        bad("campaign_field", "gpu_budget must be a positive integer", "Set it.")
    if c.get("node") is not None and not isinstance(c["node"], str):
        bad("bad_field_type", "node must be a node name (string)")

    devices = 0
    if c["target"] == "docker":
        d = c.get("docker")
        if not isinstance(d, dict) or not d.get("image") or not str(d.get("gpus", "")).strip():
            bad("campaign_field", 'target docker needs a docker block with image and gpus "0,1"')
        else:
            devices = len([x for x in str(d["gpus"]).split(",") if x.strip()])
            sudo = bool(d.get("sudo"))
            d.setdefault("client_env_from_host", [] if sudo else ["HF_TOKEN"])
            d.setdefault("env", {})
            d.setdefault("env_from_host", [])
            d.setdefault("extra_run_args", [])
            if not isinstance(d["env"], dict):
                bad("bad_field_type", "docker.env must be an object {NAME: value}")
            elif not all(isinstance(k, str) and ENV_NAME.match(k) for k in d["env"]):
                bad("bad_env_name", "docker.env keys must be variable names", "Use NAME: value.")
            elif any(targets.SECRET_NAME.search(str(k)) for k in d["env"]):
                bad(
                    "literal_secret",
                    "docker.env sets a credential as a literal value",
                    "Use docker.env_from_host or docker.env_file for secrets.",
                )
            for key in ("env_from_host", "client_env_from_host", "extra_run_args"):
                if not isinstance(d[key], list) or not all(isinstance(x, str) for x in d[key]):
                    bad("bad_field_type", f"docker.{key} must be a list of strings")
                elif key != "extra_run_args" and not all(ENV_NAME.match(x) for x in d[key]):
                    # "NAME=value" would put the value on the docker command line
                    bad(
                        "literal_secret" if any("=" in x for x in d[key]) else "bad_env_name",
                        f"docker.{key} lists something other than variable names",
                        'List names only, e.g. ["NGC_API_KEY"]; the value stays in the '
                        "host environment.",
                    )
            if sudo and (d["env_from_host"] or d["client_env_from_host"]):
                # sudo resets the environment, so -e NAME would pass nothing: the NIM starts
                # without its key and fails, after GPU time is spent
                bad(
                    "sudo_env",
                    "docker.sudo drops variables named in env_from_host",
                    "With sudo, put the secrets in docker.env_file on the host instead.",
                )
            ssh = d.get("ssh")
            if ssh is not None and (not isinstance(ssh, str) or not SSH_RE.match(ssh)):
                bad("bad_ssh", f"docker.ssh {ssh!r}", "Use user@host (no options, no leading -).")
            if isinstance(d["extra_run_args"], list):
                owned = [a for a in d["extra_run_args"] if isinstance(a, str) and owned_run_arg(a)]
                if targets.SECRET_FLAG.search(" ".join(map(str, d["extra_run_args"]))):
                    bad(
                        "literal_secret",
                        "docker.extra_run_args carries a credential value",
                        "Use docker.env_from_host or docker.env_file for secrets.",
                    )
                if owned:
                    bad(
                        "bad_run_args",
                        f"docker.extra_run_args sets {owned}, which the runner controls",
                        "Remove them: GPUs, network, names, labels, restarts and env come from "
                        "the docker block.",
                    )

    w = c.setdefault("workload", {})
    if not isinstance(w, dict):
        bad("bad_field_type", "workload must be an object")
        return c, errors
    for key in ("model", "tokenizer"):
        if not isinstance(w.get(key), str):
            bad("campaign_field", f"workload.{key} missing")
    w.setdefault("isl", 1024)
    w.setdefault("osl", 256)
    w.setdefault("concurrency", [8, 32, 128])
    w.setdefault("repeats", 3)
    w.setdefault("endpoint_type", "chat")
    w.setdefault("dataset_args", [])
    ds = w.get("dataset")
    if ds is not None and (
        not isinstance(ds, dict)
        or not isinstance(ds.get("file"), str)
        or not isinstance(ds.get("type", ""), str)
    ):
        bad("bad_field_type", "workload.dataset must be {file: PATH, type: NAME}")
    elif ds is not None:
        f = Path(ds["file"])
        f = f if f.is_absolute() else path.resolve().parent / f
        if not ds["file"] or not f.is_file():
            bad(
                "dataset_missing",
                f"workload.dataset file {f} not found",
                "Write it with prep_dataset.py, or fix workload.dataset.file.",
            )
        else:
            raw = targets.read_input(f)
            try:
                raw.decode("utf-8")
            except UnicodeDecodeError:
                bad("dataset_not_utf8", f"{f} is not UTF-8", "Rewrite it with prep_dataset.py.")
            ds.setdefault("type", "multi_turn")
            # the hash goes into every manifest, so runs on different data are never compared
            ds["sha256"] = hashlib.sha256(raw).hexdigest()
    # synthetic prompts pin the output length; a real dataset keeps its own lengths, and runs
    # greedy so every candidate generates the same tokens (speculative decoding is then lossless)
    w.setdefault("extra_inputs", ["temperature:0.0"] if has_dataset(w) else ["ignore_eos:true"])
    w.setdefault("cache_salt", True)
    if not isinstance(w["dataset_args"], list) or not all(
        isinstance(a, str) for a in w["dataset_args"]
    ):
        bad("campaign_field", "workload.dataset_args must be a list of strings", "Fix.")
    for key in ("isl", "osl"):
        if not positive_int(w[key]):
            bad("campaign_field", f"workload.{key} must be a positive integer")
    if not isinstance(w["endpoint_type"], str) or not isinstance(w["cache_salt"], bool):
        bad("bad_field_type", "workload.endpoint_type must be a string, cache_salt true/false")
    if not isinstance(w["extra_inputs"], list) or not all(
        isinstance(a, str) for a in w["extra_inputs"]
    ):
        bad("bad_field_type", "workload.extra_inputs must be a list of strings")
    conc = w["concurrency"]
    if (
        not isinstance(conc, list)
        or not conc
        or not all(isinstance(x, int) and not isinstance(x, bool) and x > 0 for x in conc)
    ):
        bad("campaign_field", "workload.concurrency must be a non-empty list of positive ints")
    if not positive_int(w["repeats"]) or w["repeats"] < 3:
        bad("too_few_repeats", "workload.repeats is below 3", "Use 3 or more repeats.")

    if "sla" in c:
        sla = c["sla"]
        if not isinstance(sla, dict):
            bad("bad_sla", f"sla {sla!r}", "Use an object, or leave sla out.")
        else:
            if sla.get("metric") not in SLA_METRICS or not positive_number(sla.get("max_ms")):
                bad(
                    "bad_sla",
                    f"sla {sla!r}",
                    "Use {'metric': 'ttft_p99', 'max_ms': 1000} with metric ttft, itl or e2e "
                    "plus _avg or _p99.",
                )
            search = sla.get("search")
            if search is not None:
                if not isinstance(search, dict):
                    bad("bad_sla", "sla.search must be an object {start, max, resolution_pct}")
                else:
                    search.setdefault("start", 8)
                    search.setdefault("max", 512)
                    search.setdefault("resolution_pct", 10)
                    # checked now: a bad value would otherwise fail mid-search, after GPU time
                    lo, hi, res = search["start"], search["max"], search["resolution_pct"]
                    if not (positive_int(lo) and positive_int(hi) and lo <= hi) or not (
                        positive_number(res) and res < 100
                    ):
                        bad(
                            "bad_sla",
                            f"sla.search {search!r}",
                            "Use whole numbers 1 <= start <= max, and 0 < resolution_pct < 100.",
                        )

    cands = c.get("candidates")
    if cands is not None and not isinstance(cands, list):
        bad("bad_field_type", "candidates must be a list")
        cands = []
    ids: list[str] = []
    for i, cand in enumerate(cands or []):
        if not isinstance(cand, dict):
            bad("bad_field_type", f"candidate {i} must be an object")
            continue
        cid = cand.get("id")
        if not isinstance(cid, str) or not ID_RE.match(cid) or len(cid) > 20:
            bad("bad_candidate_id", f"candidate {i}: id {cid!r}", "Use [a-z0-9-], 20 max.")
            continue
        if cid in ids:
            bad("duplicate_candidate", f"id {cid!r} repeats", "Make ids unique.")
        ids.append(cid)
        cand.setdefault("replicas", 1)
        cand.setdefault("args", [])
        cand.setdefault("env", {})
        g, r = cand.get("gpus"), cand["replicas"]
        if not positive_int(g) or not positive_int(r):
            bad("bad_candidate_gpus", f"{cid}: gpus and replicas", "Positive ints.")
        elif g * r > c.get("gpu_budget", 0):
            bad(
                "over_budget",
                f"{cid} uses {g * r} GPUs, budget {c.get('gpu_budget')}",
                "Lower gpus or replicas, or ask the user for a larger budget.",
            )
        args_ok = isinstance(cand["args"], list) and all(isinstance(a, str) for a in cand["args"])
        if not args_ok:
            # a string would be deployed one character per argument
            bad("bad_candidate_args", f"{cid}: args", "Use a list of strings.")
        env_ok = isinstance(cand["env"], dict) and all(
            isinstance(k, str)
            and ENV_NAME.match(k)
            and isinstance(v, str | int | float)
            and not isinstance(v, bool)
            for k, v in cand["env"].items()
        )
        if not env_ok:
            bad(
                "bad_candidate_env",
                f"{cid}: env",
                "Use {NAME: value} with string or number values.",
            )
        literal = [k for k in (cand["env"] if env_ok else {}) if targets.SECRET_NAME.search(str(k))]
        literal += [
            a
            for a in (arg_pairs(cand["args"]) if args_ok else [])
            if targets.SECRET_FLAG.fullmatch(a)
        ]
        if literal:
            # a literal secret would sit in the NIMService spec or on a docker run command line
            bad(
                "literal_secret",
                f"{cid}: {', '.join(x.split()[0] for x in literal)} set as a literal value",
                "Pass secrets by reference: a valueFrom secret in the base manifest, or "
                "docker.env_from_host / docker.env_file.",
            )
        pattern = cand.get("engagement_pattern")
        if pattern is not None:
            try:
                re.compile(str(pattern))
            except re.error as exc:
                bad(
                    "bad_pattern", f"{cid}: engagement_pattern {pattern!r}: {exc}", "Fix the regex."
                )
        if c["target"] == "docker" and (r != 1 or (isinstance(g, int) and devices and g > devices)):
            bad(
                "bad_candidate_gpus",
                f"{cid}: Docker runs one replica on at most the {devices} listed GPUs",
                "Set replicas 1 and gpus within docker.gpus.",
            )
    # recorded for scripts/write_recommended.py; the runner itself does not use them
    for key in ("model", "model_profile", "gpu_name"):
        if key in c and (not isinstance(c[key], str) or not c[key].strip()):
            bad("bad_field_type", f"{key} must be a non-empty string")
    if "image_digest" in c and not (
        isinstance(c["image_digest"], str) and IMAGE_DIGEST.match(c["image_digest"])
    ):
        bad("bad_image_digest", "image_digest must look like sha256:<64 hex characters>")
    if not ids:
        bad("no_candidates", "candidates is empty", "Add the baseline at least.")
    elif c.get("baseline") not in ids:
        bad("baseline_missing", f"baseline {c.get('baseline')!r} is not a candidate", "Add it.")
    return c, errors


def positive_int(x: Any) -> bool:
    """True for an int above zero (a bool does not count)."""
    return isinstance(x, int) and not isinstance(x, bool) and x > 0


def positive_number(x: Any) -> bool:
    """True for a finite int or float above zero (a bool does not count)."""
    return isinstance(x, int | float) and not isinstance(x, bool) and 0 < x < math.inf


def input_files(c: dict[str, Any], campaign_dir: Path) -> list[Path]:
    """The local files a campaign deploys or sends, besides the campaign file itself."""
    names = [c.get("base_manifest"), c.get("client_manifest")]
    if c.get("target") != "nim-operator":
        names = []  # Docker deploys from the campaign file alone
    ds = c.get("workload", {}).get("dataset")
    if isinstance(ds, dict):
        names.append(ds.get("file"))
    files = [Path(n) for n in names if isinstance(n, str) and n]
    return [f if f.is_absolute() else campaign_dir / f for f in files]


def plan_id(path: Path, options: dict[str, Any] | None = None) -> str:
    """The id of a reviewed plan: a hash of the campaign file, of every local file it deploys
    or sends (manifests, dataset) and of the options that decide what runs (see plan_options).
    A live run must quote it; a change to any of them voids it.
    """
    h = hashlib.sha256(targets.read_input(path))
    if options:
        h.update(b"\0options\0" + json.dumps(options, sort_keys=True).encode())
    c, _ = load_campaign(path)
    for f in input_files(c, path.resolve().parent):
        digest = hashlib.sha256(targets.read_input(f)).hexdigest() if f.is_file() else "missing"
        h.update(f"\0{f.name}\0{digest}".encode())
    return h.hexdigest()[:12]


# the options that change which candidates run, for how long, or how long a deploy may take
PLAN_OPTIONS = ("only", "max_candidates", "max_hours", "max_consecutive_failures", "ready_timeout")


def plan_options(args: argparse.Namespace, defaults: argparse.ArgumentParser) -> dict[str, Any]:
    """The plan-changing options that differ from their default, in a form that hashes the same
    on every run. A dry run and the live run must pass the same ones, or the plan id differs.
    """
    out: dict[str, Any] = {}
    for name in PLAN_OPTIONS:
        value = sorted(set(args.only)) if name == "only" else getattr(args, name)
        if value != defaults.get_default(name) and value != []:
            out[name] = value
    return out


def run_ok(d: Path) -> bool:
    """A finished run that counts: results readable and no failed request."""
    csv, log = d / compare_aiperf.CSV_NAME, d / compare_aiperf.LOG_NAME
    got = compare_aiperf.read_csv(csv) if csv.is_file() else {}
    if not got and log.is_file():
        got = compare_aiperf.read_log(log)
    return bool(got) and got.get("error_rate", 0.0) == 0


def acceptance(before: dict[str, Any], after: dict[str, Any]) -> float | None:
    """Accepted / proposed draft tokens over the campaign's runs, summed over replicas."""
    drafts = accepted = 0.0
    for pod, a in after.items():
        b = before.get(pod)
        if isinstance(a, dict) and isinstance(b, dict):
            drafts += a["spec_draft_tokens"] - b["spec_draft_tokens"]
            accepted += a["spec_accepted_tokens"] - b["spec_accepted_tokens"]
    return round(accepted / drafts, 3) if drafts > 0 else None


def has_dataset(w: dict[str, Any]) -> bool:
    """True when the workload sends a dataset file or dataset arguments."""
    return bool(w.get("dataset") or w.get("dataset_args"))


def dataset_remote(w: dict[str, Any]) -> str:
    """Where the dataset file lives in the client pod; the hash keeps versions apart."""
    ds = w["dataset"]
    return f"/work/datasets/{ds['sha256'][:12]}-{Path(ds['file']).name}"


def ordered(c: dict[str, Any], only: list[str]) -> list[dict[str, Any]]:
    """Baseline first and alone, then the rest in file order."""
    cands = [x for x in c["candidates"] if not only or x["id"] in only or x["id"] == c["baseline"]]
    return sorted(cands, key=lambda x: x["id"] != c["baseline"])


def arg_pairs(args: list[str]) -> list[str]:
    """['--tensor-parallel-size', '2', '--enforce-eager'] -> ['--tensor-parallel-size 2', ...]."""
    out: list[str] = []
    for a in args:
        if a.startswith("-") or not out:
            out.append(a)
        else:
            out[-1] += f" {a}"
    return out


def flag_values(args: list[str]) -> dict[str, str]:
    """{'--max-num-seqs': '64', '--enforce-eager': ''} from an argument list (also --flag=value)."""
    out: dict[str, str] = {}
    for pair in arg_pairs(args):
        flag, _, value = pair.partition(" ")
        if "=" in flag:  # --flag=value; never split an '=' inside the value itself
            flag, _, inline = flag.partition("=")
            value = f"{inline} {value}".strip()
        out[flag] = value.strip()
    return out


SPEC_FLAGS = ("--speculative-config", "--speculative-model", "--num-speculative-tokens")
SPEC_ENV = ("NIM_SPECDEC_ENABLE", "NIM_SPECDEC_ARGS", "NIM_DRAFT_MODEL_PATH")


def is_spec(cand: dict[str, Any]) -> bool:
    """True when the candidate turns on speculative decoding by flag or environment."""
    return any(f in flag_values(cand["args"]) for f in SPEC_FLAGS) or any(
        k in cand["env"] for k in SPEC_ENV
    )


def needs_accuracy_check(cand: dict[str, Any]) -> bool:
    """True for candidates that can change output quality: speculative or low precision."""
    f = flag_values(cand["args"])
    lowp = any(
        f.get(k, "").lower().startswith(("fp8", "nvfp4", "int8", "int4"))
        for k in ("--kv-cache-dtype", "--quantization", "--dtype")
    )
    return is_spec(cand) or lowp


def prune(c: dict[str, Any], cand: dict[str, Any]) -> str | None:
    """Reason to skip a candidate before any GPU time, or None. Pruned candidates are reported."""
    try:
        return _prune(c, cand)
    except ValueError as exc:
        return f"a value cannot be read ({exc}); write numbers in full, e.g. 32768"


def _prune(c: dict[str, Any], cand: dict[str, Any]) -> str | None:
    """The reason to skip a candidate before any GPU time, or None; may raise ValueError."""
    f = flag_values(cand["args"])
    w = c["workload"]
    for flag, value in f.items():
        if value.lower() in ("false", "true") and not flag.startswith("--no-"):
            return f"{flag} {value}: write a boolean as --FLAG or --no-FLAG, never true/false"
    tp = int(f.get("--tensor-parallel-size", "0") or 0)
    pp = int(f.get("--pipeline-parallel-size", "1") or 1)
    if tp and tp * pp != cand["gpus"]:
        return f"TP {tp} x PP {pp} does not equal the {cand['gpus']} GPUs per replica"
    mem = float(f.get("--gpu-memory-utilization") or cand["env"].get("NIM_KVCACHE_PERCENT") or 0)
    if mem > 0.95:
        return f"memory fraction {mem} leaves no activation headroom (0.95 at most)"
    mnt = int(f.get("--max-num-batched-tokens", "0") or 0)
    if mnt and mnt <= 2048 and mem >= 0.90:
        return f"batched tokens {mnt} with memory fraction {mem}: out-of-memory risk"
    mml = int(f.get("--max-model-len", "0") or cand["env"].get("NIM_MAX_MODEL_LEN") or 0)
    if mml and not has_dataset(w) and mml < w["isl"] + w["osl"] + 64:
        return f"max model length {mml} is below ISL + OSL + chat-template headroom"
    if is_spec(cand) and not has_dataset(w):
        return "speculative decoding needs a real text dataset (workload.dataset)"
    return None


def unsupported_flags(args: list[str], help_text: str) -> list[str]:
    """Flags in `args` that the engine's `vllm serve --help=all` does not list."""
    missing = []
    for flag in flag_values(args):
        base = "--" + flag[5:] if flag.startswith("--no-") else flag
        if not re.search(rf"(?<![\w-]){re.escape(base)}(?![\w-])", help_text):
            missing.append(flag)
    return missing


def request_count(conc: int) -> int:
    """How many requests one AIPerf run sends at a concurrency."""
    return max(200, 10 * conc)


def seed(conc: int, rep: int) -> int:
    """The random seed of one run, so each load and repeat differs but a rerun repeats it."""
    return 100 * conc + rep


# ---------------------------------------------------------------- SLA search


def sla_search(
    passes: Callable[[int], bool | None], start: int, hi_cap: int, resolution_pct: float
) -> dict[str, Any]:
    """Find the highest concurrency that meets the target.

    Double from `start` while points pass (probing `hi_cap` last), or halve toward 1 when `start`
    fails; then bisect until the gap is within `resolution_pct` of the passing load (at least 1).
    `passes` returns None when a point could not be measured, which ends the search.
    """
    tried: dict[int, bool] = {}

    def probe(n: int) -> bool | None:
        """Measure one load once; None when it could not be measured."""
        if n not in tried:
            got = passes(n)
            if got is None:
                return None
            tried[n] = got
        return tried[n]

    lo: int | None = None
    hi: int | None = None
    first = probe(start)
    if first is None:
        return {"max_concurrency": None, "first_failing": None, "tried": tried, "complete": False}
    if first:
        lo, n = start, start
        while hi is None:
            nxt = min(n * 2, hi_cap)
            if nxt == n:
                break
            got = probe(nxt)
            if got is None:
                return {
                    "max_concurrency": lo,
                    "first_failing": None,
                    "tried": tried,
                    "complete": False,
                }
            if got:
                lo, n = nxt, nxt
            else:
                hi = nxt
    else:
        hi, n = start, start
        while lo is None and n > 1:
            n = max(1, n // 2)
            got = probe(n)
            if got is None:
                return {
                    "max_concurrency": None,
                    "first_failing": hi,
                    "tried": tried,
                    "complete": False,
                }
            if got:
                lo = n
            else:
                hi = n
    while lo is not None and hi is not None and hi - lo > max(1, int(lo * resolution_pct / 100)):
        mid = (lo + hi) // 2
        got = probe(mid)
        if got is None:
            return {"max_concurrency": lo, "first_failing": hi, "tried": tried, "complete": False}
        if got:
            lo = mid
        else:
            hi = mid
    return {"max_concurrency": lo, "first_failing": hi, "tried": tried, "complete": True}


# ---------------------------------------------------------------- failure classification


def classify(pods: list[dict[str, Any]], logs: str) -> tuple[str, str] | None:
    """Return (kind, reason) for a failed start, kind 'config' or 'intermittent'; None if healthy.

    OOMKilled, bad arguments or fatal engine errors in the log mean the configuration cannot run.
    Image pulls, scheduling and timeouts without such evidence are intermittent.
    """
    m = FATAL.search(logs or "")
    for pod in pods:
        for cs in pod.get("status", {}).get("containerStatuses", []) or []:
            term = (cs.get("lastState", {}) or {}).get("terminated") or {}
            wait = (cs.get("state", {}) or {}).get("waiting") or {}
            if term.get("reason") in CONFIG_REASONS:
                return "config", term["reason"]
            if wait.get("reason") in CONFIG_REASONS:
                return "config", wait["reason"]
            if wait.get("reason") in INTERMITTENT_REASONS:
                return "intermittent", wait["reason"]
            if wait.get("reason") == "CrashLoopBackOff" or cs.get("restartCount", 0) >= 2:
                return ("config", m.group(0)) if m else ("intermittent", "CrashLoopBackOff")
            crashed = term or cs.get("restartCount", 0) or "terminated" in (cs.get("state") or {})
            if m and crashed:
                return "config", m.group(0)
    # a log line alone, in a pod that has not crashed, is not a failure (a warning can match)
    return None


# ---------------------------------------------------------------- cluster access


# ---------------------------------------------------------------- the campaign


class Campaign:
    """One campaign run: deploys candidates in turn, measures them, and keeps resumable state."""

    def __init__(self, c: dict[str, Any], out: Path, args: argparse.Namespace) -> None:
        """Open the run folder and log, and load the saved state when there is one."""
        self.c, self.out, self.args = c, out, args
        self.w = c["workload"]
        out.mkdir(parents=True, exist_ok=True)
        self.logf = (out / "campaign.log").open("a", encoding="utf-8")
        self.t: targets.Target = make_target(c, Path(args.campaign).resolve().parent, self.log)
        self.state_path = out / "campaign_state.json"
        self.state: dict[str, Any] = (
            json.loads(self.state_path.read_text())
            if self.state_path.is_file()
            else {"active_seconds": 0.0, "candidates": {}}
        )
        self.t0 = time.monotonic()
        self.current = ""  # the candidate being measured, removed if the client is lost
        self.pidfile = PIDFILE.format(name=c["name"])
        self.requests_failed = False  # the last measure() failed only because requests failed
        self.search_crashed = False
        self.created_client = False
        self.client_released = False
        self.client_removed = False
        self.facts: dict[str, Any] = {"run_dir": str(out)}
        self.flags_path = out / "engine_flags.txt"
        if args.engine_flags:
            self.flags_path.write_text(Path(args.engine_flags).read_text())
        self.salt_ok = bool(self.w["cache_salt"])

    # -- bookkeeping
    def write(self, path: Path, text: str) -> None:
        """Every result file goes through the scrubber: no credential is ever written."""
        path.write_text(SCRUB.text(text))

    def log(self, msg: str) -> None:
        """Write one masked, timestamped line to stderr and to campaign.log."""
        line = SCRUB.text(f"[{time.strftime('%H:%M:%S')}] {msg}")
        print(line, file=sys.stderr, flush=True)
        self.logf.write(line + "\n")
        self.logf.flush()

    @property
    def client(self) -> str:
        """The name of the AIPerf client (pod or container)."""
        return str(self.t.client)

    def save(self) -> None:
        """Write the state atomically, so a runner killed mid-write still resumes."""
        self.state["active_seconds"] = self.active()
        self.t0 = time.monotonic()
        tmp = self.state_path.with_suffix(".json.tmp")
        with tmp.open("w", encoding="utf-8") as f:
            f.write(SCRUB.dumps(self.state, indent=1, sort_keys=True))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.state_path)

    def active(self) -> float:
        """Seconds of active time, counting earlier runs of this campaign."""
        return float(self.state["active_seconds"]) + time.monotonic() - self.t0

    def cand_state(self, cid: str) -> dict[str, Any]:
        """The saved state of one candidate, created as pending on first use."""
        st: dict[str, Any] = self.state["candidates"].setdefault(
            cid, {"status": "pending", "attempts": 0}
        )
        return st

    def gate(self) -> str | None:
        """Deterministic stop gates, checked before each candidate and each load."""
        done = [
            v
            for v in self.state["candidates"].values()
            if v.get("status") in ("measured", "failed")
        ]
        if self.args.max_candidates and len(done) >= self.args.max_candidates:
            return f"{len(done)} candidates run, the cap"
        if self.args.max_hours and self.active() > self.args.max_hours * 3600:
            return f"time budget of {self.args.max_hours} h spent"
        streak = 0
        for cid in self.state.get("order", []):
            s = self.state["candidates"].get(cid, {}).get("status")
            streak = streak + 1 if s == "failed" else 0 if s == "measured" else streak
        if streak >= self.args.max_consecutive_failures:
            return f"{streak} candidates in a row failed"
        return None

    # -- client
    def ensure_client(self) -> None:
        """Start or find the client, check AIPerf in it, and upload the dataset."""
        created = self.t.ensure_client()
        uid = self.t.client_uid()
        if created:
            self.state["client_uid"] = uid
        # ownership is the client's identity, never a remembered flag: a same-named client that
        # someone else started after this campaign removed its own is never deleted
        self.created_client = bool(uid) and self.state.get("client_uid") == uid
        self.save()
        for _ in range(60):
            proc = self.t.client_exec("aiperf", "--version")
            if proc.returncode == 0:
                self.facts["aiperf_version"] = proc.stdout.strip().splitlines()[-1]
                self.upload_dataset()
                return
            time.sleep(10)
        raise KubeError(f"aiperf did not become available in {self.client}")

    def upload_dataset(self) -> None:
        """Copy workload.dataset into the client pod unless the same bytes are already there."""
        ds = self.w.get("dataset")
        if not ds:
            return
        remote = dataset_remote(self.w)
        check = (
            "import hashlib,sys;print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest())"
        )
        if self.t.client_exec("python", "-c", check, remote).stdout.strip() == ds["sha256"]:
            return
        local = self.path(ds["file"])
        self.t.client_exec(
            "sh",
            "-c",
            f"mkdir -p /work/datasets && cat > {shlex.quote(remote)}",
            # the approved bytes, byte-exact: CRLF stays CRLF
            stdin=targets.read_input(local).decode("utf-8"),
            timeout=600,
        )
        got = self.t.client_exec("python", "-c", check, remote).stdout.strip()
        if got != ds["sha256"]:
            raise KubeError(f"dataset upload to {self.client}:{remote} did not verify")
        self.log(f"dataset {local.name} uploaded to {remote}")

    def workload_args(self) -> list[str]:
        """AIPerf's input arguments: the dataset file, extra dataset flags, or synthetic lengths."""
        w = self.w
        if w.get("dataset"):
            return [
                "--custom-dataset-type",
                w["dataset"]["type"],
                "--input-file",
                dataset_remote(w),
                *w["dataset_args"],
            ]
        if w["dataset_args"]:
            return list(w["dataset_args"])
        return ["--isl", str(w["isl"]), "--osl", str(w["osl"]), "--osl-stddev", "0"]

    def check_client(self) -> None:
        """Raise when the client no longer runs, so its loss is never blamed on a candidate."""
        self.t.check_client()

    def path(self, p: str) -> Path:
        """A path from the campaign file; a relative one is read from the campaign's folder."""
        q = Path(p)
        return q if q.is_absolute() else Path(self.args.campaign).resolve().parent / q

    def node_gpus(self) -> str:
        """The target's GPU facts, for the plan and the result."""
        return str(self.t.gpus())

    # -- one candidate
    def wait_ready(self, name: str, replicas: int) -> tuple[str, str] | None:
        """Wait for every replica; return a (kind, reason) failure or None when ready."""
        waited, step = 0, 20
        while waited < self.args.ready_timeout:
            if self.t.ready_count(name) == replicas:
                self.log(f"{name}: {replicas} replica(s) ready after {waited}s")
                return None
            pods = self.t.replicas(name)
            logs = "".join(
                self.t.logs(p["metadata"]["name"], previous=prev, tail=200)
                for p in pods
                for prev in (False, True)  # the crashed container's log holds the cause
            )
            bad = classify(pods, logs)
            if bad:
                return bad
            if any(
                "terminated" in (cs.get("state") or {})
                for p in pods
                for cs in p.get("status", {}).get("containerStatuses", []) or []
            ):
                return "intermittent", "the server exited during startup"
            time.sleep(step)
            waited += step
        return "intermittent", f"not ready after {waited}s"

    def remove(self, name: str) -> None:
        """Remove this campaign's candidate and confirm it is gone; stop if it will not go."""
        if not self.t.remove(name):
            return
        for _ in range(30):
            if not self.t.replicas(name):
                self.log(f"{name}: removed")
                return
            time.sleep(10)
        # never deploy the next candidate while this one may still hold GPUs
        raise KubeError(f"{name} is still running 5 minutes after removal")

    def counters(self, name: str) -> dict[str, Any]:
        """Per-replica vLLM request and prefix-cache counters, read from the client pod."""
        out: dict[str, Any] = {}
        code = (
            "import sys,urllib.request as u\n"
            "t=u.urlopen('http://'+sys.argv[1]+':8000/metrics',timeout=10).read().decode()\n"
            "g=lambda k: sum(float(l.split()[-1]) for l in t.splitlines() if l.startswith(k))\n"
            "print(g('vllm:request_success_total'), g('vllm:prefix_cache_hits_total'),"
            " g('vllm:prefix_cache_queries_total'), g('vllm:spec_decode_num_draft_tokens_total'),"
            " g('vllm:spec_decode_num_accepted_tokens_total'))\n"
        )
        for p in self.t.replicas(name):
            ip = p.get("status", {}).get("podIP")
            proc = self.t.client_exec("python", "-c", code, str(ip))
            try:
                req, hits, queries, drafts, accepted = (float(x) for x in proc.stdout.split())
                out[p["metadata"]["name"]] = {
                    "requests": req,
                    "prefix_hits": hits,
                    "prefix_queries": queries,
                    "spec_draft_tokens": drafts,
                    "spec_accepted_tokens": accepted,
                }
            except ValueError:
                out[p["metadata"]["name"]] = "unavailable"
        return out

    def engagement(self, cand: dict[str, Any], pod: str, spec: Path, log: Path) -> dict[str, Any]:
        """Run check_nim_engagement.py on the saved pod spec and startup log."""
        checks = [f"--arg={a}" for a in arg_pairs(cand["args"])]
        # a credential's value is never read back or compared: that would put it in results
        checks += [
            f"--env={k}={v}" for k, v in cand["env"].items() if not targets.SECRET_NAME.search(k)
        ]
        if cand.get("engagement_pattern"):
            # settings the launch line cannot show (e.g. NIM_* variables): a log line proves them
            checks.append(f"--log-pattern={cand['engagement_pattern']}")
        if not checks:
            checks = ["--require-launch"]
        proc = subprocess.run(
            [
                sys.executable,
                str(ENGAGEMENT),
                *self.t.engagement_args(pod),
                "--spec-file",
                str(spec),
                "--log-file",
                str(log),
                *checks,
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=180,
            check=False,
        )
        try:
            out: dict[str, Any] = json.loads(proc.stdout)
        except json.JSONDecodeError:
            out = {"ok": False, "state": "unreadable", "facts": {}, "errors": []}
        out["exit"] = proc.returncode
        return out

    def smoke(self, name: str, salt: bool = False) -> bool:
        """Send one small chat request to the NIM; True when it answers 200."""
        code = (
            "import json,sys,urllib.request as u\n"
            "b='http://'+sys.argv[1]+':8000'\n"
            "q={'model':sys.argv[2],'max_tokens':8,\n"
            "   'messages':[{'role':'user','content':'Say hi'}]}\n"
            "q.update({'cache_salt':'smoke'} if sys.argv[3]=='1' else {})\n"
            "d=json.dumps(q).encode()\n"
            "r=u.urlopen(u.Request(b+'/v1/chat/completions',d,"
            "{'Content-Type':'application/json'}),timeout=120)\n"
            "print(r.status)\n"
        )
        self.check_client()
        proc = self.t.client_exec("python", "-c", code, name, self.w["model"], "1" if salt else "0")
        return proc.stdout.strip().endswith("200")

    def measure(self, cid: str, name: str, conc: int, rep: int) -> bool | None:
        """One AIPerf run; True when results were saved, None when the server crashed."""
        d = self.out / cid / f"c{conc}-r{rep}"
        if run_ok(d):
            return True
        d.mkdir(parents=True, exist_ok=True)
        remote = f"/work/{self.c['name']}/{cid}/c{conc}-r{rep}"
        cmd = [
            "aiperf",
            "profile",
            "--model",
            self.w["model"],
            "--tokenizer",
            self.w["tokenizer"],
            "--url",
            f"http://{name}:8000",
            "--endpoint-type",
            self.w["endpoint_type"],
            "--streaming",
            "--concurrency",
            str(conc),
            "--request-count",
            str(request_count(conc)),
            "--warmup-request-count",
            str(conc),
            *self.workload_args(),
            "--random-seed",
            str(seed(conc, rep)),
            "--artifact-dir",
            remote,
        ]
        for extra in self.w["extra_inputs"]:
            cmd += ["--extra-inputs", extra]
        if self.salt_ok:
            # a fresh salt per run keeps one repeat from warming the prefix cache for the next
            cmd += ["--extra-inputs", f"cache_salt:{name}-c{conc}-r{rep}"]
        restarts_before = self.restarts(name)
        for attempt in (1, 2):
            # per attempt: a stale True from attempt 1 must not describe a crash in attempt 2
            self.requests_failed = False
            self.check_client()
            self.log(f"{cid} c={conc} r={rep} attempt {attempt}")
            code, console = self.run_detached(cmd, remote)
            log = d / compare_aiperf.LOG_NAME
            if attempt == 2 and log.is_file():
                log.rename(d / "aiperf.attempt1.log")  # keep the failed attempt's evidence
            self.write(log, console)
            if self.restarts(name) > restarts_before:
                self.log(f"{cid}: a replica restarted during the run")
                return None
            if code == 0 and compare_aiperf.read_log(d / compare_aiperf.LOG_NAME):
                csv = self.t.client_exec("cat", f"{remote}/{compare_aiperf.CSV_NAME}")
                if csv.returncode == 0 and csv.stdout:
                    self.write(d / compare_aiperf.CSV_NAME, csv.stdout)
                if run_ok(d):
                    return True
                self.log(f"{cid} c={conc} r={rep}: requests failed; not counted")
                self.requests_failed = True
                (d / compare_aiperf.CSV_NAME).unlink(missing_ok=True)
        return False

    def run_detached(self, cmd: list[str], remote: str, timeout: float = 7200) -> tuple[int, str]:
        """Run AIPerf in the client pod, detached, and poll for its exit code.

        A kubectl exec stream can drop (API server resets); the benchmark must outlive it, so the
        exec only starts it and later calls read its exit code and console output from files.
        """
        token = str(int(time.time()))  # per-attempt files: no attempt reads another's output
        out, rc = f"{remote}.{token}.console.log", f"{remote}.{token}.exit"
        start = self.t.client_exec("python", "-c", LAUNCH, self.pidfile, out, rc, *cmd)
        waited = 0.0
        while waited < timeout:
            got = self.t.client_exec("cat", rc)
            if got.returncode == 0 and got.stdout.strip().lstrip("-").isdigit():
                console = self.t.client_exec("cat", out, timeout=300)
                return int(got.stdout.strip()), console.stdout
            self.check_client()  # a lost client stops the campaign; the run is redone on resume
            if waited >= 2 * POLL_SECONDS and self.t.client_exec("test", "-e", out).returncode:
                # no console file: it never started; never wait out the whole timeout for it
                self.stop_aiperf()
                return 127, f"AIPerf did not start: {(start.stdout + start.stderr).strip()[-400:]}"
            time.sleep(POLL_SECONDS)
            waited += POLL_SECONDS
        self.stop_aiperf()  # never leave a load generator running against the next candidate
        return 124, f"no exit code after {timeout:.0f}s"

    def stop_aiperf(self) -> None:
        """Stop any AIPerf run this campaign started in the client."""
        self.t.client_exec("python", "-c", LAUNCH, self.pidfile)

    def restarts(self, name: str) -> int:
        """The total container restarts across the replicas of one candidate."""
        return sum(
            cs.get("restartCount", 0)
            for p in self.t.replicas(name)
            for cs in p.get("status", {}).get("containerStatuses", []) or []
        )

    def point_passes(self, cid: str, name: str, conc: int) -> bool | None:
        """Measure one load for the SLA search; True if it meets the target, None if it cannot."""
        stop = self.gate()
        if stop:  # the time budget covers the search too
            self.state["stop_condition"] = stop
            return None
        sla = self.c["sla"]
        vals: list[float] = []
        for rep in range(1, self.w["repeats"] + 1):
            ok = self.measure(cid, name, conc, rep)
            if ok is None:
                self.search_crashed = True  # a replica restarted under load
                return None
            if not ok:
                # failed requests mean this load is beyond the server: it misses the target
                return False if self.requests_failed else None
            d = self.out / cid / f"c{conc}-r{rep}"
            csv = d / compare_aiperf.CSV_NAME
            got = (
                compare_aiperf.read_csv(csv)
                if csv.is_file()
                else compare_aiperf.read_log(d / compare_aiperf.LOG_NAME)
            )
            if got.get("error_rate", 0.0) > 0 or sla["metric"] not in got:
                return False
            vals.append(got[sla["metric"]])
        return max(vals) <= float(sla["max_ms"])

    def fingerprint(self, cand: dict[str, Any]) -> str:
        """What a candidate's results depend on; a resume never mixes results across a change."""
        keys = ("gpus", "replicas", "args", "env", "engagement_pattern")
        setup = {
            "candidate": {k: cand.get(k) for k in keys},
            "workload": self.w,
            "target": self.c["target"],
            "deploy": targets.redact(self.t.describe(cand)),  # a rotated key is not a change
        }
        return hashlib.sha256(json.dumps(setup, sort_keys=True).encode()).hexdigest()[:16]

    def measured_config(self, cand: dict[str, Any]) -> dict[str, Any]:
        """The settings one candidate is deployed with, kept in the state so that
        write_recommended.py can tell a campaign file changed after the measurement."""
        config: dict[str, Any] = {k: cand.get(k) for k in ("gpus", "replicas", "args", "env")}
        if self.c["target"] == "docker":
            d = self.c["docker"]
            config["docker"] = {k: d.get(k) for k in ("image", "env", "env_from_host", "env_file")}
        return config

    def run_candidate(self, cand: dict[str, Any]) -> None:
        """Deploy one candidate, measure every load and repeat, and record the result."""
        cid, st = cand["id"], self.cand_state(cand["id"])
        name = f"{self.c['name_prefix']}-{cid}"
        fp = self.fingerprint(cand)
        if st.get("fingerprint") and st["fingerprint"] != fp:
            raise ResumeMismatchError(
                f"{cid} changed since its results in {self.out} were measured"
            )
        if st["status"] == "measured" and st.get("failed_runs"):
            self.log(f"{cid}: re-measuring {st['failed_runs']} that failed before")
            st["status"], st["failed_runs"], st["overloaded_runs"] = "pending", [], []
        if st["status"] in ("measured", "pruned", "rejected") or (
            st["status"] == "failed" and st.get("kind") == "config"
        ):
            self.log(f"{cid}: already {st['status']}, skipped")
            return
        reason = prune(self.c, cand)
        if reason:
            st.update(status="pruned", reason=reason)
            self.log(f"{cid}: pruned before deploy: {reason}")
            self.save()
            return
        if self.flags_path.is_file():
            missing = unsupported_flags(cand["args"], self.flags_path.read_text())
            if missing:
                # rejected, not failed: it never used a GPU, so it does not trip the failure gate
                st.update(status="rejected", reason=f"engine does not list {missing}")
                self.log(f"{cid}: not deployed, unsupported flags {missing}")
                self.save()
                return
        if needs_accuracy_check(cand):
            st["needs_accuracy_check"] = True
        owner = self.t.owner(name)
        if owner is not None and owner != self.c["name"]:
            raise RefusedError(f"{self.t.what} {name} exists and was not created by this campaign")
        manifest = self.t.describe(cand)
        self.current = name
        st["fingerprint"] = fp
        st["measured"] = self.measured_config(cand)
        (self.out / cid).mkdir(parents=True, exist_ok=True)
        # what was deployed, with any literal credential masked (the live apply keeps it)
        self.write(self.out / cid / "deploy.json", json.dumps(targets.redact(manifest), indent=1))
        self.log(f"===== {cid}: {cand['gpus']} GPU(s) x {cand['replicas']}, args {cand['args']}")
        failure: tuple[str, str] | None = None
        for attempt in (1, 2):
            st["attempts"] = st.get("attempts", 0) + 1
            failure = self.t.deploy(cand) or self.wait_ready(name, cand["replicas"])
            if failure is None or failure[0] == "config" or attempt == 2:
                break
            self.log(f"{cid}: intermittent start failure ({failure[1]}), retrying once")
            self.remove(name)
        if failure:
            self.fail(cid, name, failure)
            return
        replicas = self.t.replicas(name)
        pods = [p["metadata"]["name"] for p in replicas]
        if len(pods) != cand["replicas"]:
            # an empty list must never pass the engagement check by default
            self.fail(cid, name, ("intermittent", f"listed {len(pods)} of {cand['replicas']} pods"))
            return
        engaged = {}
        st["nodes"] = sorted({p.get("spec", {}).get("nodeName") or "?" for p in replicas})
        want = self.c.get("node") if self.c["target"] == "nim-operator" else None
        if want and st["nodes"] != [want]:
            # measured anywhere else, it would use GPUs the user did not approve
            self.fail(cid, name, ("config", f"scheduled on {st['nodes']}, not {want}"))
            return
        for pod in pods:
            log = self.out / cid / f"{pod}.startup.log"
            spec = self.out / cid / f"{pod}.pod.json"
            self.write(log, self.t.logs(pod))
            self.write(spec, json.dumps(self.t.spec(pod, allow=list(cand["env"]))))
            engaged[pod] = self.engagement(cand, pod, spec, log)
        st["engagement"] = {
            p: {"state": e.get("state"), "launch_line": e.get("facts", {}).get("launch_line")}
            for p, e in engaged.items()
        }
        fell = sorted(
            {f for e in engaged.values() for f in e.get("facts", {}).get("engine_fallbacks", [])}
        )
        if cid == self.c["baseline"]:
            self.state["baseline_fallbacks"] = fell
        else:
            # only what this setting changed: the untuned NIM's own fallbacks are not news
            fell = [f for f in fell if f not in self.state.get("baseline_fallbacks", [])]
        if fell and cid != self.c["baseline"]:
            # the result measures the setting plus these engine changes; say so next to it
            st["engine_fallbacks"] = fell
            self.log(f"{cid}: engine fallbacks: {fell}")
        if any(e["exit"] != 0 for e in engaged.values()):
            unconfirmed = all(e.get("state") == "unconfirmed" for e in engaged.values())
            self.fail(
                cid,
                name,
                ("unconfirmed", "no engine evidence; add engagement_pattern to the candidate")
                if unconfirmed
                else ("config", "settings not engaged"),
            )
            return
        self.save()  # early, so a restart keeps the engagement and client ownership
        if not self.smoke(name):
            self.fail(cid, name, ("intermittent", "smoke test failed"))
            return
        if self.salt_ok and not self.smoke(name, salt=True):
            self.salt_ok = False
            self.facts["cache_salt"] = "rejected by the server; runs use distinct seeds only"
            self.log("server rejected cache_salt; continuing without it")
        if not self.flags_path.is_file():
            helped = self.t.exec(pods[0], "vllm", "serve", "--help=all", timeout=300)
            if helped.returncode == 0 and "--max-num-seqs" in helped.stdout:
                self.write(self.flags_path, helped.stdout)
                self.log(f"engine flags saved from {pods[0]}")
            else:
                self.facts["engine_flags"] = "could not run vllm serve --help=all; flags unverified"
        before = self.counters(name)
        crashed = False
        for conc in self.w["concurrency"]:
            stop = self.gate()
            if stop:
                self.state["stop_condition"] = stop
                break
            for rep in range(1, self.w["repeats"] + 1):
                got = self.measure(cid, name, conc, rep)
                if got is None:
                    crashed = True
                    break
                if not got:
                    st.setdefault("failed_runs", []).append(f"c{conc}-r{rep}")
                    if self.requests_failed:  # the NIM answered, but some requests failed
                        st.setdefault("overloaded_runs", []).append(f"c{conc}-r{rep}")
            if crashed:
                break
            self.save()
        if (
            not crashed
            and self.c.get("sla", {}).get("search")
            and not self.state.get("stop_condition")
        ):
            s = self.c["sla"]["search"]
            self.search_crashed = False
            result = sla_search(
                lambda n: self.point_passes(cid, name, n),
                s["start"],
                s["max"],
                s["resolution_pct"],
            )
            result["tried"] = {str(k): v for k, v in result["tried"].items()}
            st["sla_search"] = result
            self.log(f"{cid}: highest load within target {result['max_concurrency']}")
            crashed = self.search_crashed  # a replica restart during the search fails it
            if not crashed and not result.get("complete") and not self.state.get("stop_condition"):
                # a probe failed: keep the candidate resumable; its finished runs are reused
                st.setdefault("failed_runs", []).append("sla-search")
        after = self.counters(name)
        st["counters"] = {"before": before, "after": after}
        rate = acceptance(before, after)
        if rate is not None:
            st["spec_acceptance"] = rate  # explains a result; never ranks candidates
        self.write_manifest(cand, st)
        if crashed:
            self.fail(cid, name, ("config", "a replica restarted under load"))
            return
        st["status"] = "stopped" if self.state.get("stop_condition") else "measured"
        self.save()
        self.remove(name)

    def running(self) -> list[str]:
        """This campaign's candidates that still exist, and the client."""
        names = [f"{self.c['name_prefix']}-{x['id']}" for x in self.c["candidates"]]
        alive = [n for n in names if self.t.owner(n) == self.c["name"]]
        return alive + ([self.client] if self.client and not self.client_removed else [])

    def note_left_running(self, *names: str) -> None:
        """Remember resources that could not be removed, to list them in the result."""
        left = self.facts.setdefault("left_running", [])
        left += [n for n in names if n and n not in left]

    def free_current(self) -> None:
        """Remove the candidate being measured, freeing its GPUs; list it if that fails."""
        if not self.current:
            return
        try:
            self.remove(self.current)
        except KubeError as exc:
            self.log(f"could not remove {self.current}: {exc}")
            self.note_left_running(self.current)

    def release_client(self) -> None:
        """Remove the client this campaign created (once), unless --keep-client.

        Called before the result is printed, so a client that could not be removed is listed
        in left_running of that result.
        """
        if self.client_released:
            return
        self.client_released = True
        if self.client and self.created_client and not self.args.keep_client:
            try:
                self.t.remove_client()
                self.client_removed = True
                self.state.pop("client_uid", None)
            except KubeError as exc:  # the target is unreachable: say what may still run
                self.log(f"could not remove the client: {exc}")
                self.note_left_running(self.client)

    def stop(
        self,
        state: str,
        next_: str,
        errors: list[dict[str, str]],
        code: int,
    ) -> NoReturn:
        """End a stopped campaign: release the client, account for what still runs, then emit."""
        self.release_client()
        try:
            self.note_left_running(*self.running())
        except KubeError as exc:
            # the target cannot be read: list what may still hold GPUs rather than nothing
            self.log(f"could not list what is still running: {exc}")
            client = self.client if self.created_client and not self.client_removed else ""
            self.note_left_running(self.current, client)
        self.save()
        emit(False, state, next_, self.facts, errors, code)

    def fail(self, cid: str, name: str, failure: tuple[str, str]) -> None:
        """Mark a candidate failed, save its replica logs, and remove it."""
        st = self.cand_state(cid)
        st.update(status="failed", kind=failure[0], reason=failure[1])
        self.log(f"{cid}: FAILED ({failure[0]}): {failure[1]}")
        for p in self.t.replicas(name):
            pod = p["metadata"]["name"]
            (self.out / cid).mkdir(parents=True, exist_ok=True)
            self.write(self.out / cid / f"{pod}.failure.log", self.t.logs(pod, tail=400))
        self.save()
        self.remove(name)

    def write_manifest(self, cand: dict[str, Any], st: dict[str, Any]) -> None:
        """Write the candidate's manifest.json with credentials masked."""
        manifest = {
            "workload": self.w,
            "aiperf_version": self.facts.get("aiperf_version"),
            # where the pods actually ran, not where the campaign asked them to
            "node": ",".join(st.get("nodes", [])) or self.c.get("node"),
            "client": self.client,
            "cache_salt_used": self.salt_ok,
            "candidate": cand,
            "engagement": st.get("engagement"),
        }
        # the candidate's own env can hold a literal credential: never write its value
        self.write(
            self.out / cand["id"] / "manifest.json", json.dumps(targets.redact(manifest), indent=1)
        )


class RefusedError(Exception):
    """A resource that belongs to someone else is in the way; the campaign refuses to touch it."""

    pass


class ResumeMismatchError(Exception):
    """A candidate or the workload changed since the results in --out were measured."""


# ---------------------------------------------------------------- main


def compare(c: dict[str, Any], out: Path, states: dict[str, Any]) -> dict[str, Any]:
    """Run compare_aiperf.py over the results; unfinished or partly measured cases are excluded."""
    cmd = [
        sys.executable,
        str(HERE / "compare_aiperf.py"),
        str(out),
        "--baseline",
        c["baseline"],
        "--report",
        str(out / "final" / "before_after.md"),
    ]
    for cand in c["candidates"]:
        cmd += ["--gpus", f"{cand['id']}={cand['gpus'] * cand['replicas']}"]
        st = states.get(cand["id"], {})
        missing = [r for r in st.get("failed_runs", []) if r not in st.get("overloaded_runs", [])]
        if st.get("status") != "measured" or missing:
            # a failed, stopped or partly measured case must never be ranked. A load where
            # requests failed (overload, normal for an untuned baseline at the top load) is not
            # missing: compare lists it as run_had_request_errors and the case stays in
            cmd += ["--exclude", cand["id"]]
    cmd += ["--loads", ",".join(str(x) for x in c["workload"]["concurrency"])]
    if c.get("sla"):
        cmd += ["--sla", f"{c['sla']['metric']}<={c['sla']['max_ms']}"]
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
        check=False,
    )
    try:
        res: dict[str, Any] = json.loads(proc.stdout)
    except json.JSONDecodeError:
        res = {"ok": False, "errors": [err("compare_failed", proc.stderr[-300:], "Run it alone.")]}
    return res


# ---------------------------------------------------------------- one runner, supervised resume

LOCK_NAME = ".run_campaign.lock"
SUPERVISOR_ENV = "NIM_TUNE_SUPERVISOR_PID"
# A run that stopped on one of these can resume with the same command once the target answers:
# a dropped VPN or API server, a lost client pod, an unexpected error (all keep finished runs).
TRANSIENT_CODES = frozenset({"kubectl_failed", "docker_failed", "client_lost", "unexpected_error"})
SUPERVISOR_ONLY = {
    "--supervise": 0,
    "--keep-awake": 0,
    "--max-resumes": 1,
    "--resume-wait": 1,
    "--max-wait-hours": 1,
}
LOCK_FDS: dict[str, int] = {}  # this process's lock files, kept open: the flock lives with the fd
RUNNING: dict[str, Any] = {"child": None, "signal": None}  # the supervisor's attempt and stop


def read_lock(path: Path) -> dict[str, Any]:
    """Who wrote the lock file (pid, host, plan id), or {} when it is empty or unreadable."""
    try:
        held = json.loads(path.read_text() or "{}")
    except (OSError, ValueError):
        return {}
    return held if isinstance(held, dict) else {}


def refuse_lock(path: Path, held: dict[str, Any]) -> NoReturn:
    """Stop: another runner works in this folder."""
    emit(
        False,
        "refused",
        "ask_user",
        {"lock": str(path), "held_by": held},
        [
            err(
                "already_running",
                f"another run_campaign.py (pid {held.get('pid')} on {held.get('host')}, plan "
                f"{held.get('plan_id')}) is working in {path.parent}",
                "Wait for it to finish, or stop it first (kill PID; a supervisor stops its run "
                "too) and rerun the same command (it resumes). Never start a second copy. If that "
                f"runner is gone on another host, delete {path}.",
            )
        ],
        EXIT_REFUSED,
    )


def acquire_lock(out: Path, plan: str) -> Path | None:
    """Claim the run folder for this process; refuse while another runner works in it.

    Two runners in one folder stop each other's AIPerf and write the same state files. The claim is
    an flock on OUT/.run_campaign.lock, which the OS drops when its process ends, so a crashed
    runner or a reused process id never blocks a rerun and two starters cannot both win. A lock
    held by this process's supervisor is shared (returns None). A lock file written on another
    host (a shared folder) is never taken over.
    """
    out.mkdir(parents=True, exist_ok=True)
    path = out / LOCK_NAME
    host = socket.gethostname()
    while True:
        fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o644)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(fd)
            held = read_lock(path)
            supervisor = os.environ.get(SUPERVISOR_ENV)
            if held.get("host") == host and supervisor == str(held.get("pid")) == str(
                os.getppid()
            ):
                return None  # our own supervisor holds the folder for us
            refuse_lock(path, held)
        try:
            same_file = os.fstat(fd).st_ino == os.stat(path).st_ino
        except FileNotFoundError:
            same_file = False
        if not same_file:  # the holder removed the file between our open and our lock
            os.close(fd)
            continue
        held = read_lock(path)
        if held.get("host") not in (None, host):
            os.close(fd)
            refuse_lock(path, held)
        os.ftruncate(fd, 0)
        record = {"pid": os.getpid(), "host": host, "plan_id": plan, "started": time.time()}
        os.write(fd, json.dumps(record).encode())
        LOCK_FDS[str(path)] = fd
        atexit.register(release_lock, path, os.getpid())
        return path


def release_lock(path: Path, pid: int) -> None:
    """Remove the lock if this process still holds it, then let the claim go."""
    fd = LOCK_FDS.pop(str(path), None)
    if read_lock(path).get("pid") == pid:
        path.unlink(missing_ok=True)
    if fd is not None:
        os.close(fd)


def child_argv(argv: list[str]) -> list[str]:
    """The run's own arguments: the command line without the supervisor-only options."""
    out, skip = [], 0
    for tok in argv:
        if skip:
            skip -= 1
            continue
        name = tok.split("=", 1)[0]
        if name in SUPERVISOR_ONLY:
            skip = SUPERVISOR_ONLY[name] if "=" not in tok else 0
            continue
        out.append(tok)
    return out


def awake_command(pid: int) -> list[str] | None:
    """A command that keeps this machine from sleeping until process PID ends, if the host has one.
    It watches the supervisor, so the machine stays awake between attempts too, and each attempt
    stays a direct child of the supervisor (which the shared lock checks)."""
    if sys.platform == "darwin" and shutil.which("caffeinate"):
        return ["caffeinate", "-is", "-w", str(pid)]
    if shutil.which("systemd-inhibit") and shutil.which("tail"):
        return ["systemd-inhibit", "--what=sleep:idle", "--why=nim-tune campaign",
                "tail", f"--pid={pid}", "-f", "/dev/null"]  # fmt: skip
    return None


def start_awake(log: Callable[[str], None]) -> subprocess.Popen[bytes] | None:
    """Start the keep-awake process for this supervisor's whole life."""
    cmd = awake_command(os.getpid())
    if cmd is None:
        log("supervisor: --keep-awake has no effect here (no caffeinate or systemd-inhibit)")
        return None
    return subprocess.Popen(
        cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )


class StopRequestedError(Exception):
    """The supervisor got SIGTERM or SIGINT while no attempt was running."""


def on_stop_signal(signum: int, _frame: Any) -> None:
    """Stop the supervised run: pass the signal to the attempt, or end the wait between attempts.
    The attempt stops at once; finished runs stay for a resume."""
    RUNNING["signal"] = signum
    child = RUNNING["child"]
    if child is None or child.poll() is not None:
        raise StopRequestedError
    try:
        os.killpg(child.pid, signum)  # the attempt and the kubectl or docker calls it started
    except (ProcessLookupError, PermissionError):
        child.send_signal(signum)


def target_reachable(c: dict[str, Any], campaign_dir: Path) -> bool:
    """True when the target answers: the Kubernetes API server, or the Docker daemon."""
    if c["target"] == "docker":
        t = make_target(c, campaign_dir, lambda m: None)
        return t.docker("version", "--format", "{{.Server.Version}}", timeout=30).returncode == 0
    kubectl = os.environ.get("NIM_TUNE_KUBECTL", "kubectl")
    argv = [kubectl, "--context", c["context"], "--request-timeout=15s", "get", "--raw", "/version"]
    return targets.run_cmd(argv, None, 30).returncode == 0


def run_child(cmd: list[str], env: dict[str, str]) -> tuple[int, str]:
    """Run one supervised attempt; its progress goes to stderr, its contract JSON to stdout."""
    # its own process group, so a stop reaches the commands it started too
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True, env=env, start_new_session=True)
    RUNNING["child"] = proc
    try:
        stdout, _ = proc.communicate()
    finally:
        RUNNING["child"] = None
    return proc.returncode, stdout


def stopped_result(why: str) -> dict[str, Any]:
    """The supervisor's result after it was stopped on purpose."""
    return {
        "ok": False,
        "state": "stopped",
        "next": "ask_user",
        "facts": {},
        "errors": [err("stopped", why, "Rerun the same command to resume; finished runs stay.")],
    }


def supervise(argv: list[str], args: argparse.Namespace, c: dict[str, Any], plan: str) -> NoReturn:
    """Run the approved campaign until it ends, resuming after transient stops.

    The supervisor holds the folder lock, so no second runner can start between attempts. Each
    attempt is the same approved command; a rerun resumes and keeps finished runs. Any other stop
    (a failed baseline, a refused plan, resume_mismatch, all candidates done) is final.
    """
    campaign_dir = args.campaign.resolve().parent
    if not target_reachable(c, campaign_dir):
        # a wrong context, a missing CLI or no network at the start is a setup problem: say so
        # now instead of waiting forever for a target that was never there
        emit(
            False,
            "error",
            "fix_errors",
            errors=[
                err(
                    "target_unreachable",
                    "the target does not answer (kubectl get --raw /version, or docker version)",
                    "Check the context, the kubectl or docker binary and the network or VPN, "
                    "then start again. --supervise waits out outages only after a good start.",
                )
            ],
            code=EXIT_EXTERNAL,
        )
    lock = acquire_lock(args.out, plan)
    log_path = args.out / "campaign.log"

    def log(msg: str) -> None:
        line = SCRUB.text(f"[{time.strftime('%H:%M:%S')}] {msg}")  # like every campaign.log line
        print(line, file=sys.stderr, flush=True)
        with log_path.open("a") as f:
            f.write(line + "\n")

    awake = start_awake(log) if args.keep_awake else None
    cmd = [sys.executable, str(Path(__file__).resolve()), *child_argv(argv)]
    env = {**os.environ, SUPERVISOR_ENV: str(os.getpid())}
    history: list[dict[str, Any]] = []
    resumes = 0
    RUNNING.update(child=None, signal=None)
    previous = {s: signal.signal(s, on_stop_signal) for s in (signal.SIGTERM, signal.SIGINT)}

    def finish(payload: dict[str, Any], code: int) -> NoReturn:
        for s, handler in previous.items():
            signal.signal(s, handler)
        if awake is not None:
            awake.terminate()
        facts = dict(payload.get("facts") or {})
        facts["supervisor"] = {"resumes": resumes, "attempts": history}
        if lock is not None:
            release_lock(lock, os.getpid())  # before the result, not only at interpreter exit
        emit(
            bool(payload.get("ok")),
            str(payload.get("state")),
            str(payload.get("next")),
            facts,
            payload.get("errors") or [],
            code,
        )

    log(f"supervisor {os.getpid()}: plan {plan}, up to {args.max_resumes} resumes")
    last_unexpected = False
    try:
        while True:
            waited = 0
            while not target_reachable(c, campaign_dir):
                if waited >= args.max_wait_hours * 3600:
                    log(f"supervisor: target not reachable for {waited // 60} min; giving up")
                    unreachable = err(
                        "target_unreachable",
                        f"the target did not answer for {waited // 60} min",
                        "Fix the context, credentials or network, then rerun the same command "
                        "(it resumes; finished runs stay).",
                    )
                    finish({"state": "error", "next": "fix_errors", "errors": [unreachable]},
                           EXIT_EXTERNAL)  # fmt: skip
                if waited % 600 == 0:
                    log(f"supervisor: target not reachable; waiting ({waited // 60} min so far)")
                time.sleep(60)
                waited += 60
            code, stdout = run_child(cmd, env)
            if RUNNING["signal"] or code < 0:
                # a stop on purpose (kill of either process), or the system killed the attempt
                # (out of memory): never resumed by itself
                sig = RUNNING["signal"] or -code
                history.append({"exit": code, "state": "stopped", "codes": ["stopped"]})
                log(f"supervisor: the attempt ended on signal {sig}; not resumed")
                finish(stopped_result(f"the run was stopped by signal {sig}"), EXIT_PRECONDITION)
            try:
                payload = json.loads(stdout.strip().splitlines()[-1])
            except (IndexError, ValueError):
                payload = {
                    "ok": False,
                    "state": "crashed",
                    "next": "fix_errors",
                    "facts": {},
                    "errors": [err("unexpected_error", f"no result (exit {code})", "Rerun.")],
                }
            codes = sorted({e.get("code", "?") for e in payload.get("errors", [])})
            history.append({"exit": code, "state": payload.get("state"), "codes": codes})
            unexpected = "unexpected_error" in codes
            # an unexpected error is retried once: twice in a row is a bug, not an outage
            transient = bool(codes) and set(codes) <= TRANSIENT_CODES
            repeated = unexpected and last_unexpected
            last_unexpected = unexpected
            if transient and not repeated and resumes < args.max_resumes:
                resumes += 1
                log(f"supervisor: stopped on {codes}; resume {resumes} after the target answers")
                time.sleep(args.resume_wait)
                continue
            if repeated:
                log("supervisor: an unexpected error twice in a row; not resumed again")
            elif transient:
                log(f"supervisor: stopped on {codes}; {args.max_resumes} resumes used, giving up")
            else:
                log(f"supervisor: done ({payload.get('state')}, {codes or 'no errors'})")
            finish(payload, code)
    except StopRequestedError:
        sig = RUNNING["signal"]
        history.append({"exit": None, "state": "stopped", "codes": ["stopped"]})
        log(f"supervisor: stopped by signal {sig} between attempts")
        finish(stopped_result(f"the supervisor was stopped by signal {sig}"), EXIT_PRECONDITION)


def main(argv: list[str] | None = None) -> None:
    """Plan with --dry-run, or run the approved campaign, and print the contract JSON."""
    parser = ContractParser(
        description="Deploy, verify and benchmark NIM candidates one at a time "
        "(NIM Operator or Docker).",
        epilog="Example: python3 scripts/run_campaign.py campaign.json --out runs/qwen7b --dry-run",
        allow_abbrev=False,  # --supervise must be spelled out, or it would reach the attempt too
    )
    parser.add_argument("campaign", type=Path, help="campaign file (JSON), see campaign.md")
    parser.add_argument("--out", type=Path, required=True, help="run folder for all results")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="render and server-dry-run every manifest; change nothing",
    )
    parser.add_argument(
        "--only",
        action="append",
        default=[],
        metavar="ID",
        help="run only these candidates (the baseline always runs)",
    )
    parser.add_argument(
        "--max-hours",
        type=float,
        default=0.0,
        help="stop after this much active time, kept across resumes (0: no cap)",
    )
    parser.add_argument(
        "--max-consecutive-failures",
        type=int,
        default=2,
        help="stop after this many failed candidates in a row (default 2)",
    )
    parser.add_argument(
        "--ready-timeout",
        type=int,
        default=2700,
        help="seconds to wait for every replica (default 2700)",
    )
    parser.add_argument("--keep-client", action="store_true", help="leave the client running")
    parser.add_argument(
        "--max-candidates", type=int, default=0, help="stop after this many candidates (0: no cap)"
    )
    parser.add_argument(
        "--approved",
        metavar="PLAN_ID",
        help="the plan_id from --dry-run, after the user approved that plan (required to run)",
    )
    parser.add_argument(
        "--engine-flags",
        help="saved `vllm serve --help=all` output; without it the baseline pod is probed",
    )
    parser.add_argument(
        "--supervise",
        action="store_true",
        help="keep the approved campaign going unattended: resume after a lost target, client or "
        "unexpected error once the target answers again (not part of the plan id)",
    )
    parser.add_argument(
        "--max-resumes",
        type=int,
        default=20,
        help="with --supervise: give up after this many resumes (default 20)",
    )
    parser.add_argument(
        "--resume-wait",
        type=int,
        default=30,
        help="with --supervise: seconds to wait before a resume (default 30)",
    )
    parser.add_argument(
        "--keep-awake",
        action="store_true",
        help="with --supervise: keep this machine awake (caffeinate on macOS, systemd-inhibit "
        "on Linux) while the campaign runs",
    )
    parser.add_argument(
        "--max-wait-hours",
        type=float,
        default=4.0,
        help="with --supervise: give up when the target does not answer for this long (default 4)",
    )
    argv = list(sys.argv[1:] if argv is None else argv)
    args = parser.parse_args(argv)

    targets.freeze_inputs()  # the plan's hash and the run use the same bytes of every file
    c, errors = load_campaign(args.campaign)
    if errors:
        emit(False, "error", "fix_errors", errors=errors, code=EXIT_INPUT)
    unknown = [i for i in args.only if i not in {x["id"] for x in c["candidates"]}]
    if unknown:
        emit(
            False,
            "error",
            "fix_errors",
            errors=[
                err("unknown_candidate", f"--only {unknown}", "Use ids from the campaign file.")
            ],
            code=EXIT_INPUT,
        )
    cands = ordered(c, args.only)
    options = plan_options(args, parser)
    plan = plan_id(args.campaign, options)

    if args.dry_run:
        t = make_target(c, args.campaign.resolve().parent, lambda m: print(m, file=sys.stderr))
        try:
            rendered: dict[str, Any] = {}
            help_text = Path(args.engine_flags).read_text() if args.engine_flags else None
            for cand in cands:
                reason = prune(c, cand)
                missing = unsupported_flags(cand["args"], help_text) if help_text else []
                if reason or missing:
                    rendered[cand["id"]] = {
                        "skipped": reason or f"engine does not list {missing}",
                    }
                    continue
                name = f"{c['name_prefix']}-{cand['id']}"
                owner = t.owner(name)
                if owner is not None and owner != c["name"]:
                    emit(
                        False,
                        "refused",
                        "ask_user",
                        errors=[
                            err(
                                "foreign_resource",
                                f"{t.what} {name} already exists",
                                "Pick another name_prefix or ask its owner.",
                            )
                        ],
                        code=EXIT_REFUSED,
                    )
                t.dry_run(cand)
                rendered[cand["id"]] = {
                    "name": name,
                    "gpus_total": cand["gpus"] * cand["replicas"],
                    "args": cand["args"],
                    "env": targets.redact({"env": cand["env"]})["env"],
                    "needs_accuracy_check": needs_accuracy_check(cand),
                }
        except KubeError as exc:
            emit(
                False,
                "error",
                "fix_errors",
                errors=[err("dry_run_failed", str(exc), "Fix the campaign file or the target.")],
                code=EXIT_EXTERNAL,
            )
        w = c["workload"]
        runnable = [x for x in rendered.values() if "skipped" not in x]
        runs = len(runnable) * len(w["concurrency"]) * w["repeats"]
        emit(
            True,
            "planned",
            "ask_user",
            {
                "target": c["target"],
                "candidates": rendered,
                "order": [x["id"] for x in cands],
                "aiperf_runs_fixed_loads": runs,
                "sla_search": bool(c.get("sla", {}).get("search")),
                "engine_flags": "checked"
                if help_text
                else "probed from the untuned NIM at run time",
                "creates": t.created_resources([x["name"] for x in runnable]),
                "deletes": "only what it creates",
                "plan_id": plan,
                "plan_options": options,
                "run_with": f"--approved {plan}",
            },
        )

    if args.approved != plan:
        # nothing changes on a cluster or host until the user approved this exact plan
        emit(
            False,
            "refused",
            "ask_user",
            {"plan_id": plan, "plan_options": options},
            [
                err(
                    "not_approved",
                    "no --approved, or the campaign file or the run options (--only, "
                    "--max-candidates, --max-hours, --max-consecutive-failures, "
                    "--ready-timeout) changed since its plan was shown",
                    "Run --dry-run with the options you will run with, show the plan to the "
                    "user, and after their yes rerun with the same options and "
                    "--approved PLAN_ID from the dry run.",
                )
            ],
            EXIT_REFUSED,
        )

    if args.supervise:
        supervise(argv, args, c, plan)
    acquire_lock(args.out, plan)
    camp = Campaign(c, args.out, args)
    camp.state["order"] = [x["id"] for x in cands]
    camp.state.pop("stop_condition", None)  # each invocation checks the gates afresh
    errors = []
    try:
        camp.ensure_client()
        camp.facts["gpus_at_start"] = camp.node_gpus()
        for cand in cands:
            stop = camp.gate()
            if stop:
                camp.state["stop_condition"] = stop
                camp.log(f"stop: {stop}")
                break
            camp.run_candidate(cand)
            camp.save()
            if camp.state.get("stop_condition"):
                break
            if cand["id"] == c["baseline"] and camp.cand_state(cand["id"])["status"] != "measured":
                # nothing can be compared without it; never spend GPU time on the rest
                camp.state["stop_condition"] = "baseline not measured"
                camp.log("stop: baseline not measured")
                break
    except ResumeMismatchError as exc:
        camp.stop(
            "refused",
            "ask_user",
            [
                err(
                    "resume_mismatch",
                    str(exc),
                    "Use a new --out for the changed campaign, or restore the original setting.",
                )
            ],
            EXIT_REFUSED,
        )
    except RefusedError as exc:
        camp.stop(
            "refused",
            "ask_user",
            [err("foreign_resource", str(exc), "Pick another name_prefix or ask its owner.")],
            EXIT_REFUSED,
        )
    except ClientLostError as exc:
        camp.log(f"stop: {exc}")
        camp.free_current()  # the candidate stays pending for a rerun
        camp.stop(
            "client_lost",
            "fix_errors",
            [
                err(
                    "client_lost",
                    str(exc),
                    f"{camp.t.client_fix()}; finished runs are kept and the interrupted"
                    " candidate restarts.",
                )
            ],
            EXIT_EXTERNAL,
        )
    except KubeError as exc:
        camp.log(f"stop: {exc}")
        camp.stop(
            "error",
            "fix_errors",
            [
                err(
                    "kubectl_failed" if c["target"] == "nim-operator" else "docker_failed",
                    str(exc),
                    "Check access to the target (context and namespace, or the Docker host), then"
                    " rerun the same command: it reuses what is in left_running and keeps finished"
                    " runs.",
                )
            ],
            EXIT_EXTERNAL,
        )
    except Exception as exc:  # never end on a traceback: keep state, say what is still running
        camp.log(f"stopped on an unexpected error: {exc!r}")
        camp.stop(
            "crashed",
            "fix_errors",
            [
                err(
                    "unexpected_error",
                    f"{type(exc).__name__}: {exc}"[:400],
                    "Rerun the same command to resume; it reuses the running NIMService. Or "
                    "ask the user before removing what is listed in left_running.",
                )
            ],
            EXIT_EXTERNAL,
        )
    finally:
        camp.release_client()  # no-op when stop() already did; covers an interrupt
    camp.facts["gpus_at_end"] = camp.node_gpus()
    camp.state.setdefault("stop_condition", "all candidates done")
    camp.save()
    camp.facts["candidates"] = camp.state["candidates"]
    camp.facts["stop_condition"] = camp.state["stop_condition"]
    camp.facts["active_hours"] = round(camp.active() / 3600, 2)
    result = compare(c, args.out, camp.state["candidates"])
    camp.facts["compare"] = {
        k: result.get("facts", {}).get(k)
        for k in ("picks", "sla_boundary", "recommendation", "report")
    }
    failed = [k for k, v in camp.state["candidates"].items() if v["status"] == "failed"]
    errors = [
        err(
            "candidate_failed",
            f"{k}: {camp.state['candidates'][k].get('reason')}",
            "Read OUT/ID/*.failure.log; fix or drop the candidate, then rerun to resume.",
        )
        for k in failed
    ]
    errors += [
        err(
            f"candidate_{v['status']}",
            f"{k}: {v.get('reason')}",
            "Not deployed. Fix the setting (check engine_flags.txt) or drop the candidate.",
        )
        for k, v in camp.state["candidates"].items()
        if v["status"] in ("pruned", "rejected")
    ]
    errors += list(result.get("errors", []))
    base_ok = camp.state["candidates"].get(c["baseline"], {}).get("status") == "measured"
    if not base_ok:
        emit(False, "baseline_failed", "fix_errors", camp.facts, errors, EXIT_PRECONDITION)
    emit(
        not errors,
        "measured",
        "decide" if not errors else "fix_errors",
        camp.facts,
        errors,
        EXIT_OK if not errors else EXIT_PRECONDITION,
    )


if __name__ == "__main__":
    main()
