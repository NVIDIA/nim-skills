# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The readiness wait of scripts/verify.py: what a container that Docker is restarting means for
the wait, and what one GET /v1/models answer gives. A local endpoint and a fake `docker inspect`:
no network, no docker, no GPU."""

from __future__ import annotations

import json
import os
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import nd_common as nd
import pytest
import verify
from _testkit import DOCKER_VALUES, assert_contract, fake_tool, make_run
from _testkit import runs_home as runs_home

pytestmark = pytest.mark.usefixtures("runs_home")

FREE = "nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.7"
MODEL_FREE: dict[str, Any] = {
    "image": FREE,
    "model_path": "hf://Qwen/Qwen3-0.6B",
    "gpus": "device=0",
    "model_free": "true",
    "name": "vllm-qwen",
    "port": "8000",
}
MODELS = {"object": "list", "data": [{"id": "org/a", "object": "model", "max_model_len": 8192}]}


@contextmanager
def endpoint(routes: dict[str, list[tuple[int, Any]]]) -> Iterator[tuple[str, dict[str, int]]]:
    """A local server: each path answers (status, JSON body) in order, then repeats the last one.
    Yields the base URL and the number of requests each path has had so far."""
    hits: dict[str, int] = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            answers = routes.get(self.path)
            if answers is None:
                status, body = 404, {}
            else:
                index = hits.get(self.path, 0)
                hits[self.path] = index + 1
                status, body = answers[min(index, len(answers) - 1)]
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args: Any) -> None:
            return

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}", hits
    finally:
        server.shutdown()
        server.server_close()


def run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, dict[str, Any]]:
    code = 0
    try:
        verify.main(list(argv))
    except SystemExit as exit_info:
        code = int(exit_info.code or 0)
    payload = json.loads(capsys.readouterr().out)
    assert_contract(payload)
    return code, payload


def fake_inspect(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *answers: str, cycle: bool = False
) -> Path:
    """A docker whose `inspect` prints `STATUS EXIT_CODE RESTART_COUNT`: the next answer on each
    call, then the last one for ever (or, with `cycle`, the first one again). Returns the file
    that counts the calls."""
    counter = tmp_path / "inspect-calls"
    last = len(answers) - 1
    cases = "".join(f'  {index}) echo "{answer}";;\n' for index, answer in enumerate(answers))
    pick = f"$((n % {len(answers)}))" if cycle else f"$((n > {last} ? {last} : n))"
    body = (
        '[ "$1" = "inspect" ] || exit 1\n'
        f'n=$(cat "{counter}" 2>/dev/null || echo 0)\n'
        f'echo $((n + 1)) > "{counter}"\n'
        f'case "{pick}" in\n{cases}esac'
    )
    fake_tool(tmp_path / "inspect-bin", "docker", body)
    monkeypatch.setenv("PATH", f"{tmp_path / 'inspect-bin'}{os.pathsep}{os.environ['PATH']}")
    return counter


@pytest.fixture
def fake_clock(monkeypatch: pytest.MonkeyPatch) -> None:
    """The clock of verify.py only: a sleep moves it on and costs no time, so a wait of minutes
    is exact (13 polls of a 60 s wait every 5 s) and instant."""
    now = [0.0]

    def sleep(seconds: float) -> None:
        now[0] += seconds

    clock = SimpleNamespace(monotonic=lambda: now[0], sleep=sleep, perf_counter=time.perf_counter)
    monkeypatch.setattr(verify, "time", clock)


def free_run(**change: Any) -> dict[str, Any]:
    """A model-free Docker run that has just entered wait_ready (a 60 minute startup budget)."""
    state = make_run({**MODEL_FREE, **change}, target="docker", state="wait_ready")
    started = nd.utc_now().isoformat()
    state["history"] = [{"to": "apply", "at": started}, {"to": "wait_ready", "at": started}]
    nd.save_state(state)
    return state


# --- a container that Docker is restarting is not over ----------------------------------------


def test_a_container_docker_restarts_is_waited_for_and_a_recovery_is_ready(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """on-failure:3: one failed attempt, Docker starts another, and that one comes up. A failure
    that recovers (a network blip while the weights download) must not end the wait."""
    free_run()
    fake_inspect(tmp_path, monkeypatch, "restarting 1 1", "running 0 1")
    routes = {"/v1/health/ready": [(503, {}), (503, {}), (200, {})], "/v1/models": [(200, MODELS)]}
    with endpoint(routes) as (url, _):
        args = ("ready", "--url", url, "--run", "run1", "--interval", "0.01", "--timeout", "30")
        code, payload = run(capsys, *args)
    assert code == 0 and payload["state"] == "verify", payload
    assert payload["facts"]["ready"] is True and payload["facts"]["polls"] == 3
    assert "container" not in payload["facts"]


def test_a_container_that_used_up_its_retries_ends_the_wait_once_it_has_exited(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """on-failure:3: every attempt fails. The wait goes on while Docker restarts the container,
    including the last retry (restarting, 3 restarts), and ends when it is `exited`."""
    free_run()
    calls = fake_inspect(
        tmp_path, monkeypatch, "restarting 1 1", "restarting 1 2", "restarting 1 3", "exited 1 3"
    )
    with endpoint({"/v1/health/ready": [(503, {})]}) as (url, _):
        args = ("ready", "--url", url, "--run", "run1", "--interval", "0.01", "--timeout", "30")
        code, payload = run(capsys, *args)
    assert code == 4 and payload["state"] == "diagnose", payload
    assert payload["facts"]["container"] == {"status": "exited", "exit_code": 1, "restarts": 3}
    assert int(calls.read_text()) == 4  # it looked at the container until it had exited
    error = payload["errors"][0]
    assert error["code"] == "not_ready"
    assert "exited with code 1 after 3 restarts" in error["message"]
    assert "will not start by itself" in error["message"]
    assert "triage --docker vllm-qwen" in error["fix"]


@pytest.mark.usefixtures("fake_clock")
@pytest.mark.parametrize("budgeted", [True, False], ids=["startup-budget", "no-budget"])
def test_a_crash_loop_that_never_exits_is_bounded_and_ends_at_the_triage(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    budgeted: bool,
) -> None:
    """unless-stopped (or always): Docker restarts the container for ever, so it is never `exited`.
    The wait is bounded by `--timeout` and, for a run with a startup budget, by the budget; each
    stop names the triage that reads the log."""
    if budgeted:
        free_run(restart="unless-stopped")
        name = "vllm-qwen"
    else:
        catalog = {**DOCKER_VALUES, "restart": "unless-stopped"}
        make_run(catalog, target="docker", state="wait_ready")
        name = DOCKER_VALUES["name"]
    loop = ("running 0 4", "restarting 1 5", "running 0 5", "restarting 1 6")
    calls = fake_inspect(tmp_path, monkeypatch, *loop, cycle=True)
    with endpoint({"/v1/health/ready": [(503, {})]}) as (url, _):
        args = ("ready", "--url", url, "--run", "run1", "--interval", "5", "--timeout", "60")
        code, payload = run(capsys, *args)
    assert code == 4 and payload["state"] == "diagnose", payload
    facts, error = payload["facts"], payload["errors"][0]
    assert error["code"] == "not_ready" and "not ready after 60s" in error["message"]
    assert "container" not in facts and facts["polls"] == 13  # every 5 s, and then it stopped
    assert int(calls.read_text()) == 1 + 13  # the container was looked at before and at each poll
    assert "verify.py triage" in error["fix"]
    assert f"verify.py triage --docker {name} --run run1" in facts["next_command"]
    if not budgeted:
        assert "startup_budget_left_min" not in facts and "then_command" not in facts
        return
    assert facts["startup_budget_left_min"] > 0 and "verify.py ready" in facts["then_command"]
    # a later chunk, after the budget has run out: no container check, no poll, the user is asked
    state = nd.load_state("run1")
    old = (nd.utc_now() - timedelta(minutes=61)).isoformat()
    state["history"] = [{"to": "apply", "at": old}, {"to": "wait_ready", "at": old}]
    nd.save_state(state)
    before = int(calls.read_text())
    code, payload = run(capsys, "ready", "--url", "http://127.0.0.1:9", "--run", "run1")
    assert code == 4 and payload["next"] == "ask_user", payload
    error = payload["errors"][0]
    assert "budget of 60 minutes is spent" in error["message"]
    assert "verify.py triage" in error["fix"]
    assert int(calls.read_text()) == before


# --- one /v1/models answer gives the ids and the context length --------------------------------


def ready_models(
    capsys: pytest.CaptureFixture[str], *answers: tuple[int, Any]
) -> tuple[int, dict[str, Any], dict[str, int]]:
    routes = {"/v1/health/ready": [(200, {})], "/v1/models": list(answers)}
    with endpoint(routes) as (url, hits):
        code, payload = run(capsys, "ready", "--url", url, "--interval", "0.01", "--timeout", "0.3")
    return code, payload, dict(hits)


@pytest.mark.parametrize(
    "later",
    [
        {"data": [{"id": "org/b", "max_model_len": 4096}]},  # the endpoint now serves another model
        {"data": {"unexpected": True}},
        {"data": None},
        {"data": []},
        "text",
    ],
    ids=["other-model", "data-is-an-object", "data-is-null", "no-models", "not-an-object"],
)
def test_ready_reads_the_ids_and_the_context_length_from_one_answer(
    capsys: pytest.CaptureFixture[str], later: Any
) -> None:
    first = {"data": [{"id": "org/a", "max_model_len": 8192}]}
    code, payload, hits = ready_models(capsys, (200, first), (200, later))
    assert code == 0 and payload["facts"]["models"] == ["org/a"], payload
    assert payload["facts"]["max_model_len"] == 8192  # model a, never the length of another answer
    assert hits["/v1/models"] == 1  # one request: a second one could answer differently


def test_the_context_length_belongs_to_the_first_model_that_is_listed(
    capsys: pytest.CaptureFixture[str],
) -> None:
    models = {
        "data": [
            {"max_model_len": 1000},  # no id: not a served model, its length is not reported
            {"id": "org/a", "max_model_len": 2000},
            {"id": "org/b", "max_model_len": 4000},
        ]
    }
    code, payload, _ = ready_models(capsys, (200, models))
    assert code == 0 and payload["facts"]["models"] == ["org/a", "org/b"], payload
    assert payload["facts"]["max_model_len"] == 2000


@pytest.mark.parametrize(
    "value",
    [True, False, 0, -5, 67_108_865, 10**30, 8192.5, "8192", None, [8192], {"n": 8192}],
    ids=repr,
)
def test_ready_leaves_out_a_context_length_that_is_not_valid(
    capsys: pytest.CaptureFixture[str], value: Any
) -> None:
    models = {"data": [{"id": "org/a", "max_model_len": value}]}
    code, payload, _ = ready_models(capsys, (200, models))
    assert code == 0 and payload["facts"]["models"] == ["org/a"], payload
    assert "max_model_len" not in payload["facts"]


@pytest.mark.parametrize("value", [1, 67_108_864])
def test_ready_keeps_the_ends_of_the_valid_context_range(
    capsys: pytest.CaptureFixture[str], value: int
) -> None:
    models = {"data": [{"id": "org/a", "max_model_len": value}]}
    code, payload, _ = ready_models(capsys, (200, models))
    assert code == 0 and payload["facts"]["max_model_len"] == value


@pytest.mark.parametrize(
    "answer",
    [
        {"data": None},
        {"data": 5},
        {"data": "text"},
        {"data": {"unexpected": True}},
        {"data": [None, 3, "text", [], {"id": ""}, {"name": "org/a"}]},
        {"object": "list"},
        [],
        "text",
        7,
        None,
    ],
    ids=repr,
)
def test_an_odd_models_answer_is_not_ready_and_never_a_crash(
    capsys: pytest.CaptureFixture[str], answer: Any
) -> None:
    code, payload, _ = ready_models(capsys, (200, answer))
    assert code == 4 and payload["facts"]["ready"] is False, payload
    assert payload["errors"][0]["code"] == "not_ready"
    assert "/v1/models" in payload["facts"]["last"] and "models" not in payload["facts"]


def test_smoke_with_an_odd_models_answer_asks_instead_of_crashing(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with endpoint({"/v1/models": [(200, {"data": 5})]}) as (url, _):
        code, payload = run(capsys, "smoke", "--url", url)
    assert code == 3 and payload["errors"][0]["code"] == "model_ambiguous", payload
