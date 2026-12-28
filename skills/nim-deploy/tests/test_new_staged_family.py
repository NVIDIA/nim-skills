# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""`nimdeploy.py new`: the model-free check and the refusal of Helm and the Operator for a non-LLM
NIM both judge the full state of the run.

`new --from` stores the select values, the tune values and then the user's `--set` values, and only
then judges them. The model-free check (`check_model_inputs`) needs the user's `confirm_remote_code`
for a tuned `--trust-remote-code`; `refuse_unsupported_family` needs the user's own `family`. Each
judgement runs once, on everything that is stored, and the model-input refusal comes first."""

from __future__ import annotations

import copy
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import nd_common as nd
import nimdeploy
import pytest
from _testkit import TESTS, assert_contract
from _testkit import runs_home as runs_home
from test_new_staged_inputs import (
    CODE_ARGS,
    FREE,
    PINNED,
    UNPINNED,
    YES,
    build_lets_pass,
    froms,
    select_file,
    tune_file,
)

pytestmark = pytest.mark.usefixtures("runs_home")

EMBEDDING = ["--set", "family=embedding"]
K8S_REFUSAL = {"helm": "helm_chart_not_supported", "nim-operator": "family_target_unsupported"}


def new_on(
    capsys: pytest.CaptureFixture[str], target: str, *argv: str
) -> tuple[int, dict[str, Any]]:
    code = 0
    try:
        nimdeploy.main(["new", "--target", target, *argv])
    except SystemExit as exit_info:
        code = int(exit_info.code or 0)
    payload = json.loads(capsys.readouterr().out)
    assert_contract(payload)
    return code, payload


def refusal(payload: dict[str, Any]) -> str | None:
    return str(payload["errors"][0]["code"]) if payload["errors"] else None


def saved_runs() -> list[Path]:
    return sorted((nd.runs_root() / "runs").glob("*/state.json"))


def spy_on_the_judgements(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, dict[str, Any]]]:
    """Record (name, inputs of the run at that moment) each time `new` judges the run, then judge."""
    calls: list[tuple[str, dict[str, Any]]] = []

    def spy(name: str, real: Callable[[dict[str, Any]], None]) -> Callable[[dict[str, Any]], None]:
        def wrapper(state: dict[str, Any]) -> None:
            calls.append((name, copy.deepcopy(nd.run_inputs(state))))
            real(state)

        return wrapper

    monkeypatch.setattr(
        nimdeploy, "check_model_inputs", spy("check_model_inputs", nimdeploy.check_model_inputs)
    )
    monkeypatch.setattr(
        nimdeploy,
        "refuse_unsupported_family",
        spy("refuse_unsupported_family", nimdeploy.refuse_unsupported_family),
    )
    return calls


# --- the user's values, stored after the files, reach both judgements -----------------------


@pytest.mark.parametrize("target", ["docker", "helm", "nim-operator"])
def test_the_users_yes_lets_a_tuned_remote_code_argument_through_on_every_target(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, target: str
) -> None:
    code, payload = new_on(capsys, target, *froms(select_file(tmp_path), tune_file(tmp_path)), *YES)
    assert code == 0, payload["errors"]
    assert payload["ok"] is True and len(saved_runs()) == 1


@pytest.mark.parametrize(
    ("target", "refused"),
    [("docker", None), ("helm", "helm_chart_not_supported"), ("nim-operator", "family_target_unsupported")],
)
def test_the_users_family_is_judged_with_the_files_and_the_yes_stored_before_it(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, target: str, refused: str | None
) -> None:
    """The yes passes the model-free check; the family the user names last is the one judged:
    Helm and the Operator refuse an embedding NIM, Docker (the verified path) takes it."""
    files = froms(select_file(tmp_path), tune_file(tmp_path))
    code, payload = new_on(capsys, target, *files, *YES, *EMBEDDING)
    assert (code, refusal(payload)) == ((0, None) if refused is None else (2, refused))
    if refused is None:
        inputs = nd.load_state(payload["facts"]["run_id"])["inputs"]
        assert inputs["family"] == {"value": "embedding", "source": "user"}
        assert inputs["confirm_remote_code"] == {"value": "yes", "source": "user"}
        assert inputs["extra_args"] == {"value": CODE_ARGS, "source": "tune"}
    else:
        assert "Docker" in payload["errors"][0]["fix"]
        assert saved_runs() == []  # refused before a run exists


@pytest.mark.parametrize("target", ["helm", "nim-operator"])
def test_a_select_file_family_is_refused_and_the_users_own_family_overrides_it(
    capsys: pytest.CaptureFixture[str], target: str
) -> None:
    embedding = str(TESTS / "fixtures" / "select-embedding-native.json")
    confirm = ["--set", "confirm_handoff=yes"]
    code, payload = new_on(capsys, target, "--from", embedding, *confirm)
    assert (code, refusal(payload)) == (2, K8S_REFUSAL[target])
    assert saved_runs() == []
    code, payload = new_on(capsys, target, "--from", embedding, *confirm, "--set", "family=llm")
    assert code == 0, payload["errors"]  # the user's family is stored after the select values
    assert nd.load_state(payload["facts"]["run_id"])["inputs"]["family"]["source"] == "user"


# --- each judgement runs once, on the full state ----------------------------------------------


@pytest.mark.parametrize(
    ("target", "refused"),
    [("docker", None), ("helm", "helm_chart_not_supported")],
    ids=["accepted", "refused"],
)
def test_each_judgement_of_new_from_runs_once_on_everything_stored(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch, target: str,
    refused: str | None,
) -> None:  # fmt: skip
    calls = spy_on_the_judgements(monkeypatch)
    files = froms(select_file(tmp_path), tune_file(tmp_path))
    code, payload = new_on(capsys, target, *files, *YES, *EMBEDDING)
    assert (code, refusal(payload)) == ((0, None) if refused is None else (2, refused))
    assert [name for name, _ in calls] == ["check_model_inputs", "refuse_unsupported_family"]
    for _, inputs in calls:  # the select source, the tuned arguments and both of the user's values
        assert inputs["model_path"] == PINNED and inputs["extra_args"] == CODE_ARGS
        assert inputs["confirm_remote_code"] == "yes" and inputs["family"] == "embedding"


def test_the_model_free_check_runs_once_and_not_after_each_stage(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Three stages store values (select, tune, user); `accept_inputs` would check after each one."""
    calls = spy_on_the_judgements(monkeypatch)
    code, payload = new_on(capsys, "docker", *froms(select_file(tmp_path), tune_file(tmp_path)), *YES)
    assert code == 0, payload["errors"]
    assert [name for name, _ in calls].count("check_model_inputs") == 1


# --- the model-input refusal still comes before the refusal of the family ----------------------


@pytest.mark.parametrize("target", ["helm", "nim-operator"])
def test_the_users_values_alone_are_refused_by_the_model_check_first(
    capsys: pytest.CaptureFixture[str], target: str
) -> None:
    source = ["--set", f"image={FREE}", "--set", f"model_path={UNPINNED}"]
    code, payload = new_on(capsys, target, *source, "--set", "extra_args=--trust-remote-code", *EMBEDDING)
    assert (code, refusal(payload)) == (2, "engine_arg_refused")
    assert saved_runs() == []
    code, payload = new_on(capsys, target, *source, *EMBEDDING)  # no code-loading argument left
    assert (code, refusal(payload)) == (2, K8S_REFUSAL[target])


@pytest.mark.parametrize("target", ["helm", "nim-operator"])
def test_a_file_value_the_build_let_pass_is_refused_by_the_model_check_before_the_family(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch, target: str
) -> None:
    """`new` judges the file values itself: with no yes it refuses the tuned argument, and it does so
    before it looks at the family the user named."""
    build_lets_pass(monkeypatch, extra_args=CODE_ARGS)
    calls = spy_on_the_judgements(monkeypatch)
    tune = tune_file(tmp_path, args=["--max-num-seqs", "64"])
    code, payload = new_on(capsys, target, *froms(tune), *EMBEDDING)
    assert (code, refusal(payload)) == (2, "engine_arg_refused")
    assert [name for name, _ in calls] == ["check_model_inputs"]  # the family was never judged
    assert saved_runs() == []
