# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""`nimdeploy.py new --from`: the values of the result files (select, then tune) and the user's
`--set` values are stored one after the other, and the model-free check must judge them together.
A tuned `--trust-remote-code` (or `NIM_TRUST_CUSTOM_CODE=true`) is allowed only with the user's own
`confirm_remote_code=yes` and a source pinned to a commit; the yes is one of the user's values, so
the check must not run before it is stored, and must still refuse when it is not there."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import handoff
import nd_common as nd
import nd_contract
import nimdeploy
import pytest
from _testkit import TESTS, assert_contract
from _testkit import runs_home as runs_home

pytestmark = pytest.mark.usefixtures("runs_home")

FIXTURES = TESTS / "fixtures"
SHA = "0123456789abcdef0123456789abcdef01234567"
PINNED = f"hf://Qwen/Qwen3-0.6B:{SHA}"
UNPINNED = "hf://Qwen/Qwen3-0.6B"
FREE = "nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.7"
CODE_ARGS = ["--trust-remote-code", "--max-num-seqs", "64"]
CODE_ENV = {"NIM_TRUST_CUSTOM_CODE": "true"}
YES = ["--set", "confirm_remote_code=yes"]


def tune_file(
    folder: Path, source: str = PINNED, args: list[str] | None = None, env: dict[str, str] | None = None
) -> str:
    """The tune golden for a model-free NIM with the given source, arguments (default: one that
    loads code) and extra env, written under `folder`."""
    data = json.loads((FIXTURES / "tune-model-free.json").read_text())
    data.update(created_at=nd.utc_now().isoformat(), model=source, args=CODE_ARGS if args is None else args)
    data["env"].update({"NIM_MODEL_PATH": source, **(env or {})})
    path = folder / "tune.json"
    path.write_text(json.dumps(data))
    return str(path)


def select_file(folder: Path, source: str = PINNED) -> str:
    """The select golden of a model-free NIM, for the same source as the tune file."""
    data = json.loads((FIXTURES / "select-model-free-hf.json").read_text())
    data["environment_summary"]["captured_at"] = nd.utc_now().isoformat()
    data["handoff"].update(model=source, model_source=source)
    path = folder / "select.json"
    path.write_text(json.dumps(data))
    return str(path)


def froms(*paths: str) -> list[str]:
    return [item for path in paths for item in ("--from", path)]


def new(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, dict[str, Any]]:
    code = 0
    try:
        nimdeploy.main(["new", "--target", "docker", *argv])
    except SystemExit as exit_info:
        code = int(exit_info.code or 0)
    payload = json.loads(capsys.readouterr().out)
    assert_contract(payload)
    return code, payload


def refusal(payload: dict[str, Any]) -> str:
    return str(payload["errors"][0]["code"])


def saved_runs() -> list[Path]:
    return sorted((nd.runs_root() / "runs").glob("*/state.json"))


# --- the yes of the user lets a tuned code-loading value through ----------------------------


@pytest.mark.parametrize("with_select", [False, True], ids=["tune only", "select and tune"])
def test_a_tuned_remote_code_argument_passes_intake_with_the_users_yes(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, with_select: bool
) -> None:
    files = froms(*([select_file(tmp_path)] if with_select else []), tune_file(tmp_path))
    code, payload = new(capsys, *files, *YES)
    assert code == 0, payload["errors"]
    state = nd.load_state(payload["facts"]["run_id"])
    assert state["inputs"]["confirm_remote_code"] == {"value": "yes", "source": "user"}
    assert state["inputs"]["extra_args"] == {"value": CODE_ARGS, "source": "tune"}
    assert state["inputs"]["model_path"]["value"] == PINNED
    nd_contract.check_inputs(nd.run_inputs(state), "docker")  # the check the renderers run too


def test_a_tuned_code_loading_env_passes_intake_with_the_users_yes(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    tune = tune_file(tmp_path, args=["--max-num-seqs", "64"], env=CODE_ENV)
    code, payload = new(capsys, *froms(tune), *YES)
    assert code == 0, payload["errors"]
    assert nd.load_state(payload["facts"]["run_id"])["inputs"]["env"]["value"] == {
        "NIM_TRUST_CUSTOM_CODE": "true"
    }


# --- every refusal stays when the confirmation is not there ---------------------------------


@pytest.mark.parametrize(
    ("carrier", "code_name"),
    [
        pytest.param({"args": CODE_ARGS}, "engine_arg_refused", id="argument"),
        pytest.param({"args": ["--max-num-seqs", "64"], "env": CODE_ENV}, "env_refused", id="env"),
    ],
)
@pytest.mark.parametrize(
    "answer",
    [[], ["--set", "confirm_remote_code=no"], ["--set", "confirm_remote_code=maybe"]],
    ids=["no answer", "no", "neither"],
)
@pytest.mark.parametrize("with_select", [False, True], ids=["tune only", "select and tune"])
def test_the_refusal_stays_when_the_confirmation_is_missing(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, carrier: dict[str, Any], code_name: str,
    answer: list[str], with_select: bool,
) -> None:  # fmt: skip
    files = froms(*([select_file(tmp_path)] if with_select else []), tune_file(tmp_path, **carrier))
    code, payload = new(capsys, *files, *answer)
    assert (code, refusal(payload)) == (2, code_name)
    assert "confirm_remote_code=yes" in payload["errors"][0]["message"]
    assert saved_runs() == []  # refused before a run exists


@pytest.mark.parametrize("with_select", [False, True], ids=["tune only", "select and tune"])
def test_the_pin_rule_stays_with_the_yes(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, with_select: bool
) -> None:
    files = froms(*([select_file(tmp_path, UNPINNED)] if with_select else []), tune_file(tmp_path, UNPINNED))
    code, payload = new(capsys, *files, *YES)
    assert (code, refusal(payload)) == (2, "engine_arg_refused")
    assert "40-character commit" in payload["errors"][0]["message"]
    assert saved_runs() == []


def test_the_users_unpinned_source_does_not_pass_a_tuned_remote_code_argument(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    code, payload = new(capsys, *froms(tune_file(tmp_path)), *YES, "--set", f"model_path={UNPINNED}")
    assert (code, refusal(payload)) == (2, "engine_arg_refused")
    assert saved_runs() == []


def test_a_confirmation_that_is_neither_yes_nor_no_is_still_named(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """Leaving the model-free check to the end of `new` keeps the other checks of the user's values."""
    clean = tune_file(tmp_path, args=["--max-num-seqs", "64"])
    code, payload = new(capsys, *froms(clean), "--set", "confirm_remote_code=maybe")
    assert (code, refusal(payload)) == (2, "bad_input")
    assert "confirm_remote_code must be yes or no" in payload["errors"][0]["message"]
    assert saved_runs() == []


# --- the intake check itself: handoff.build refuses these first, so it is made to let them pass --


def build_lets_pass(monkeypatch: pytest.MonkeyPatch, **tuned: Any) -> None:
    """Make handoff.build add TUNED (input -> value) after its own checks, so that only the check
    of `new` is left to judge them."""
    real_build = handoff.build

    def lenient_build(*args: Any, **kwargs: Any) -> handoff.Plan:
        plan = real_build(*args, **kwargs)
        for key, value in tuned.items():
            plan.put(key, value, "tune")
        return plan

    monkeypatch.setattr(handoff, "build", lenient_build)


CARRIED = [({"extra_args": CODE_ARGS}, "engine_arg_refused"), ({"env": CODE_ENV}, "env_refused")]
CARRIED_IDS = ["argument", "env"]


@pytest.mark.parametrize(("carried", "code_name"), CARRIED, ids=CARRIED_IDS)
@pytest.mark.parametrize(
    "answer", [["--set", "gpus=1"], ["--set", "confirm_remote_code=no"]], ids=["no answer", "no"]
)
def test_intake_judges_the_file_values_itself_without_the_yes(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    carried: dict[str, Any], code_name: str, answer: list[str],
) -> None:  # fmt: skip
    """With `gpus=1` no `--set` value names a model-free input: only the file values are in question."""
    build_lets_pass(monkeypatch, **carried)
    code, payload = new(capsys, *froms(tune_file(tmp_path, args=["--max-num-seqs", "64"])), *answer)
    assert (code, refusal(payload)) == (2, code_name)
    assert saved_runs() == []


@pytest.mark.parametrize("carried", [carried for carried, _ in CARRIED], ids=CARRIED_IDS)
def test_intake_accepts_the_file_values_with_the_yes(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    carried: dict[str, Any],
) -> None:  # fmt: skip
    build_lets_pass(monkeypatch, **carried)
    code, payload = new(capsys, *froms(tune_file(tmp_path, args=["--max-num-seqs", "64"])), *YES)
    assert code == 0, payload["errors"]


def test_intake_keeps_the_pin_rule_with_the_yes(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    build_lets_pass(monkeypatch, extra_args=CODE_ARGS)
    code, payload = new(capsys, *froms(tune_file(tmp_path, UNPINNED, ["--max-num-seqs", "64"])), *YES)
    assert (code, refusal(payload)) == (2, "engine_arg_refused")
    assert "40-character commit" in payload["errors"][0]["message"]
    assert saved_runs() == []


def test_the_users_own_remote_code_argument_still_needs_the_yes_without_files(
    capsys: pytest.CaptureFixture[str],
) -> None:
    own = [
        "--set", f"image={FREE}", "--set", f"model_path={PINNED}",
        "--set", "extra_args=--trust-remote-code",
    ]  # fmt: skip
    code, payload = new(capsys, *own)
    assert (code, refusal(payload)) == (2, "engine_arg_refused")
    code, payload = new(capsys, *own, *YES)
    assert code == 0, payload["errors"]
