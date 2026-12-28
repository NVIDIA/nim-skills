# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The visit limit of `wait_ready` and `diagnose` in a run with a startup budget is counted from the
most recent apply, as the startup clock is: a start that used most of its visits does not take them
from the next approved apply. The render and apply limits stay for the whole run, and a run without
a startup budget keeps three visits for the whole run. Real transitions on a saved run and a local
fake NIM; no docker, no GPU."""

from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from types import ModuleType
from typing import Any

import nd_common as nd
import nd_contract
import nextstep
import nimdeploy
import pytest
import verify
from _testkit import DOCKER_VALUES, assert_contract, make_run
from _testkit import runs_home as runs_home

pytestmark = pytest.mark.usefixtures("runs_home")

FREE = "nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.7"
CATALOG = "nvcr.io/nim/meta/llama-3.1-8b-instruct:1.8"
VALUES: dict[str, Any] = {
    "image": FREE, "model_path": "hf://o/m", "gpus": "1", "name": "mf", "port": "8000",
    "container_port": "8000", "served_model_name": "o/m", "url": "http://127.0.0.1:9",
}  # fmt: skip
LONGEST = "240"  # minutes: 30 chunks of 480 s, so a cap of 35 visits for one start


@contextmanager
def loading_nim() -> Iterator[str]:
    """A local fake NIM that answers 503 on every path: it is loading and never gets ready."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response(503)
            self.send_header("Content-Length", "2")
            self.end_headers()
            self.wfile.write(b"{}")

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


def new_run(values: dict[str, Any] | None = None, **change: Any) -> dict[str, Any]:
    """A run in render, as `nimdeploy.py new` leaves it (render visited once)."""
    state = make_run({**(values or VALUES), **change}, target="docker", state="render")
    state["attempts"] = {"render": 1}
    nd.save_state(state)
    return nd.load_state("run1")


def go(state: dict[str, Any], *path: str) -> None:
    for step in path:
        nd.transition(state, step)


def wait_chunks(state: dict[str, Any], count: int) -> None:
    """COUNT chunks of a long start: each enters wait_ready and ends in diagnose, and the next one
    comes back from diagnose."""
    for _ in range(count):
        if state["state"] != "wait_ready":
            go(state, "wait_ready")
        go(state, "diagnose")


def reapply(state: dict[str, Any]) -> None:
    """The recovery of a failed start: an input is corrected, then render, validate, approve, apply."""
    go(state, "render", "validate", "approve", "apply")


def visits(state: dict[str, Any], *names: str) -> tuple[int, ...]:
    return tuple(state["attempts"].get(name, 0) for name in names)


# --- the cap of one start -------------------------------------------------------------------------


def test_the_second_start_has_the_whole_cap_of_its_own() -> None:
    state = new_run(startup_timeout_min=LONGEST)
    go(state, "validate", "approve", "apply")
    assert (nd.visit_cap(state, "wait_ready"), nd.visit_cap(state, "diagnose")) == (35, 35)
    wait_chunks(state, 30)  # the whole 240 minutes of the first start
    assert visits(state, "wait_ready", "diagnose") == (30, 30)
    reapply(state)  # the input is corrected and the user approves again
    assert nd.visit_cap(state, "wait_ready") == nd.visit_cap(state, "diagnose") == 65
    wait_chunks(state, 30)  # the whole 240 minutes of the second start
    assert visits(state, "wait_ready", "diagnose") == (60, 60)
    wait_chunks(state, 5)  # a start may enter wait_ready 35 times
    with pytest.raises(nd.VisitLimitError, match="'wait_ready' already had 65 visit"):
        go(state, "wait_ready")


def test_the_cap_of_the_first_start_is_unchanged() -> None:
    state = new_run(startup_timeout_min=LONGEST)
    go(state, "validate", "approve", "apply")
    wait_chunks(state, 35)
    with pytest.raises(nd.VisitLimitError, match="'wait_ready' already had 35 visit"):
        go(state, "wait_ready")


def test_a_reapply_with_a_longer_budget_is_not_cut_short_by_the_first_start() -> None:
    """The way out of a spent budget is a corrected `startup_timeout_min` and a new approval."""
    state = new_run(startup_timeout_min="60")
    go(state, "validate", "approve", "apply")
    wait_chunks(state, 8)  # 60 minutes
    go(state, "render")
    state["inputs"]["startup_timeout_min"]["value"] = LONGEST  # what `set` does before the new approval
    nd.save_state(state)
    go(state, "validate", "approve", "apply")
    assert nd.visit_cap(state, "wait_ready") == 35 + 8
    wait_chunks(state, 30)  # the whole 240 minutes: 8 + 30 visits in the run, over the run-wide 35
    assert visits(state, "wait_ready", "diagnose") == (38, 38)


def test_the_third_start_counts_from_its_own_apply() -> None:
    state = new_run(startup_timeout_min=LONGEST)
    go(state, "validate", "approve", "apply")
    wait_chunks(state, 30)
    reapply(state)
    wait_chunks(state, 30)
    reapply(state)
    assert nd.visit_cap(state, "wait_ready") == 35 + 60
    wait_chunks(state, 30)
    assert visits(state, "wait_ready", "diagnose", "apply") == (90, 90, 3)


# --- what stays for the whole run -----------------------------------------------------------------


def test_the_render_and_apply_limits_are_for_the_whole_run() -> None:
    state = new_run(startup_timeout_min=LONGEST)
    go(state, "validate", "approve", "apply")
    for _ in range(2):
        wait_chunks(state, 1)
        reapply(state)
    assert visits(state, "render", "apply") == (3, 3)
    assert [nd.visit_cap(state, name) for name in ("render", "validate", "approve", "apply")] == [3] * 4
    wait_chunks(state, 1)
    with pytest.raises(nd.VisitLimitError, match="'render' already had 3 visit"):
        go(state, "render")  # a fourth apply is out of reach


def test_a_run_without_a_startup_budget_keeps_three_visits_for_the_whole_run() -> None:
    state = new_run(DOCKER_VALUES)
    go(state, "validate", "approve", "apply")
    wait_chunks(state, 1)
    reapply(state)
    assert nd.visit_cap(state, "wait_ready") == nd.visit_cap(state, "diagnose") == nd.MAX_VISITS
    wait_chunks(state, 2)
    assert visits(state, "wait_ready", "diagnose") == (3, 3)
    with pytest.raises(nd.VisitLimitError, match="'wait_ready' already had 3 visit"):
        go(state, "wait_ready")


def test_the_visit_counters_still_count_the_whole_run() -> None:
    state = new_run(startup_timeout_min=LONGEST)
    go(state, "validate", "approve", "apply")
    wait_chunks(state, 4)
    reapply(state)
    wait_chunks(state, 3)
    assert visits(state, "wait_ready", "diagnose", "apply") == (7, 7, 2)
    assert nextstep.status_facts(state)["attempts"]["wait_ready"] == 7


# --- the earlier visits ---------------------------------------------------------------------------


def history(*names: str) -> dict[str, Any]:
    return {"history": [{"from": "x", "to": name, "at": "2026-12-07T09:00:00+00:00"} for name in names]}


def test_earlier_visits_are_those_before_the_most_recent_apply() -> None:
    names = ("wait_ready", "diagnose", "render", "apply")
    assert nd_contract.earlier_visits({}, "wait_ready") == 0
    assert nd_contract.earlier_visits(history("render", "validate"), "render") == 0  # never applied
    first = history("render", "apply", "wait_ready", "diagnose", "wait_ready", "diagnose")
    assert [nd_contract.earlier_visits(first, name) for name in names] == [0, 0, 1, 0]  # the render before it
    second = history(
        "render", "apply", "wait_ready", "diagnose", "wait_ready", "diagnose", "render", "apply", "wait_ready"
    )
    assert [nd_contract.earlier_visits(second, name) for name in names] == [2, 2, 2, 1]


def test_the_cap_function_adds_the_earlier_visits_to_a_budget_run_only() -> None:
    free = {"image": FREE, "model_path": "hf://o/m", "startup_timeout_min": LONGEST}
    assert nd_contract.visit_cap_for(free, "wait_ready", 3) == 35  # the default of earlier is none
    assert nd_contract.visit_cap_for(free, "wait_ready", 3, 30) == 65
    assert nd_contract.visit_cap_for(free, "diagnose", 3, 30) == 65
    assert nd_contract.visit_cap_for(free, "render", 3, 1) == 3
    assert nd_contract.visit_cap_for({"image": CATALOG}, "wait_ready", 3, 5) == 3  # no budget: three, for the run


# --- the commands the run offers ------------------------------------------------------------------


def test_the_ready_command_of_the_second_start_is_not_refused_at_the_cap_of_the_first(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with loading_nim() as url:
        state = new_run(url=url, startup_timeout_min=LONGEST)
        go(state, "validate", "approve", "apply")
        wait_chunks(state, 30)
        reapply(state)
        wait_chunks(state, 5)  # 35 visits in the run, the cap the whole run had
        assert state["state"] == "diagnose" and visits(state, "wait_ready") == (35,)
        assert verify.budget_exhausted(state) is None  # the clock of this start has 240 minutes
        state["verify"] = {"ready": {"ready": False, "polls": 96, "url": url, "last": "/v1/health/ready -> 503"}}
        nd.save_state(state)  # what the last chunk of `verify.py ready` stored
        facts = nextstep.status_facts(state)
        assert facts["startup_budget_left_min"] >= 239 and "verify.py ready" in facts["then_command"]
        argv = ("ready", "--url", url, "--run", "run1", "--timeout", "1", "--interval", "0.2")
        code, payload = call(capsys, verify, *argv)
    assert (code, payload["next"]) == (4, "diagnose"), payload  # it polled: not a question to the user
    assert payload["facts"]["polls"] >= 1 and nd.load_state("run1")["attempts"]["wait_ready"] == 36


def test_status_offers_the_ready_recheck_of_a_run_whose_second_start_came_up() -> None:
    url = "http://127.0.0.1:9"
    state = new_run(url=url, startup_timeout_min=LONGEST)
    go(state, "validate", "approve", "apply")
    wait_chunks(state, 30)
    reapply(state)
    wait_chunks(state, 4)
    go(state, "wait_ready", "verify", "record", "done")  # the 35th visit of wait_ready in the run
    state["record_outcome"], state["record_handoff"] = {"result": "ok", "reason": ""}, True
    state["verify"] = {"ready": {"ready": True, "url": url, "models": ["o/m"]}, "smoke": {"model": "o/m", "url": url}}
    nd.save_state(state)
    assert not (nd.run_dir("run1") / nd.ENDPOINT_FILE).exists()
    next_, command = nextstep.next_step(state)
    assert next_ == "wait_ready" and "verify.py ready" in command  # the file is gone: check again, not only smoke


def test_the_ready_command_is_refused_at_the_cap_of_the_current_start(
    capsys: pytest.CaptureFixture[str],
) -> None:
    state = new_run(startup_timeout_min=LONGEST)
    go(state, "validate", "approve", "apply")
    wait_chunks(state, 30)
    reapply(state)
    wait_chunks(state, 35)
    assert "wait_ready was entered 65 times" in str(verify.budget_exhausted(state))
    code, payload = call(capsys, verify, "ready", "--url", "http://127.0.0.1:9", "--run", "run1")
    assert (code, payload["next"]) == (4, "ask_user") and "polls" not in payload["facts"], payload


def test_advance_to_wait_ready_uses_the_cap_of_the_current_start(
    capsys: pytest.CaptureFixture[str],
) -> None:
    state = new_run(startup_timeout_min=LONGEST)
    go(state, "validate", "approve", "apply")
    wait_chunks(state, 30)
    reapply(state)
    wait_chunks(state, 5)
    code, payload = call(capsys, nimdeploy, "advance", "run1", "--to", "wait_ready")
    assert (code, payload["state"]) == (0, "wait_ready"), payload
    assert nd.load_state("run1")["attempts"]["wait_ready"] == 36
