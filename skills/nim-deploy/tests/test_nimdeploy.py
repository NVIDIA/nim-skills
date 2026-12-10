# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Tests for scripts/nimdeploy.py: the run state machine, approval token and resume point."""

from __future__ import annotations

import json
import os
import shlex
from pathlib import Path
from typing import Any

import nd_common as nd
import nextstep
import nimdeploy
import pytest
from _testkit import (
    DOCKER_VALUES,
    FAKE_HF,
    FAKE_NVAPI,
    K8S_VALUES,
    assert_contract,
    docs_cli,
    make_run,
    run_cli,
    with_docs,
)
from _testkit import runs_home as runs_home

pytestmark = pytest.mark.usefixtures("runs_home")


def call(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, dict[str, Any]]:
    """Run nimdeploy.main in-process; return (exit code, the JSON object it printed)."""
    code = 0
    try:
        nimdeploy.main(list(argv))
    except SystemExit as exit_info:
        code = int(exit_info.code or 0)
    payload = json.loads(capsys.readouterr().out)
    assert_contract(payload)
    return code, payload


def sets(values: dict[str, Any]) -> list[str]:
    return [
        item
        for key, value in values.items()
        if key != "model"
        for item in ("--set", f"{key}={value}")
    ]


def new_operator(capsys: pytest.CaptureFixture[str]) -> str:
    _, payload = call(capsys, "new", "--target", "nim-operator", *sets(K8S_VALUES))
    return str(payload["facts"]["run_id"])


def test_new_with_missing_inputs_waits_in_plan(capsys: pytest.CaptureFixture[str]) -> None:
    code, payload = call(
        capsys, "new", "--target", "docker", "--model", "meta/llama-3.1-8b-instruct"
    )
    assert code == 0
    assert (payload["state"], payload["next"]) == ("plan", "ask_user")
    assert payload["facts"]["missing"] == ["image"]  # name, port, gpus default
    assert "set " in payload["facts"]["next_command"]


def test_new_with_all_inputs_goes_to_render(capsys: pytest.CaptureFixture[str]) -> None:
    run = new_operator(capsys)
    _, payload = call(capsys, "status", run)
    assert payload["state"] == "render"
    assert payload["facts"]["next_command"].endswith(
        f"render_k8s.py --run {run} --kind nim-operator"
    )


def test_set_completes_inputs_and_moves_to_render(capsys: pytest.CaptureFixture[str]) -> None:
    _, payload = call(capsys, "new", "--target", "docker", "--model", "m")
    run = payload["facts"]["run_id"]
    code, payload = call(
        capsys, "set", run, "image=nvcr.io/nim/x:1", "gpus=all", "port=8000", "name=n"
    )
    assert (code, payload["state"]) == (0, "render")


def test_set_refuses_secret_values_with_exit_5(capsys: pytest.CaptureFixture[str]) -> None:
    run = new_operator(capsys)
    code, payload = call(capsys, "set", run, f"ngc_api_key={FAKE_NVAPI}")
    assert code == nd.EXIT_REFUSED
    assert payload["errors"][0]["code"] == "secret_input"
    assert "nvapi" not in json.dumps(nd.load_state(run))


def test_new_refuses_a_secret_in_set(capsys: pytest.CaptureFixture[str]) -> None:
    code, payload = call(
        capsys, "new", "--target", "docker", "--model", "m", "--set", f"hf_token={FAKE_HF}"
    )
    assert (code, payload["errors"][0]["code"]) == (nd.EXIT_REFUSED, "secret_input")
    assert list((nd.runs_root() / "runs").glob("*")) == []


def test_set_rejects_malformed_pairs(capsys: pytest.CaptureFixture[str]) -> None:
    run = new_operator(capsys)
    code, payload = call(capsys, "set", run, "Not-Valid=1")
    assert (code, payload["errors"][0]["code"]) == (nd.EXIT_INPUT, "bad_input")


def test_unknown_run_is_an_input_error(capsys: pytest.CaptureFixture[str]) -> None:
    code, payload = call(capsys, "status", "nope")
    assert (code, payload["errors"][0]["code"]) == (nd.EXIT_INPUT, "run_not_found")


def test_advance_rejects_illegal_edges_and_is_a_noop_for_the_current_state(
    capsys: pytest.CaptureFixture[str],
) -> None:
    run = new_operator(capsys)
    code, payload = call(capsys, "advance", run, "--to", "apply")
    assert (code, payload["errors"][0]["code"]) == (nd.EXIT_INPUT, "illegal_transition")
    code, payload = call(capsys, "advance", run, "--to", "render")
    assert (code, payload["state"]) == (0, "render")


def test_three_visits_then_ask_the_user(capsys: pytest.CaptureFixture[str]) -> None:
    run = new_operator(capsys)
    for _ in range(nd.MAX_VISITS - 1):  # render was visited once by `new`
        call(capsys, "advance", run, "--to", "validate")
        call(capsys, "advance", run, "--to", "render")
    call(capsys, "advance", run, "--to", "validate")
    code, payload = call(capsys, "advance", run, "--to", "render")
    assert (code, payload["errors"][0]["code"]) == (nd.EXIT_PRECONDITION, "too_many_attempts")
    assert payload["next"] == "ask_user"


def render_and_validate(run: str) -> dict[str, Any]:
    """Render and validate a nim-operator run offline; return validate's facts."""
    env = {**os.environ, "NIM_DEPLOY_HOME": str(nd.runs_root())}
    code, _ = run_cli("render_k8s.py", "--run", run, "--kind", "nim-operator", env=env)
    assert code == 0
    docs_cli(run, env)
    code, payload = run_cli("validate.py", "--run", run, "--offline", env=env)
    assert code == 0
    return payload


def test_full_approval_flow(capsys: pytest.CaptureFixture[str]) -> None:
    run = new_operator(capsys)
    summary = render_and_validate(run)["facts"]
    assert summary["token"] and summary["apply_command"].startswith("kubectl apply -f ")
    assert "--context prod-a -n nim-prod" in summary["apply_command"]

    code, payload = call(capsys, "approve", run, "--token", "00000000")
    assert (code, payload["errors"][0]["code"]) == (nd.EXIT_REFUSED, "token_mismatch")
    assert nd.load_state(run)["state"] == "approve"


    code, payload = call(capsys, "approve", run, "--token", summary["token"])
    assert (code, payload["state"], payload["next"]) == (0, "apply", "apply")
    record = nd.load_state(run)["approvals"][-1]
    assert record["context"] == "prod-a" and record["namespace"] == "nim-prod"
    assert list(record["artifacts"]) == [str(nd.run_dir(run) / "nimservice.yaml")]
    assert payload["facts"]["then_command"].endswith(f"advance {run} --to wait_ready")

    code, payload = call(capsys, "set", run, "namespace=other")
    assert (code, payload["errors"][0]["code"]) == (nd.EXIT_REFUSED, "run_approved")


def test_review_unverified_labels_need_an_explicit_recorded_confirmation(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    run = new_operator(capsys)
    token = render_and_validate(run)["facts"]["token"]
    state = nd.load_state(run)
    state["placement_check"] = {"status": "unverified"}
    nd.save_state(state)
    _, summary = call(capsys, "approval-summary", run)
    assert "--confirm-placement" not in summary["facts"]["approve_command"]
    checked = {"status": "unverified", "selector": "pool=a"}
    monkeypatch.setattr(nimdeploy.placement, "check", lambda _state: (checked, []))
    code, payload = call(capsys, "approve", run, "--token", token)
    assert code == nd.EXIT_PRECONDITION
    assert payload["errors"][0]["code"] == "placement_confirmation_required"
    code, payload = call(
        capsys, "approve", run, "--token", token, "--confirm-placement"
    )
    assert (code, payload["state"]) == (0, "apply")
    confirmation = nd.load_state(run)["approvals"][-1]["placement_confirmation"]
    assert confirmation["selector"] == "pool=a" and confirmation["token"] == token


def test_approve_refuses_a_placement_check_weaker_than_the_approved_summary(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    run = new_operator(capsys)
    token = render_and_validate(run)["facts"]["token"]
    state = nd.load_state(run)
    state["placement_check"] = {"status": "verified", "nodes_matched": ["n1"]}
    nd.save_state(state)
    now = {"status": "unverified", "reason": "nodes is forbidden"}
    monkeypatch.setattr(nimdeploy.placement, "check", lambda _state: (now, []))
    code, payload = call(capsys, "approve", run, "--token", token)
    assert (code, payload["errors"][0]["code"]) == (nd.EXIT_PRECONDITION, "placement_weaker")
    assert "advance" in payload["errors"][0]["fix"]
    kept = nd.load_state(run)
    assert kept["state"] == "approve" and kept["placement_check"]["status"] == "verified"
    now = {"status": "verified", "nodes_matched": ["n1"]}
    code, payload = call(capsys, "approve", run, "--token", token)
    assert (code, payload["state"]) == (0, "apply")


@pytest.mark.parametrize(
    ("now", "error"),
    [
        ("unverified", "placement_confirmation_required"),
        ("skipped", "placement_unchecked"),
    ],
)
def test_review_approval_requires_shown_confirmation_or_a_live_check(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    now: str,
    error: str,
) -> None:
    run = new_operator(capsys)
    token = render_and_validate(run)["facts"]["token"]
    state = nd.load_state(run)
    state["placement_check"] = {"status": "skipped"}
    nd.save_state(state)
    monkeypatch.setattr(
        nimdeploy.placement, "check", lambda _state: ({"status": now}, [])
    )
    code, payload = call(capsys, "approve", run, "--token", token)
    assert (code, payload["errors"][0]["code"]) == (nd.EXIT_PRECONDITION, error)
    assert nd.load_state(run)["state"] == "approve"


def test_token_changes_when_the_approved_file_changes(capsys: pytest.CaptureFixture[str]) -> None:
    run = new_operator(capsys)
    token = render_and_validate(run)["facts"]["token"]
    (nd.run_dir(run) / "nimservice.yaml").write_text("edited: true\n")
    code, payload = call(capsys, "approve", run, "--token", token)
    assert (code, payload["errors"][0]["code"]) == (nd.EXIT_REFUSED, "token_mismatch")


def test_approve_outside_the_approve_state_is_a_precondition_error(
    capsys: pytest.CaptureFixture[str],
) -> None:
    run = new_operator(capsys)
    code, payload = call(capsys, "approve", run, "--token", "abcd1234")
    assert (code, payload["errors"][0]["code"]) == (nd.EXIT_PRECONDITION, "wrong_state")


def test_record_finishes_the_run_and_appends_a_history_line(
    capsys: pytest.CaptureFixture[str],
) -> None:
    make_run(K8S_VALUES, state="verify")
    code, payload = call(capsys, "record", "run1", "--result", "ok")
    assert (code, payload["state"]) == (0, "done")
    line = json.loads((nd.runs_root() / "runs.jsonl").read_text())
    assert (line["run_id"], line["result"]) == ("run1", "ok")


def passed_checks(run: str, url: str = "http://localhost:8000") -> None:
    """Store what verify.py ready and smoke record when both pass."""
    state = nd.load_state(run)
    state["verify"] = {
        "ready": {
            "ready": True,
            "url": url,
            "models": ["meta/llama-3.1-8b-instruct"],
            "profile_check": {"status": "confirmed"},
        },
        "smoke": {"model": "meta/llama-3.1-8b-instruct", "url": url, "latency_ms": 12.0},
    }
    nd.save_state(state)


def test_record_ok_writes_the_endpoint_file_for_nim_benchmark(
    capsys: pytest.CaptureFixture[str],
) -> None:
    make_run({**K8S_VALUES, "model_profile": "abc123"}, state="verify")
    passed_checks("run1")
    code, payload = call(capsys, "record", "run1", "--result", "ok")
    assert code == 0
    path = Path(payload["facts"]["endpoint_file"])
    assert path == nd.run_dir("run1") / "endpoint.json"
    assert "nimbench.py check --from" in payload["facts"]["benchmark"]
    data = json.loads(path.read_text())
    assert data["schema"] == nimdeploy.ENDPOINT_SCHEMA and data["result"] == "ok"
    assert (data["endpoint"], data["model"]) == (
        "http://localhost:8000",
        "meta/llama-3.1-8b-instruct",
    )
    assert (data["model_profile"], data["profile_check"]) == ("abc123", "confirmed")
    assert (data["context"], data["namespace"]) == ("prod-a", "nim-prod")
    assert data["port_forward"].startswith("kubectl port-forward svc/llama 8000:")
    assert path.stat().st_mode & 0o777 == 0o600


def test_a_docker_endpoint_file_has_no_kubernetes_fields(
    capsys: pytest.CaptureFixture[str],
) -> None:
    make_run(DOCKER_VALUES, "docker", state="verify")
    passed_checks("run1", "http://127.0.0.1:8000")
    _, payload = call(capsys, "record", "run1", "--result", "ok")
    data = json.loads(Path(payload["facts"]["endpoint_file"]).read_text())
    assert data["endpoint"] == "http://127.0.0.1:8000"
    assert (data["context"], data["namespace"], data["port_forward"]) == (None, None, None)


def test_a_kubernetes_handoff_with_an_ingress_url_has_no_port_forward(
    capsys: pytest.CaptureFixture[str],
) -> None:
    make_run(K8S_VALUES, state="verify")
    url = "https://nim.example.test"
    passed_checks("run1", url)
    code, payload = call(capsys, "record", "run1", "--result", "ok")
    data = json.loads(Path(payload["facts"]["endpoint_file"]).read_text())
    assert code == 0 and data["endpoint"] == url
    assert (data["context"], data["namespace"], data["port_forward"]) == ("prod-a", "nim-prod", None)


@pytest.mark.parametrize(
    "verify",
    [
        {},
        {"ready": {"ready": False, "url": "http://localhost:8000"}},
        {
            "ready": {"ready": True, "url": "http://localhost:8000", "models": ["m"]},
            "smoke": {"model": "m", "latency_ms": 3.0, "status": 500},
        },
        {
            "ready": {"ready": True, "url": "http://localhost:8000", "models": ["m"]},
            "smoke": {"model": "m", "url": "http://localhost:9000", "latency_ms": 3.0},
        },
    ],
)
def test_no_endpoint_file_without_passed_checks(
    capsys: pytest.CaptureFixture[str], verify: dict[str, Any]
) -> None:
    state = make_run(K8S_VALUES, state="verify")
    state["verify"] = verify
    nd.save_state(state)
    code, payload = call(capsys, "record", "run1", "--result", "ok")
    assert code == 0 and payload["facts"]["endpoint_file"] is None
    assert "verify.py" in payload["facts"]["endpoint_file_skipped"]
    assert not (nd.run_dir("run1") / "endpoint.json").exists()


def test_a_failed_run_writes_no_endpoint_file(capsys: pytest.CaptureFixture[str]) -> None:
    make_run(K8S_VALUES, state="verify")
    passed_checks("run1")
    _, payload = call(capsys, "record", "run1", "--result", "fail", "--reason", "x")
    assert "endpoint_file" not in payload["facts"]
    assert not (nd.run_dir("run1") / "endpoint.json").exists()


def test_record_is_illegal_early(capsys: pytest.CaptureFixture[str]) -> None:
    make_run(K8S_VALUES, state="render")
    code, payload = call(capsys, "record", "run1", "--result", "ok")
    assert (code, payload["errors"][0]["code"]) == (nd.EXIT_INPUT, "illegal_transition")


def test_list_shows_runs(capsys: pytest.CaptureFixture[str]) -> None:
    _, empty = call(capsys, "list")
    assert empty["facts"]["runs"] == []
    run = new_operator(capsys)
    _, payload = call(capsys, "list")
    assert payload["facts"]["runs"][0]["run_id"] == run


@pytest.mark.parametrize(
    ("target", "values", "state", "apply_prefix", "rollback_prefix"),
    [
        ("nim-operator", K8S_VALUES, "apply", "kubectl apply -f ", "kubectl delete -f "),
        ("docker", DOCKER_VALUES, "apply", "bash ", "docker rm -f nim-llama"),
    ],
)
def test_apply_and_rollback_commands(
    target: str, values: dict[str, Any], state: str, apply_prefix: str, rollback_prefix: str
) -> None:
    record = make_run(values, target=target, state=state)
    assert nextstep.apply_command(record).startswith(apply_prefix)
    assert nextstep.rollback_command(record).startswith(rollback_prefix)


def test_helm_commands_carry_context_and_namespace() -> None:
    record = make_run(K8S_VALUES, target="helm", state="apply")
    folder = nd.run_dir("run1")
    (folder / "values.yaml").write_text("a: 1\n")
    head = "helm upgrade --install llama nim/nim-llm --kube-context prod-a -n nim-prod -f"
    (folder / "helm-cmd.txt").write_text(f"{head} values.yaml\n")
    assert nextstep.apply_command(record) == f"{head} {folder}/values.yaml"
    assert (
        nextstep.rollback_command(record)
        == "helm uninstall llama -n nim-prod --kube-context prod-a"
    )


def test_status_gives_the_resume_command_for_every_state() -> None:
    expected = {
        "validate": "validate.py --run run1",
        "approve": "approval-summary run1",
        "wait_ready": "verify.py ready --url http://localhost:8000 --run run1",
        "verify": "verify.py smoke --url http://localhost:8000 --model meta/llama-3.1-8b-instruct",
        "record": "record run1 --result ok",
        "diagnose": "verify.py triage --k8s nim-prod/POD --context prod-a --run run1",
    }
    for state, text in expected.items():
        record = with_docs(make_run(K8S_VALUES, state=state))
        assert text in nextstep.next_step(record)[1], state


def test_status_in_wait_ready_gives_a_port_forward_for_kubernetes() -> None:
    record = make_run(K8S_VALUES, state="wait_ready")
    forward = nextstep.status_facts(record)["port_forward"]
    assert forward == "kubectl port-forward svc/llama 8000:8000 --context prod-a -n nim-prod"
    assert "port_forward" not in nextstep.status_facts(
        make_run(DOCKER_VALUES, "docker", "wait_ready")
    )


def test_an_unknown_runner_is_refused(capsys: pytest.CaptureFixture[str]) -> None:
    code, payload = call(
        capsys, "new", "--target", "docker", "--model", "m", "--set", "runner=nope"
    )
    assert (code, payload["errors"][0]["code"]) == (nd.EXIT_INPUT, "bad_runner")
    assert "docker" in payload["errors"][0]["fix"]


def test_the_runner_input_is_frozen_into_the_approval(capsys: pytest.CaptureFixture[str]) -> None:
    code, payload = call(
        capsys, "new", "--target", "docker", "--model", "m", "--set", "runner=docker"
    )
    assert code == 0 and payload["facts"]["inputs"]["runner"] == "docker"
    state = make_run(DOCKER_VALUES, target="docker", state="approve")
    assert nd.approval_bindings(state)["runner"] == "docker"
    assert nd.approval_bindings(make_run(K8S_VALUES))["runner"] is None


def test_cli_contract_and_exit_codes(tmp_path: Path) -> None:
    env = {**os.environ, "NIM_DEPLOY_HOME": str(tmp_path / "home")}
    code, payload = run_cli("nimdeploy.py", "new", "--target", "docker", "--model", "m", env=env)
    assert (code, payload["state"]) == (0, "plan")
    code, payload = run_cli("nimdeploy.py", "status", "nope", env=env)
    assert (code, payload["errors"][0]["code"]) == (2, "run_not_found")
    code, payload = run_cli("nimdeploy.py", "new", "--target", "bogus", "--model", "m", env=env)
    assert (code, payload["errors"][0]["code"]) == (2, "bad_input")


def test_an_unsupported_target_is_an_input_error_that_lists_the_supported_ones(
    tmp_path: Path,
) -> None:
    env = {**os.environ, "NIM_DEPLOY_HOME": str(tmp_path / "home")}
    code, payload = run_cli("nimdeploy.py", "new", "--target", "podman", "--model", "m", env=env)
    assert (code, payload["errors"][0]["code"]) == (2, "bad_input")
    message = payload["errors"][0]["message"]
    assert "invalid choice: 'podman'" in message
    assert all(target in message for target in nd.TARGETS)
    assert not (tmp_path / "home").exists()  # no run was created


def test_a_failed_endpoint_write_leaves_the_run_to_record_again(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    make_run(K8S_VALUES, state="verify")
    passed_checks("run1")

    def full(*_args: Any, **_kwargs: Any) -> None:
        raise OSError("No space left on device")

    write_atomic = nd.write_atomic
    monkeypatch.setattr(nd, "write_atomic", full)
    code, payload = call(capsys, "record", "run1", "--result", "ok")
    failed = (code, payload["errors"][0]["code"])
    assert failed == (nd.EXIT_PRECONDITION, "endpoint_write_failed")
    assert nd.load_state("run1")["state"] == "verify"
    assert not (nd.runs_root() / "runs.jsonl").exists()
    monkeypatch.setattr(nd, "write_atomic", write_atomic)
    code, payload = call(capsys, "record", "run1", "--result", "ok")
    assert code == 0 and Path(payload["facts"]["endpoint_file"]).exists()


def test_record_can_retry_after_the_handoff_lock_cannot_be_opened(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    make_run(K8S_VALUES, state="verify")
    passed_checks("run1")
    folder = nd.run_dir("run1")
    before = nd.load_state("run1")
    original_open = Path.open

    def open_file(path: Path, *args: Any, **kwargs: Any) -> Any:
        if path == folder / ".endpoint.lock":
            raise PermissionError("Cannot open handoff lock")
        return original_open(path, *args, **kwargs)

    args = ("record", "run1", "--result", "ok")
    with monkeypatch.context() as patch:
        patch.setattr(Path, "open", open_file)
        code, payload = call(capsys, *args)
    assert (code, payload["errors"][0]["code"]) == (nd.EXIT_PRECONDITION, "endpoint_write_failed")
    assert nd.load_state("run1") == before
    assert not (folder / nd.PENDING_ENDPOINT_FILE).exists()
    assert not (folder / nd.ENDPOINT_FILE).exists()
    code, payload = call(capsys, *args)
    assert code == 0 and Path(payload["facts"]["endpoint_file"]).is_file()


def test_a_failed_done_transition_does_not_publish_the_endpoint(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    make_run(K8S_VALUES, state="verify")
    passed_checks("run1")
    save_state = nd.nd_state.save_state
    path = nd.run_dir("run1") / "endpoint.json"

    def fail_done(state: dict[str, Any]) -> None:
        if state["state"] == "done":
            assert not path.exists()
            raise OSError("Cannot save completed run")
        save_state(state)

    with monkeypatch.context() as patch:
        patch.setattr(nd.nd_state, "save_state", fail_done)
        code, payload = call(capsys, "record", "run1", "--result", "ok")
    assert (code, payload["state"], payload["errors"][0]["code"]) == (
        nd.EXIT_PRECONDITION, "record", "endpoint_write_failed",
    )
    assert not path.exists()
    assert not path.with_name(nd.PENDING_ENDPOINT_FILE).exists()
    assert nd.load_state("run1")["state"] == "record"
    code, _ = call(capsys, "record", "run1", "--result", "ok")
    assert code == 0 and path.exists()


def test_advancing_to_recheck_invalidates_the_published_handoff(
    capsys: pytest.CaptureFixture[str],
) -> None:
    make_run(K8S_VALUES, state="verify")
    passed_checks("run1")
    code, payload = call(capsys, "record", "run1", "--result", "ok")
    path = Path(payload["facts"]["endpoint_file"])
    assert code == 0 and path.is_file()
    code, _ = call(capsys, "advance", "run1", "--to", "wait_ready")
    assert code == 0 and not path.exists()
    code, _ = call(capsys, "advance", "run1", "--to", "verify")
    assert code == 0
    code, payload = call(capsys, "record", "run1", "--result", "ok")
    assert code == 0 and payload["facts"]["endpoint_file"] is None


def test_advancing_to_apply_clears_verification_from_an_earlier_deployment(
    capsys: pytest.CaptureFixture[str],
) -> None:
    make_run(K8S_VALUES, state="approve")
    passed_checks("run1")
    for step in ("apply", "wait_ready", "verify"):
        code, _ = call(capsys, "advance", "run1", "--to", step)
        assert code == 0
    code, payload = call(capsys, "record", "run1", "--result", "ok")
    assert code == 0 and payload["facts"]["endpoint_file"] is None
    assert not (nd.run_dir("run1") / "endpoint.json").exists()


@pytest.mark.parametrize("fail_at", ["log", "partial_log", "publish"])
def test_record_can_retry_a_handoff_after_saving_done(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, fail_at: str
) -> None:
    make_run(K8S_VALUES, state="verify")
    passed_checks("run1")
    folder = nd.run_dir("run1")
    path, pending = folder / nd.ENDPOINT_FILE, folder / nd.PENDING_ENDPOINT_FILE
    log = nd.runs_root() / "runs.jsonl"
    open_file, replace = os.open, Path.replace

    def fail_log(path: str | Path, *args: Any, **kwargs: Any) -> int:
        if Path(path) == log:
            if fail_at == "partial_log":
                log.write_text('{"run_id":"earlier"}\n{"attempts":')
            raise OSError("Run log is unavailable")
        return open_file(path, *args, **kwargs)

    def fail_publish(source: Path, target: Path) -> Path:
        if source == pending:
            raise OSError("Cannot publish handoff")
        return replace(source, target)

    args = ("record", "run1", "--result", "ok", "--reason", "verified")
    with monkeypatch.context() as patch:
        if fail_at in ("log", "partial_log"):
            patch.setattr(os, "open", fail_log)
        else:
            patch.setattr(Path, "replace", fail_publish)
        code, payload = call(capsys, *args)
    assert (code, payload["errors"][0]["code"]) == (nd.EXIT_PRECONDITION, "endpoint_publish_failed")
    assert nd.load_state("run1")["state"] == "done"
    assert pending.exists() and not path.exists()
    code, status = call(capsys, "status", "run1")
    assert code == 0 and status["next"] == "record"
    assert "record run1 --result ok" in status["facts"]["next_command"]
    code, payload = call(capsys, *args)
    assert code == 0 and Path(payload["facts"]["endpoint_file"]) == path
    assert path.exists() and not pending.exists()
    entries = [json.loads(line) for line in log.read_text().splitlines()]
    if fail_at == "partial_log":
        assert entries.pop(0) == {"run_id": "earlier"}
    entry, = entries
    assert (entry["run_id"], entry["result"], entry["reason"]) == ("run1", "ok", "verified")


def test_diagnose_reloads_a_run_that_finished_recording(
    capsys: pytest.CaptureFixture[str],
) -> None:
    make_run(K8S_VALUES, state="verify")
    passed_checks("run1")
    before_record = nd.load_state("run1")
    code, payload = call(capsys, "record", "run1", "--result", "ok")
    assert code == 0
    path = Path(payload["facts"]["endpoint_file"])
    nd.transition(before_record, "diagnose")
    latest = nd.load_state("run1")
    assert latest["history"][-1]["from"] == "done"
    assert latest["state"] == "diagnose" and not path.exists()


def test_the_benchmark_hint_quotes_a_path_with_spaces(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("NIM_DEPLOY_HOME", str(tmp_path / "my runs"))
    make_run(K8S_VALUES, state="verify")
    passed_checks("run1")
    _, payload = call(capsys, "record", "run1", "--result", "ok")
    words = shlex.split(payload["facts"]["benchmark"].split(": ", 1)[1])
    assert words[-2:] == ["--from", payload["facts"]["endpoint_file"]]


def test_a_failed_record_removes_an_endpoint_file_left_behind(
    capsys: pytest.CaptureFixture[str],
) -> None:
    make_run(K8S_VALUES, state="verify")
    stale = nd.run_dir("run1") / "endpoint.json"
    stale.write_text("{}")  # as an interrupted earlier record --result ok could leave it
    code, _ = call(capsys, "record", "run1", "--result", "fail", "--reason", "smoke failed")
    assert code == 0 and not stale.exists()


def test_a_skipped_handoff_removes_an_endpoint_file_left_behind(
    capsys: pytest.CaptureFixture[str],
) -> None:
    make_run(K8S_VALUES, state="verify")  # no passed checks: the handoff is skipped
    stale = nd.run_dir("run1") / "endpoint.json"
    stale.write_text("{}")
    _, payload = call(capsys, "record", "run1", "--result", "ok")
    assert payload["facts"]["endpoint_file"] is None and not stale.exists()


def test_no_endpoint_file_when_recorded_from_diagnose(capsys: pytest.CaptureFixture[str]) -> None:
    make_run(K8S_VALUES, state="diagnose")
    passed_checks("run1")
    _, payload = call(capsys, "record", "run1", "--result", "ok")
    assert payload["facts"]["endpoint_file"] is None
    assert "diagnose" in payload["facts"]["endpoint_file_skipped"]


def test_no_endpoint_file_when_advanced_to_record_from_diagnose(
    capsys: pytest.CaptureFixture[str],
) -> None:
    make_run(K8S_VALUES, state="verify")
    passed_checks("run1")
    code, _ = call(capsys, "advance", "run1", "--to", "diagnose")
    assert code == 0
    code, _ = call(capsys, "advance", "run1", "--to", "record")
    assert code == 0
    _, payload = call(capsys, "record", "run1", "--result", "ok")
    assert payload["facts"]["endpoint_file"] is None
    assert "diagnose" in payload["facts"]["endpoint_file_skipped"]
    assert not (nd.run_dir("run1") / "endpoint.json").exists()


def test_stopping_a_recorded_run_removes_its_endpoint_file(
    capsys: pytest.CaptureFixture[str],
) -> None:
    make_run(K8S_VALUES, state="verify")
    passed_checks("run1")
    _, payload = call(capsys, "record", "run1", "--result", "ok")
    path = Path(payload["facts"]["endpoint_file"])
    assert path.exists()
    code, _ = call(capsys, "advance", "run1", "--to", "diagnose")
    assert code == 0 and not path.exists()


def test_a_new_approval_clears_checks_of_the_earlier_deployment(
    capsys: pytest.CaptureFixture[str],
) -> None:
    run = new_operator(capsys)
    token = render_and_validate(run)["facts"]["token"]
    passed_checks(run)
    code, _ = call(capsys, "approve", run, "--token", token)
    assert code == 0 and "verify" not in nd.load_state(run)


def test_advance_to_record_cannot_restore_checks_cleared_by_a_recheck(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch,
) -> None:
    make_run(K8S_VALUES, state="verify")
    passed_checks("run1")
    transition = nd.transition

    def advance_with_recheck(state: dict[str, Any], to: str, artifacts: list[str]) -> None:
        latest = nd.load_state("run1")
        assert nd.update_verification(latest, "ready", None, "wait_ready")
        transition(state, to, artifacts)

    with monkeypatch.context() as patch:
        patch.setattr(nd, "transition", advance_with_recheck)
        code, _ = call(capsys, "advance", "run1", "--to", "record")
    assert code == 0 and nd.load_state("run1")["verify"] == {}
    code, payload = call(capsys, "record", "run1", "--result", "ok")
    assert code == 0 and payload["facts"]["endpoint_file"] is None


@pytest.mark.parametrize(
    ("transition_error", "error_code", "exit_code"),
    [
        (PermissionError("run is read-only"), "run_update_failed", nd.EXIT_PRECONDITION),
        (nd.VisitLimitError("visit limit reached"), "too_many_attempts", nd.EXIT_PRECONDITION),
        (
            nd.RecheckUnavailableError("the previous record did not verify the deployment"),
            "recheck_unavailable",
            nd.EXIT_PRECONDITION,
        ),
        (ValueError("illegal transition diagnose -> verify"), "illegal_transition", nd.EXIT_INPUT),
    ],
)
def test_advance_reports_transition_errors(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    transition_error: Exception,
    error_code: str,
    exit_code: int,
) -> None:
    state = make_run(K8S_VALUES, state="wait_ready")

    def fail_transition(*_args: Any) -> None:
        raise transition_error

    monkeypatch.setattr(nd, "transition", fail_transition)
    code, payload = call(capsys, "advance", "run1", "--to", "verify")
    assert (code, payload["errors"][0]["code"]) == (exit_code, error_code)
    assert nd.load_state("run1") == state


def test_interrupt_after_done_commit_keeps_pending_publication(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch,
) -> None:
    make_run(K8S_VALUES, state="verify")
    passed_checks("run1")
    save_state = nd.nd_state.save_state

    def interrupt_after_save(state: dict[str, Any]) -> None:
        save_state(state)
        if state["state"] == "done":
            raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr(nd.nd_state, "save_state", interrupt_after_save)
        with pytest.raises(KeyboardInterrupt):
            call(capsys, "record", "run1", "--result", "ok")
    code, status = call(capsys, "status", "run1")
    assert code == 0 and status["next"] == "record"
    code, payload = call(capsys, "record", "run1", "--result", "ok")
    assert code == 0 and Path(payload["facts"]["endpoint_file"]).is_file()


def test_record_skips_an_endpoint_base_that_benchmark_would_reinterpret(
    capsys: pytest.CaptureFixture[str],
) -> None:
    make_run(K8S_VALUES, state="verify")
    passed_checks("run1")
    state = nd.load_state("run1")
    for check in ("ready", "smoke"):
        state["verify"][check]["url"] = "http://localhost:8000/service/v1"
    nd.save_state(state)
    code, payload = call(capsys, "record", "run1", "--result", "ok")
    assert code == 0 and payload["facts"]["endpoint_file"] is None
    assert "/v1" in payload["facts"]["endpoint_file_skipped"]
    code, status = call(capsys, "status", "run1")
    assert code == 0 and status["next"] == "done"
    assert status["facts"]["endpoint_file_skipped"] == payload["facts"]["endpoint_file_skipped"]


@pytest.mark.parametrize("requested_step", ["rollback", "render"])
def test_stale_diagnosis_cannot_overwrite_a_recovered_run(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, requested_step: str,
) -> None:
    make_run(K8S_VALUES, state="diagnose")
    transition = nd.transition
    endpoint_path = nd.run_dir("run1") / nd.ENDPOINT_FILE

    def advance_after_recovery(state: dict[str, Any], to: str, artifacts: list[str]) -> None:
        latest = nd.load_state("run1")
        for step in ("render", "validate", "approve", "apply", "wait_ready", "verify"):
            transition(latest, step)
        passed_checks("run1")
        code, payload = call(capsys, "record", "run1", "--result", "ok")
        assert code == 0 and Path(payload["facts"]["endpoint_file"]) == endpoint_path
        transition(state, to, artifacts)

    monkeypatch.setattr(nd, "transition", advance_after_recovery)
    code, payload = call(capsys, "advance", "run1", "--to", requested_step)
    assert (code, payload["errors"][0]["code"]) == (nd.EXIT_INPUT, "illegal_transition")
    latest = nd.load_state("run1")
    assert latest["state"] == "done" and latest["record_outcome"]["result"] == "ok"
    assert endpoint_path.is_file()


def test_recovering_from_diagnose_removes_leftover_handoff_files(
    capsys: pytest.CaptureFixture[str],
) -> None:
    make_run(K8S_VALUES, state="diagnose")
    folder = nd.run_dir("run1")
    endpoint = folder / nd.ENDPOINT_FILE
    pending = folder / nd.PENDING_ENDPOINT_FILE
    for path in (endpoint, pending):
        path.write_text("{}")  # older run state may have left a handoff behind

    code, payload = call(capsys, "advance", "run1", "--to", "render")
    assert code == 0 and payload["state"] == "render"
    assert nd.load_state("run1")["state"] == "render"
    assert not endpoint.exists() and not pending.exists()


def test_status_returns_a_published_handoff_after_record_was_interrupted(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch,
) -> None:
    make_run(K8S_VALUES, state="verify")
    passed_checks("run1")
    folder = nd.run_dir("run1")
    endpoint = folder / nd.ENDPOINT_FILE
    pending = folder / nd.PENDING_ENDPOINT_FILE
    replace = Path.replace

    def interrupt_after_publish(path: Path, target: Path) -> Path:
        published = replace(path, target)
        if path == pending:
            raise KeyboardInterrupt
        return published

    with monkeypatch.context() as patch:
        patch.setattr(Path, "replace", interrupt_after_publish)
        with pytest.raises(KeyboardInterrupt):
            call(capsys, "record", "run1", "--result", "ok")
    code, status = call(capsys, "status", "run1")
    assert code == 0 and status["next"] == "done"
    assert status["facts"]["endpoint_file"] == str(endpoint)
    assert endpoint.is_file() and not pending.exists()


def test_delayed_docs_check_cannot_overwrite_a_published_run(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch,
) -> None:
    make_run(K8S_VALUES, state="validate")
    endpoint = nd.run_dir("run1") / nd.ENDPOINT_FILE

    def publish_during_docs_check(*_args: Any) -> bool:
        state = nd.load_state("run1")
        state["state"] = "done"
        state["record_outcome"] = {"result": "ok"}
        nd.save_state(state)
        endpoint.write_text('{"result":"ok"}')
        return False

    monkeypatch.setattr(nd, "looks_secret", publish_during_docs_check)
    code, payload = call(capsys, "docs-check", "run1", "--offline", "--reason", "blocked")
    assert (code, payload["errors"][0]["code"]) == (nd.EXIT_PRECONDITION, "run_changed")
    assert nd.load_state("run1")["state"] == "done" and endpoint.is_file()


@pytest.mark.parametrize("recheck", ["wait_ready", "verify"])
def test_status_offers_a_recheck_after_interrupted_withdrawal(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, recheck: str,
) -> None:
    state = make_run({**K8S_VALUES, "model": "requested/model"}, state="verify")
    if recheck == "verify":
        state["attempts"]["wait_ready"] = nd.MAX_VISITS
        nd.save_state(state)
    url = "http://verified.example:8000"
    passed_checks("run1", url)
    code, recorded = call(capsys, "record", "run1", "--result", "ok")
    path = Path(recorded["facts"]["endpoint_file"])
    assert code == 0 and path.is_file()
    save_state = nd.nd_state.save_state

    def interrupt_after_withdrawal(state: dict[str, Any]) -> None:
        if state["state"] == recheck:
            assert not path.exists()
            raise KeyboardInterrupt
        save_state(state)

    with monkeypatch.context() as patch:
        patch.setattr(nd.nd_state, "save_state", interrupt_after_withdrawal)
        with pytest.raises(KeyboardInterrupt):
            call(capsys, "advance", "run1", "--to", recheck)
    code, status = call(capsys, "status", "run1")
    assert code == 0 and status["state"] == "done"
    check = "smoke" if recheck == "verify" else "ready"
    assert status["next"] == recheck
    assert f"verify.py {check} --url {url}" in status["facts"]["next_command"]
    if check == "smoke":
        assert "--model meta/llama-3.1-8b-instruct" in status["facts"]["next_command"]
        assert status["facts"]["port_forward"] == (
            "kubectl port-forward svc/llama 8000:8000 --context prod-a -n nim-prod"
        )
    assert "endpoint_file" not in status["facts"]


def test_set_cannot_overwrite_a_newer_docs_check(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch,
) -> None:
    make_run(K8S_VALUES, state="validate")
    calculate_defaults = nimdeploy.apply_defaults

    def save_newer_docs(state: dict[str, Any]) -> None:
        latest = nd.load_state(state["run_id"])
        latest["docs_check"] = {"mode": "offline", "reason": "approved"}
        nd.save_state(latest)
        calculate_defaults(state)

    monkeypatch.setattr(nimdeploy, "apply_defaults", save_newer_docs)
    code, payload = call(capsys, "set", "run1", "gpus=2")
    assert (code, payload["errors"][0]["code"]) == (nd.EXIT_PRECONDITION, "run_changed")
    latest = nd.load_state("run1")
    assert latest["docs_check"]["reason"] == "approved"
    assert nd.input_value(latest, "gpus") == K8S_VALUES["gpus"]


def test_set_saves_new_inputs_and_invalidates_the_render_together(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = make_run(K8S_VALUES, state="validate")
    state["artifacts"] = {"values.yaml": "old"}
    nd.save_state(state)
    save_state = nd.save_state
    checkpoints: list[tuple[str, Any, dict[str, Any]]] = []

    def capture(candidate: dict[str, Any]) -> None:
        save_state(candidate)
        checkpoints.append((candidate["state"], nd.input_value(candidate, "gpus"), candidate["artifacts"]))

    monkeypatch.setattr(nd, "save_state", capture)
    monkeypatch.setattr(nd.nd_state, "save_state", capture)
    code, payload = call(capsys, "set", "run1", "gpus=2")
    assert code == 0 and payload["state"] == "render"
    assert checkpoints == [("render", "2", {})]
