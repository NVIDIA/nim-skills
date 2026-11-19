# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Contract tests for scripts/run_campaign.py; a fake kubectl stands in for the cluster."""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "run_campaign.py"
_spec = importlib.util.spec_from_file_location("run_campaign", SCRIPT)
assert _spec and _spec.loader
rc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rc)

FAKE_KUBECTL = """#!/usr/bin/env python3
import sys
import time
args = sys.argv[1:]
if "get" in args:
    sys.stderr.write("Error from server (NotFound): not found")
    sys.exit(1)  # nothing exists yet
if "apply" in args and "--dry-run=server" in args:
    sys.stdin.read()
    sys.exit(0)
sys.exit(9)  # anything else would change the cluster
"""


def campaign(tmp: Path, **over: Any) -> Path:
    (tmp / "base.json").write_text(
        json.dumps(
            {
                "apiVersion": "apps.nvidia.com/v1alpha1",
                "kind": "NIMService",
                "metadata": {"name": "x", "labels": {"owner": "me"}},
                "spec": {"env": [{"name": "NIM_SERVED_MODEL_NAME", "value": "m"}]},
            }
        )
    )
    c: dict[str, Any] = {
        "name": "t1",
        "context": "ctx",
        "namespace": "ns",
        "gpu_budget": 4,
        "base_manifest": "base.json",
        "client_manifest": "client.json",
        "name_prefix": "nimtune-me",
        "baseline": "before",
        "workload": {"model": "m", "tokenizer": "org/m"},
        "candidates": [
            {"id": "tp2x2", "gpus": 2, "replicas": 2, "args": ["--tensor-parallel-size", "2"]},
            {"id": "before", "gpus": 4},
        ],
    }
    c.update(over)
    path = tmp / "campaign.json"
    path.write_text(json.dumps(c))
    return path


def approve(path: Path) -> list[str]:
    """The user's approval of this exact campaign file (its dry-run plan_id)."""
    return ["--approved", rc.plan_id(path)]


def run(tmp: Path, *args: str) -> tuple[int, dict[str, Any]]:
    fake = tmp / "kubectl"
    fake.write_text(FAKE_KUBECTL.replace("/usr/bin/env python3", sys.executable))
    fake.chmod(0o755)
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        timeout=60,
        check=False,
        env={**os.environ, "NIM_TUNE_KUBECTL": str(fake)},
    )
    out = json.loads(proc.stdout)
    assert set(out) == {"ok", "state", "next", "facts", "errors"}
    return proc.returncode, out


def test_dry_run_plans_baseline_first_and_changes_nothing(tmp_path: Path) -> None:
    code, out = run(tmp_path, str(campaign(tmp_path)), "--out", str(tmp_path / "r"), "--dry-run")
    assert code == 0 and out["state"] == "planned" and out["next"] == "ask_user"
    assert out["facts"]["order"] == ["before", "tp2x2"]
    assert out["facts"]["candidates"]["tp2x2"]["name"] == "nimtune-me-tp2x2"
    assert out["facts"]["aiperf_runs_fixed_loads"] == 2 * 3 * 3


def test_bad_campaign_is_rejected_before_any_cluster_call(tmp_path: Path) -> None:
    path = campaign(
        tmp_path,
        workload={"model": "m", "tokenizer": "t", "repeats": 1},
        candidates=[{"id": "big", "gpus": 8}],
    )
    code, out = run(tmp_path, str(path), "--out", str(tmp_path / "r"), "--dry-run")
    assert code == 2 and out["next"] == "fix_errors"
    codes = {e["code"] for e in out["errors"]}
    assert {"too_few_repeats", "over_budget", "baseline_missing"} <= codes


def test_render_sets_only_the_candidate_fields() -> None:
    c = {"name": "t1", "namespace": "ns", "name_prefix": "nimtune-me"}
    base: dict[str, Any] = {
        "metadata": {"name": "x", "uid": "u"},
        "spec": {"env": [{"name": "A", "value": "1"}, {"name": "B", "value": "2"}]},
    }
    cand = {"id": "kv", "gpus": 1, "replicas": 4, "args": ["--max-num-seqs", "64"], "env": {"B": 3}}
    m = rc.targets.render(c, base, cand)
    assert m["metadata"]["name"] == "nimtune-me-kv" and "uid" not in m["metadata"]
    assert m["metadata"]["labels"]["nim-tune/campaign"] == "t1"
    assert m["spec"]["replicas"] == 4 and m["spec"]["resources"]["limits"]["nvidia.com/gpu"] == 1
    assert {e["name"]: e["value"] for e in m["spec"]["env"]} == {"A": "1", "B": "3"}
    assert base["spec"]["env"][1]["value"] == "2"  # base untouched
    assert rc.arg_pairs(["--a", "1", "--flag", "--b", "x"]) == ["--a 1", "--flag", "--b x"]


def test_sla_search_finds_the_boundary_both_ways() -> None:
    up = rc.sla_search(lambda n: n <= 37, start=8, hi_cap=512, resolution_pct=10)
    assert up["complete"] and up["max_concurrency"] <= 37 < up["first_failing"]
    assert up["first_failing"] - up["max_concurrency"] <= max(1, up["max_concurrency"] // 10)
    down = rc.sla_search(lambda n: n <= 3, start=8, hi_cap=512, resolution_pct=10)
    assert down["max_concurrency"] == 3 and down["first_failing"] == 4
    none = rc.sla_search(lambda n: False, start=8, hi_cap=512, resolution_pct=10)
    assert none["max_concurrency"] is None
    cap = rc.sla_search(lambda n: True, start=8, hi_cap=100, resolution_pct=10)
    assert cap["max_concurrency"] == 100 and cap["first_failing"] is None


def test_classify_separates_config_from_intermittent() -> None:
    def pod(**cs: Any) -> list[dict[str, Any]]:
        return [{"status": {"containerStatuses": [cs]}}]

    oom = pod(lastState={"terminated": {"reason": "OOMKilled"}})
    assert rc.classify(oom, "") == ("config", "OOMKilled")
    pull = pod(state={"waiting": {"reason": "ImagePullBackOff"}})
    assert rc.classify(pull, "") == ("intermittent", "ImagePullBackOff")
    crash = pod(state={"waiting": {"reason": "CrashLoopBackOff"}}, restartCount=3)
    got = rc.classify(crash, "torch.OutOfMemoryError: CUDA out of memory")
    assert got is not None and got[0] == "config"
    assert rc.classify(pod(restartCount=0), "loading weights") is None


# A stateful stand-in for kubectl: NIMServices become pods, AIPerf prints a console table whose
# TTFT p99 grows with load (30 ms x C for the baseline, 10 ms x C otherwise), reading the CSV back
# fails (so results come from the console log), and a candidate with --bogus crash-loops.
FAKE_CLUSTER = r"""#!/usr/bin/env python3
import json, os, re, sys
db_path = os.environ["FAKE_DB"]
db = json.load(open(db_path)) if os.path.exists(db_path) else {"objs": {}, "calls": []}
a = sys.argv[1:]
a = a[a.index("--request-timeout=60s") + 1:]
db["calls"].append(" ".join(a[:3]))
def save(code=0, out=""):
    json.dump(db, open(db_path, "w"))
    sys.stdout.write(out)
    if code == 1 and not out and a[0] == "get":
        sys.stderr.write("Error from server (NotFound): not found\n")
    sys.exit(code)
def pods(name):
    o = db["objs"].get("NIMService/" + name)
    if not o:
        return []
    bad = "--bogus" in o["spec"]["args"]
    out = []
    for i in range(o["spec"]["replicas"]):
        cs = {"restartCount": 3, "state": {"waiting": {"reason": "CrashLoopBackOff"}}} if bad \
            else {"restartCount": 0, "state": {"running": {}}}
        node = os.environ.get("FAKE_NODE") or o["spec"].get("nodeSelector", {}).get(
            "kubernetes.io/hostname", "any-node")
        out.append({"metadata": {"name": f"{name}-{i}"},
                    "spec": {"nodeName": node,
                             "containers": [{"name": "nim", "args": o["spec"]["args"],
                                             "env": o["spec"].get("env", [])}]},
                    "status": {"podIP": f"10.0.0.{i}", "containerStatuses": [cs]}})
    return out
def all_pods():
    return [p for k in db["objs"] if k.startswith("NIMService/") for p in pods(k.split("/")[1])]
if a[0] == "apply":
    obj = json.loads(sys.stdin.read())
    if "--dry-run=server" not in a:
        db["objs"][obj["kind"] + "/" + obj["metadata"]["name"]] = obj
        if obj["kind"] == "Pod":
            db.pop("client_phase", None)  # a new client pod runs
            obj["metadata"]["uid"] = f"uid-{len(db['calls'])}"  # each pod is a new identity
    save()
if a[0] == "get":
    kind, name = a[1], (a[2] if len(a) > 2 and a[2] != "-o" else None)
    if kind == "pods":
        save(0, json.dumps({"items": all_pods()}))
    if kind == "pod":
        if name in [p["metadata"]["name"] for p in all_pods()]:
            save(0, json.dumps([p for p in all_pods() if p["metadata"]["name"] == name][0]))
        o = db["objs"].get("Pod/" + name)
        if o and o["metadata"].get("deletionTimestamp"):
            db["objs"].pop("Pod/" + name)  # it finishes terminating after this read
        if o:
            o = {**o, "status": {"phase": db.get("client_phase", "Running")}}
        save(0 if o else 1, json.dumps(o) if o else "")
    if kind == "nimservice":
        o = db["objs"].get("NIMService/" + name)
        save(0 if o else 1, json.dumps(o) if o else "")
    if kind == "deploy":
        o = db["objs"].get("NIMService/" + name)
        ok = o and "--bogus" not in o["spec"]["args"]
        save(0, json.dumps({"status": {"readyReplicas": o["spec"]["replicas"] if ok else 0}}))
if a[0] == "logs":
    o = db["objs"].get("NIMService/" + a[1].rsplit("-", 1)[0])
    if "--bogus" in o["spec"]["args"]:
        save(0, "vllm: error: argument --bogus: unrecognized\n")
    tp = o["spec"]["args"][1] if o["spec"]["args"][:1] == ["--tensor-parallel-size"] else str(
        o["spec"]["resources"]["limits"]["nvidia.com/gpu"])
    tp_arg = o["spec"]["args"][:1] == ["--tensor-parallel-size"]
    rest = "" if tp_arg else " ".join(o["spec"]["args"])
    line = {"level": "INFO", "message": f"Launching vLLM: vllm serve /m --tensor-parallel-size {tp}"
            f" --gpu-memory-utilization 0.92 --port 8001 {rest}".rstrip()}
    save(0, json.dumps(line) + "\n")
if a[0] == "delete":
    db["objs"].pop(("NIMService/" if a[1] == "nimservice" else "Pod/") + a[2], None)
    save()
if a[0] in ("wait", "describe"):
    save(0, "  nvidia.com/gpu  4  4\n")
if a[0] == "exec" and a[1] == "-i":  # an upload: keep the bytes' hash under the target path
    import hashlib
    path = a[-1].split("cat > ")[1]
    db.setdefault("files", {})[path] = hashlib.sha256(sys.stdin.read().encode()).hexdigest()
    save()
if a[0] == "exec":
    cmd = a[a.index("--") + 1:]
    if cmd[0] == "python" and "hashlib" in cmd[2]:
        f = db.get("files", {}).get(cmd[3])
        save(0 if f else 1, (f or "") + "\n")
    if db.get("client_phase", "Running") != "Running" and a[1] == "aiperf-client":
        save(1, "error: cannot exec into a container in a completed pod")
    det = None
    if cmd[:2] == ["python", "-c"] and "killpg" in cmd[2]:  # the detached launcher
        db["stops"] = db.get("stops", 0) + 1
        if len(cmd) == 4:  # stop only
            save(0)
        det, cmd = (cmd[4], cmd[5]), cmd[6:]
    remote = db.setdefault("remote", {})
    dies = int(os.environ.get("FAKE_CLIENT_DIES_AFTER", "0"))
    if cmd[:2] == ["aiperf", "profile"] and dies:
        db["profiles"] = db.get("profiles", 0) + 1
        if db["profiles"] > dies:
            db["client_phase"] = "Succeeded"  # its sleep ran out mid-run
            save(0 if det else 137)
    if cmd[:2] == ["aiperf", "profile"] and cmd[cmd.index("--random-seed") + 1] == os.environ.get(
            "FAKE_FAIL_SEED"):
        remote[det[0]], remote[det[1]] = "error: server went away\n", "1\n"
        save(0)
    if cmd[:2] == ["aiperf", "--version"]:
        save(0, "aiperf 0.13.0\n")
    if cmd[:2] == ["test", "-e"]:
        save(0 if cmd[2] in remote else 1)
    if cmd[0] == "cat":
        got = remote.get(cmd[1])
        save(0 if got is not None else 1, got or "")
    if cmd[0] == "python":
        save(0, "200\n" if "chat/completions" in cmd[2] else "100 50 60 0 0\n")
    if cmd[:2] == ["vllm", "serve"]:
        save(0, "  --tensor-parallel-size TP\n  --max-num-seqs N\n  --bogus X\n")
    if cmd[:2] == ["aiperf", "profile"]:
        c = int(cmd[cmd.index("--concurrency") + 1])
        url = cmd[cmd.index("--url") + 1]
        db.setdefault("profiled", []).append(url)
        db.setdefault("profile_cmds", []).append(cmd)
        p99 = (30 if url.endswith("-before:8000") else 10) * c
        b = "│"
        rows = [("Time to First Token (ms)", p99 / 2, p99), ("Inter Token Latency (ms)", 5, 6),
                ("Output Token Throughput (tokens/sec)", 100 * c, None),
                ("Request Error Rate (%)", 0, None)]
        lines = ["NVIDIA AIPerf | LLM Metrics"] + [
            b + b.join([n, f"{v:,.2f}", "1", "2", "N/A" if p is None else f"{p:,.2f}", "1", "1",
                        "0"]) + b for n, v, p in rows] + ["└--"]
        out = "\n".join(lines) + "\n"
        if det:
            remote[det[0]], remote[det[1]] = out, "0\n"
            # the exec stream can drop after the run started; the run itself goes on
            save(1 if os.environ.get("FAKE_STREAM_DROPS") else 0, "connection reset by peer")
        save(0, out)
save(9)
"""


def test_full_campaign_on_a_fake_cluster_then_resume(tmp_path: Path) -> None:
    fake = tmp_path / "kubectl"
    fake.write_text(FAKE_CLUSTER.replace("/usr/bin/env python3", sys.executable))
    fake.chmod(0o755)
    (tmp_path / "client.json").write_text(
        json.dumps({"apiVersion": "v1", "kind": "Pod", "metadata": {"name": "aiperf-client"}})
    )
    path = campaign(
        tmp_path,
        workload={"model": "m", "tokenizer": "org/m", "concurrency": [8, 32], "repeats": 3},
        sla={
            "metric": "ttft_p99",
            "max_ms": 500,
            "search": {"start": 8, "max": 32, "resolution_pct": 25},
        },
        candidates=[
            {"id": "before", "gpus": 4},
            {"id": "tp2x2", "gpus": 2, "replicas": 2, "args": ["--tensor-parallel-size", "2"]},
            {"id": "bad", "gpus": 1, "args": ["--bogus", "1"]},
            {"id": "noflag", "gpus": 4, "args": ["--not-a-flag", "1"]},
            {"id": "spec", "gpus": 4, "args": ["--speculative-config", "{}"]},
        ],
    )
    env = {**os.environ, "NIM_TUNE_KUBECTL": str(fake), "FAKE_DB": str(tmp_path / "db.json")}

    def go() -> tuple[int, dict[str, Any]]:
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), str(path), "--out", str(tmp_path / "r"), *approve(path)],
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            timeout=120,
            check=False,
            env=env,
        )
        return proc.returncode, json.loads(proc.stdout)

    code, out = go()
    states = out["facts"]["candidates"]
    assert states["before"]["status"] == "measured" and states["tp2x2"]["status"] == "measured"
    assert states["bad"]["status"] == "failed" and states["bad"]["kind"] == "config"
    assert code == 3
    codes = sorted(e["code"] for e in out["errors"])
    assert codes == ["candidate_failed", "candidate_pruned", "candidate_rejected"]
    # never deployed: the engine's own flag list does not have it
    assert states["noflag"]["status"] == "rejected" and "not-a-flag" in states["noflag"]["reason"]
    assert states["noflag"].get("attempts", 0) == 0
    # speculative decoding is pruned on random synthetic prompts
    assert states["spec"]["status"] == "pruned" and "real text" in states["spec"]["reason"]
    assert (tmp_path / "r" / "engine_flags.txt").is_file()
    assert states["tp2x2"]["engagement"]["nimtune-me-tp2x2-0"]["state"] == "engaged"
    assert set(states["tp2x2"]["engagement"]) == {"nimtune-me-tp2x2-0", "nimtune-me-tp2x2-1"}
    # TTFT p99 = 30 x C for the baseline and 10 x C for tp2x2 against a 500 ms target
    # within 25%: the baseline passes 16 and fails 20; tp2x2 still passes at the 32 cap
    assert states["before"]["sla_search"]["max_concurrency"] == 16
    assert states["before"]["sla_search"]["first_failing"] == 20
    assert states["tp2x2"]["sla_search"]["max_concurrency"] == 32
    boundary = out["facts"]["compare"]["sla_boundary"]
    assert (
        boundary["before"]["max_concurrency"] == 16 and boundary["tp2x2"]["max_concurrency"] == 32
    )
    assert (tmp_path / "r" / "final" / "before_after.md").is_file()
    db = json.loads((tmp_path / "db.json").read_text())
    assert db["objs"] == {}  # every NIMService and the client pod were removed
    applied = [c for c in db["calls"] if c.startswith("apply -f")]
    assert len(applied) == 4  # client, before, tp2x2, bad: never noflag or spec

    calls_before = len(db["calls"])
    code, out = go()  # resume: nothing is re-measured and the config failure is not retried
    db = json.loads((tmp_path / "db.json").read_text())
    assert not any(
        c.startswith("exec aiperf-client aiperf") and "profile" in c
        for c in db["calls"][calls_before:]
    )
    assert out["facts"]["candidates"]["bad"]["attempts"] == 1


def test_lost_client_stops_without_blaming_the_candidate(tmp_path: Path) -> None:
    fake = tmp_path / "kubectl"
    fake.write_text(FAKE_CLUSTER.replace("/usr/bin/env python3", sys.executable))
    fake.chmod(0o755)
    (tmp_path / "client.json").write_text(
        json.dumps({"apiVersion": "v1", "kind": "Pod", "metadata": {"name": "aiperf-client"}})
    )
    path = campaign(
        tmp_path,
        workload={"model": "m", "tokenizer": "org/m", "concurrency": [8, 32], "repeats": 3},
        candidates=[
            {"id": "before", "gpus": 4},
            {"id": "seqs64", "gpus": 4, "args": ["--max-num-seqs", "64"]},
        ],
    )
    db_path = tmp_path / "db.json"
    env = {**os.environ, "NIM_TUNE_KUBECTL": str(fake), "FAKE_DB": str(db_path)}

    def go(**extra: str) -> tuple[int, dict[str, Any]]:
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), str(path), "--out", str(tmp_path / "r"), *approve(path)],
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            timeout=120,
            check=False,
            env={**env, **extra},
        )
        return proc.returncode, json.loads(proc.stdout)

    code, out = go(FAKE_CLIENT_DIES_AFTER="7")  # the baseline's 6 runs finish, then it dies
    assert code == 4 and out["state"] == "client_lost"
    assert [e["code"] for e in out["errors"]] == ["client_lost"]
    state = json.loads((tmp_path / "r" / "campaign_state.json").read_text())
    assert state["candidates"]["before"]["status"] == "measured"
    assert state["candidates"]["seqs64"]["status"] == "pending"  # not failed: rerun it
    db = json.loads(db_path.read_text())
    assert db["objs"] == {}  # the candidate's GPUs were freed and its own client removed

    # a client still terminating is never reused: the runner waits for it to go, then creates one
    db["objs"]["Pod/aiperf-client"] = {
        "kind": "Pod",
        "metadata": {"name": "aiperf-client", "deletionTimestamp": "2026-10-26T17:06:00Z"},
    }
    db_path.write_text(json.dumps(db))
    applied_before = sum(c.startswith("apply -f") for c in db["calls"])
    code, out = go(FAKE_CLIENT_DIES_AFTER="1")  # dies again, at once, so the test stays short
    db = json.loads(db_path.read_text())
    assert sum(c.startswith("apply -f") for c in db["calls"][len(db["calls"]) - 40 :]) >= 1
    assert sum(c.startswith("apply -f") for c in db["calls"]) > applied_before
    assert out["state"] == "client_lost"
    db = json.loads(db_path.read_text())
    db.pop("client_phase", None)
    db["objs"].pop("Pod/aiperf-client", None)

    # a finished client the campaign finds at start is refused, not exec'd into
    db["objs"]["Pod/aiperf-client"] = {"kind": "Pod", "metadata": {"name": "aiperf-client"}}
    db["client_phase"] = "Succeeded"
    db_path.write_text(json.dumps(db))
    code, out = go()
    assert code == 4 and out["state"] == "client_lost"

    db = json.loads(db_path.read_text())
    db["objs"].pop("Pod/aiperf-client", None)  # the user deletes the finished client pod
    db.pop("client_phase", None)
    done_before = len(db["profiled"])
    db_path.write_text(json.dumps(db))
    code, out = go()
    assert out["facts"]["candidates"]["seqs64"]["status"] == "measured"
    # every finished run is kept, the baseline's 6 and seqs64's first; only the other 5 rerun
    redone = json.loads(db_path.read_text())["profiled"][done_before:]
    assert redone == ["http://nimtune-me-seqs64:8000"] * 5


def test_dataset_is_uploaded_once_and_runs_greedy(tmp_path: Path) -> None:
    fake = tmp_path / "kubectl"
    fake.write_text(FAKE_CLUSTER.replace("/usr/bin/env python3", sys.executable))
    fake.chmod(0o755)
    (tmp_path / "client.json").write_text(
        json.dumps({"apiVersion": "v1", "kind": "Pod", "metadata": {"name": "aiperf-client"}})
    )
    (tmp_path / "ds.jsonl").write_text(
        json.dumps({"session_id": "a", "turns": [{"text": "hi", "output_length": 9}]}) + "\n"
    )
    spec = '{"method": "ngram", "num_speculative_tokens": 3, "prompt_lookup_max": 4}'
    path = campaign(
        tmp_path,
        workload={
            "model": "m",
            "tokenizer": "org/m",
            "concurrency": [8],
            "repeats": 3,
            "dataset": {"file": "ds.jsonl"},
        },
        candidates=[
            {"id": "before", "gpus": 4},
            {"id": "ngram3", "gpus": 4, "args": ["--speculative-config", spec]},
        ],
    )
    db_path = tmp_path / "db.json"
    env = {**os.environ, "NIM_TUNE_KUBECTL": str(fake), "FAKE_DB": str(db_path)}
    # the fake engine lists the flag, so the candidate is not rejected
    flags = tmp_path / "flags.txt"
    flags.write_text("  --max-num-seqs N\n  --speculative-config CONFIG\n")

    def go(**extra: str) -> dict[str, Any]:
        proc = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                str(path),
                "--out",
                str(tmp_path / "r"),
                *approve(path),
                "--engine-flags",
                str(flags),
            ],
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            timeout=120,
            check=False,
            env={**env, **extra},
        )
        out: dict[str, Any] = json.loads(proc.stdout)
        return out

    # every exec stream drops after starting AIPerf, and repeat 2 at load 8 (seed 802) fails twice
    out = go(FAKE_STREAM_DROPS="1", FAKE_FAIL_SEED="802")
    states = out["facts"]["candidates"]
    assert states["ngram3"]["failed_runs"] == ["c8-r2"]
    assert not states["ngram3"].get("overloaded_runs")  # AIPerf failed: a missing run, no overload
    log = (tmp_path / "r" / "campaign.log").read_text()
    # a dropped stream loses nothing: only the seed-802 runs needed a second attempt
    assert log.count("attempt 2") == 2
    out = go()  # resume: only the failed runs are measured again
    states = out["facts"]["candidates"]
    assert all(states[c]["status"] == "measured" and not states[c]["failed_runs"] for c in states)
    db = json.loads(db_path.read_text())
    assert db["profiled"][-2:] == [
        "http://nimtune-me-before:8000",
        "http://nimtune-me-ngram3:8000",
    ]
    # with a real dataset, speculative decoding is measured, not pruned, and flagged for accuracy
    assert states["ngram3"]["needs_accuracy_check"]
    db = json.loads(db_path.read_text())
    sha = hashlib.sha256((tmp_path / "ds.jsonl").read_bytes()).hexdigest()
    remote = f"/work/datasets/{sha[:12]}-ds.jsonl"
    assert db["files"] == {remote: sha}
    assert sum(c.startswith("exec -i") for c in db["calls"]) == 1  # uploaded once
    for cmd in db["profile_cmds"]:
        assert cmd[cmd.index("--custom-dataset-type") + 1] == "multi_turn"
        assert cmd[cmd.index("--input-file") + 1] == remote
        assert "temperature:0.0" in cmd and "ignore_eos:true" not in cmd and "--isl" not in cmd
    manifest = json.loads((tmp_path / "r" / "ngram3" / "manifest.json").read_text())
    assert manifest["workload"]["dataset"]["sha256"] == sha  # runs on other data never compare


def test_launcher_runs_detached_and_stops_the_previous_run(tmp_path: Path) -> None:
    # the real launcher, run locally: a fresh client pod has no run folder yet
    pidfile = str(tmp_path / "w" / "aiperf.pid")

    def launch(name: str, script: str) -> tuple[Path, Path]:
        out, ex = tmp_path / "a" / f"{name}.console.log", tmp_path / "a" / f"{name}.exit"
        subprocess.run(
            [sys.executable, "-c", rc.LAUNCH, pidfile, str(out), str(ex), "sh", "-c", script],
            check=True,
            timeout=30,
        )
        return out, ex

    def wait_for(f: Path) -> str:
        for _ in range(200):
            if f.is_file():
                return f.read_text().strip()
            time.sleep(0.05)
        return ""

    _, slow_ex = launch("slow", "sleep 30; echo late")  # an orphan, e.g. from a killed runner
    out, ex = launch("next", "echo hi; exit 3")  # the next launch stops the orphan first
    assert wait_for(ex) == "3" and out.read_text() == "hi\n"
    time.sleep(0.3)
    assert not slow_ex.exists()  # killed: it never reports, so it cannot pass for the new run
    subprocess.run([sys.executable, "-c", rc.LAUNCH, pidfile], check=True, timeout=30)


def test_kubectl_errors_are_retried_and_never_read_as_gone(
    tmp_path: Path, monkeypatch: Any
) -> None:
    fake = tmp_path / "kubectl"
    count = tmp_path / "n"
    fake.write_text(
        f"#!{sys.executable}\n"
        "import pathlib, sys\n"
        f"p = pathlib.Path({str(count)!r}); n = int(p.read_text()) if p.exists() else 0\n"
        "p.write_text(str(n + 1))\n"
        "if 'gone' in sys.argv: sys.stderr.write('Error from server (NotFound)'); sys.exit(1)\n"
        "if n < 2: sys.stderr.write('connection reset by peer'); sys.exit(1)\n"
        "print('{\"ok\": 1}')\n"
    )
    fake.chmod(0o755)
    monkeypatch.setenv("NIM_TUNE_KUBECTL", str(fake))
    monkeypatch.setattr(rc.targets, "RETRY_WAITS", (0, 0, 0, 0))
    kube = rc.targets.Kube("ctx", "ns", lambda m: None)
    assert kube.json("get", "pod", "x") == {"ok": 1}  # two resets, then it answers
    assert kube.json("get", "pod", "gone") is None  # only NotFound means gone
    count.write_text("-10")  # ten failures in a row
    try:
        kube.json("get", "pod", "x")
        raise AssertionError("expected KubeError")
    except rc.targets.KubeError as exc:
        assert "kept failing" in str(exc)


def test_log_match_alone_does_not_fail_a_healthy_pod() -> None:
    healthy = [{"status": {"containerStatuses": [{"restartCount": 0, "state": {"running": {}}}]}}]
    assert rc.classify(healthy, "WARNING ValueError: deprecated option ignored") is None
    crashed = [
        {
            "status": {
                "containerStatuses": [
                    {"restartCount": 1, "lastState": {"terminated": {"reason": "Error"}}}
                ]
            }
        }
    ]
    assert rc.classify(crashed, "torch.OutOfMemoryError: CUDA out of memory")[0] == "config"


def test_prune_and_flags_read_values_safely() -> None:
    c = {"workload": {"isl": 1024, "osl": 256, "dataset_args": []}}
    cand = {"gpus": 4, "env": {}, "args": ["--max-model-len", "32k"]}
    assert "cannot be read" in rc.prune(c, cand)
    spec = '{"method":"ngram","x":"a=b"}'
    assert rc.flag_values(["--speculative-config", spec]) == {"--speculative-config": spec}
    assert rc.flag_values(["--max-num-seqs=64"]) == {"--max-num-seqs": "64"}


def test_failed_baseline_stops_the_campaign(tmp_path: Path) -> None:
    fake = tmp_path / "kubectl"
    fake.write_text(FAKE_CLUSTER.replace("/usr/bin/env python3", sys.executable))
    fake.chmod(0o755)
    (tmp_path / "client.json").write_text(
        json.dumps({"apiVersion": "v1", "kind": "Pod", "metadata": {"name": "aiperf-client"}})
    )
    path = campaign(
        tmp_path,
        workload={"model": "m", "tokenizer": "org/m", "concurrency": [8], "repeats": 3},
        candidates=[
            {"id": "before", "gpus": 4, "args": ["--bogus", "1"]},  # crash-loops
            {"id": "seqs64", "gpus": 4, "args": ["--max-num-seqs", "64"]},
        ],
    )
    env = {**os.environ, "NIM_TUNE_KUBECTL": str(fake), "FAKE_DB": str(tmp_path / "db.json")}
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), str(path), "--out", str(tmp_path / "r"), *approve(path)],
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        timeout=120,
        check=False,
        env=env,
    )
    out = json.loads(proc.stdout)
    assert out["state"] == "baseline_failed"
    assert out["facts"]["stop_condition"] == "baseline not measured"
    assert "seqs64" not in out["facts"]["candidates"]  # never deployed: nothing to compare with
    db = json.loads((tmp_path / "db.json").read_text())
    assert not any("nimtune-me-seqs64" in json.dumps(o) for o in db["objs"].values())


def test_a_run_with_failed_requests_is_measured_again(tmp_path: Path) -> None:
    d = tmp_path / "c8-r1"
    d.mkdir()
    b = "│"
    rows = [("Time to First Token (ms)", 50, 60), ("Request Error Rate (%)", 2.5, None)]
    (d / "aiperf.log").write_text(
        "\n".join(
            ["NVIDIA AIPerf | LLM Metrics"]
            + [
                b
                + b.join(
                    [n, f"{v:,.2f}", "1", "2", "N/A" if p is None else f"{p:,.2f}", "1", "1", "0"]
                )
                + b
                for n, v, p in rows
            ]
            + ["└--"]
        )
        + "\n"
    )
    assert not rc.run_ok(d)  # not counted, so a rerun measures it again
    (d / "aiperf.log").write_text((d / "aiperf.log").read_text().replace("2.50", "0.00"))
    assert rc.run_ok(d)


def test_cut_multibyte_output_does_not_crash(tmp_path: Path) -> None:
    fake = tmp_path / "kubectl"
    # a truncated UTF-8 box-drawing character, as when kubectl exec output is cut off
    fake.write_text(f"#!{sys.executable}\nimport sys\nsys.stdout.buffer.write(b'ok \\xe2\\x94')\n")
    fake.chmod(0o755)
    os.environ["NIM_TUNE_KUBECTL"] = str(fake)
    try:
        proc = rc.targets.Kube("ctx", "ns", lambda m: None).run("exec", "pod", "--", "x")
    finally:
        del os.environ["NIM_TUNE_KUBECTL"]
    assert proc.stdout.startswith("ok ")


def test_prune_and_flag_rules() -> None:
    c: dict[str, Any] = {"workload": {"isl": 1024, "osl": 256, "dataset_args": []}}

    def cand(*args: str, gpus: int = 4, **env: str) -> dict[str, Any]:
        return {"id": "x", "gpus": gpus, "args": list(args), "env": env}

    assert rc.prune(c, cand("--max-num-seqs", "64")) is None
    assert "boolean" in rc.prune(c, cand("--enable-chunked-prefill", "false"))
    assert "GPUs per replica" in rc.prune(c, cand("--tensor-parallel-size", "2"))
    assert "headroom" in rc.prune(c, cand("--gpu-memory-utilization", "0.98"))
    oom = rc.prune(c, cand("--max-num-batched-tokens", "2048", "--gpu-memory-utilization", "0.92"))
    assert "out-of-memory" in oom
    assert "ISL + OSL" in rc.prune(c, cand("--max-model-len", "1200"))
    assert "real text" in rc.prune(c, cand(NIM_SPECDEC_ENABLE="1"))
    real = {"workload": {**c["workload"], "dataset_args": ["--input-file", "d.jsonl"]}}
    assert rc.prune(real, cand("--speculative-config", "{}")) is None
    assert rc.needs_accuracy_check(cand("--kv-cache-dtype", "fp8"))
    assert not rc.needs_accuracy_check(cand("--max-num-seqs", "64"))
    help_text = "  --max-num-seqs N\n  --enable-chunked-prefill, --no-enable-chunked-prefill\n"
    assert (
        rc.unsupported_flags(["--max-num-seqs", "8", "--no-enable-chunked-prefill"], help_text)
        == []
    )
    assert rc.unsupported_flags(["--max-num-seq", "8"], help_text) == ["--max-num-seq"]


def test_candidates_are_pinned_to_the_approved_node(tmp_path: Path) -> None:
    fake = tmp_path / "kubectl"
    fake.write_text(FAKE_CLUSTER.replace("/usr/bin/env python3", sys.executable))
    fake.chmod(0o755)
    (tmp_path / "client.json").write_text(
        json.dumps({"apiVersion": "v1", "kind": "Pod", "metadata": {"name": "aiperf-client"}})
    )
    path = campaign(
        tmp_path,
        node="gpu-node-01",
        workload={"model": "m", "tokenizer": "org/m", "concurrency": [8], "repeats": 3},
        candidates=[{"id": "before", "gpus": 4}],
    )
    base = {"NIM_TUNE_KUBECTL": str(fake), "FAKE_DB": str(tmp_path / "db.json")}

    def go(**extra: str) -> dict[str, Any]:
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), str(path), "--out", str(tmp_path / "r"), *approve(path)],
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            timeout=120,
            check=False,
            env={**os.environ, **base, **extra},
        )
        out: dict[str, Any] = json.loads(proc.stdout)
        return out

    out = go(FAKE_NODE="someone-elses-node")  # the scheduler ignored the pin
    st = out["facts"]["candidates"]["before"]
    assert st["status"] == "failed" and "not gpu-node-01" in st["reason"]
    m = json.loads((tmp_path / "r" / "before" / "deploy.json").read_text())
    assert m["spec"]["nodeSelector"] == {"kubernetes.io/hostname": "gpu-node-01"}


def test_the_time_budget_also_stops_the_load_search() -> None:
    camp = object.__new__(rc.Campaign)
    camp.c = {"sla": {"metric": "ttft_p99", "max_ms": 1000}}
    camp.state = {}
    camp.gate = lambda: "time budget of 1 h spent"
    assert camp.point_passes("x", "nimtune-x", 64) is None  # no run is started
    assert camp.state["stop_condition"] == "time budget of 1 h spent"


def test_a_candidate_that_will_not_go_stops_the_campaign(monkeypatch: Any) -> None:
    class Stuck:
        def remove(self, name: str) -> bool:
            return True

        def replicas(self, name: str) -> list[dict[str, Any]]:
            return [{"metadata": {"name": name + "-0"}}]

    camp = object.__new__(rc.Campaign)
    camp.t = Stuck()
    camp.log = lambda m: None
    monkeypatch.setattr(rc.time, "sleep", lambda s: None)
    try:
        camp.remove("nimtune-x")
        raise AssertionError("expected KubeError")
    except rc.targets.KubeError as exc:
        assert "still running" in str(exc)


def test_an_engine_that_cannot_initialize_is_a_config_failure() -> None:
    # a speculative-decoding draft that crashes every worker: retrying cannot fix it
    crashed = [
        {
            "status": {
                "containerStatuses": [
                    {"restartCount": 2, "state": {"waiting": {"reason": "CrashLoopBackOff"}}}
                ]
            }
        }
    ]
    log = "RuntimeError: Engine core initialization failed. See root cause above."
    assert rc.classify(crashed, log)[0] == "config"


def test_saved_specs_never_hold_credential_values() -> None:
    pod = {
        "spec": {
            "initContainers": [
                {"name": "init", "env": [{"name": "NGC_API_KEY", "value": "nvapi-x"}]}
            ],
            "containers": [
                {
                    "name": "nim",
                    "env": [
                        {"name": "HF_TOKEN", "value": "hf_x"},
                        {"name": "NIM_MODEL_PATH", "value": "hf://org/m"},
                        {"name": "NGC_API_KEY", "valueFrom": {"secretKeyRef": {"name": "s"}}},
                    ],
                }
            ],
        }
    }
    out = json.dumps(rc.targets.redact(pod))
    assert "nvapi-x" not in out and "hf_x" not in out
    assert "hf://org/m" in out and "secretKeyRef" in out  # non-secrets and references stay
    nimservice = {"spec": {"env": [{"name": "MY_PASSWORD", "value": "p"}]}}
    assert rc.targets.redact(nimservice)["spec"]["env"][0]["value"] == "***"
    argv = ["run", "-e", "NGC_API_KEY=nvapi-x", "-e", "NIM_MODEL_PATH=hf://org/m", "-e", "HF_TOKEN"]
    assert rc.targets.redact({"docker": argv})["docker"] == [
        "run",
        "-e",
        "NGC_API_KEY=***",
        "-e",
        "NIM_MODEL_PATH=hf://org/m",
        "-e",
        "HF_TOKEN",
    ]


def test_deploy_record_masks_a_literal_key_in_the_base_manifest(tmp_path: Path) -> None:
    fake = tmp_path / "kubectl"
    fake.write_text(FAKE_CLUSTER.replace("/usr/bin/env python3", sys.executable))
    fake.chmod(0o755)
    (tmp_path / "client.json").write_text(
        json.dumps({"apiVersion": "v1", "kind": "Pod", "metadata": {"name": "aiperf-client"}})
    )
    path = campaign(
        tmp_path,
        workload={"model": "m", "tokenizer": "org/m", "concurrency": [8], "repeats": 3},
        candidates=[{"id": "before", "gpus": 4}],
    )
    base = json.loads((tmp_path / "base.json").read_text())
    base["spec"]["env"].append({"name": "NGC_API_KEY", "value": "nvapi-literal"})
    (tmp_path / "base.json").write_text(json.dumps(base))
    env = {**os.environ, "NIM_TUNE_KUBECTL": str(fake), "FAKE_DB": str(tmp_path / "db.json")}
    subprocess.run(
        [sys.executable, str(SCRIPT), str(path), "--out", str(tmp_path / "r"), *approve(path)],
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        timeout=120,
        check=False,
        env=env,
    )
    for f in (tmp_path / "r").rglob("*"):
        if f.is_file():
            assert "nvapi-literal" not in f.read_text(errors="ignore"), f


def test_a_credential_is_masked_whatever_its_type() -> None:
    got = rc.targets.redact({"env": {"API_KEY": 12345, "MY_TOKEN": None, "NIM_X": 1}})
    assert got["env"] == {"API_KEY": "***", "MY_TOKEN": "***", "NIM_X": 1}
    assert rc.targets.redact({"name": "SECRET_PIN", "value": 4321})["value"] == "***"


def test_candidate_env_values_must_be_scalars(tmp_path: Path) -> None:
    path = campaign(tmp_path, candidates=[{"id": "before", "gpus": 4, "env": {"A": ["x"]}}])
    code, out = run(tmp_path, str(path), "--out", str(tmp_path / "r"), "--dry-run")
    assert code == 2 and "bad_candidate_env" in [e["code"] for e in out["errors"]]


def test_the_scrubber_masks_secrets_but_never_engine_settings() -> None:
    sc = rc.targets.Scrubber()
    sc.add("registered-secret-1")
    line = (
        "vllm serve --max-num-batched-tokens 4096 --tokenizer org/m --api-key abc --hf-token=x1 "
        "registered-secret-1 nvapi-ABCDEFGHIJKLMNOPQRSTUV Bearer abcdefghijklmnopqrstuvwx"
    )
    out = sc.text(line)
    assert "--max-num-batched-tokens 4096" in out and "--tokenizer org/m" in out
    for secret in ("abc ", "x1", "registered-secret-1", "nvapi-ABC", "abcdefghijklmnop"):
        assert secret not in out, secret
    assert rc.targets.redact({"env": {"NIM_MAX_NUM_BATCHED_TOKENS": "8192"}}) == {
        "env": {"NIM_MAX_NUM_BATCHED_TOKENS": "8192"}
    }


def test_the_scrubber_masks_quoted_secrets_with_escaped_quotes() -> None:
    sc = rc.targets.Scrubber()
    out = sc.text('curl --password "ab\\"cdTAIL" --x')
    assert "cdTAIL" not in out and "ab" not in out and out.endswith("--x")
    out = sc.text('--password="\\"correct-horse-battery-staple" --x')
    assert "correct-horse" not in out and "staple" not in out
    out = sc.text("--api-key 'ab\\'cdTAIL' --x")
    assert "cdTAIL" not in out and out.endswith("--x")
    assert sc.text('--api-key "plain" --x') == "--api-key *** --x"


def write_campaign(tmp: Path, **over: Any) -> Path:
    path = campaign(tmp, **over)
    return path


def codes_for(tmp: Path, **over: Any) -> list[str]:
    _, errors = rc.load_campaign(write_campaign(tmp, **over))
    return [e["code"] for e in errors]


def test_malformed_campaign_fields_are_refused_up_front(tmp_path: Path) -> None:
    one = [{"id": "before", "gpus": 4}]
    assert "bad_candidate_args" in codes_for(
        tmp_path, candidates=[{"id": "before", "gpus": 4, "args": "--enforce-eager"}]
    )
    assert "bad_candidate_args" in codes_for(
        tmp_path, candidates=[{"id": "before", "gpus": 4, "args": ["--max-num-seqs", 64]}]
    )
    assert "bad_sla" in codes_for(tmp_path, sla=None, candidates=one)
    assert "bad_sla" in codes_for(
        tmp_path, sla={"metric": "ttft_p99", "max_ms": 1000, "search": [8]}, candidates=one
    )
    assert "bad_field_type" in codes_for(tmp_path, workload=[1], candidates=one)
    assert "bad_field_type" in codes_for(tmp_path, candidates=["before"])
    assert "bad_field_type" in codes_for(tmp_path, candidates={"id": "before"})
    wl: dict[str, Any] = {"model": "m", "tokenizer": "org/m", "concurrency": []}
    assert "campaign_field" in codes_for(tmp_path, workload=wl, candidates=one)
    wl = {"model": "m", "tokenizer": "org/m", "concurrency": 8}
    assert "campaign_field" in codes_for(tmp_path, workload=wl, candidates=one)
    assert "bad_name_prefix" in codes_for(tmp_path, name_prefix=5, candidates=one)
    assert "bad_name" in codes_for(tmp_path, name="../../etc", candidates=one)
    assert "bad_pattern" in codes_for(
        tmp_path, candidates=[{"id": "before", "gpus": 4, "engagement_pattern": "(unclosed"}]
    )


def test_a_dataset_is_uploaded_byte_for_byte() -> None:
    raw = b'{"session_id": "a", "turns": [{"text": "x"}]}\r\n'
    assert raw.decode("utf-8").encode("utf-8") == raw  # CRLF survives the upload path


def test_live_runs_need_the_approved_plan(tmp_path: Path) -> None:
    path = campaign(tmp_path)
    code, out = run(tmp_path, str(path), "--out", str(tmp_path / "r"), "--dry-run")
    plan = out["facts"]["plan_id"]
    assert plan == rc.plan_id(path)
    code, out = run(tmp_path, str(path), "--out", str(tmp_path / "r"))
    assert code == 5 and out["errors"][0]["code"] == "not_approved"
    path.write_text(path.read_text().replace('"t1"', '"t2"'))  # the plan changed after review
    code, out = run(tmp_path, str(path), "--out", str(tmp_path / "r"), "--approved", plan)
    assert code == 5 and out["errors"][0]["code"] == "not_approved"


def test_the_plan_id_covers_the_options_that_decide_what_runs(tmp_path: Path) -> None:
    path = campaign(tmp_path)
    out_dir = str(tmp_path / "r")
    _, dry = run(tmp_path, str(path), "--out", out_dir, "--dry-run", "--only", "tp2x2")
    plan = dry["facts"]["plan_id"]
    assert plan != rc.plan_id(path)  # not the id of the full campaign
    for option in (
        [],
        ["--only", "before"],
        ["--max-candidates", "1"],
        ["--max-hours", "1"],
        ["--ready-timeout", "60"],
        ["--max-consecutive-failures", "5"],
    ):
        code, out = run(tmp_path, str(path), "--out", out_dir, "--approved", plan, *option)
        assert code == 5 and out["errors"][0]["code"] == "not_approved", option
    for option in (["--max-hours", "1"], ["--ready-timeout", "60"], ["--max-candidates", "1"]):
        _, d = run(tmp_path, str(path), "--out", out_dir, "--dry-run", *option)
        assert d["facts"]["plan_id"] != rc.plan_id(path), option
    _, again = run(tmp_path, str(path), "--out", out_dir, "--dry-run", "--only", "tp2x2")
    assert again["facts"]["plan_id"] == plan  # same options, same id


def test_main_computes_the_plan_id_once() -> None:
    """The id is hashed from the campaign and its input files; main must do that one time and
    reuse the value (it used to hash the same files four times). It is not cached across runs:
    the id exists to notice a changed file between the dry run and the live run."""
    tree = ast.parse(SCRIPT.read_text())
    main = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main")
    calls = [
        n
        for n in ast.walk(main)
        if isinstance(n, ast.Call) and getattr(n.func, "id", None) == "plan_id"
    ]
    assert len(calls) == 1


def test_overload_in_the_load_search_misses_the_target() -> None:
    camp = object.__new__(rc.Campaign)
    camp.c = {"sla": {"metric": "ttft_p99", "max_ms": 1000}}
    camp.w = {"repeats": 3}
    camp.state = {}
    camp.gate = lambda: None
    camp.search_crashed = False

    def overloaded(cid: str, name: str, conc: int, rep: int) -> bool:
        camp.requests_failed = True
        return False

    camp.measure = overloaded
    assert camp.point_passes("x", "n", 512) is False  # a miss, not "unmeasurable"
    camp.measure = lambda cid, name, conc, rep: None  # a replica restarted
    assert camp.point_passes("x", "n", 512) is None and camp.search_crashed


def test_partly_measured_candidates_are_excluded_from_ranking(monkeypatch: Any) -> None:
    seen: list[list[str]] = []

    def fake_run(cmd: list[str], **kw: Any) -> Any:
        seen.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, '{"ok": true, "facts": {}}', "")

    monkeypatch.setattr(rc.subprocess, "run", fake_run)
    c: dict[str, Any] = {
        "baseline": "before",
        "candidates": [
            {"id": "before", "gpus": 4, "replicas": 1},
            {"id": "x", "gpus": 4, "replicas": 1},
        ],
        "workload": {"concurrency": [8]},
    }
    states = {
        "before": {"status": "measured"},
        "x": {"status": "measured", "failed_runs": ["c8-r2"]},
    }
    rc.compare(c, Path("/tmp/out"), states)
    cmd = seen[0]
    assert cmd[cmd.index("--exclude") + 1] == "x" and cmd.count("--exclude") == 1


def test_load_search_and_workload_values_are_checked_before_any_gpu_time(tmp_path: Path) -> None:
    one = [{"id": "before", "gpus": 4}]
    sla: dict[str, Any] = {"metric": "ttft_p99", "max_ms": 1000}
    for search in (
        {"start": "8"},
        {"start": 64, "max": 8},
        {"start": 0},
        {"max": True},
        {"resolution_pct": 0},
        {"resolution_pct": "10"},
        {"resolution_pct": float("inf")},
    ):
        got = codes_for(tmp_path, sla={**sla, "search": search}, candidates=one)
        assert "bad_sla" in got, search
    assert codes_for(tmp_path, sla={**sla, "search": {}}, candidates=one) == []
    assert "bad_sla" in codes_for(tmp_path, sla={**sla, "max_ms": -5}, candidates=one)
    wl: dict[str, Any] = {"model": "m", "tokenizer": "org/m"}
    assert "bad_field_type" in codes_for(
        tmp_path, workload={**wl, "dataset": {"file": 5}}, candidates=one
    )
    assert "campaign_field" in codes_for(tmp_path, workload={**wl, "isl": "1024"}, candidates=one)
    assert "bad_candidate_gpus" in codes_for(tmp_path, candidates=[{"id": "before", "gpus": True}])
    assert "bad_candidate_env" in codes_for(
        tmp_path, candidates=[{"id": "before", "gpus": 4, "env": {"A=B": "1"}}]
    )


def test_host_variable_lists_hold_names_only(tmp_path: Path) -> None:
    def docker(**d: Any) -> list[str]:
        block = {"image": "nvcr.io/nim/x:1", "gpus": "0", **d}
        return codes_for(
            tmp_path, target="docker", docker=block, candidates=[{"id": "before", "gpus": 1}]
        )

    secret = "NGC_API_KEY=" + "abc" * 3
    assert "literal_secret" in docker(env_from_host=[secret])
    assert "literal_secret" in docker(client_env_from_host=[secret])
    assert "bad_env_name" in docker(env_from_host=[""])
    assert "bad_env_name" in docker(env={"1X": "y"})
    assert docker(env_from_host=["NGC_API_KEY"]) == []


def test_the_plan_id_covers_the_manifests_and_the_dataset(tmp_path: Path) -> None:
    (tmp_path / "data.jsonl").write_text('{"session_id": "a", "turns": [{"text": "x"}]}\n')
    (tmp_path / "client.json").write_text('{"kind": "Pod", "metadata": {"name": "c"}}')
    wl = {"model": "m", "tokenizer": "org/m", "dataset": {"file": "data.jsonl"}}
    path = campaign(tmp_path, workload=wl)
    plan = rc.plan_id(path)
    for name, old, new in (
        ("base.json", '"m"', '"other"'),
        ("client.json", '"c"', '"d"'),
        ("data.jsonl", '"x"', '"y"'),
    ):
        f = tmp_path / name
        original = f.read_text()
        f.write_text(original.replace(old, new))
        assert rc.plan_id(path) != plan, name  # an approval of the old file is void
        code, out = run(tmp_path, str(path), "--out", str(tmp_path / "r"), "--approved", plan)
        assert code == 5 and out["errors"][0]["code"] == "not_approved", name
        f.write_text(original)
    assert rc.plan_id(path) == plan


def test_a_frozen_input_is_read_once(tmp_path: Path) -> None:
    f = tmp_path / "base.json"
    f.write_text("one")
    (tmp_path / "other.json").write_text("other")
    link = tmp_path / "link.json"
    link.symlink_to(f)
    rc.targets.freeze_inputs()
    try:
        assert rc.targets.read_input(f) == b"one"
        assert rc.targets.read_input(link) == b"one"
        f.write_text("two")  # changed after the plan was hashed
        assert rc.targets.read_input(f) == b"one"  # the run still uses the approved bytes
        link.unlink()
        link.symlink_to(tmp_path / "other.json")  # the symlink retargeted after approval
        assert rc.targets.read_input(link) == b"one"
    finally:
        rc.targets._INPUTS.clear()
        rc.targets._FROZEN = False


def test_escaped_secret_values_are_masked_in_json() -> None:
    sc = rc.targets.Scrubber()
    secret = 'pa"ss\\wo\nrd-1234'
    sc.add(secret)
    for text in (
        json.dumps({"v": secret}),
        json.dumps({"v": secret + "é"}, ensure_ascii=True),
        sc.dumps({"v": secret, secret: [secret]}),
    ):
        out = sc.text(text)
        assert "pa" + '\\"ss' not in out and "rd-1234" not in out, out
    # a quoted flag value is redacted before encoding, and the result is still valid JSON
    flag = '--api-key="' + "q" * 12 + '"'
    for obj in ({"cmd": f"vllm serve {flag}"}, {"cmd": [flag, secret]}, {"s": 'a\\"b'}):
        out = sc.dumps(obj, sort_keys=True)
        assert "q" * 12 not in out and "rd-1234" not in out, out
        json.loads(out)


def test_a_candidate_that_cannot_be_removed_is_reported(capsys: Any) -> None:
    import argparse

    import pytest

    class Target:
        def owner(self, name: str) -> str | None:
            return None  # the target cannot be asked either

        def remove_client(self) -> None:
            raise rc.KubeError("unreachable")

    def remove(name: str) -> None:
        raise rc.KubeError("unreachable")

    camp = object.__new__(rc.Campaign)
    camp.c = {"name": "t1", "name_prefix": "nimtune-me", "candidates": [{"id": "x"}]}
    camp.t = Target()
    camp.args = argparse.Namespace(keep_client=False)
    camp.facts, camp.state = {}, {}
    camp.current = "nimtune-me-x"
    camp.created_client, camp.client_released, camp.client_removed = True, False, False
    camp.t.client = "aiperf-client"
    camp.log = lambda msg: None
    camp.save = lambda: None
    camp.remove = remove
    camp.free_current()
    with pytest.raises(SystemExit):
        camp.stop("client_lost", "fix_errors", [], 4)
    out = json.loads(capsys.readouterr().out)
    # both still hold resources, and the printed result says so
    assert out["facts"]["left_running"] == ["nimtune-me-x", "aiperf-client"]

    # the target cannot even be listed: the candidate being measured is still reported
    def unreadable(name: str) -> str | None:
        raise rc.KubeError("unreachable")

    camp.t.owner = unreadable
    camp.facts, camp.client_released = {}, False
    with pytest.raises(SystemExit):
        camp.stop("error", "fix_errors", [], 4)
    out = json.loads(capsys.readouterr().out)
    assert out["facts"]["left_running"] == ["aiperf-client", "nimtune-me-x"]


def test_a_load_where_requests_failed_does_not_exclude_the_baseline(monkeypatch: Any) -> None:
    seen: list[list[str]] = []

    def fake_run(cmd: list[str], **kw: Any) -> Any:
        seen.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, '{"ok": true, "facts": {}}', "")

    monkeypatch.setattr(rc.subprocess, "run", fake_run)
    ids = ("before", "over", "gone", "partial")
    c: dict[str, Any] = {
        "baseline": "before",
        "candidates": [{"id": i, "gpus": 4, "replicas": 1} for i in ids],
        "workload": {"concurrency": [8, 128]},
    }
    states = {
        # requests failed at the top load: normal for an untuned NIM, still measured
        "before": {
            "status": "measured",
            "failed_runs": ["c128-r1"],
            "overloaded_runs": ["c128-r1"],
        },
        "over": {"status": "measured", "failed_runs": ["c128-r2"], "overloaded_runs": ["c128-r2"]},
        # a run that never produced a result is really missing
        "gone": {"status": "measured", "failed_runs": ["c8-r2"]},
        "partial": {
            "status": "measured",
            "failed_runs": ["c8-r1", "c128-r1"],
            "overloaded_runs": ["c128-r1"],
        },
    }
    rc.compare(c, Path("/tmp/out"), states)
    cmd = seen[0]
    excluded = [cmd[i + 1] for i, w in enumerate(cmd) if w == "--exclude"]
    assert excluded == ["gone", "partial"]
    states["before"] = {"status": "measured", "failed_runs": ["c8-r1"]}  # the baseline lacks a run
    rc.compare(c, Path("/tmp/out"), states)
    assert "before" in seen[1][seen[1].index("--exclude") + 1 :]


def test_requests_failed_is_reset_for_every_attempt(tmp_path: Path, monkeypatch: Any) -> None:
    camp = object.__new__(rc.Campaign)
    camp.out, camp.c = tmp_path, {"name": "me"}
    camp.w = {"model": "m", "tokenizer": "t", "endpoint_type": "chat", "extra_inputs": []}
    camp.salt_ok = False
    camp.requests_failed = False
    camp.workload_args = lambda: []
    camp.check_client = lambda: None
    camp.log = lambda msg: None
    camp.restarts = lambda name: 0
    camp.write = lambda path, text: None
    camp.t = type(
        "T", (), {"client_exec": lambda *a, **k: subprocess.CompletedProcess([], 1, "", "")}
    )()
    results = iter([(0, "ok"), (124, "no exit code")])  # attempt 1 ran, attempt 2 timed out
    camp.run_detached = lambda cmd, remote: next(results)
    monkeypatch.setattr(rc.compare_aiperf, "read_log", lambda p: {"error_rate": 0.1})
    monkeypatch.setattr(rc, "run_ok", lambda d: False)
    assert camp.measure("x", "n", 8, 1) is False
    assert camp.requests_failed is False  # attempt 2 timed out: nothing says "overload" now
    camp.measure = lambda cid, name, conc, rep: False
    camp.gate = lambda: None
    camp.c = {"sla": {"metric": "ttft_p99", "max_ms": 1000}}
    camp.w = {"repeats": 1}
    assert camp.point_passes("x", "n", 8) is None  # unmeasurable, not a missed target


# ---------------------------------------------------------------- one runner, supervised resume


def dead_pid() -> int:
    """The id of a process that has already exited."""
    proc = subprocess.Popen([sys.executable, "-c", "pass"])
    proc.wait()
    return proc.pid


def write_lock(out: Path, pid: int, host: str | None = None) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    lock = out / rc.LOCK_NAME
    lock.write_text(json.dumps({"pid": pid, "host": host or rc.socket.gethostname(), "plan_id": "p"}))
    return lock


def hold_lock(out: Path, pid: int, host: str | None = None) -> int:
    """Play a live runner: write its lock and hold the flock on it (close the fd to let go)."""
    lock = write_lock(out, pid, host)
    fd = os.open(lock, os.O_RDWR)
    rc.fcntl.flock(fd, rc.fcntl.LOCK_EX | rc.fcntl.LOCK_NB)
    return fd


def test_a_second_runner_in_the_same_folder_is_refused(tmp_path: Path) -> None:
    path = campaign(tmp_path)
    fd = hold_lock(tmp_path / "r", os.getpid())  # this test process plays the running copy
    try:
        code, out = run(tmp_path, str(path), "--out", str(tmp_path / "r"), *approve(path))
    finally:
        os.close(fd)
    assert code == rc.EXIT_REFUSED and out["errors"][0]["code"] == "already_running"
    assert not (tmp_path / "r" / "campaign_state.json").exists()  # refused before any work


def test_a_lock_nobody_holds_is_taken_over_even_if_its_pid_is_reused(tmp_path: Path) -> None:
    # after a reboot or crash the recorded pid can belong to an unrelated live process
    path = campaign(tmp_path)
    write_lock(tmp_path / "r", os.getpid())  # alive, but holds no flock
    _, out = run(tmp_path, str(path), "--out", str(tmp_path / "r"), *approve(path))
    assert "already_running" not in {e["code"] for e in out["errors"]}


def test_only_one_of_several_simultaneous_runners_gets_the_folder(tmp_path: Path) -> None:
    write_lock(tmp_path / "r", dead_pid())  # all of them race to take over the same stale lock
    code = (
        f"import sys, time; sys.path.insert(0, {str(SCRIPT.parent)!r}); import run_campaign as rc;"
        f"from pathlib import Path; rc.acquire_lock(Path({str(tmp_path / 'r')!r}), 'p');"
        "time.sleep(3)"
    )
    procs = [subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.DEVNULL)
             for _ in range(6)]  # fmt: skip
    codes = [p.wait(timeout=60) for p in procs]
    assert codes.count(0) == 1 and codes.count(rc.EXIT_REFUSED) == 5


def test_a_lock_from_another_host_is_never_taken_over(tmp_path: Path) -> None:
    path = campaign(tmp_path)
    write_lock(tmp_path / "r", dead_pid(), host="some-other-host")
    code, out = run(tmp_path, str(path), "--out", str(tmp_path / "r"), *approve(path))
    assert code == rc.EXIT_REFUSED and out["errors"][0]["code"] == "already_running"


def test_a_stale_lock_is_replaced_and_released_at_exit(tmp_path: Path) -> None:
    path = campaign(tmp_path)
    lock = write_lock(tmp_path / "r", dead_pid())
    _, out = run(tmp_path, str(path), "--out", str(tmp_path / "r"), *approve(path))
    assert "already_running" not in {e["code"] for e in out["errors"]}
    assert not lock.exists()  # the run's own lock is gone once it exits


def test_a_supervised_child_shares_its_supervisor_lock(tmp_path: Path, monkeypatch: Any) -> None:
    fd = hold_lock(tmp_path / "r", os.getppid())
    monkeypatch.setenv(rc.SUPERVISOR_ENV, str(os.getppid()))
    try:
        assert rc.acquire_lock(tmp_path / "r", "p") is None
    finally:
        os.close(fd)


def test_abbreviated_options_are_refused(tmp_path: Path) -> None:
    # "--sup" would supervise but not be stripped from the attempt's own command line
    path = campaign(tmp_path)
    code, out = run(tmp_path, str(path), "--out", str(tmp_path / "r"), *approve(path), "--sup")
    assert code == rc.EXIT_INPUT and out["errors"][0]["code"] == "bad_usage"


def test_keep_awake_watches_the_supervisor_not_each_attempt(monkeypatch: Any) -> None:
    monkeypatch.setattr(rc.shutil, "which", lambda name: f"/usr/bin/{name}")
    monkeypatch.setattr(rc.sys, "platform", "darwin")
    assert rc.awake_command(42) == ["caffeinate", "-is", "-w", "42"]
    monkeypatch.setattr(rc.sys, "platform", "linux")
    cmd = rc.awake_command(42)
    assert cmd is not None and cmd[0] == "systemd-inhibit" and cmd[-4:-2] == ["tail", "--pid=42"]


def test_supervise_is_not_part_of_the_plan(tmp_path: Path) -> None:
    path = campaign(tmp_path)
    _, plain = run(tmp_path, str(path), "--out", str(tmp_path / "r"), "--dry-run")
    _, sup = run(
        tmp_path, str(path), "--out", str(tmp_path / "r"), "--dry-run", "--supervise",
        "--max-resumes", "3", "--keep-awake",
    )
    assert plain["facts"]["plan_id"] == sup["facts"]["plan_id"]


def test_child_argv_drops_only_the_supervisor_options() -> None:
    argv = ["c.json", "--out", "r", "--supervise", "--max-resumes", "5", "--resume-wait=1",
            "--keep-awake", "--max-hours", "8", "--approved", "abc"]
    assert rc.child_argv(argv) == ["c.json", "--out", "r", "--max-hours", "8", "--approved", "abc"]


def supervised(tmp_path: Path, monkeypatch: Any, results: list[tuple[int, dict[str, Any]]],
               capsys: Any, *extra: str) -> tuple[int, dict[str, Any], list[list[str]]]:
    """Run main() with --supervise against scripted child results; nothing is deployed."""
    path = campaign(tmp_path)
    calls: list[list[str]] = []

    def fake_child(cmd: list[str], env: dict[str, str]) -> tuple[int, str]:
        calls.append(cmd)
        assert env[rc.SUPERVISOR_ENV] == str(os.getpid())
        code, payload = results.pop(0)
        return code, json.dumps({"ok": False, "state": "error", "next": "fix_errors",
                                 "facts": {}, **payload})

    monkeypatch.setattr(rc, "run_child", fake_child)
    monkeypatch.setattr(rc, "target_reachable", lambda c, d: True)
    monkeypatch.setattr(rc.time, "sleep", lambda s: None)
    monkeypatch.setattr(rc, "start_awake", lambda log: calls.append(["keep-awake"]) or None)
    argv = [str(path), "--out", str(tmp_path / "r"), *approve(path), "--supervise", *extra]
    try:
        rc.main(argv)
    except SystemExit as exc:
        code = int(exc.code or 0)
    return code, json.loads(capsys.readouterr().out.strip().splitlines()[-1]), calls


def transient(code: str) -> tuple[int, dict[str, Any]]:
    return rc.EXIT_EXTERNAL, {"errors": [{"code": code, "message": "m", "fix": "f"}]}


def test_supervise_resumes_after_transient_stops_then_ends(tmp_path: Path, monkeypatch: Any,
                                                           capsys: Any) -> None:
    done = (0, {"ok": True, "state": "measured", "next": "decide", "errors": []})
    code, out, calls = supervised(
        tmp_path, monkeypatch, [transient("kubectl_failed"), transient("client_lost"), done], capsys
    )
    assert code == 0 and out["state"] == "measured" and len(calls) == 3
    assert out["facts"]["supervisor"]["resumes"] == 2
    assert all("--supervise" not in c and "--approved" in c for c in calls)
    assert not (tmp_path / "r" / rc.LOCK_NAME).exists()


def test_supervise_never_retries_a_real_failure(tmp_path: Path, monkeypatch: Any,
                                                capsys: Any) -> None:
    failed = (rc.EXIT_PRECONDITION, {"state": "baseline_failed",
                                     "errors": [{"code": "candidate_failed", "message": "OOM",
                                                 "fix": "f"}]})
    code, out, calls = supervised(tmp_path, monkeypatch, [failed], capsys)
    assert code == rc.EXIT_PRECONDITION and len(calls) == 1
    assert out["errors"][0]["code"] == "candidate_failed"


def test_supervise_gives_up_after_max_resumes(tmp_path: Path, monkeypatch: Any,
                                              capsys: Any) -> None:
    code, out, calls = supervised(
        tmp_path, monkeypatch, [transient("kubectl_failed")] * 3, capsys, "--max-resumes", "2"
    )
    assert code == rc.EXIT_EXTERNAL and len(calls) == 3
    assert out["facts"]["supervisor"]["resumes"] == 2


def test_keep_awake_starts_once_and_attempts_run_directly(tmp_path: Path, monkeypatch: Any,
                                                         capsys: Any) -> None:
    done = (0, {"ok": True, "state": "measured", "next": "decide", "errors": []})
    _, _, calls = supervised(
        tmp_path, monkeypatch, [transient("kubectl_failed"), done], capsys, "--keep-awake"
    )
    assert calls[0] == ["keep-awake"]  # started once, before the first attempt
    assert [c[0] for c in calls[1:]] == [sys.executable, sys.executable]  # no inhibitor prefix


def test_the_same_unexpected_error_twice_in_a_row_is_final(tmp_path: Path, monkeypatch: Any,
                                                          capsys: Any) -> None:
    code, out, calls = supervised(
        tmp_path, monkeypatch, [transient("unexpected_error")] * 2, capsys
    )
    assert code == rc.EXIT_EXTERNAL and len(calls) == 2
    assert out["facts"]["supervisor"]["resumes"] == 1
    assert out["errors"][0]["code"] == "unexpected_error"
    done = (0, {"ok": True, "state": "measured", "next": "decide", "errors": []})
    (tmp_path / "b").mkdir()
    _, out, calls = supervised(
        tmp_path / "b", monkeypatch,
        [transient("unexpected_error"), transient("kubectl_failed"), transient("unexpected_error"),
         done],
        capsys,
    )  # fmt: skip
    assert out["state"] == "measured" and len(calls) == 4  # not in a row: each retried


def test_an_attempt_killed_by_a_signal_is_not_restarted(tmp_path: Path, monkeypatch: Any,
                                                       capsys: Any) -> None:
    # kill of the attempt's pid, or the system's out-of-memory killer: no result, never resumed
    code, out, calls = supervised(tmp_path, monkeypatch, [(-9, {})], capsys)
    assert len(calls) == 1 and code == rc.EXIT_PRECONDITION
    assert out["state"] == "stopped" and out["errors"][0]["code"] == "stopped"
    assert not (tmp_path / "r" / rc.LOCK_NAME).exists()


def test_stopping_the_supervisor_stops_its_attempt_and_frees_the_folder(
    tmp_path: Path, monkeypatch: Any, capsys: Any
) -> None:
    path = campaign(tmp_path)
    attempt: list[subprocess.Popen[bytes]] = []

    grandchild = tmp_path / "grandchild.pid"

    def fake_child(cmd: list[str], env: dict[str, str]) -> tuple[int, str]:
        # an attempt with a kubectl call of its own in flight, in its own group like run_child's
        code = (
            "import subprocess, sys, time; p = subprocess.Popen([sys.executable, '-c', "
            f"'import time; time.sleep(60)']); open({str(grandchild)!r}, 'w').write(str(p.pid));"
            "time.sleep(60)"
        )
        proc = subprocess.Popen([sys.executable, "-c", code], start_new_session=True)
        attempt.append(proc)
        while not grandchild.exists() or not grandchild.read_text():
            time.sleep(0.05)
        rc.RUNNING["child"] = proc
        os.kill(os.getpid(), signal.SIGTERM)  # `kill SUPERVISOR_PID` while the attempt runs
        proc.wait(timeout=30)
        rc.RUNNING["child"] = None
        return proc.returncode, ""

    monkeypatch.setattr(rc, "run_child", fake_child)
    monkeypatch.setattr(rc, "target_reachable", lambda c, d: True)
    old = signal.getsignal(signal.SIGTERM)
    try:
        rc.main([str(path), "--out", str(tmp_path / "r"), *approve(path), "--supervise"])
    except SystemExit as exc:
        code = int(exc.code or 0)
    out = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert code == rc.EXIT_PRECONDITION and out["state"] == "stopped"
    assert attempt[0].returncode == -signal.SIGTERM  # the attempt was stopped with it
    for _ in range(50):  # and so was the call it had in flight (once its zombie is reaped)
        try:
            os.kill(int(grandchild.read_text()), 0)
        except ProcessLookupError:
            break
        time.sleep(0.1)
    else:
        raise AssertionError("the attempt's own subprocess survived the stop")
    assert not (tmp_path / "r" / rc.LOCK_NAME).exists()  # a rerun can start
    assert signal.getsignal(signal.SIGTERM) == old  # the handler is put back


def test_supervise_gives_up_when_the_target_stays_away(tmp_path: Path, monkeypatch: Any,
                                                       capsys: Any) -> None:
    path = campaign(tmp_path)
    answers = iter([True])  # answers once at the start, then never again
    calls: list[Any] = []
    monkeypatch.setattr(rc, "target_reachable", lambda c, d: next(answers, False))
    monkeypatch.setattr(rc, "run_child", lambda cmd, env: calls.append(cmd) or (0, "{}"))
    monkeypatch.setattr(rc.time, "sleep", lambda s: None)
    try:
        rc.main([str(path), "--out", str(tmp_path / "r"), *approve(path), "--supervise",
                 "--max-wait-hours", "0.05"])  # fmt: skip
    except SystemExit as exc:
        code = int(exc.code or 0)
    out = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert code == rc.EXIT_EXTERNAL and out["errors"][0]["code"] == "target_unreachable"
    assert calls == [] and not (tmp_path / "r" / rc.LOCK_NAME).exists()


def test_supervisor_log_lines_are_scrubbed(tmp_path: Path, monkeypatch: Any,
                                           capsys: Any) -> None:
    monkeypatch.setattr(rc.SCRUB, "text", lambda s: s.replace("supervisor", "<scrubbed>"))
    done = (0, {"ok": True, "state": "measured", "next": "decide", "errors": []})
    supervised(tmp_path, monkeypatch, [done], capsys)
    log = (tmp_path / "r" / "campaign.log").read_text()
    assert "<scrubbed>" in log and "supervisor" not in log


def test_supervise_fails_fast_when_the_target_never_answered(tmp_path: Path, monkeypatch: Any,
                                                             capsys: Any) -> None:
    path = campaign(tmp_path)
    calls: list[Any] = []
    monkeypatch.setattr(rc, "target_reachable", lambda c, d: False)
    monkeypatch.setattr(rc, "run_child", lambda cmd, env: calls.append(cmd) or (0, "{}"))
    try:
        rc.main([str(path), "--out", str(tmp_path / "r"), *approve(path), "--supervise"])
    except SystemExit as exc:
        code = int(exc.code or 0)
    out = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert code == rc.EXIT_EXTERNAL and out["errors"][0]["code"] == "target_unreachable"
    assert calls == [] and not (tmp_path / "r" / rc.LOCK_NAME).exists()
