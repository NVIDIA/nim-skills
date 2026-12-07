#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""nb_loadgen: a small closed-loop load generator for BioNeMo NIMs. A library: it sends nothing alone.

BioNeMo NIMs take REST bodies (a protein sequence, a molecule), not chat or embedding requests, so
AIPerf cannot replay them. This module sends a few authored bodies from `load` worker threads,
each worker sending its next request when the last answer arrives (a closed loop), and returns an
export in the shape `nim-benchmark/loadgen-v1`. Counting rules:
  request_count     every request that got an HTTP answer or timed out (so it equals the plan).
  shed_count        HTTP 503 or 429: the NIM refused for load. Counted on its own, never an error,
                    never retried.
  request_error_rate  the share of timeouts, bad bodies and any other status.
A run sends load, so every entry point takes the approved plan id and refuses a plan that does not
hash to it. The scripts of this skill reach it only through scripts/nimbench.py. Every request goes
through nb_common.post_json. Only counts, times and hashes are kept: no body, no answer.
It is a library: the guard refuses to start it by hand, and it sends nothing when imported.
Exit codes: 0 ok, 2 bad input. Never prompts. Standard library only.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import stat
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))

import nb_common
import nb_families
from nb_common import ContractParser, emit

SCHEMA = "nim-benchmark/loadgen-v1"
LOG_NAME = "loadgen.log"
SHED_STATUSES = (503, 429)
REJECT_STATUSES = (400, 422)
READY_WAIT_S = 120.0
READY_POLL_S = 2.0
ROUTE = re.compile(r"^/[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*$")
CREDENTIAL_WORD = re.compile(r"\b(?:Bearer|Basic)\s+\S{8,}", re.IGNORECASE)

# A protein sequence authored for this repository (a helix-like repeat); longer ones extend it.
BASE_SEQUENCE = "MKEELLKRAEELLKKAEELIKKAEELLRKAEELAKKAEELLKRAEELLKKAEELLKKASR"
FRAGMENT = "CC(=O)Nc1ccccc1.[*{12-12}]"


def extend(length: int) -> str:
    """The base sequence repeated and cut to `length` residues."""
    return (BASE_SEQUENCE * (length // len(BASE_SEQUENCE) + 1))[:length]


def _boltz2_body(length: int) -> dict[str, Any]:
    return {
        "polymers": [{"id": "A", "molecule_type": "protein", "sequence": extend(length)}],
        "recycling_steps": 1,
        "sampling_steps": 10,
        "diffusion_samples": 1,
        "step_scale": 1.638,
        "output_format": "mmcif",
    }


def _genmol_body(count: int) -> dict[str, Any]:
    return {
        "smiles": FRAGMENT,
        "num_molecules": count,
        "temperature": 1.0,
        "noise": 1.0,
        "scoring": "QED",
    }


# One pool per NIM: the documented minimal request first, then two authored variants of it.
POOL_TABLE: dict[str, dict[str, Any]] = {
    "openfold2": {
        "path": "/biology/openfold/openfold2/predict-structure-from-msa-and-template",
        "timeout_s": 300,
        "bodies": [
            {"sequence": extend(n), "selected_models": [1]} for n in (60, 100, 150)
        ],
    },
    "boltz2": {
        "path": "/biology/mit/boltz2/predict",
        "timeout_s": 420,
        "bodies": [_boltz2_body(n) for n in (60, 100, 150)],
    },
    "genmol": {
        "path": "/generate",
        "timeout_s": 120,
        "bodies": [_genmol_body(n) for n in (10, 5, 20)],
    },
}


class LoadgenError(Exception):
    """A run that cannot be counted, with the error code the skill reports."""

    def __init__(self, code: str, message: str, fix: str) -> None:
        super().__init__(message)
        self.code, self.message, self.fix = code, message, fix


class RequestFileError(ValueError):
    """A request file that cannot be used. The message never holds the file's content."""


class Pool(NamedTuple):
    nim: str
    path: str
    bodies: tuple[dict[str, Any], ...]
    timeout_s: int
    sha256: str


def request_set_sha256(path: str, bodies: list[dict[str, Any]] | tuple[dict[str, Any], ...]) -> str:
    """The hash of what is sent: the route and the bodies. The plan keeps this, never the bodies."""
    text = nb_common.canonical_json({"path": path, "bodies": list(bodies)})
    return hashlib.sha256(text.encode()).hexdigest()


def nim_name(model: str) -> str | None:
    """The pool a served or short name selects (`mit/boltz2`, `openfold2`, `GenMol-2.0.0`), or None."""
    leaf = (model or "").rsplit("/", 1)[-1].lower()
    for name in POOL_TABLE:
        if leaf == name or leaf.startswith((name + "-", name + ".")):
            return name
    return None


def pool_for(model: str) -> Pool | None:
    name = nim_name(model)
    if name is None:
        return None
    entry = POOL_TABLE[name]
    bodies = tuple(entry["bodies"])
    return Pool(name, entry["path"], bodies, entry["timeout_s"], request_set_sha256(entry["path"], bodies))


def _strings(value: Any) -> list[str]:
    """Every string VALUE of a JSON document. Key names are never tested."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [s for item in value for s in _strings(item)]
    if isinstance(value, dict):
        return [s for item in value.values() for s in _strings(item)]
    return []


def load_request_file(path: str) -> Pool:
    """Read a request file once and check it: `{"path": "/route", "requests": [body, ...]}`.

    A regular file (no symlink), at most 1 MiB, an object with a route and at most 20 bodies, no
    credential-shaped string value. Key names are not tested: `max_tokens` is a normal key. The
    error never quotes the file.
    """
    try:
        info = os.lstat(path)
    except OSError:
        raise RequestFileError("the request file cannot be read") from None
    if not stat.S_ISREG(info.st_mode):
        raise RequestFileError("the request file is not a regular file (a link is refused)")
    if info.st_size > nb_families.MAX_REQUEST_FILE_BYTES:
        raise RequestFileError("the request file is over 1 MiB")
    try:
        with open(path, "rb") as handle:
            raw = handle.read(nb_families.MAX_REQUEST_FILE_BYTES + 1)
        doc = json.loads(raw.decode("utf-8"))
    except (OSError, ValueError, RecursionError):  # RecursionError: nested far too deep
        raise RequestFileError("the request file is not valid JSON") from None
    if len(raw) > nb_families.MAX_REQUEST_FILE_BYTES:
        raise RequestFileError("the request file is over 1 MiB")
    if not isinstance(doc, dict) or set(doc) - {"path", "requests"}:
        raise RequestFileError('the request file must be {"path": ..., "requests": [...]}')
    route, bodies = doc.get("path"), doc.get("requests")
    if not isinstance(route, str) or not ROUTE.match(route) or {".", ".."} & set(route.split("/")):
        raise RequestFileError("the route is not a plain absolute path such as /generate")
    if not isinstance(bodies, list) or not bodies or not all(isinstance(b, dict) for b in bodies):
        raise RequestFileError("requests must be a list of JSON objects")
    if len(bodies) > nb_families.MAX_REQUEST_FILE_BODIES:
        raise RequestFileError(f"at most {nb_families.MAX_REQUEST_FILE_BODIES} requests are allowed")
    try:
        for text in _strings(bodies):
            if nb_common.TOKEN_SHAPES.search(text) or CREDENTIAL_WORD.search(text):
                raise RequestFileError("a value looks like a credential")
        return Pool("custom", route, tuple(bodies), 600, request_set_sha256(route, bodies))
    except RecursionError:
        raise RequestFileError("the request file is nested too deep") from None


def shape_ok(nim: str, data: Any) -> bool:
    """Whether an HTTP 200 body has the documented top-level shape of its NIM. Not a quality check."""
    if not isinstance(data, (dict, list)):
        return False
    if nim == "openfold2":
        return (
            isinstance(data, dict)
            and data.get("of2_nim_handled_error_message") == "no-handled-error"
            and isinstance(data.get("structures_in_ranked_order"), list)
            and bool(data["structures_in_ranked_order"])
        )
    if nim == "boltz2":
        return (
            isinstance(data, dict)
            and isinstance(data.get("structures"), list)
            and bool(data["structures"])
        )
    if nim == "genmol":
        return (
            isinstance(data, dict)
            and data.get("status") == "success"
            and isinstance(data.get("molecules"), list)
            and bool(data["molecules"])
        )
    return True


class Sample(NamedTuple):
    """One request: its outcome, seconds, HTTP status (0 for none) and the field names of an error."""

    outcome: str  # ok | shed | rejected | bad_response | timeout | error
    seconds: float
    status: int
    fields: tuple[str, ...] = ()


def percentile(sorted_values: list[float], q: float) -> float:
    """The nearest-rank percentile of an ascending list."""
    index = max(0, math.ceil(q / 100 * len(sorted_values)) - 1)
    return sorted_values[index]


def export_of(samples: list[Sample], duration: float) -> dict[str, Any]:
    """The loadgen-v1 export of one run."""
    count = len(samples)
    ok = sorted(s.seconds for s in samples if s.outcome == "ok")
    shed = sum(s.outcome == "shed" for s in samples)
    errors = count - len(ok) - shed
    kinds: dict[str, int] = {}
    statuses: dict[str, int] = {}
    for s in samples:
        statuses[str(s.status) if s.status else s.outcome] = (
            statuses.get(str(s.status) if s.status else s.outcome, 0) + 1
        )
        if s.outcome not in ("ok", "shed"):
            kinds[s.outcome] = kinds.get(s.outcome, 0) + 1
    doc: dict[str, Any] = {
        "schema": SCHEMA,
        "is_complete": True,
        "was_cancelled": False,
        "request_count": {"avg": float(count)},
        "request_error_rate": {"avg": errors / count if count else 0.0},
        "shed_count": {"avg": float(shed)},
        "request_throughput": {"avg": len(ok) / duration if duration > 0 else 0.0},
        "status_counts": statuses,
        "error_kinds": kinds,
    }
    if ok:
        # milliseconds, like every AIPerf export, so one report unit holds for every family
        doc["request_latency"] = {
            "unit": "ms",
            "avg": 1000 * sum(ok) / len(ok),
            "p50": 1000 * percentile(ok, 50),
            "p95": 1000 * percentile(ok, 95),
            "min": 1000 * ok[0],
            "max": 1000 * ok[-1],
        }
    return doc


def check_export(doc: Any, requested: int) -> tuple[str, str]:
    """Judge one loadgen export: ('ok' | 'request_errors' | 'loadgen_bad_response' | 'tool_failed', why).

    A shed answer is ok with a warning in the why text. Only an error rate above zero retries.
    """
    if not isinstance(doc, dict) or doc.get("schema") != SCHEMA:
        return "tool_failed", f"the export is not a {SCHEMA} document"
    if doc.get("was_cancelled") or doc.get("is_complete") is False:
        return "tool_failed", "the run was cancelled or did not finish"
    answered = (doc.get("request_count") or {}).get("avg")
    if answered is None or int(answered) != requested:
        return "tool_failed", f"{answered} of {requested} requests are in the export"
    rate = (doc.get("request_error_rate") or {}).get("avg", 0)
    if rate:
        kinds = doc.get("error_kinds") or {}
        if kinds and set(kinds) == {"bad_response"}:
            return "loadgen_bad_response", "an HTTP 200 body broke the documented shape"
        return "request_errors", "some requests failed"
    metric = doc.get("request_latency")
    if not isinstance(metric, dict) or "p50" not in metric:
        return "tool_failed", "every request was shed, so nothing was measured"
    shed = int((doc.get("shed_count") or {}).get("avg", 0))
    return "ok", f"{shed} requests were shed (HTTP 503 or 429)" if shed else ""


def wait_ready(
    base: str,
    key_env: str | None,
    timeout: float = READY_WAIT_S,
    poll: float = READY_POLL_S,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> bool:
    """Poll the readiness route until it answers 200. Bounded."""
    deadline = clock() + timeout
    while True:
        if nb_common.health_status(base, key_env, timeout=10) == 200:
            return True
        left = deadline - clock()
        if left <= 0:
            return False
        sleep(min(poll, left))


def send_one(url: str, body: dict[str, Any], key_env: str | None, timeout: float, nim: str) -> Sample:
    """One request through nb_common.post_json, classified. Never raises."""
    started = time.perf_counter()
    try:
        reply = nb_common.post_json(url, body, key_env, timeout)
    except Exception as exc:  # noqa: BLE001 - every failure of one request is a counted outcome
        seconds = time.perf_counter() - started
        reason = getattr(exc, "reason", None)
        late = isinstance(exc, TimeoutError) or isinstance(reason, TimeoutError)
        return Sample("timeout" if late else "error", seconds, 0)
    seconds = time.perf_counter() - started
    if reply.status in SHED_STATUSES:
        return Sample("shed", seconds, reply.status)
    if reply.status in REJECT_STATUSES:
        return Sample("rejected", seconds, reply.status, reply.fields)
    if reply.status != 200:
        return Sample("error", seconds, reply.status, reply.fields)
    if reply.bad_json or not shape_ok(nim, reply.data):
        return Sample("bad_response", seconds, 200)
    return Sample("ok", seconds, 200)


def run_load(
    plan: dict[str, Any],
    approved_plan_id: str | None,
    load: int,
    repeat: int,
    seed: int,
    *,
    pool: Pool | None = None,
    ready_timeout: float = READY_WAIT_S,
) -> dict[str, Any]:
    """Send one run: `requests_per_load[load]` requests from `load` workers. Returns the export.

    The plan must hash to the approved id, or nothing is sent. Raises LoadgenError when the NIM
    refused every request as malformed (the run is then not a measurement).
    """
    if not nb_common.approved_plan_ok(plan, approved_plan_id):
        raise LoadgenError(
            "not_approved",
            "the plan does not match the approved plan id, so no load was sent",
            "Run scripts/nimbench.py with --dry-run, show the plan, and use the plan id the user approves",
        )
    pool = pool or pool_for(str(plan.get("nim") or plan.get("model")))
    if pool is None or pool.sha256 != plan.get("request_set_sha256"):
        raise LoadgenError(
            "bad_input",
            "the request set is not the one the plan was approved with",
            "Plan again with --dry-run",
        )
    base, key_env = plan["endpoint"], plan.get("key_env")
    if not wait_ready(base, key_env, ready_timeout):
        raise LoadgenError(
            "endpoint_unreachable",
            f"{nb_common.strip_userinfo(base)}{nb_common.HEALTH_PATH} did not answer 200",
            "Check that the NIM is ready, then run again",
        )
    url = base.rstrip("/") + pool.path
    timeout = float(plan.get("request_timeout_s") or pool.timeout_s)
    total = int(plan["requests_per_load"][str(load)])
    for index in range(int(plan.get("warmup_requests") or 0)):  # not counted: a first request loads kernels
        send_one(url, pool.bodies[(seed + index) % len(pool.bodies)], key_env, timeout, pool.nim)
    samples: list[Sample] = []
    lock = threading.Lock()
    cursor = [0]

    def worker() -> None:
        while True:
            with lock:
                index = cursor[0]
                if index >= total:
                    return
                cursor[0] += 1
            sample = send_one(url, pool.bodies[(seed + index) % len(pool.bodies)], key_env, timeout, pool.nim)
            with lock:
                samples.append(sample)

    started = time.perf_counter()
    threads = [threading.Thread(target=worker, daemon=True) for _ in range(min(load, total))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    duration = time.perf_counter() - started
    if samples and all(s.status in REJECT_STATUSES for s in samples):
        names = sorted({f for s in samples for f in s.fields})
        raise LoadgenError(
            "loadgen_payload_rejected",
            f"HTTP {sorted({s.status for s in samples})[0]} on every request"
            + (f"; the NIM named the fields: {', '.join(names)}" if names else ""),
            "The NIM refused the request: check its API page or the request file (the NIM's message is never shown)",
        )
    return export_of(samples, duration)


def main(argv: list[str] | None = None) -> None:
    parser = ContractParser(
        description="A closed-loop load generator for BioNeMo NIMs. It is a library: it sends "
        "nothing here. Load goes through scripts/nimbench.py with an approved plan id.",
        epilog="Example: python3 scripts/nimbench.py perf --family bionemo --model openfold2 --dry-run",
    )
    parser.parse_args(argv)
    emit(
        True,
        "library",
        "use_nimbench",
        {"schema": SCHEMA, "nims": sorted(POOL_TABLE), "sends": "nothing"},
    )


if __name__ == "__main__":
    main()
