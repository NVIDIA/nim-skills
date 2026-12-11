# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Tests for selection and approval of packaged deploy runners."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import guard
import nd_common as nd
import pytest
import runners
from _testkit import DOCKER_VALUES, make_run, run_cli, with_docs
from _testkit import runs_home as runs_home

pytestmark = pytest.mark.usefixtures("runs_home")


def test_registry_default_and_loading(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("NIM_DEPLOY_RUNNER", raising=False)
    assert runners.registry() == {"docker": "runners.docker", "nimcli": "runners.nimcli"}
    assert runners.load().__name__ == "runners.docker"
    assert runners.load("docker").required_inputs() == ("image",)


def test_environment_cannot_register_or_replace_runners(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NIM_DEPLOY_RUNNERS_EXTRA", "other=json,docker=json")
    assert runners.load("docker").__name__ == "runners.docker"
    monkeypatch.setenv("NIM_DEPLOY_RUNNER", "other")
    with pytest.raises(ValueError, match="unknown runner 'other'"):
        runners.load()


def test_the_effective_runner_is_saved_with_the_run(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NIM_DEPLOY_RUNNER", "nimcli")
    assert runners.runner_of({"inputs": {}}).__name__ == "runners.nimcli"
    code, payload = run_cli(
        "nimdeploy.py", "new", "--target", "docker", "--model", "acme/tiny", "--set", "port=9000"
    )
    assert code == 0
    run = payload["facts"]["run_id"]
    monkeypatch.setenv("NIM_DEPLOY_RUNNER", "docker")
    state = nd.load_state(run)
    assert state["runner"] == "nimcli"
    assert runners.runner_of(state).__name__ == "runners.nimcli"
    assert nd.approval_bindings(state)["runner"] == "nimcli"
    code, _ = run_cli("nimdeploy.py", "set", run, "runner=docker")
    assert code == 0 and nd.load_state(run)["runner"] == "docker"


def test_the_docker_runner_forms_are_allowed_for_an_approved_docker_run(
    tmp_path: Path
) -> None:
    state = make_run(DOCKER_VALUES, target="docker", state="render", run_id="dock")
    folder = nd.run_dir("dock")
    paths = runners.load("docker").render(nd.run_inputs(state), folder)
    nd.transition(state, "validate", [str(p) for p in paths])
    nd.transition(state, "approve")
    with_docs(state)
    summary = run_cli("nimdeploy.py", "approval-summary", "dock")[1]["facts"]
    run_cli("nimdeploy.py", "approve", "dock", "--token", summary["token"])
    assert nd.load_state("dock")["approvals"][-1]["runner_programs"] == ["docker"]
    now = nd.utc_now()
    assert guard.evaluate(f"bash {folder}/docker-run.sh", tmp_path, now)[0] == "allow"
    assert guard.evaluate("docker rm -f nim-llama", tmp_path, now)[0] == "allow"
    assert guard.evaluate("docker rm -f other", tmp_path, now)[0] == "deny"


def test_a_bad_runner_name_is_refused_at_the_command_line() -> None:
    code, payload = run_cli(
        "nimdeploy.py", "new", "--target", "docker", "--model", "m", "--set", "runner=nope"
    )
    error = payload["errors"][0]
    assert (code, error["code"]) == (2, "bad_runner")
    assert "docker, nimcli" in error["fix"]


@pytest.mark.parametrize("saved_programs", [True, False])
def test_retired_runner_approval_leaves_unrelated_commands_available(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, saved_programs: bool,
) -> None:
    state = make_run(DOCKER_VALUES, target="docker", state="apply")
    folder = nd.run_dir("run1")
    artifact = folder / "legacy-run.sh"
    artifact.write_text("#!/bin/sh\n")
    now = nd.utc_now()
    state["runner"] = "retired"
    state["approvals"] = [{
        **nd.approval_bindings(state),
        "at": now.isoformat(),
        "expires_at": (now + nd.APPROVAL_TTL).isoformat(),
        "artifacts": {str(artifact): nd.sha256_file(artifact)},
    }]
    if saved_programs:
        state["approvals"][-1]["runner_programs"] = ["legacy-cli"]
    else:
        monkeypatch.setenv("NIM_DEPLOY_RETIRED_RUNNER_PROGRAMS", "legacy-cli")
    nd.save_state(state)

    assert guard.evaluate("pwd", tmp_path, now)[0] == "allow"
    for command in (f"bash {artifact}", "docker rm -f nim-llama"):
        decision, rule, reason = guard.evaluate(command, tmp_path, now)
        assert decision == "deny" and rule != "guard-error"
        assert "retired" in reason

    assert guard.evaluate("legacy-cli status", tmp_path, now)[0] == "deny"
    assert guard.evaluate("legacy-cli stop nim-llama", tmp_path, now)[0] == "deny"
    expected_rule = "runner-command" if saved_programs else "retired-runner-program"
    for command in (
        "ionice legacy-cli status",
        "ionice -c 3 legacy-cli status",
        "ionice --class 3 -- /usr/local/bin/legacy-cli status",
    ):
        decision, rule, _ = guard.evaluate(command, tmp_path, now)
        assert (decision, rule) == ("deny", expected_rule)
    assert guard.evaluate("ionice -c 3 pwd", tmp_path, now)[0] == "allow"
    later = now + nd.APPROVAL_TTL + timedelta(seconds=1)
    expected = "allow" if saved_programs else "deny"
    assert guard.evaluate("legacy-cli status", tmp_path, later)[0] == expected

    code, payload = run_cli("nimdeploy.py", "status", "run1")
    assert (code, payload["errors"][0]["code"]) == (nd.EXIT_PRECONDITION, "retired_runner")
    _, held = run_cli("approvals.py")
    assert held["facts"]["approved_runs"] == []


@pytest.mark.parametrize("recheck", ["wait_ready", "verify"])
def test_a_recheck_does_not_restore_old_deployment_approval(tmp_path: Path, recheck: str) -> None:
    state = make_run(DOCKER_VALUES, target="docker", state="done")
    now = nd.utc_now()
    old_approval = {
        **nd.approval_bindings(state),
        "at": (now - timedelta(minutes=1)).isoformat(),
        "expires_at": (now + nd.APPROVAL_TTL).isoformat(),
        "artifacts": {},
    }
    state["record_outcome"] = {"result": "ok"}
    state["approvals"] = [old_approval]
    nd.save_state(state)
    nd.transition(nd.load_state("run1"), recheck)

    command = "docker rm -f nim-llama"
    assert guard.evaluate(command, tmp_path, nd.utc_now())[0] == "deny"
    assert guard.evaluate("pwd", tmp_path, nd.utc_now())[0] == "allow"
    _, held = run_cli("approvals.py")
    assert held["facts"]["approved_runs"] == []
    nd.transition(nd.load_state("run1"), "diagnose")
    nd.transition(nd.load_state("run1"), "rollback")
    state = nd.load_state("run1")
    state["approvals"].append({**old_approval, "at": nd.utc_now().isoformat()})
    nd.save_state(state)
    assert guard.evaluate(command, tmp_path, nd.utc_now())[0] == "allow"
