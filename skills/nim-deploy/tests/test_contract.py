# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The cross-skill contract of a model-free run, from nim-deploy's side: the golden files that
nim-select and nim-tune hold byte-equal copies of, the pin rule, the keys, the mounts, the startup
budget and the endpoint keys. Every test that loads a select golden passes `now=` to
`handoff.build` (a select file older than 7 days raises a question, so a golden would go stale)."""

from __future__ import annotations

import json
import os
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import endpoint_extras
import handoff
import modelsource
import nd_common as nd
import nd_contract
import nextstep
import nimdeploy
import pytest
import render_docker
import validate
from _testkit import TESTS, DOCKER_VALUES, assert_contract, make_run, with_docs
from _testkit import runs_home as runs_home
from runners import docker

pytestmark = pytest.mark.usefixtures("runs_home")

FIXTURES = TESTS / "fixtures"
SKILLS = TESTS.parents[1]
FREE = "nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.7"
CATALOG = "nvcr.io/nim/meta/llama-3.1-8b-instruct:1.8"
NOW = datetime(2026, 10, 24, tzinfo=timezone.utc)
# the golden in nim-select (under tests/fixtures/model-free) and its byte-equal copy here
SELECT_GOLDENS = {
    "select-hf-qwen3-0.6b.json": "select-model-free-hf.json",
    "select-local-acme-7b.json": "select-model-free-local.json",
    "select-ngc-llama-ft.json": "select-model-free-ngc.json",
    "select-sglang-qwen3-0.6b.json": "select-model-free-sglang.json",
}


def golden(name: str) -> dict[str, Any]:
    return json.loads((FIXTURES / name).read_text())


def sibling(*parts: str) -> Path:
    """A file of another skill, or skip: skills install alone, so an equality test needs both."""
    path = SKILLS.joinpath(*parts)
    if not path.is_file():
        pytest.skip(f"{path.parent.parent.name} is not installed next to nim-deploy")
    return path


def write(folder: Path, name: str, data: Any) -> str:
    path = folder / name
    path.write_text(json.dumps(data))
    return str(path)


def build(paths: list[str], target: str = "docker", user: dict[str, Any] | None = None) -> handoff.Plan:
    return handoff.build(paths, target, "docker", user or {}, now=NOW)


def values(plan: handoff.Plan) -> dict[str, Any]:
    return {key: entry["value"] for key, entry in plan.values.items()}


def call(capsys: pytest.CaptureFixture[str], module: Any, *argv: str) -> tuple[int, dict[str, Any]]:
    """Run the main() of a script in this process: (exit code, the one JSON object it printed)."""
    code = 0
    try:
        module.main(list(argv))
    except SystemExit as exit_info:
        code = int(exit_info.code or 0)
    payload = json.loads(capsys.readouterr().out)
    assert_contract(payload)
    return code, payload


# --- the golden files -----------------------------------------------------------------------


@pytest.mark.parametrize(("producer", "copy_name"), sorted(SELECT_GOLDENS.items()))
def test_select_goldens_equal_the_nim_select_copies(producer: str, copy_name: str) -> None:
    theirs = sibling("nim-select", "tests", "fixtures", "model-free", producer)
    assert theirs.read_bytes() == (FIXTURES / copy_name).read_bytes()


def test_env_host_fixture_equals_the_nim_select_copy() -> None:
    theirs = sibling("nim-select", "tests", "fixtures", "env-host.json")
    assert theirs.read_bytes() == (FIXTURES / "env-host.json").read_bytes()


def test_tune_golden_equals_the_nim_tune_copy() -> None:
    theirs = sibling("nim-tune", "tests", "fixtures", "recommended-model-free.json")
    assert theirs.read_bytes() == (FIXTURES / "tune-model-free.json").read_bytes()


def test_the_tune_golden_validates_against_the_schema_and_pairs_with_the_select_golden() -> None:
    plan = build([str(FIXTURES / "select-model-free-hf.json"), str(FIXTURES / "tune-model-free.json")])
    inputs = values(plan)
    assert inputs["model_profile"] == "vllm-tp1-pp1" and inputs["model_path"] == "hf://Qwen/Qwen3-0.6B"
    assert inputs["image"].startswith(FREE + "@sha256:")


def test_the_goldens_carry_no_address_or_home_path() -> None:
    for path in FIXTURES.iterdir():
        text = path.read_text(errors="replace")
        assert "/home/" not in text and "/tmp/" not in text, path.name
        assert "@" not in text.replace("@sha256", ""), path.name


@pytest.mark.parametrize("name", sorted(SELECT_GOLDENS.values()))
def test_new_from_each_select_golden(name: str, capsys: pytest.CaptureFixture[str]) -> None:
    data = golden(name)["handoff"]
    plan = build([str(FIXTURES / name)])
    inputs = values(plan)
    assert plan.record["profile"]["mode"] == data["profile_mode"]
    assert inputs["image"] == data["image"] and inputs["model_path"] == data["model_source"]
    assert inputs["model_free"] == "true"
    if data["family_source"] == "default":  # nim-select only defaulted: information, never an input
        assert "family" not in inputs and plan.record["family_source"] == "default"
    else:
        assert inputs["family"] == "llm" and plan.record["family_source"] == data["family_source"]
    assert nd_contract.family_of(inputs) == "llm"  # either way a model-free image reads as llm
    assert inputs["gpus"] == data["gpus"] and inputs["served_model_name"] == data["served_model_name"]
    if data["profile_mode"] == "pinned":
        assert inputs["model_profile"] == data["model_profile"] == plan.record["profile"]["id"]
        assert plan.record["profile"]["name"] == data["profile_name"]
        assert plan.record["profile"]["pinned_as"] == "-e NIM_MODEL_PROFILE"
        assert "extra_args" not in inputs
    else:  # SGLang: no profile is named, the size is pinned by the arguments
        assert "model_profile" not in inputs and plan.record["profile"]["id"] is None
        assert inputs["extra_args"] == ["--tensor-parallel-size", "1"]
        assert plan.record["profile"]["pinned_as"] == "engine_args"
        assert any("SGLang start not verified" in note for note in plan.record["warnings"])
    # the real command accepts the file too (the file is old: its question is answered)
    code = 0
    try:
        nimdeploy.main(["new", "--target", "docker", "--from", str(FIXTURES / name),
                        "--set", "confirm_handoff=yes"])  # fmt: skip
    except SystemExit as exit_info:
        code = int(exit_info.code or 0)
    payload = json.loads(capsys.readouterr().out)
    assert_contract(payload)
    assert code == 0 and payload["facts"]["missing"] == [], payload["errors"]
    state = nd.load_state(payload["facts"]["run_id"])
    assert state["handoff"]["profile"]["mode"] == data["profile_mode"]


def test_the_ngc_golden_names_a_key_the_run_needs_and_two_gpus() -> None:
    plan = build([str(FIXTURES / "select-model-free-ngc.json")])
    inputs = values(plan)
    assert inputs["model_profile"] == "vllm-tp2-pp1" and inputs["gpus"] == "device=0,1"
    assert nd_contract.required_keys(inputs)["required"] == ["NGC_API_KEY"]


def test_the_local_golden_is_a_docker_only_hand_off(tmp_path: Path) -> None:
    plan = build([str(FIXTURES / "select-model-free-local.json")])
    assert values(plan)["model_path"] == "/data/models/acme-7b"
    with pytest.raises(handoff.HandoffError) as raised:
        build([str(FIXTURES / "select-model-free-local.json")], target="helm")
    assert raised.value.code == "local_model_unsupported_on_kubernetes"


# --- the pin rule -----------------------------------------------------------------------------


def state_with(handoff_mode: str | None | bool, profile: str | None, image: str = FREE,
               extra: dict[str, Any] | None = None, gpus: str = "device=0") -> dict[str, Any]:  # fmt: skip
    """handoff_mode: False is no hand-off at all, None a hand-off without a recorded mode."""
    run = {"image": image, "gpus": gpus, **(extra or {})}
    if profile:
        run["model_profile"] = profile
    state = make_run(run, target="docker")
    if handoff_mode is not False:
        record: dict[str, Any] = {"profile": {"id": profile, "name": profile}}
        if handoff_mode is not None:
            record["profile"]["mode"] = handoff_mode
        state["handoff"] = record
    return state


@pytest.mark.parametrize(
    ("recorded", "profile", "image", "required", "mode"),
    [
        ("pinned", None, FREE, True, "pinned"),
        (None, None, FREE, True, "pinned"),  # an old file: absent is pinned
        ("pinned", "vllm-tp1-pp1", FREE, True, "pinned"),
        ("args", None, FREE, False, "args"),
        ("args", "vllm-tp1-pp1", FREE, False, "pinned"),  # a profile that was set is the pin
        ("automatic", None, FREE, False, "automatic"),
        ("automatic", "vllm-tp1-pp1", FREE, False, "pinned"),
        ("weird", None, FREE, True, "pinned"),  # unknown is normalised to pinned
        (False, None, FREE, False, "args"),  # no hand-off, model-free: the arguments pin
        (False, "vllm-tp1-pp1", FREE, False, "pinned"),
        (False, None, CATALOG, False, "automatic"),  # no hand-off, catalog: the NIM chooses
        ("pinned", "a" * 64, CATALOG, True, "pinned"),
    ],
)
def test_pin_required_truth_table(
    recorded: Any, profile: str | None, image: str, required: bool, mode: str
) -> None:
    state = state_with(recorded, profile, image)
    assert nd_contract.pin_required(state) is required
    assert nd_contract.profile_mode(state) == mode


def test_pin_problems_truth_table() -> None:
    def codes(state: dict[str, Any]) -> list[str]:
        return [code for code, _, _ in nd_contract.pin_problems(state)]

    assert codes(state_with("pinned", "vllm-tp1-pp1")) == []
    assert codes(state_with("pinned", "vllm-tp2-pp1")) == ["parallel_size_mismatch"]  # one GPU named
    assert codes(state_with("pinned", "vllm-tp2-pp1", gpus="device=0,1")) == []
    assert codes(state_with("pinned", "vllm-tp1-pp1", extra={"extra_args": "--tensor-parallel-size 2"}, gpus="device=0,1")) == ["parallel_size_mismatch"]
    assert codes(state_with("args", None, extra={"extra_args": "--tensor-parallel-size 2"}, gpus="device=0,1")) == []
    assert codes(state_with("args", None)) == []  # exactly one GPU
    assert codes(state_with("args", None, gpus="device=0,1")) == ["engine_not_pinned"]
    assert codes(state_with("automatic", None, gpus="device=0,1")) == []
    assert codes(state_with(False, None, gpus="all")) == ["engine_not_pinned"]  # no hand-off
    assert codes(state_with(False, "vllm-tp1-pp1", gpus="all")) == []  # gpus=all with a pin: a warning
    assert codes(state_with(False, None, image=CATALOG, gpus="device=0,1")) == []  # not model-free


def test_unknown_recorded_mode_is_normalized_to_pinned(tmp_path: Path) -> None:
    for bad in ("weird", None, 7, ""):
        data = golden("select-model-free-hf.json")
        data["handoff"]["profile_mode"] = bad
        plan = build([write(tmp_path, "s.json", data)])
        assert plan.record["profile"]["mode"] == "pinned", bad
    assert nd_contract.normalize_mode("args") == "args"
    assert nd_contract.normalize_mode("automatic") == "automatic"


def test_a_select_without_a_name_is_refused_unless_the_mode_allows_it(tmp_path: Path) -> None:
    data = golden("select-model-free-hf.json")
    data["handoff"]["model_profile"] = None
    with pytest.raises(handoff.HandoffError) as raised:
        build([write(tmp_path, "s.json", data)])
    assert raised.value.code == "select_no_profile"
    data["handoff"]["profile_mode"] = "automatic"
    plan = build([write(tmp_path, "a.json", data)])
    assert "model_profile" not in values(plan) and plan.record["profile"]["mode"] == "automatic"
    data["handoff"]["profile_mode"] = "weird"  # unknown means pinned: a name is required
    with pytest.raises(handoff.HandoffError):
        build([write(tmp_path, "w.json", data)])


def test_a_model_free_select_file_is_hostile_input(tmp_path: Path) -> None:
    def refused(**change: Any) -> str:
        data = golden("select-model-free-hf.json")
        data["handoff"].update(change)
        with pytest.raises(handoff.HandoffError) as raised:
            build([write(tmp_path, "s.json", data)])
        return str(raised.value)

    assert "profile name or id" in refused(model_profile="vllm tp1; echo x")
    assert "handoff.image" in refused(image="evil.example/vllm-model-free-nim:2.1.7")
    assert "handoff.model_source" in refused(model_source="hf://org/model?token=abc")
    assert "gpu_count must equal" in refused(gpu_count=2, gpus="device=0,1")
    assert "engine_args" in refused(engine_args="--max-model-len 8192")
    assert "engine_args" in refused(engine_args=["--max-model-len", 8192])
    assert "credentials" in refused(credentials="HF_TOKEN")


def test_unknown_enum_values_fall_back(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    # a value outside the six reads as `other`, so an unknown NIM never gets chat requests
    assert nd_contract.family_of({"family": "quantum"}) == "other"
    assert nd_contract.family_of({}) == "llm" and nd_contract.family_of({"family": None}) == "llm"
    assert nd_contract.family_of({"family": "EMBEDDING"}) == "embedding"
    data = golden("select-model-free-hf.json")
    data["handoff"].update(family="quantum", family_source="telepathy", support_state="odd", pull="odd")
    plan = build([write(tmp_path, "s.json", data)])
    # a value outside the six becomes `other` with a plan warning
    assert values(plan)["family"] == "other" and plan.record["family_source"] == "telepathy"
    assert any("family this skill does not know" in item for item in plan.record["warnings"])
    state = make_run({"image": FREE, "model_free": "true", "family": "quantum"}, target="docker")
    assert nextstep.family_summary(state) == {"value": "other", "source": "user"}
    state["inputs"]["family"] = {"value": "vlm", "source": "select"}
    state["handoff"] = {"family_source": "telepathy"}
    assert nextstep.family_summary(state) == {"value": "vlm", "source": "select"}
    state["handoff"] = {"family_source": "checkpoint"}
    assert nextstep.family_summary(state) == {"value": "vlm", "source": "checkpoint"}
    code = 0
    try:
        nimdeploy.main(["set", state["run_id"], "family=quantum"])
    except SystemExit as exit_info:
        code = int(exit_info.code or 0)
    assert code == 2 and json.loads(capsys.readouterr().out)["errors"][0]["code"] == "bad_input"


def test_unknown_handoff_keys_are_ignored(tmp_path: Path) -> None:
    plain = build([str(FIXTURES / "select-model-free-hf.json")])
    data = golden("select-model-free-hf.json")
    # nim_name, engine_model_name and precision are read since the non-LLM families (see
    # test_family_handoff.py); profile_scope is text only and stays ignored
    data["handoff"].update(profile_scope="single", future_key={"a": [1, 2]})
    data["future_top_level"] = [1]
    extended = build([write(tmp_path, "s.json", data)])
    assert values(extended) == values(plain)
    assert extended.record["profile"] == plain.record["profile"]


def test_old_select_without_the_new_keys_is_unchanged() -> None:
    plan = build([str(FIXTURES / "select-host.json")])
    inputs = values(plan)
    profile = golden("select-host.json")["handoff"]["model_profile"]
    assert inputs["model_profile"] == profile
    assert "model_free" not in inputs and "family" not in inputs and "model_path" not in inputs
    record = plan.record["profile"]
    assert (record["mode"], record["pinned_as"], record["id"]) == ("pinned", "-e NIM_MODEL_PROFILE", profile)
    state = state_with("pinned", profile, CATALOG)
    assert nd_contract.pin_required(state) and nd_contract.pin_problems(state) == []


def test_a_model_free_hand_off_is_not_tied_to_an_image_tag(tmp_path: Path) -> None:
    """A profile NAME is generated per start: another tag keeps it, and says the listing is stale."""
    state = make_run({"image": FREE.replace("2.1.7", "2.2.0"), "model_free": "true",
                      "model_profile": "vllm-tp1-pp1", "model_path": "hf://o/m", "gpus": "1"},
                     target="docker")  # fmt: skip
    state["handoff"] = {"profile": {"id": "vllm-tp1-pp1", "name": "vllm-tp1-pp1", "mode": "pinned"},
                        "values": {"image": {"value": FREE, "source": "select"}}}  # fmt: skip
    assert nd.overridden_pending(state) == []


# --- the image class and the profile names (copies of the shared tables) ----------------------


def test_model_free_image_table() -> None:
    """Shared table (a copy): the rows of the contract, through the one test of this skill."""
    rows = {
        "nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.7": True,
        "nvcr.io/nim/nvidia/sglang-model-free-nim:2.1.7": True,
        "nvcr.io/nim/nvidia/vllm-model-free-nim-experimental:2.1.7": True,
        "nvcr.io/nim/nvidia/model-free-nim-pb6:2.1.4": True,
        "nvcr.io/nim/nvidia/model-free-nim:2.0.13": True,
        "registry.example/mirror/nim/nvidia/vllm-model-free-nim:2.1.7": True,
        "registry.example/vllm-model-free-nim:2.1.7": True,
        "registry.example/nim/nvidia/vllm-model-free-nim@sha256:" + "ab" * 32: True,
        "nvcr.io/nim/nvidia/llm-nim:1.0": False,
        "nvcr.io/nim/meta/llama-3.1-8b-instruct:1.8": False,
        "nvcr.io/nim/nvidia/nemotron-embed:2.5": False,
        "vllm/vllm-openai:v0.9": False,
        None: False,
    }
    for image, expected in rows.items():
        assert modelsource.is_model_free(image) is expected, image
        assert docker.is_model_free(image) is expected, image  # the runner has no second rule


def test_profile_name_table() -> None:
    """Shared table (a copy): nim-select writes the name, nim-deploy parses its size."""
    import engineargs

    rows = [("vllm-tp1-pp1", 1, 1, False), ("vllm-tp1-pp1-feat_lora", 1, 1, True),
            ("vllm-tp2-pp1", 2, 1, False), ("vllm-tp8-pp1-feat_lora", 8, 1, True),
            ("vllm-tp4-pp2", 4, 2, False)]  # fmt: skip
    for name, tp, pp, lora in rows:
        assert engineargs.parse_profile_name(name) == (tp, pp, lora)
    assert engineargs.parse_profile_name("d655bc3a" + "0" * 56) is None  # an id skips the size checks


# --- the listing parser ---------------------------------------------------------------------


def test_listing_parser_on_the_recorded_listing() -> None:
    import profiles

    text = (FIXTURES / "listing-model-free-2.1.7.txt").read_text()
    result = profiles.parse_listing(text)
    assert len(result["profiles"]) == 24 and result["gpus_seen"] == 1
    assert profiles.classify(result, {"model_profile": "vllm-tp1-pp1"})["status"] == "compatible"
    assert profiles.classify(result, {"model_profile": "vllm-tp2-pp1"})["status"] == "incompatible"
    assert profiles.classify(result, {"model_profile": "vllm-tp9-pp9"})["status"] == "not_listed"


# --- keys, mounts, startup budget -------------------------------------------------------------


@pytest.mark.parametrize(
    ("inputs", "required", "optional"),
    [
        ({"image": CATALOG}, ["NGC_API_KEY"], []),
        ({"image": CATALOG, "pass_hf_token": "true"}, ["NGC_API_KEY"], ["HF_TOKEN"]),
        ({"image": FREE, "model_path": "hf://o/m"}, [], []),
        ({"image": FREE, "model_path": "hf://o/m", "pass_hf_token": "yes"}, [], ["HF_TOKEN"]),
        ({"image": FREE, "model_path": "/data/models/m"}, [], []),
        ({"image": FREE, "model_path": "ngc://org/team/m:1"}, ["NGC_API_KEY"], []),
        ({"image": FREE, "model_path": "ngc://org/team/m:1", "pass_hf_token": True}, ["NGC_API_KEY"], ["HF_TOKEN"]),
        ({"image": CATALOG, "model_free": "true", "model_path": "hf://o/m"}, [], []),
        ({"image": FREE, "model_free": "false"}, ["NGC_API_KEY"], []),
        ({"image": FREE, "model_path": "bad value"}, [], []),  # a bad source is refused elsewhere
    ],
)
def test_required_keys_table(inputs: dict[str, Any], required: list[str], optional: list[str]) -> None:
    keys = nd_contract.required_keys(inputs)
    assert keys == {"required": required, "any_of": [], "optional": optional}


def test_a_group_of_alternative_keys_passes_only_the_first_one_that_is_set(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The any_of mechanism (a retriever needs one of two keys): built now, tested on a fake
    environment; the script passes ONE name, chosen when it runs."""
    monkeypatch.setattr(
        nd_contract, "required_keys",
        lambda inputs: {"required": [], "any_of": [["HF_TOKEN", "NGC_API_KEY"]], "optional": []},
    )  # fmt: skip
    inputs = {"image": FREE, "model_path": "hf://o/m", "gpus": "1", "name": "x", "port": "8000",
              "container_port": "8000", "run_id": "r"}  # fmt: skip
    text = docker.render_text(inputs)
    assert "KEY_ARGS" in text and "export one of: HF_TOKEN NGC_API_KEY" in text
    script = tmp_path / "run.sh"
    fake = tmp_path / "bin"
    fake.mkdir()
    (fake / "docker").write_text('#!/usr/bin/env bash\nprintf "%s\\n" "$@" > "$OUT"\n')
    (fake / "docker").chmod(0o755)
    script.write_text(text)

    def passed(**env: str) -> tuple[int, list[str]]:
        out = tmp_path / "out.txt"
        out.write_text("")
        base = {"PATH": f"{fake}{os.pathsep}{os.environ['PATH']}", "HOME": str(tmp_path), "OUT": str(out)}
        proc = subprocess.run(["bash", str(script)], env={**base, **env}, capture_output=True, text=True)
        return proc.returncode, out.read_text().split()

    code, argv = passed(HF_TOKEN="a", NGC_API_KEY="b")
    assert code == 0 and argv.count("HF_TOKEN") == 1 and "NGC_API_KEY" not in argv
    code, argv = passed(NGC_API_KEY="b")
    assert code == 0 and "NGC_API_KEY" in argv and "HF_TOKEN" not in argv
    code, _ = passed()
    assert code == 1


def test_mounts_table() -> None:
    cache_only = docker.mounts({"image": CATALOG})
    assert cache_only == [{"host": "~/.cache/nim", "container": "/opt/nim/.cache", "mode": "rw", "role": "cache"}]
    assert docker.mounts({"image": CATALOG, "cache_dir": "/data/nim-cache"})[0]["host"] == "/data/nim-cache"
    assert docker.mounts({"image": FREE, "model_path": "hf://o/m"}) == docker.mounts({"image": FREE})
    assert docker.mounts({"image": CATALOG, "model_path": "/data/models/m"}) == cache_only  # not model-free
    entries = docker.mounts({"image": FREE, "model_path": "/data/models/acme-7b"})
    assert [e["role"] for e in entries] == ["cache", "model"]  # the cache is first
    model = entries[1]
    assert (model["container"], model["mode"]) == ("/data/models/acme-7b", "ro")
    assert model["host"] == os.path.realpath("/data/models/acme-7b")


def test_the_model_mount_is_the_real_path(tmp_path: Path) -> None:
    real = tmp_path / "real-model"
    real.mkdir()
    link = tmp_path / "linked"
    link.symlink_to(real)
    entry = docker.mounts({"image": FREE, "model_path": str(link)})[1]
    assert entry["host"] == str(real.resolve()) and entry["container"] == str(link)


def test_the_summary_shows_the_folder_the_approved_script_mounts(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A link in model_path is resolved when the script is rendered. When it points to another
    folder by the time the summary is made, the summary still shows the mount of the script that
    the approval token hashes, and says where the link points now."""
    first, second = tmp_path / "checkpoint-a", tmp_path / "checkpoint-b"
    for folder in (first, second):
        folder.mkdir()
        (folder / "config.json").write_text("{}")
    link = tmp_path / "current"
    link.symlink_to(first)
    make_run(
        {**FREE_INPUTS, "model_path": str(link), "model_profile": "vllm-tp1-pp1",
         "model_free": "true", "skip_fit_listing": "yes"},
        target="docker", state="render",
    )  # fmt: skip
    code, payload = call(capsys, render_docker, "--run", "run1")
    assert code == 0, payload
    with_docs(nd.load_state("run1"))
    code, payload = call(capsys, validate, "--run", "run1", "--offline")
    assert code == 0 and payload["ok"], payload
    script = (nd.run_dir("run1") / "docker-run.sh").read_text()
    assert str(first.resolve()) in script and str(second.resolve()) not in script

    def model_mount() -> tuple[dict[str, str], str]:
        summary = nextstep.approval_summary(nd.load_state("run1"))
        return next(m for m in summary["mounts"] if m["role"] == "model"), summary["token"]

    mount, token = model_mount()
    assert mount["host"] == str(first.resolve()) and "resolves" not in mount["note"]
    link.unlink()
    link.symlink_to(second)
    moved, moved_token = model_mount()
    assert moved_token == token  # the token still binds the script that mounts the first folder
    assert moved["host"] == str(first.resolve())  # not where the link points now
    assert (moved["container"], moved["mode"]) == (str(link), "ro")
    assert f"under {first.resolve()}:" in moved["note"]  # what the container can read: the mounted folder
    assert f"{link} resolves to {second.resolve()} now" in moved["note"]
    assert "render and validate again" in moved["note"]


@pytest.mark.parametrize("name", ["plain", "with space", "hash#dir", "quo'te", "dollar$HOME"])
def test_the_mount_is_read_back_from_the_script_for_any_folder_name(tmp_path: Path, name: str) -> None:
    real = tmp_path / name
    real.mkdir()
    link = tmp_path / "current"
    link.symlink_to(real)
    inputs = {**FREE_INPUTS, "run_id": "r1", "model_path": str(link), "model_profile": "vllm-tp1-pp1"}
    script = tmp_path / "docker-run.sh"
    script.write_text(docker.render_text(inputs))
    state = {"run_id": "r1", "inputs": {"image": {"value": FREE}}, "artifacts": {str(script): "0" * 64}}
    entry = docker.mounts(inputs)[1]
    assert nextstep.approved_mount_host(state, entry) == str(real.resolve())
    assert nextstep.approved_mount_host({**state, "artifacts": {}}, entry) is None  # no script to read
    other = {**entry, "container": "/data/models/elsewhere"}
    assert nextstep.approved_mount_host(state, other) is None  # the script names no such mount
    # what follows the image is for the engine, not for Docker: it is never read as a mount
    script.write_text(f"docker run -d \\\n  -p 8000:8000 \\\n  {FREE} -v /x:{link}:ro\n")
    assert nextstep.approved_mount_host(state, entry) is None


def test_a_folder_name_with_a_colon_is_refused_before_there_is_a_script_to_read(tmp_path: Path) -> None:
    """A colon would change the HOST:CONTAINER:MODE spec of `-v`, so the render refuses it."""
    real = tmp_path / "col:on"
    real.mkdir()
    link = tmp_path / "current"
    link.symlink_to(real)
    inputs = {**FREE_INPUTS, "run_id": "r1", "model_path": str(link), "model_profile": "vllm-tp1-pp1"}
    with pytest.raises(nd.ModelInputError, match="colon"):
        docker.render_text(inputs)


@pytest.mark.parametrize(
    ("inputs", "expected"),
    [
        ({"image": FREE, "model_path": "hf://o/m"}, (60, "default")),
        ({"image": FREE, "model_path": "ngc://o/t/m:1"}, (60, "default")),
        ({"image": FREE, "model_path": "s3://b/k"}, (60, "default")),
        ({"image": FREE, "model_path": "/data/models/m"}, (20, "default")),
        ({"image": FREE}, (60, "default")),
        ({"image": FREE, "model_path": "hf://o/m", "startup_timeout_min": "90"}, (90, "user")),
        ({"image": FREE, "model_path": "/data/m", "startup_timeout_min": 5}, (5, "user")),
        ({"image": FREE, "model_path": "hf://o/m", "startup_timeout_min": "0"}, (60, "default")),
        ({"image": FREE, "model_path": "hf://o/m", "startup_timeout_min": "241"}, (60, "default")),
        ({"image": FREE, "model_path": "hf://o/m", "startup_timeout_min": "soon"}, (60, "default")),
        ({"image": CATALOG}, (None, "default")),  # a catalog run keeps the legacy 900 s default
        ({"image": CATALOG, "startup_timeout_min": "45"}, (45, "user")),
    ],
)
def test_startup_minutes_table(inputs: dict[str, Any], expected: tuple[int | None, str]) -> None:
    assert nd_contract.startup_minutes(inputs) == expected
    assert nd_contract.budget_run(inputs) is (expected[0] is not None)


def test_chunks_and_caps() -> None:
    assert [nd_contract.chunk_seconds(left) for left in (5000, 480, 479, 5, 0, -3)] == [480, 480, 479, 5, 1, 1]
    assert nd_contract.chunks_for(60) == 8 and nd_contract.chunks_for(240) == 30
    free = {"image": FREE, "model_path": "hf://o/m"}
    assert nd_contract.visit_cap_for(free, "wait_ready", 3) == 30
    assert nd_contract.visit_cap_for({**free, "startup_timeout_min": "240"}, "diagnose", 3) == 35
    assert nd_contract.visit_cap_for(free, "render", 3) == 3
    assert nd_contract.visit_cap_for({"image": CATALOG}, "wait_ready", 3) == 3


# --- the endpoint keys (written only through this pure function until the file exists) --------


def test_endpoint_extras_match_the_golden() -> None:
    state = json.loads((FIXTURES / "run-state-model-free-verified.json").read_text())
    assert endpoint_extras.fields_for(state) == golden("endpoint-extras-model-free.json")


def test_endpoint_extras_never_hold_a_host_path_a_credential_or_an_environment_value() -> None:
    state = json.loads((FIXTURES / "run-state-model-free-verified.json").read_text())
    state["inputs"]["model_path"] = {"value": "/data/models/acme-7b", "source": "select"}
    state["inputs"]["env"] = {"value": {"NIM_LOG_LEVEL": "DEBUG"}, "source": "user"}
    state["inputs"]["pass_hf_token"] = {"value": "true", "source": "user"}
    state["verify"]["ready"]["profile_check"]["model_url"] = "symlink:/models/m"
    extras = endpoint_extras.fields_for(state)
    assert extras["model_source"] == "local:acme-7b" and extras["model_revision"] is None
    assert extras["tokenizer_hint"] is None
    flat = json.dumps(extras)
    for forbidden in ("/data", "HF_TOKEN", "NIM_LOG_LEVEL", "DEBUG"):
        assert forbidden not in flat
    routes = ("request_path", "health_path")  # routes of the NIM's API, not host paths
    assert not any(isinstance(v, str) and v.startswith("/") for k, v in extras.items() if k not in routes)


def test_endpoint_extras_validate_what_they_read_back() -> None:
    state = json.loads((FIXTURES / "run-state-model-free-verified.json").read_text())
    state["inputs"]["extra_args"] = {"value": [], "source": "user"}
    ready = state["verify"]["ready"]
    ready["max_model_len"] = 10**12
    ready["profile_check"]["model_url"] = "hf://Qwen/Qwen3-0.6B:bad rev/../x"
    extras = endpoint_extras.fields_for(state)
    assert extras["max_model_len"] is None and extras["model_revision"] is None
    ready["max_model_len"] = True
    assert endpoint_extras.fields_for(state)["max_model_len"] is None
    state["inputs"]["extra_args"] = {"value": ["--max-model-len", "4096"], "source": "user"}
    assert endpoint_extras.fields_for(state)["max_model_len"] == 4096  # from the argument
    state["inputs"]["model_path"] = {"value": "hf://Qwen/Qwen3-0.6B:abc123", "source": "user"}
    assert endpoint_extras.fields_for(state)["model_revision"] == "abc123"
    state["inputs"]["image"] = {"value": CATALOG, "source": "user"}
    state["inputs"].pop("model_free")
    extras = endpoint_extras.fields_for(state)  # a catalog run gets the family keys only
    assert extras["family"] == "llm" and "model_free" not in extras and "model_source" not in extras


# --- the startup clock, the visit cap, the edge back to wait_ready ----------------------------


def at(minutes: float) -> datetime:
    return datetime(2026, 12, 7, 9, 0, tzinfo=timezone.utc) + timedelta(minutes=minutes)


def history(*steps: tuple[str, float]) -> list[dict[str, str]]:
    return [{"to": to, "at": at(minute).isoformat()} for to, minute in steps]


def test_startup_clock_restarts_on_reapply() -> None:
    state = make_run({"image": FREE, "model_path": "hf://o/m", "gpus": "1", "startup_timeout_min": "30"}, target="docker", state="wait_ready")
    state["history"] = history(("apply", 0), ("wait_ready", 1), ("diagnose", 9), ("wait_ready", 9.5))
    assert nd_contract.startup_clock(state) == at(1)  # the round trip does not restart it
    assert nd_contract.budget_left_seconds(state, at(11)) == 20 * 60
    state["history"] += history(("diagnose", 20), ("render", 21), ("apply", 22), ("wait_ready", 23))
    assert nd_contract.startup_clock(state) == at(23)  # a new apply does
    assert nd_contract.budget_left_seconds(state, at(24)) == 29 * 60
    assert nd_contract.budget_left_seconds(state, at(100)) == 0
    state["history"] = history(("apply", 0))
    assert nd_contract.startup_clock(state) is None
    assert nd_contract.budget_left_seconds(state, at(5)) == 30 * 60  # the full budget before the clock
    catalog = make_run({**DOCKER_VALUES}, target="docker", state="wait_ready", run_id="run2")
    assert nd_contract.budget_left_seconds(catalog, at(5)) is None


def test_the_printed_ready_command_is_one_chunk_with_a_tool_timeout() -> None:
    state = make_run({"image": FREE, "model_path": "hf://o/m", "gpus": "1", "startup_timeout_min": "60"}, target="docker", state="wait_ready")
    state["history"] = history(("apply", 0), ("wait_ready", 1))
    command = nextstep.ready_command(state, at(2))
    assert "--timeout 480 --interval 5" in command
    assert "--timeout 5 --interval 5" in nextstep.ready_command(state, at(1 + 59 + 55 / 60))
    assert "--timeout 1 --interval 5" in nextstep.ready_command(state, at(500))  # never zero
    facts = nextstep.budget_facts(state, at(2))
    assert facts["startup_budget_left_min"] == 59 and facts["tool_timeout_ms"] == 540_000
    assert "exit 4 with startup_budget_left_min above 0 means keep waiting" in facts["tool_timeout_note"]
    spent = nextstep.budget_facts(state, at(500))
    assert spent["startup_budget_left_min"] == 0
    catalog = make_run({**DOCKER_VALUES}, target="docker", state="wait_ready", run_id="run2")
    assert nextstep.budget_facts(catalog) == {}
    assert "--timeout" not in nextstep.ready_command(catalog)  # the legacy default stays


def test_advance_uses_the_long_start_cap(capsys: pytest.CaptureFixture[str]) -> None:
    state = make_run({"image": FREE, "model_path": "hf://o/m", "gpus": "1"}, target="docker", state="diagnose")
    state["attempts"] = {"wait_ready": 5, "diagnose": 5}
    nd.save_state(state)
    code = 0
    try:
        nimdeploy.main(["advance", state["run_id"], "--to", "wait_ready"])
    except SystemExit as exit_info:
        code = int(exit_info.code or 0)
    payload = json.loads(capsys.readouterr().out)
    assert code == 0 and payload["state"] == "wait_ready", payload
    state = nd.load_state(state["run_id"])
    state["state"], state["attempts"]["wait_ready"] = "diagnose", 30
    nd.save_state(state)
    try:
        nimdeploy.main(["advance", state["run_id"], "--to", "wait_ready"])
    except SystemExit as exit_info:
        code = int(exit_info.code or 0)
    assert code != 0 and json.loads(capsys.readouterr().out)["state"] == "diagnose"


def test_diagnose_to_wait_ready_on_a_catalog_run() -> None:
    """The edge is global: a late `ready` after a diagnose can move on, with the old cap of 3."""
    assert "wait_ready" in nd.EDGES["diagnose"]
    state = make_run({**DOCKER_VALUES}, target="docker", state="diagnose")
    state["attempts"] = {"wait_ready": 2}
    nd.save_state(state)  # a transition re-reads the saved run
    nd.transition(state, "wait_ready")
    assert state["state"] == "wait_ready" and state["attempts"]["wait_ready"] == 3
    state["state"] = "diagnose"
    nd.save_state(state)
    with pytest.raises(ValueError, match="already had 3 visit"):
        nd.transition(state, "wait_ready")
    assert nd.visit_cap(state, "wait_ready") == 3


def test_a_model_free_run_may_wait_many_chunks() -> None:
    state = make_run({"image": FREE, "model_path": "hf://o/m", "gpus": "1"}, target="docker", state="diagnose")
    state["attempts"] = {"wait_ready": 29}
    nd.save_state(state)  # a transition re-reads the saved run
    nd.transition(state, "wait_ready")
    assert state["attempts"]["wait_ready"] == 30
    state["state"] = "diagnose"
    nd.save_state(state)
    with pytest.raises(ValueError):
        nd.transition(state, "wait_ready")


# --- rendering ---------------------------------------------------------------------------------

FREE_INPUTS = {"image": FREE, "model_path": "hf://Qwen/Qwen3-0.6B", "gpus": "device=0",
               "name": "x", "port": "8000", "container_port": "8000"}  # fmt: skip


def test_render_text_needs_no_state() -> None:
    text = docker.render_text(FREE_INPUTS)
    assert "NGC_API_KEY" not in text and "HF_TOKEN" not in text
    assert "-e NIM_MODEL_PATH=hf://Qwen/Qwen3-0.6B" in text
    catalog = docker.render_text({**DOCKER_VALUES, "model": None})
    assert ': "${NGC_API_KEY:?' in catalog and "-e NGC_API_KEY" in catalog
    ngc = docker.render_text({**FREE_INPUTS, "model_path": "ngc://org/team/m:1"})
    assert ': "${NGC_API_KEY:?' in ngc and "-e NGC_API_KEY" in ngc
    hf = docker.render_text({**FREE_INPUTS, "pass_hf_token": "true"})
    assert ': "${HF_TOKEN:?' in hf and "-e HF_TOKEN \\" in hf and "NGC_API_KEY" not in hf


def test_model_free_restart_policy() -> None:
    assert "--restart on-failure:3" in docker.render_text(FREE_INPUTS)
    assert "--restart unless-stopped" in docker.render_text({**DOCKER_VALUES, "model": None})
    for good in ("on-failure:5", "on-failure:10", "on-failure", "always", "no", "unless-stopped"):
        assert f"--restart {good} " in docker.render_text({**FREE_INPUTS, "restart": good}) + " "
    for bad in ("on-failure:0", "on-failure:11", "on-failure:x", "sometimes", "on-failure:3; echo x"):
        with pytest.raises(nd.RenderError):
            docker.render_text({**FREE_INPUTS, "restart": bad})


def test_the_render_tests_do_not_read_the_home_folder_of_whoever_runs_them(tmp_path: Path) -> None:
    """The cases above name no cache_dir, so the render checks ~/.cache/nim under HOME. A model-free
    run refuses that folder when HOME is a container folder such as /root, so HOME is a folder of
    the test (set by the runs_home fixture before anything renders)."""
    home = Path(os.environ["HOME"])
    assert home.parent == tmp_path and home.is_dir() and not any(home.iterdir())
    assert modelsource.mount_problem("~/.cache/nim", must_exist=False) is None
    assert 'mkdir -p "$HOME/.cache/nim"' in docker.render_text(FREE_INPUTS)


def test_tuned_args_merge_after_select_engine_args(tmp_path: Path) -> None:
    select = golden("select-model-free-hf.json")
    select["handoff"]["engine_args"] = ["--max-model-len", "8192"]
    s_path = write(tmp_path, "select.json", select)
    tune = golden("tune-model-free.json")
    plan = build([s_path, write(tmp_path, "tune.json", tune)])
    assert values(plan)["extra_args"] == ["--max-model-len", "8192", "--max-num-seqs", "64"]
    assert plan.values["extra_args"]["source"] == "tune"
    # the same setting twice is one; another value is a disagreement
    same = {**tune, "args": ["--max-model-len=8192", "--max-num-seqs", "64"]}
    assert values(build([s_path, write(tmp_path, "same.json", same)]))["extra_args"] == [
        "--max-model-len", "8192", "--max-num-seqs", "64",
    ]  # fmt: skip
    for tuned in (["--max-model-len", "4096"], ["--gpu-memory-utilization", "0.5"]):
        if tuned[0] == "--gpu-memory-utilization":
            select["handoff"]["engine_args"] = ["--gpu-memory-utilization", "0.9"]
            s_path = write(tmp_path, "select2.json", select)
        with pytest.raises(handoff.HandoffError) as raised:
            build([s_path, write(tmp_path, "t.json", {**tune, "args": tuned})])
        assert raised.value.code == "handoff_disagree"
    # a tuned argument the table refuses never reaches the run
    with pytest.raises(handoff.HandoffError) as raised:
        build([s_path, write(tmp_path, "bad.json", {**tune, "args": ["--config", "/x.yaml"]})])
    assert raised.value.code == "engine_arg_refused"
    # tuned alone (no select) still pins the name through NIM_MODEL_PROFILE and keeps its args
    alone = build([write(tmp_path, "alone.json", tune)])
    assert values(alone)["model_profile"] == "vllm-tp1-pp1" and values(alone)["extra_args"] == ["--max-num-seqs", "64"]
    assert values(alone)["model_free"] == "true" and values(alone)["model_path"] == "hf://Qwen/Qwen3-0.6B"


def test_a_catalog_run_keeps_the_replace_of_the_tune_result(tmp_path: Path) -> None:
    select = json.loads((FIXTURES / "select-host.json").read_text())
    select["environment_summary"]["captured_at"] = NOW.isoformat()
    select["handoff"]["engine_args"] = ["--max-model-len", "8192"]  # not read for a catalog NIM
    tune = {
        "apiVersion": "nim-tune/v1", "kind": "RecommendedConfig", "created_at": NOW.isoformat(),
        "campaign": "c", "model": select["handoff"]["model"], "image": select["handoff"]["image"],
        "model_profile": select["handoff"]["model_profile"], "target": "docker", "gpus": 1,
        "gpu_name": select["handoff"]["gpu_name"], "replicas": 1, "args": ["--max-num-seqs", "64"],
        "env": {}, "env_from_host": [], "baseline_won": False, "verdict": "better",
    }  # fmt: skip
    plan = build([write(tmp_path, "s.json", select), write(tmp_path, "t.json", tune)])
    assert values(plan)["extra_args"] == ["--max-num-seqs", "64"]



# --- the hand-off on Kubernetes and the disagreements ---------------------------------------


def test_a_model_free_hand_off_on_kubernetes_keeps_the_pin_and_the_length_as_env(tmp_path: Path) -> None:
    data = golden("select-model-free-hf.json")
    data["handoff"].update(engine_args=["--max-model-len", "8192", "--enable-lora"], credentials=["HF_TOKEN"])
    data["environment_summary"]["target"] = "k8s"
    plan = build([write(tmp_path, "s.json", data)], target="helm")
    inputs = values(plan)
    assert inputs["env"] == {"NIM_MAX_MODEL_LEN": "8192"} and inputs["extra_args"] == ["--enable-lora"]
    assert inputs["model_profile"] == "vllm-tp1-pp1" and inputs["gpus"] == "1"
    assert plan.record["profile"]["pinned_as"] == "env NIM_MODEL_PROFILE"
    assert "hf_token_secret" in [p["key"] for p in plan.record["pending"]]  # a Secret NAME is asked
    assert "pass_hf_token" not in inputs
    assert "env" not in values(build([str(FIXTURES / "select-model-free-hf.json")]))


def test_a_gated_hand_off_on_docker_passes_the_token_by_name(tmp_path: Path) -> None:
    data = golden("select-model-free-hf.json")
    data["handoff"]["credentials"] = ["HF_TOKEN"]
    inputs = values(build([write(tmp_path, "s.json", data)]))
    assert inputs["pass_hf_token"] == "true"
    assert nd_contract.required_keys(inputs)["optional"] == ["HF_TOKEN"]


def test_the_args_mode_pin_is_env_on_kubernetes(tmp_path: Path) -> None:
    data = golden("select-model-free-sglang.json")
    data["environment_summary"]["target"] = "k8s"
    plan = build([write(tmp_path, "s.json", data)], target="nim-operator")
    inputs = values(plan)
    assert inputs["env"] == {"NIM_TENSOR_PARALLEL_SIZE": "1", "NIM_PIPELINE_PARALLEL_SIZE": "1"}
    assert "extra_args" not in inputs and plan.record["profile"]["pinned_as"] == (
        "env NIM_TENSOR_PARALLEL_SIZE and NIM_PIPELINE_PARALLEL_SIZE"
    )


def test_a_large_model_gets_a_cache_volume_that_holds_it(tmp_path: Path) -> None:
    data = golden("select-model-free-hf.json")
    data["environment_summary"]["target"] = "k8s"
    data["handoff"]["estimate"] = {"weights_gib": 140.0}
    assert values(build([write(tmp_path, "s.json", data)], target="helm"))["cache_size"] == "220Gi"
    data["handoff"]["estimate"] = {"weights_gib": 1.4}
    assert "cache_size" not in values(build([write(tmp_path, "t.json", data)], target="helm"))


def test_the_select_and_tune_files_must_name_the_same_model(tmp_path: Path) -> None:
    tune = golden("tune-model-free.json")
    tune["env"]["NIM_MODEL_PATH"] = "hf://Other/Model"
    with pytest.raises(handoff.HandoffError) as raised:
        build([str(FIXTURES / "select-model-free-hf.json"), write(tmp_path, "t.json", tune)])
    assert raised.value.code == "handoff_disagree" and "model source" in str(raised.value)


def test_a_tuned_env_the_table_refuses_never_reaches_the_run(tmp_path: Path) -> None:
    tune = golden("tune-model-free.json")
    tune["env"]["PYTHONPATH"] = "/x"
    with pytest.raises(handoff.HandoffError) as raised:
        build([str(FIXTURES / "select-model-free-hf.json"), write(tmp_path, "t.json", tune)])
    assert raised.value.code == "env_refused"


def test_a_value_the_user_sets_over_the_files_is_checked_by_the_same_tables() -> None:
    with pytest.raises(handoff.HandoffError) as raised:
        build([str(FIXTURES / "select-model-free-hf.json")], user={"extra_args": "--config x"})
    assert raised.value.code == "engine_arg_refused"
    with pytest.raises(handoff.HandoffError) as raised:
        build([str(FIXTURES / "select-model-free-hf.json")], user={"served_model_name": "a b"})
    assert raised.value.code == "model_source_invalid"
