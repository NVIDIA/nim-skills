# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A finished model-free run after the startup budget of its first start is spent: the recheck that
`status` offers (`verify.py ready`) is not refused as a first start that ran out of time, a limit
that does refuse it keeps the saved readiness result, and the recheck has a budget of its own. A
local fake NIM; no docker, no GPU."""

from __future__ import annotations

import json
import shlex
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from types import ModuleType
from typing import Any

import nd_common as nd
import nd_contract
import nextstep
import nimdeploy
import pytest
import verify
from _testkit import assert_contract, make_run
from _testkit import runs_home as runs_home

pytestmark = pytest.mark.usefixtures("runs_home")

FREE = "nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.7"
VALUES: dict[str, Any] = {
    "image": FREE, "model_path": "hf://o/m", "gpus": "1", "name": "mf", "port": "8000",
    "container_port": "8000", "served_model_name": "o/m", "startup_timeout_min": "30",
}  # fmt: skip
MODELS = {"object": "list", "data": [{"id": "o/m", "object": "model", "max_model_len": 8192}]}
CHAT = {"choices": [{"finish_reason": "length", "message": {"content": "OK"}}]}
UP = {"/v1/health/ready": (200, {}), "/v1/models": (200, MODELS), "/v1/chat/completions": (200, CHAT)}
DOWN = {"/v1/health/ready": (503, {})}
LONG_AGO = 300  # minutes: ten times the 30 minute budget of the first start
NOWHERE = "http://127.0.0.1:9"  # the discard port: nothing answers, so a test that uses it must stop before a probe


@contextmanager
def nim(routes: dict[str, tuple[int, Any]]) -> Iterator[str]:
    """A local fake NIM: each path answers (status, JSON body); the dict may change while it serves."""

    class Handler(BaseHTTPRequestHandler):
        def respond(self) -> None:
            self.rfile.read(int(self.headers.get("Content-Length") or 0))
            status, body = routes.get(self.path, (404, {}))
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = respond

        def log_message(self, *args: Any) -> None:
            return

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()


def call(
    capsys: pytest.CaptureFixture[str], module: ModuleType, *argv: str
) -> tuple[int, dict[str, Any]]:
    code = 0
    try:
        module.main(list(argv))
    except SystemExit as exit_info:
        code = int(exit_info.code or 0)
    payload = json.loads(capsys.readouterr().out)
    assert_contract(payload)
    return code, payload


def agent_runs(command: str) -> list[str]:
    """The arguments of a printed `python3 .../verify.py ARGS` command."""
    words = shlex.split(command)
    assert words[0] == "python3" and words[1].endswith("verify.py"), command
    return words[2:]


def steps(*entries: tuple[str, str, float], age: float = LONG_AGO) -> list[dict[str, str]]:
    """History entries (from, to, minutes after the start); the start was AGE minutes ago."""
    start = nd.utc_now() - timedelta(minutes=age)
    return [{"from": a, "to": b, "at": (start + timedelta(minutes=m)).isoformat()} for a, b, m in entries]


def finished_run(url: str, run_id: str = "run1") -> dict[str, Any]:
    """A model-free run on the docker target, applied LONG_AGO, that passed ready and smoke and was recorded ok."""
    state = make_run({**VALUES, "url": url}, target="docker", state="done", run_id=run_id)
    state["history"] = steps(
        ("approve", "apply", 0), ("apply", "wait_ready", 0.1), ("wait_ready", "verify", 6),
        ("verify", "record", 7), ("record", "done", 7.1),
    )  # fmt: skip
    state["attempts"] = {"apply": 1, "wait_ready": 1, "verify": 1, "record": 1, "done": 1}
    state["record_outcome"], state["record_handoff"] = {"result": "ok", "reason": ""}, True
    state["verify"] = {
        "ready": {"ready": True, "url": url, "models": ["o/m"], "polls": 3},
        "smoke": {"model": "o/m", "url": url, "latency_ms": 12.0},
    }
    nd.save_state(state)
    return nd.load_state(run_id)


def first_start(name: str, run_id: str = "run1") -> dict[str, Any]:
    """A first start in wait_ready or diagnose whose first wait_ready was LONG_AGO."""
    state = make_run({**VALUES, "url": NOWHERE}, target="docker", state=name, run_id=run_id)
    state["history"] = steps(("approve", "apply", 0), ("apply", "wait_ready", 0.1))
    if name == "diagnose":
        state["history"] += steps(("wait_ready", "diagnose", 9))
    state["attempts"] = {"apply": 1, "wait_ready": 1, **({"diagnose": 1} if name == "diagnose" else {})}
    nd.save_state(state)
    return nd.load_state(run_id)


# --- the offered recheck --------------------------------------------------------------------------


def test_the_recheck_that_status_offers_runs_after_the_first_start_budget_is_spent(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with nim(UP) as url:
        state = finished_run(url)
        assert not (nd.run_dir("run1") / nd.ENDPOINT_FILE).exists()
        next_, command = nextstep.next_step(state)
        assert next_ == "wait_ready" and "verify.py ready" in command
        code, payload = call(capsys, verify, *agent_runs(command))  # what the agent runs
        assert code == 0 and payload["next"] == "verify", payload  # not "ask_user": no budget refusal
        saved = nd.load_state("run1")
        assert saved["state"] == "verify" and saved["verify"]["ready"]["ready"] is True
        code, payload = call(capsys, verify, "smoke", "--url", url, "--run", "run1", "--model", "o/m")
        assert code == 0 and payload["next"] == "record", payload
        code, payload = call(capsys, nimdeploy, "record", "run1", "--result", "ok")
    assert code == 0 and payload["facts"]["endpoint_file"], payload  # the handoff is published again
    assert (nd.run_dir("run1") / nd.ENDPOINT_FILE).is_file()
    assert nd.load_state("run1")["state"] == "done"


def test_a_plain_recheck_of_a_finished_run_that_still_has_its_endpoint_file_runs_too(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with nim(UP) as url:
        finished_run(url)
        (nd.run_dir("run1") / nd.ENDPOINT_FILE).write_text("{}")
        code, payload = call(capsys, verify, "ready", "--url", url, "--run", "run1")
    assert code == 0 and payload["state"] == "verify", payload
    assert nd.load_state("run1")["verify"]["ready"]["ready"] is True


@pytest.mark.parametrize("step", ["wait_ready", "verify", "record", "done"])
def test_a_recheck_that_a_limit_refuses_keeps_the_saved_readiness_result(
    capsys: pytest.CaptureFixture[str], step: str
) -> None:
    state = finished_run(NOWHERE)
    state["attempts"][step] = nd.visit_cap(state, step)  # the recheck cannot enter this state again
    nd.save_state(state)
    saved = nd.load_state("run1")["verify"]
    code, payload = call(capsys, verify, "ready", "--url", NOWHERE, "--run", "run1")
    assert code == nd.EXIT_PRECONDITION and payload["errors"][0]["code"] == "too_many_attempts", payload
    assert "polls" not in payload["facts"]  # refused before it probed
    after = nd.load_state("run1")
    assert after["state"] == "done" and after["verify"] == saved  # the passing result was not overwritten


def test_a_run_without_a_successful_record_is_told_it_cannot_be_rechecked(
    capsys: pytest.CaptureFixture[str],
) -> None:
    state = finished_run(NOWHERE)
    state["record_outcome"] = {"result": "fail", "reason": "rolled back"}
    state["record_handoff"] = False
    nd.save_state(state)
    saved = nd.load_state("run1")["verify"]
    code, payload = call(capsys, verify, "ready", "--url", NOWHERE, "--run", "run1")
    assert code == nd.EXIT_PRECONDITION and payload["errors"][0]["code"] == "recheck_unavailable", payload
    assert "budget" not in payload["errors"][0]["message"]
    after = nd.load_state("run1")
    assert after["state"] == "done" and after["verify"] == saved  # refused unseen: nothing was overwritten


# --- the budget of the recheck --------------------------------------------------------------------


def test_a_recheck_that_times_out_can_be_waited_on_again_with_a_budget_of_its_own(
    capsys: pytest.CaptureFixture[str],
) -> None:
    routes = dict(DOWN)
    with nim(routes) as url:
        finished_run(url)
        argv = ("ready", "--url", url, "--run", "run1", "--timeout", "1", "--interval", "0.2")
        code, payload = call(capsys, verify, *argv)
        assert code == 4 and payload["state"] == "diagnose", payload
        facts = payload["facts"]
        assert facts["polls"] >= 1  # it polled: not refused unseen
        assert facts["startup_budget_left_min"] in (29, 30), facts  # its own 30 minutes, not the spent ones
        assert "--timeout 480" in facts["then_command"]
        routes.update(UP)  # the NIM is up now
        code, payload = call(capsys, verify, *agent_runs(facts["then_command"]))
    assert code == 0 and payload["state"] == "verify", payload


def test_an_interrupted_recheck_is_printed_with_a_chunk_of_its_own_budget() -> None:
    finished_run(NOWHERE)
    nd.transition(nd.load_state("run1"), "wait_ready")  # the recheck began; its tool call was killed
    state = nd.load_state("run1")
    assert state["state"] == "wait_ready" and state["history"][-1]["from"] == "done"
    next_, command = nextstep.next_step(state)
    assert next_ == "wait_ready" and "--timeout 480 --interval 5" in command  # not `--timeout 1`
    facts = nextstep.status_facts(state)
    assert facts["startup_budget_left_min"] in (29, 30) and facts["tool_timeout_ms"] == 540_000


def test_the_startup_clock_restarts_when_a_finished_run_is_rechecked() -> None:
    def at(minutes: float) -> datetime:
        return datetime(2026, 12, 7, 9, 0, tzinfo=timezone.utc) + timedelta(minutes=minutes)

    def step(a: str, b: str, minute: float) -> dict[str, str]:
        return {"from": a, "to": b, "at": at(minute).isoformat()}

    state = make_run(VALUES, target="docker", state="done")
    state["history"] = [
        step("approve", "apply", 0), step("apply", "wait_ready", 1), step("wait_ready", "verify", 5),
        step("verify", "record", 6), step("record", "done", 6),
    ]  # fmt: skip
    assert nd_contract.startup_clock(state) == at(1)
    state["history"].append(step("done", "wait_ready", 600))
    assert nd_contract.startup_clock(state) == at(600)  # the recheck has a budget of its own
    assert nd_contract.budget_left_seconds(state, at(605)) == 25 * 60
    state["history"] += [step("wait_ready", "diagnose", 608), step("diagnose", "wait_ready", 609)]
    assert nd_contract.startup_clock(state) == at(600)  # a diagnose round trip does not restart it
    state["history"] += [step("diagnose", "render", 650), step("approve", "apply", 700)]
    assert nd_contract.startup_clock(state) is None  # a new apply waits for its own wait_ready
    state["history"].append(step("apply", "wait_ready", 701))
    assert nd_contract.startup_clock(state) == at(701)


# --- what the exemption does not reach ------------------------------------------------------------


def test_a_recheck_that_outlasted_its_own_budget_is_refused_like_a_first_start(
    capsys: pytest.CaptureFixture[str],
) -> None:
    state = finished_run(NOWHERE)
    state["history"] += steps(("done", "wait_ready", LONG_AGO - 40))  # the recheck began 40 minutes ago
    state["state"] = "wait_ready"
    nd.save_state(state)
    code, payload = call(capsys, verify, "ready", "--url", NOWHERE, "--run", "run1")
    assert code == 4 and payload["next"] == "ask_user", payload
    assert "budget of 30 minutes is spent" in payload["errors"][0]["message"]


@pytest.mark.parametrize("name", ["wait_ready", "diagnose"])
def test_a_first_start_that_outlasted_its_budget_is_still_refused(
    capsys: pytest.CaptureFixture[str], name: str
) -> None:
    first_start(name)
    code, payload = call(capsys, verify, "ready", "--url", NOWHERE, "--run", "run1")
    assert code == 4 and payload["next"] == "ask_user", payload
    assert "budget of 30 minutes is spent" in payload["errors"][0]["message"]
    assert "polls" not in payload["facts"]  # refused before it probed


def test_only_a_run_that_is_not_finished_is_held_to_the_budget() -> None:
    assert verify.budget_exhausted(finished_run(NOWHERE)) is None
    spent = verify.budget_exhausted(first_start("wait_ready", run_id="run2"))
    assert spent and "budget of 30 minutes is spent" in spent
    assert verify.budget_exhausted(None) is None
