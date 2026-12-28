# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A container an interrupted run left behind and a Docker host that does not answer the model
folder probe: the candidate stays retryable and nothing is marked for removal. A fake docker and a
fake `test` stand in for the host; nothing here needs a network, a GPU or a clock."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

TESTS = Path(__file__).resolve().parent
SCRIPTS = TESTS.parent / "scripts"
sys.path.insert(0, str(TESTS))


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


D = _load("docker_campaign_fixture_resume", TESTS / "test_docker_target.py")
targets = D.targets
IMAGE = "nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.7"
PIN = "vllm-tp2-pp1"
NAME = "nimtune-me-before"  # the candidate's container: name_prefix + id, as D.setup names them


# --- the host seen from targets.py ------------------------------------------------------------


def remote_target(**over: Any) -> Any:
    """A DockerTarget for a remote host (`ssh`) whose model folder is /srv/models."""
    docker = {"image": IMAGE, "gpus": "0,1", "ssh": "alice@gpu-host", "model_dir": "/srv/models"}
    c = {"name": "d1", "name_prefix": "p", "docker": {**docker, "env": {}, **over}}
    return targets.DockerTarget(c, Path("."), lambda m: None)


def answering(monkeypatch: pytest.MonkeyPatch, *statuses: int) -> list[str]:
    """The host answers each command in turn with the next of STATUSES (255 is what ssh gives
    when the connection drops, 1 is `test` saying no); the commands asked are returned, and the
    pauses between tries are skipped."""
    asked: list[str] = []
    left = iter(statuses)

    def run(argv: list[str], *rest: Any, **kw: Any) -> subprocess.CompletedProcess[str]:
        asked.append(argv[-1])  # the one quoted line the host runs
        status = next(left)
        said = "ssh: connection reset" if status else ""
        return subprocess.CompletedProcess(argv, status, "", said)

    monkeypatch.setattr(targets, "run_cmd", run)
    monkeypatch.setattr(targets.time, "sleep", lambda s: None)
    return asked


def refuse_docker(t: Any) -> list[list[str]]:
    """Every docker command of T is recorded and answers nothing: a test says what it may ask."""
    calls: list[list[str]] = []

    def docker(*args: str, **k: Any) -> subprocess.CompletedProcess[str]:
        calls.append(list(args))
        return subprocess.CompletedProcess(args, 0, "", "")

    t.docker = docker
    return calls


def survivor(t: Any, cand: dict[str, Any]) -> dict[str, Any]:
    """This campaign's container of an interrupted run, started with the settings of CAND."""
    labels = {targets.LABEL: "d1", "nim-tune/fingerprint": t.describe(cand)["fingerprint"]}
    return {"Id": "beef", "Config": {"Labels": labels}}


CAND = {"id": "a", "gpus": 1, "args": [], "env": {}, "replicas": 1}


def test_a_probe_that_never_answers_raises_and_touches_no_container(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # no failure result to retire: a result would be marked for removal with no identity to bind
    # it to, and the container an earlier run left under the name would be refused as foreign
    t = remote_target()
    box = survivor(t, CAND)
    t.inspect = lambda name: box
    calls = refuse_docker(t)
    asked = answering(monkeypatch, *[255] * len(targets.RETRY_WAITS))
    with pytest.raises(targets.KubeError, match="could not test -d /srv/models"):
        t.deploy(CAND)
    assert asked == ["test -d /srv/models"] * len(targets.RETRY_WAITS)  # asked again, only that
    assert calls == [] and t.deployed == ""  # nothing read, removed or started


def test_a_probe_that_answers_on_a_later_try_goes_on_to_the_deploy(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    t = remote_target()
    t.inspect = lambda name: survivor(t, CAND)
    calls = refuse_docker(t)
    asked = answering(monkeypatch, 255, 124, 0)  # a dropped connection, a timeout, then yes
    assert t.deploy(CAND) is None and t.deployed == "beef"  # the container of the earlier run
    assert asked == ["test -d /srv/models"] * 3
    assert calls == []  # reused as it stands: not removed, not started again


def test_only_a_probe_that_ran_to_its_answer_can_say_the_folder_is_absent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    t = remote_target()
    t.inspect = lambda name: survivor(t, CAND)
    calls = refuse_docker(t)
    asked = answering(monkeypatch, 255, 1)  # no answer, then `test` says the folder is absent
    got = t.deploy(CAND)
    assert got is not None and got[0] == "config" and "is missing" in got[1]
    assert len(asked) == 2 and calls == []  # the first answer ends the tries; no docker command


# --- a whole campaign: an interrupted run, then a resume ---------------------------------------

# the runner starts as a script, but its host pauses are not what these tests are about
BOOT = (
    "import runpy, sys\n"
    "sys.path.insert(0, sys.argv[1])\n"
    "import targets\n"
    "targets.RETRY_WAITS = (0,) * len(targets.RETRY_WAITS)\n"
    "script = sys.argv[2]\n"
    "sys.argv = [script, *sys.argv[3:]]\n"
    "runpy.run_path(script, run_name='__main__')\n"
)

# a `test` ahead of the real one on PATH: the model folder probe (`-d`) fails with status 255, the
# way a dropped ssh session does, for its first N calls (N is the number in the `fail` file, the
# calls so far are counted in `count`); every other call answers like the real `test`
TEST_STUB = """#!{python}
import os, sys
base = {base!r}
fail = int(open(base + ".fail").read())
count = int(open(base + ".count").read()) if os.path.exists(base + ".count") else 0
flag, path = sys.argv[1:3]
if flag == "-d":
    open(base + ".count", "w").write(str(count + 1))
    if count < fail:
        sys.stderr.write("ssh: connection reset\\n")
        sys.exit(255)
holds = {{"-d": os.path.isdir, "-f": os.path.isfile, "-r": lambda p: os.access(p, os.R_OK)}}
sys.exit(0 if holds[flag](path) else 1)
"""


def model_block(tmp: Path) -> dict[str, Any]:
    """A model-free docker block with a local model folder, mounted read-only."""
    model = tmp / "models" / "acme-7b"
    model.mkdir(parents=True)
    (model / "config.json").write_text("{}")
    (model / "model.safetensors").write_bytes(b"\0" * 8)
    (tmp / "cache").mkdir()
    return {
        "image": IMAGE,
        "gpus": "2,3",
        "env": {
            "NIM_MODEL_PATH": str(model),
            "NIM_SERVED_MODEL_NAME": "m",
            "NIM_MODEL_PROFILE": PIN,
        },
        "env_from_host": ["HF_TOKEN"],
        "cache_dir": str(tmp / "cache"),
        "model_dir": str(model.parent),
    }


def interrupted_run(tmp: Path) -> tuple[Path, dict[str, str]]:
    """A campaign whose runner is killed (SIGKILL) at its first smoke request, with the baseline's
    container running: the fake docker kills the process that asked. Returns the campaign file
    and the environment to run it with."""
    path, env = D.setup(tmp, docker=model_block(tmp), candidates=[{"id": "before", "gpus": 2}])
    fake = (tmp / "docker").read_text()
    hook = '        if "chat/completions" in code:\n'
    assert hook in fake
    fake = fake.replace(
        hook,
        '        if "chat/completions" in code and os.environ.get("FAKE_KILL_RUNNER"):\n'
        "            os.kill(os.getppid(), 9)\n" + hook,
    )
    (tmp / "docker").write_text(fake)
    proc = launch(tmp, path, {**env, "FAKE_KILL_RUNNER": "1"}, wrapped=False)
    assert proc.returncode == -9, proc.stderr[-500:]  # killed: no state saved after the deploy
    boxes = json.loads((tmp / "db.json").read_text())["boxes"]
    assert NAME in boxes and boxes[NAME]["State"]["Running"]  # the container outlived the runner
    return path, env


def launch(
    tmp: Path, path: Path, env: dict[str, str], *, wrapped: bool = True
) -> subprocess.CompletedProcess[str]:
    """The approved plan of the campaign, run to its end."""
    args = [str(path), "--out", str(tmp / "r"), "--approved", D.rc.plan_id(path)]
    cmd = [sys.executable, str(D.SCRIPT), *args]
    if wrapped:
        cmd = [sys.executable, "-c", BOOT, str(SCRIPTS), str(D.SCRIPT), *args]
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        timeout=120,
        check=False,
        env=env,
    )


def resume(
    tmp: Path, path: Path, env: dict[str, str], fail_probes: int
) -> tuple[int, dict[str, Any]]:
    """Run the campaign again with the model folder probe failing FAIL_PROBES times first."""
    stub = tmp / "bin" / "test"
    stub.parent.mkdir(exist_ok=True)
    base = tmp / "probe"
    stub.write_text(TEST_STUB.format(python=sys.executable, base=str(base)))
    stub.chmod(0o755)
    Path(f"{base}.fail").write_text(str(fail_probes))
    Path(f"{base}.count").write_text("0")
    path_env = os.pathsep.join((str(stub.parent), env["PATH"]))
    proc = launch(tmp, path, {**env, "PATH": path_env})
    return proc.returncode, json.loads(proc.stdout.strip().splitlines()[-1])


def candidate_state(tmp: Path) -> dict[str, Any]:
    state = json.loads((tmp / "r" / "campaign_state.json").read_text())
    return state["candidates"]["before"]


def test_one_failed_probe_never_strands_the_container_an_interrupted_run_left(
    tmp_path: Path,
) -> None:
    path, env = interrupted_run(tmp_path)
    code, out = resume(tmp_path, path, env, fail_probes=1)
    codes = [e["code"] for e in out["errors"]]
    assert code == 0 and out["state"] == "measured", (code, codes, out["errors"])
    state = candidate_state(tmp_path)
    assert state["status"] == "measured" and not [k for k in state if k.startswith("cleanup")]
    db = json.loads((tmp_path / "db.json").read_text())
    runs = [c for c in db["calls"] if c[0] == "run"]
    assert len(runs) == 2  # the client and the baseline of the first run: reused, not started again
    assert db["boxes"] == {}  # and removed with the client once it was measured


def test_a_host_that_stays_silent_stops_the_run_with_nothing_marked_and_a_rerun_resumes(
    tmp_path: Path,
) -> None:
    path, env = interrupted_run(tmp_path)
    code, out = resume(tmp_path, path, env, fail_probes=99)  # every try of every deploy fails
    assert [e["code"] for e in out["errors"]] == ["docker_failed"], out["errors"]
    assert code == 4 and "could not test -d" in out["errors"][0]["message"]
    state = candidate_state(tmp_path)
    assert state["status"] != "failed"  # no candidate failed: the host was never asked about it
    assert not [k for k in state if k.startswith("cleanup")]  # nothing to remove, nothing foreign
    boxes = json.loads((tmp_path / "db.json").read_text())["boxes"]
    assert NAME in boxes and NAME in out["facts"]["left_running"]  # still there, and said so
    # the host answers again: the same command resumes, with no state edited by hand
    code, out = resume(tmp_path, path, env, fail_probes=0)
    assert code == 0 and out["state"] == "measured", out["errors"]
    state = candidate_state(tmp_path)
    assert state["status"] == "measured" and not [k for k in state if k.startswith("cleanup")]
    assert json.loads((tmp_path / "db.json").read_text())["boxes"] == {}
