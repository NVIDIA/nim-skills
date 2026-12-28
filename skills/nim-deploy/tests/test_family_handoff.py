# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A select file of a NeMo Retriever, BioNeMo or vision-language NIM becomes a run: the family and
the profile mode travel, a NIM with no profile list asks no profile question, a profile on such a
NIM is refused at validate, and the family hints of the image survive a second `set`."""

from __future__ import annotations

import json
import os
import shlex
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import handoff
import nd_common as nd
import nd_contract
import nextstep
import nimdeploy
import pytest
import runners.docker as docker
import validate
from _testkit import TESTS, assert_contract, fake_tool, run_cli
from _testkit import runs_home as runs_home

pytestmark = pytest.mark.usefixtures("runs_home")

FIXTURES = TESTS / "fixtures"
NOW = datetime(2026, 10, 24, tzinfo=timezone.utc)
GOLDENS = {
    "select-embedding-native.json": ("embedding", "automatic"),
    "select-embedding-1x.json": ("embedding", "pinned"),
    "select-rerank-1x.json": ("reranking", "pinned"),
    "select-bionemo-openfold2.json": ("bionemo", "automatic"),
    "select-vlm.json": ("vlm", "pinned"),
}


def golden(name: str) -> dict[str, Any]:
    return json.loads((FIXTURES / name).read_text())


def build(path: str, user: dict[str, Any] | None = None) -> handoff.Plan:
    return handoff.build([path], "docker", "docker", user or {}, now=NOW)


def values(plan: handoff.Plan) -> dict[str, Any]:
    return {key: entry["value"] for key, entry in plan.values.items()}


def write(tmp_path: Path, data: Any, name: str = "select.json") -> str:
    path = tmp_path / name
    path.write_text(json.dumps(data))
    return str(path)


def cli(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, dict[str, Any]]:
    code = 0
    try:
        nimdeploy.main(list(argv))
    except SystemExit as exit_info:
        code = int(exit_info.code or 0)
    payload = json.loads(capsys.readouterr().out)
    assert_contract(payload)
    return code, payload


@pytest.mark.parametrize("name", sorted(GOLDENS))
def test_new_from_each_family_golden(name: str, capsys: pytest.CaptureFixture[str]) -> None:
    family, mode = GOLDENS[name]
    data = golden(name)["handoff"]
    plan = build(str(FIXTURES / name))
    inputs = values(plan)
    assert inputs["family"] == family and plan.record["family_source"] == data["family_source"]
    assert inputs["image"] == data["image"] and inputs["gpus"] == data["gpus"]
    assert inputs["nim_name"] == data["nim_name"] and "model_free" not in inputs
    record = plan.record["profile"]
    assert record["mode"] == mode and record["gpus_needed"] == data["gpu_count"]
    if mode == "pinned":
        assert inputs["model_profile"] == data["model_profile"] == record["id"]
        assert record["pinned_as"] == "-e NIM_MODEL_PROFILE"
    else:
        assert "model_profile" not in inputs and record["id"] is None and record["pinned_as"] == "none"
    assert any("not confirmed to fit" in line for line in plan.record["warnings"])  # verdict unknown
    code, payload = cli(capsys, "new", "--target", "docker", "--from", str(FIXTURES / name), "--set", "confirm_handoff=yes")
    assert code == 0, payload["errors"]
    assert payload["facts"]["missing"] == [] and payload["state"] == "render"
    state = nd.load_state(payload["facts"]["run_id"])
    assert state["handoff"]["profile"]["mode"] == mode
    assert nextstep.family_summary(state)["value"] == family
    assert nd_contract.profile_mode(state) == mode and nd_contract.pin_required(state) is (mode == "pinned")


def test_select_notes_reach_the_plan_warnings() -> None:
    old = build(str(FIXTURES / "select-embedding-1x.json")).record["warnings"]
    assert any("End of Support: NVIDIA no longer maintains it" in line for line in old)
    vlm = build(str(FIXTURES / "select-vlm.json")).record["warnings"]
    assert any("not listed as guest-pullable" in line for line in vlm)
    native = build(str(FIXTURES / "select-embedding-native.json")).record["warnings"]
    assert not any("End of Support" in line or "guest-pullable" in line for line in native)


def test_engine_model_name_and_precision_become_inputs(tmp_path: Path) -> None:
    inputs = values(build(str(FIXTURES / "select-embedding-native.json")))
    assert inputs["engine_model_name"] == "nvidia/Nemotron-3.5-Embed-1B-BF16" and inputs["precision"] == "fp16"
    inputs = values(build(str(FIXTURES / "select-bionemo-openfold2.json")))
    assert "engine_model_name" not in inputs and "precision" not in inputs  # only written for a retriever
    data = golden("select-embedding-native.json")
    data["handoff"].update(engine_model_name="org/m; echo x", precision="fp 16", nim_name="no slash")
    plan = build(write(tmp_path, data))
    assert not {"engine_model_name", "precision", "nim_name"} & set(values(plan))
    assert sum("does not look like a value this skill can use" in line for line in plan.record["warnings"]) == 3


def test_automatic_run_asks_no_profile_question(capsys: pytest.CaptureFixture[str]) -> None:
    for name in ("select-embedding-native.json", "select-bionemo-openfold2.json"):
        _, payload = cli(capsys, "new", "--target", "docker", "--from", str(FIXTURES / name), "--set", "confirm_handoff=yes")
        assert "questions" not in payload["facts"] and "model_profile" not in payload["facts"]["missing"]
        state = nd.load_state(payload["facts"]["run_id"])
        assert nd.missing_inputs(state) == [] and nd_contract.profile_mode(state) == "automatic"
        assert nd.handoff_pending(state) == []


def test_profile_not_supported_on_native(capsys: pytest.CaptureFixture[str]) -> None:
    _, payload = cli(capsys, "new", "--target", "docker", "--from", str(FIXTURES / "select-embedding-native.json"),
                     "--set", "confirm_handoff=yes")  # fmt: skip
    run = payload["facts"]["run_id"]
    code, _ = cli(capsys, "set", run, "model_profile=0123abcd")
    assert code == 0  # `set` takes any key: the refusal comes when the run is validated
    state = nd.load_state(run)
    errors, _, _ = validate.validate_run(state, True)
    assert [error["code"] for error in errors] == ["profile_not_supported"]
    assert "cannot be pinned" in errors[0]["message"] and errors[0]["fix"]
    # a blank profile is still refused at `set` (it would unpin a pinned run)
    assert cli(capsys, "set", run, "model_profile=")[1]["errors"][0]["code"] == "profile_not_pinned"


def test_profile_not_supported_stops_new_from_a_hand_off_that_pins_a_native_retriever(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A hand-off that names a profile for a native retriever is accepted by `new` (it is data);
    the run is refused when validated."""
    data = golden("select-embedding-native.json")
    data["handoff"].update(model_profile="abc123", profile_mode="pinned")
    _, payload = cli(capsys, "new", "--target", "docker", "--from", write(tmp_path, data), "--set", "confirm_handoff=yes")
    state = nd.load_state(payload["facts"]["run_id"])
    errors, _, _ = validate.validate_run(state, True)
    assert [error["code"] for error in errors] == ["profile_not_supported"]


def test_unknown_family_value_becomes_other_with_a_warning(tmp_path: Path) -> None:
    data = golden("select-embedding-1x.json")  # pinned: a family nobody knows has no pin-free hand-off
    data["handoff"]["family"] = "quantum"
    plan = build(write(tmp_path, data))
    assert values(plan)["family"] == "other"
    assert any("family this skill does not know" in line for line in plan.record["warnings"])
    data["handoff"]["family"] = ""
    assert "family" not in values(build(write(tmp_path, data, "b.json")))


def test_old_select_without_family_keys_is_unchanged() -> None:
    plan = build(str(FIXTURES / "select-host.json"))
    inputs = values(plan)
    assert not {"family", "nim_name", "engine_model_name", "precision"} & set(inputs)
    assert plan.record["profile"]["mode"] == "pinned" and "family_source" not in plan.record
    assert not any("End of Support" in line for line in plan.record["warnings"])


def test_overridden_pending_skips_the_profile_question_for_automatic(capsys: pytest.CaptureFixture[str]) -> None:
    """A new image tag asks "which profile?" only when a profile id is pinned."""
    _, payload = cli(capsys, "new", "--target", "docker", "--from", str(FIXTURES / "select-embedding-native.json"),
                     "--set", "confirm_handoff=yes")  # fmt: skip
    run = payload["facts"]["run_id"]
    _, payload = cli(capsys, "set", run, "image=nvcr.io/nim/nvidia/nemotron-embed:2.6")
    assert "model_profile" not in [item["key"] for item in payload["facts"].get("questions", [])]
    _, pinned = cli(capsys, "new", "--target", "docker", "--from", str(FIXTURES / "select-embedding-1x.json"),
                    "--set", "confirm_handoff=yes")  # fmt: skip
    _, payload = cli(capsys, "set", pinned["facts"]["run_id"], "image=nvcr.io/nim/nvidia/llama-nemotron-embed-300m-v2:1.14.0")
    assert "model_profile" in [item["key"] for item in payload["facts"]["questions"]]


# --- the image hints ------------------------------------------------------------------------


def install_docker(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, config: str, fixtures: Path = FIXTURES) -> None:
    bin_dir = tmp_path / "fake-bin"
    fake_tool(bin_dir, "docker", f'case "$1 $2" in\n  "image inspect") cat {shlex.quote(str(fixtures / config))};;\nesac\nexit 0')
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    docker.inspect_image.cache_clear()


def test_the_fake_docker_reads_a_fixture_in_a_folder_with_spaces(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A checkout path with a space stays one `cat` argument (the command quotes the path)."""
    spaced = tmp_path / "check out"
    spaced.mkdir()
    (spaced / "image-config-embedding-native.json").write_text((FIXTURES / "image-config-embedding-native.json").read_text())
    install_docker(tmp_path, monkeypatch, "image-config-embedding-native.json", spaced)
    assert docker.inspect_image("images.example.com/acme/textvec:1")


def test_the_image_labels_become_recorded_hints(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                capsys: pytest.CaptureFixture[str]) -> None:
    install_docker(tmp_path, monkeypatch, "image-config-embedding-native.json")
    _, payload = cli(capsys, "new", "--target", "docker", "--set", "image=images.example.com/acme/textvec:1",
                     "--set", "gpus=device=0")  # fmt: skip
    state = nd.load_state(payload["facts"]["run_id"])
    inputs = state["inputs"]
    assert {key: inputs[key]["value"] for key in ("image_type", "image_protocol", "image_user")} == {
        "image_type": "embedding", "image_protocol": "native-v1", "image_user": "1000"}
    assert all(inputs[key]["source"] == "image-metadata" for key in ("image_type", "image_protocol", "image_user"))
    assert nextstep.family_summary(state) == {"value": "embedding", "source": "label"}
    assert families_protocol(state) == ("native-v1", "label")


def families_protocol(state: dict[str, Any]) -> tuple[str, str]:
    return docker.families.protocol(nd.run_inputs(state))


def test_family_hints_survive_a_second_apply_defaults(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                      capsys: pytest.CaptureFixture[str]) -> None:
    """`apply_defaults` deletes every auto-sourced entry the runner did not return: the reuse
    branch must copy the hints too, or the family would silently change from `label` to `name`."""
    install_docker(tmp_path, monkeypatch, "image-config-embedding-native.json")
    _, payload = cli(capsys, "new", "--target", "docker", "--set", "image=images.example.com/acme/textvec:1")
    run = payload["facts"]["run_id"]
    before = nd.load_state(run)["inputs"]
    install_docker(tmp_path, monkeypatch, "image-config-bionemo.json")  # a second lookup would now differ
    cli(capsys, "set", run, "gpus=device=2")
    cli(capsys, "set", run, "name=my-textvec")
    state = nd.load_state(run)
    for key in ("image_type", "image_protocol", "image_user"):
        assert state["inputs"][key] == before[key], key
    assert nextstep.family_summary(state)["source"] == "label"
    cli(capsys, "set", run, "image=images.example.com/acme/textvec:2")  # a new image is looked up again
    assert nd.load_state(run)["inputs"]["image_type"]["value"] == "bionemo"


def test_a_hint_the_image_lacks_is_absent_and_the_name_decides(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                              capsys: pytest.CaptureFixture[str]) -> None:
    install_docker(tmp_path, monkeypatch, "image-config-embedding-triton.json")
    _, payload = cli(capsys, "new", "--target", "docker", "--set", "image=nvcr.io/nim/nvidia/llama-nemotron-embed-300m-v2:1.13.0")
    state = nd.load_state(payload["facts"]["run_id"])
    assert "image_protocol" not in state["inputs"] and state["inputs"]["image_user"]["value"] == "nim"
    assert nextstep.family_summary(state)["source"] == "label"
    assert families_protocol(state) == ("triton", "default")


def test_hints_are_never_stored_for_a_user_family(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                  capsys: pytest.CaptureFixture[str]) -> None:
    install_docker(tmp_path, monkeypatch, "image-config-embedding-native.json")
    _, payload = cli(capsys, "new", "--target", "docker", "--set", "image=images.example.com/acme/textvec:1",
                     "--set", "family=reranking")  # fmt: skip
    state = nd.load_state(payload["facts"]["run_id"])
    assert nextstep.family_summary(state) == {"value": "reranking", "source": "user"}  # the user wins over the label


def test_the_family_summary_says_so_when_nothing_is_known() -> None:
    state = {"run_id": "r", "state": "plan", "target": "docker",
             "inputs": {"image": {"value": "images.example.com/acme/chat:1", "source": "user"}}}  # fmt: skip
    found = nextstep.family_summary(state)
    assert found["value"] == "llm" and found["source"] == "default" and "Family not detected" in found["note"]
    state["inputs"]["image"]["value"] = "nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.7"
    assert nextstep.family_summary(state) == {"value": "llm", "source": "default"}  # a model-free run: no note
    state["inputs"]["image"]["value"] = "nvcr.io/nim/nvidia/nemotron-embed:2.5"
    assert nextstep.family_summary(state) == {"value": "embedding", "source": "name"}
    assert run_cli  # the CLI helper is used by the other family files
