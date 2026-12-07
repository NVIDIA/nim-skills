# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Findings of the last review of the non-LLM family support: the restart policy that the approval
summary shows is the one the script runs, Helm and the Operator are refused at `new`, one
`hf_token_wanted`, and the BioNeMo start logs of a real run (the triage rules)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import families
import nd_common as nd
import nd_contract
import nd_state
import nextstep
import pytest
import runners.docker as docker
import verify
from _testkit import TESTS, make_run, run_cli
from _testkit import runs_home as runs_home
from test_verify import run

pytestmark = pytest.mark.usefixtures("runs_home")

FIXTURES = TESTS / "fixtures"
BASE: dict[str, Any] = {"gpus": "device=3", "port": 18090, "container_port": 8000, "name": "nim-test"}
FREE = "nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.7"
# one run per family row, a catalog VLM and the model-free runs (the restart default differs)
RESTART_CASES: dict[str, dict[str, Any]] = {
    "embedding-native": {"image": "nvcr.io/nim/nvidia/nemotron-embed:2.5"},
    "embedding-triton": {"image": "nvcr.io/nim/nvidia/llama-nemotron-embed-300m-v2:1.13.0", "image_protocol": "triton"},
    "reranking-native": {"image": "nvcr.io/nim/nvidia/nemotron-rerank:2.5"},
    "reranking-triton": {"image": "nvcr.io/nim/nvidia/llama-nemotron-rerank-1b-v2:1.8.0", "image_protocol": "triton"},
    "bionemo-openfold2": {"image": "nvcr.io/nim/openfold/openfold2:2.7.0"},
    "bionemo-boltz2": {"image": "nvcr.io/nim/mit/boltz2:1.10.0"},
    "bionemo-genmol": {"image": "nvcr.io/nim/nvidia/genmol:2.0.0"},
    "bionemo-generic": {"image": "nvcr.io/nim/mit/diffdock:2.3"},
    "other": {"image": "nvcr.io/nim/nvidia/parakeet-ctc-1.1b-asr:1.0", "family": "other"},
    "vlm-catalog": {"image": "nvcr.io/nim/nvidia/nemotron-nano-12b-v2-vl:1.6.0", "family": "vlm"},
    "vlm-model-free": {"image": FREE, "family": "vlm", "model_path": "hf://Qwen/Qwen2.5-VL-3B-Instruct"},
    "embedding-model-free": {"image": FREE, "family": "embedding", "model_path": "hf://Qwen/Qwen3-0.6B"},
}


def script_restart(text: str) -> str:
    found = re.findall(r"--restart (\S+)", text)
    assert len(found) == 1, text
    return found[0]


@pytest.mark.parametrize("override", [None, "no", "always", "on-failure:5"])
@pytest.mark.parametrize("case", RESTART_CASES)
def test_the_summary_restart_is_the_restart_of_the_script(case: str, override: str | None) -> None:
    inputs = {**BASE, **RESTART_CASES[case], **({"restart": override} if override else {})}
    state = make_run(inputs, target="docker", state="approve")
    shown = nextstep.family_spec(state)["restart"]
    text = docker.render_text({**inputs, "run_id": "r"})
    assert shown == script_restart(text), case
    if override:
        assert shown == override


def test_the_restart_rows_differ_so_the_check_above_means_something() -> None:
    shown = {case: script_restart(docker.render_text({**BASE, **RESTART_CASES[case], "run_id": "r"})) for case in RESTART_CASES}
    assert shown["vlm-catalog"] == "unless-stopped" and shown["vlm-model-free"] == "on-failure:3"
    assert nextstep.family_spec(make_run({**BASE, **RESTART_CASES["vlm-model-free"]}, target="docker"))["restart"] == "on-failure:3"


# --- the refusal of Helm and the Operator at `new` ------------------------------------------------


def run_names() -> list[str]:
    folder = nd.runs_root() / "runs"
    return sorted(path.name for path in folder.glob("*")) if folder.exists() else []


@pytest.mark.parametrize("name", ["select-embedding-native.json", "select-embedding-1x.json", "select-rerank-1x.json", "select-bionemo-openfold2.json"])
@pytest.mark.parametrize(
    ("target", "code"), [("helm", "helm_chart_not_supported"), ("nim-operator", "family_target_unsupported")]
)
def test_new_refuses_helm_and_the_operator_for_a_retriever_or_bionemo_select_file(name: str, target: str, code: str) -> None:
    exit_code, payload = run_cli("nimdeploy.py", "new", "--target", target, "--from", str(FIXTURES / name), "--set", "confirm_handoff=yes")
    assert exit_code == 2 and payload["ok"] is False and payload["errors"][0]["code"] == code
    assert "Docker" in payload["errors"][0]["fix"] and "missing" not in payload["facts"]  # no five questions
    assert run_names() == []  # no run was created
    # the renderer keeps the same refusal as its second guard (same code and fix)
    state = make_run({"image": "nvcr.io/nim/nvidia/nemotron-embed:2.5", "namespace": "n", "context": "c", "name": "x", "ngc_secret": "s", "gpus": "1"}, target=target)
    _, rendered = run_cli("render_k8s.py", "--run", state["run_id"])
    assert rendered["errors"][0]["code"] == code and "Docker" in rendered["errors"][0]["fix"]


def test_new_refuses_a_retriever_image_given_by_set_and_accepts_the_override() -> None:
    image = "nvcr.io/nim/nvidia/nemotron-embed:2.5"
    code, payload = run_cli("nimdeploy.py", "new", "--target", "helm", "--set", f"image={image}")
    assert code == 2 and payload["errors"][0]["code"] == "helm_chart_not_supported" and "set family=llm" in payload["errors"][0]["fix"]
    assert run_names() == []
    code, payload = run_cli("nimdeploy.py", "new", "--target", "helm", "--set", f"image={image}", "--set", "family=llm")
    assert code == 0 and payload["state"] == "plan"  # the user's own family wins over the name guess
    assert len(run_names()) == 1


@pytest.mark.parametrize("target", ["helm", "nim-operator"])
def test_new_keeps_helm_and_the_operator_for_a_vlm_and_docker_for_a_retriever(target: str) -> None:
    code, payload = run_cli("nimdeploy.py", "new", "--target", target, "--from", str(FIXTURES / "select-vlm.json"), "--set", "confirm_handoff=yes")
    assert code == 0 and "namespace" in payload["facts"]["missing"]
    code, payload = run_cli("nimdeploy.py", "new", "--target", "docker", "--from", str(FIXTURES / "select-embedding-native.json"), "--set", "confirm_handoff=yes")
    assert code == 0


# --- one hf_token_wanted ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "wanted"),
    [(True, True), (False, False), ("yes", True), (" YES ", True), ("on", True), ("1", True), (1, True), ("true", True),
     ("no", False), ("off", False), ("0", False), (0, False), ("", False), ("2", False), (2, False), ("maybe", False), (None, False)],
)  # fmt: skip
def test_every_module_reads_pass_hf_token_the_same_way(value: Any, wanted: bool) -> None:
    inputs = {"image": "nvcr.io/nim/nvidia/nemotron-embed:2.5", "pass_hf_token": value, "weights_dir": ""}
    assert nd_state.hf_token_wanted(inputs) is wanted
    native = families.spec("embedding", inputs)["keys"]
    assert "HF_TOKEN" not in native["optional"] and native["any_of"] == [["HF_TOKEN", "NGC_API_KEY"]]  # not named twice
    chat = nd_contract.required_keys({"image": "nvcr.io/nim/meta/llama-3.1-8b-instruct:1.8", "pass_hf_token": value})
    assert ("HF_TOKEN" in chat["optional"]) is wanted
    other = families.spec("bionemo", {"image": "nvcr.io/nim/mit/diffdock:2.3", "pass_hf_token": value})
    assert ("HF_TOKEN" in other["keys"]["optional"]) is wanted
    assert nd_state.hf_token_wanted({}) is False


def test_the_private_copies_are_gone() -> None:
    assert not hasattr(families, "_hf_token_wanted") and not hasattr(nd_contract, "_hf_token_wanted")
    for path in (Path(families.__file__), Path(nd_contract.__file__)):
        assert "def _hf_token_wanted" not in path.read_text()


# --- the BioNeMo start logs of a real run -----------------------------------------------------------

INFO_PROFILE = (
    '{"level":"INFO","time":"2026-12-04T09:41:07Z","message":"TagsBasedProfileSelector not able to find the profile: '
    'No matching profiles were found, 0 profiles remaining: ."}'
)
SELECTED = "ManifestProfileSelector compatible profile selected"
FAILED_START = [
    INFO_PROFILE,
    SELECTED,
    '  File "/opt/nim/start.py", line 211, in download',
    '    raise ManifestDownloadError(f"Error downloading manifest: {err}") from err',
    "ManifestDownloadError: Error downloading manifest: Authentication Error",
]
HEALTHY_START = [INFO_PROFILE, SELECTED, "INFO processor built for model 3 of 5"]


def triage_ids(tmp_path: Path, capsys: pytest.CaptureFixture[str], lines: list[str]) -> list[str]:
    log = tmp_path / "start.log"
    log.write_text("\n".join(lines) + "\n")
    code, payload = run(capsys, "triage", "--log", str(log))
    assert code == 0
    return [match["id"] for match in payload["facts"]["matches"]]


def test_a_failing_bionemo_start_is_the_key_problem_not_a_missing_profile(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ids = triage_ids(tmp_path, capsys, FAILED_START)
    assert ids == ["ngc-weights-auth"]
    rule = next(rule for rule in json.loads(verify.TRIAGE_RULES.read_text()) if rule["id"] == "ngc-weights-auth")
    assert "NGC_API_KEY" in rule["fix"] and "cache_dir" in rule["fix"] and "2.7.0" in rule["meaning"] and "2.5.0" in rule["meaning"]
    assert "sk-" not in json.dumps(rule) and "nvapi-" not in json.dumps(rule)  # a name, never a value


def test_the_second_wording_of_the_missing_key_is_the_same_problem(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The same empty-cache start without a key also ended with this wording on a later start."""
    second = FAILED_START[:-1] + [
        "Exception: The requested operation requires an API key, but none was found",
        "ManifestDownloadError: Error downloading manifest: The requested operation requires an API key, but none was found",
    ]
    assert triage_ids(tmp_path, capsys, second) == ["ngc-weights-auth"]
    assert triage_ids(tmp_path, capsys, ["Exception: The requested operation requires an API key, but none was found"]) == ["ngc-weights-auth"]


def test_a_healthy_bionemo_start_log_matches_no_error_rule(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert triage_ids(tmp_path, capsys, HEALTHY_START) == []
    assert triage_ids(tmp_path, capsys, [INFO_PROFILE, SELECTED]) == []


@pytest.mark.parametrize(
    "line",
    [
        "ERROR: No compatible profile found for this system",
        '{"level":"ERROR","message":"No matching profiles were found"}',
        "Could not find a profile for NIM_MODEL_PROFILE=abc",
        "RuntimeError: Profile abc is not compatible with this GPU",
    ],
)
def test_profile_not_found_still_matches_real_errors(tmp_path: Path, capsys: pytest.CaptureFixture[str], line: str) -> None:
    assert "profile-not-found" in triage_ids(tmp_path, capsys, [INFO_PROFILE, line])


@pytest.mark.parametrize("line", ["INFO No matching profile for this GPU", '{"level": "INFO", "message": "No compatible profile"}'])
def test_profile_not_found_ignores_info_records(tmp_path: Path, capsys: pytest.CaptureFixture[str], line: str) -> None:
    assert triage_ids(tmp_path, capsys, [line]) == []


def test_the_still_building_rule_names_the_driver_check() -> None:
    rule = next(rule for rule in json.loads(verify.TRIAGE_RULES.read_text()) if rule["id"] == "first-start-still-building")
    assert "driver" in rule["fix"] and "Prerequisites" in rule["fix"] and "15 minutes" in rule["fix"]


def test_openfold2_row_takes_an_optional_key_and_its_request_was_run() -> None:
    row = families.spec("bionemo", {"image": "nvcr.io/nim/openfold/openfold2:2.5.0"})
    assert row["keys"] == {"required": [], "any_of": [], "optional": ["NGC_API_KEY"]} and row["request_verified"] == "run"
    assert nd_contract.required_keys({"image": "nvcr.io/nim/openfold/openfold2:2.5.0"})["optional"] == ["NGC_API_KEY"]
    for name in ("mit/boltz2", "nvidia/genmol"):
        assert families.BIONEMO_ROWS[name]["request_verified"] == "docs"
    state = make_run({**BASE, "image": "nvcr.io/nim/mit/boltz2:1.10.0"}, target="docker")
    assert any("not run by the skill authors" in line for line in nextstep.family_spec(state)["warnings"])
    state = make_run({**BASE, "image": "nvcr.io/nim/openfold/openfold2:2.5.0"}, target="docker")
    assert not any("not run by the skill authors" in line for line in nextstep.family_spec(state)["warnings"])
