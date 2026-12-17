# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""scripts/profiles.py: the listing parser on the recorded `list-model-profiles` text, the status of
a pin, and the user-confirmed listing step against a fake docker (no network, no GPU)."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import nd_common as nd
import pytest
import profiles
from _testkit import TESTS, assert_contract, fake_tool, make_run
from _testkit import runs_home as runs_home

pytestmark = pytest.mark.usefixtures("runs_home")

LISTING = (TESTS / "fixtures" / "listing-model-free-2.1.7.txt").read_text()
IMAGE = "nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.7"
VALUES: dict[str, Any] = {
    "image": IMAGE,
    "model_path": "hf://Qwen/Qwen3-0.6B",
    "gpus": "device=0",
    "model_profile": "vllm-tp1-pp1",
    "model_free": "true",
}
ID = "ab" * 32
MAIL = "admin" + "@" + "example.org"  # built at run time: no address in the repository


def parsed(text: str = LISTING) -> dict[str, Any]:
    return profiles.parse_listing(text)


def status(inputs: dict[str, Any], text: str = LISTING) -> str:
    return profiles.classify(parsed(text), inputs)["status"]


# --- the parser on the recorded listing ---------------------------------------------------------


def test_the_recorded_listing_parses_in_full() -> None:
    result = parsed()
    assert len(result["profiles"]) == 24
    assert result["sections"] == {"runnable": 2, "low_memory": 0, "compilable": 0, "incompatible": 22}
    assert result["gpus_seen"] == 1
    first = result["profiles"][0]
    assert first["name"] == "vllm-tp1-pp1" and first["section"] == "runnable"
    assert first["id"] == "d655bc3a760b0d20b2ce2e638bb8212015e1a564bdcdc6f1642fdc4d9619f000"
    assert first["requires_gb"] == 8 and first["lora_group"] is False
    lora = result["profiles"][1]
    assert lora["name"] == "vllm-tp1-pp1-feat_lora" and lora["lora_group"] is True
    names = {p["name"] for p in result["profiles"]}
    assert "vllm-tp2-pp1" in names and "vllm-tp8-pp4-feat_lora" in names


def test_the_fixture_is_the_recorded_text_without_the_banner_or_an_address() -> None:
    assert LISTING.startswith("SYSTEM INFO\n")
    assert "@" not in LISTING and "NVIDIA CORPORATION" not in LISTING
    assert "/home/" not in LISTING and "/tmp/" not in LISTING


@pytest.mark.parametrize(
    ("inputs", "expected"),
    [
        ({"model_profile": "vllm-tp1-pp1"}, "compatible"),
        ({"model_profile": "vllm-tp1-pp1-feat_lora"}, "compatible"),
        ({"model_profile": "vllm-tp2-pp1"}, "incompatible"),  # more GPUs than the listing saw
        ({"model_profile": "vllm-tp8-pp4"}, "incompatible"),
        ({"model_profile": "vllm-tp1-pp1-0123abcd"}, "not_listed"),
        ({"model_profile": "vllm-bf16-tp1-pp1"}, "not_listed"),
        ({"model_profile": "d655bc3a760b0d20b2ce2e638bb8212015e1a564bdcdc6f1642fdc4d9619f000"}, "compatible"),
        ({"model_profile": "0010974da01a56d5542f40fb325762c2a0f4c32227487e0ac9fe84f4b21dc882"}, "incompatible"),
        ({"model_profile": "f" * 64}, "not_listed"),
        # mode args: the tp, pp and LoRA of the arguments against the tags of the names
        ({"extra_args": "--tensor-parallel-size 1"}, "compatible"),
        ({"extra_args": "--tensor-parallel-size 2"}, "incompatible"),
        ({"extra_args": "--tensor-parallel-size 1 --enable-lora"}, "compatible"),
        ({"env": {"NIM_TENSOR_PARALLEL_SIZE": "4"}}, "incompatible"),
        ({}, "compatible"),  # one GPU, TP 1 implied
    ],
)
def test_the_status_of_a_pin_in_the_recorded_listing(inputs: dict[str, Any], expected: str) -> None:
    assert status(inputs) == expected


def test_a_pinned_name_matches_exactly_never_by_prefix() -> None:
    assert status({"model_profile": "vllm-tp1"}) == "not_listed"
    assert status({"model_profile": "tp1-pp1"}) == "not_listed"


def test_the_incompatible_result_blocks_and_names_what_the_nim_said() -> None:
    result = profiles.classify(parsed(), {"model_profile": "vllm-tp2-pp1"})
    assert "vllm-tp2-pp1 is listed as incompatible" in result["detail"]
    assert result["matched"].startswith("- 0010974d")


def listing_of(section: str, line: str) -> str:
    return f"MODEL PROFILES\n{section}\n  {line}\n"


def test_the_low_memory_section_carries_the_nims_own_hint() -> None:
    text = listing_of(
        "- Compatible with system but low memory:",
        f"- {ID} (vllm-tp1-pp1) [requires >=8 GB/gpu, try --max-model-len=24320 to reduce to >=6 GB/gpu]",
    )
    result = profiles.classify(parsed(text), {"model_profile": "vllm-tp1-pp1"})
    assert result["status"] == "low_memory" and result["suggested_max_model_len"] == 24320
    assert "--max-model-len=24320" in result["detail"]


def test_a_compilable_profile_is_unparsed_never_a_pass() -> None:
    text = listing_of(
        "- Compilable to TRT-LLM using just-in-time compilation of HF models to TRTLLM engines:",
        f"- {ID} (vllm-tp1-pp1) [requires >=8 GB/gpu]",
    )
    assert status({"model_profile": "vllm-tp1-pp1"}, text) == "unparsed"


def test_the_runnable_section_wins_when_a_name_is_listed_twice() -> None:
    text = (
        "MODEL PROFILES\n- Incompatible with system:\n"
        f"  - {ID} (vllm-tp1-pp1) [requires >=8 GB/gpu]\n"
        "- Compatible with system and runnable:\n"
        f"  - {ID} (vllm-tp1-pp1) [requires >=8 GB/gpu]\n"
    )
    assert status({"model_profile": "vllm-tp1-pp1"}, text) == "compatible"


@pytest.mark.parametrize(
    "text",
    [
        "",
        "nothing to see\n",
        "MODEL PROFILES\n- Compatible with system and runnable: <None>\n",
        "MODEL PROFILES\n- Compatible with system and runnable:\n  - not a profile line\n",
        "- Compatible with system and runnable:\n  - " + ID + " (vllm-tp1-pp1) [requires >= lots GB/gpu]\n",
        "- Compatible with system and runnable:\n  - " + ID + " (vllm-tp1-pp1) [requires >=8 GB/gpu, try --max-model-len=NaN]\n",
        "- Compatible with system and runnable:\n  - " + ID + " (vllm-tp1-pp1)\n",
        "\x00\x01 binary \ufffd" * 50,
    ],
)
def test_an_odd_listing_never_crashes_and_never_blocks_by_itself(text: str) -> None:
    result = profiles.classify(parsed(text), {"model_profile": "vllm-tp1-pp1"})
    assert result["status"] in ("unparsed", "compatible", "not_listed")
    if not parsed(text)["profiles"]:
        assert result["status"] == "unparsed"


def test_the_two_public_doc_shapes_give_not_listed_or_unparsed_never_a_crash() -> None:
    bf16 = listing_of("- Compatible with system and runnable:", f"- {ID} (vllm-bf16-tp1-pp1)")
    hashed = listing_of("- Compatible with system and runnable:", f"- {ID} (vllm-tp1-pp1-0123abcd)")
    pinned = {"model_profile": "vllm-tp1-pp1"}
    assert status(pinned, bf16) == "not_listed" and status(pinned, hashed) == "not_listed"
    # mode args reads the tags: both shapes carry tp1 and pp1
    assert status({"extra_args": "--tensor-parallel-size 1"}, bf16) == "compatible"
    assert status({"extra_args": "--tensor-parallel-size 1"}, hashed) == "compatible"
    untagged = listing_of("- Compatible with system and runnable:", f"- {ID} (default)")
    assert status({"extra_args": "--tensor-parallel-size 1"}, untagged) == "unparsed"


# --- the listing step ---------------------------------------------------------------------------


def call(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, dict[str, Any]]:
    code = 0
    try:
        profiles.main(list(argv))
    except SystemExit as exit_info:
        code = int(exit_info.code or 0)
    payload = json.loads(capsys.readouterr().out)
    assert_contract(payload)
    return code, payload


class FakeDocker:
    """A docker on PATH that logs its argv and answers like the real one would."""

    def __init__(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, text: str = LISTING) -> None:
        self.dir = tmp_path / "fakebin"
        self.log = tmp_path / "docker.log"
        self.mark = tmp_path / "image-present"
        self.listing = tmp_path / "listing.txt"
        self.listing.write_text(text)
        self.write()
        monkeypatch.setenv("PATH", f"{self.dir}{os.pathsep}{os.environ['PATH']}")

    def write(self, pull_sleep: float = 0, run_sleep: float = 0, run_code: int = 0) -> None:
        body = f"""
echo "$@" >> '{self.log}'
case "$1" in
  image) [ -f '{self.mark}' ] && exit 0 || exit 1;;
  pull) sleep {pull_sleep}; touch '{self.mark}'; exit 0;;
  rm) exit 0;;
  run) sleep {run_sleep}; cat '{self.listing}'; exit {run_code};;
esac
exit 0
"""
        fake_tool(self.dir, "docker", body)

    def present(self) -> None:
        self.mark.write_text("")

    def calls(self) -> list[str]:
        return self.log.read_text().splitlines() if self.log.exists() else []

    def verbs(self) -> list[str]:
        out = []
        for line in self.calls():
            words = line.split()
            out.append(" ".join(words[:2]) if words[0] in ("image",) else words[0])
        return out


@pytest.fixture
def docker(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> FakeDocker:
    return FakeDocker(tmp_path, monkeypatch)


def a_run(values: dict[str, Any] | None = None, state: str = "validate") -> dict[str, Any]:
    return make_run({**VALUES, **(values or {})}, target="docker", state=state)


def run_listing(capsys: pytest.CaptureFixture[str], run: str = "run1") -> tuple[int, dict[str, Any]]:
    _, payload = call(capsys, "command", "--run", run)
    return call(capsys, "run", "--run", run, "--token", payload["facts"]["token"])


def test_command_shows_the_exact_argv_what_it_does_and_a_token(capsys: pytest.CaptureFixture[str]) -> None:
    a_run()
    code, payload = call(capsys, "command", "--run", "run1")
    assert code == 0 and payload["next"] == "ask_user"
    facts = payload["facts"]
    argv = facts["argv"]
    assert argv[:5] == ["docker", "run", "--rm", "--name", "nim-deploy-listing-run1"]
    assert "-d" not in argv and "-p" not in argv and "--restart" not in argv
    assert argv[argv.index("--gpus") + 1] == '"device=0"'
    assert argv[argv.index("-u") + 1] == f"{os.getuid()}:0"
    assert "--shm-size=8g" in argv
    assert argv[-2:] == [IMAGE, "list-model-profiles"]
    assert "NIM_MODEL_PATH=hf://Qwen/Qwen3-0.6B" in argv
    cache = argv[argv.index("-v") + 1]
    assert cache.endswith("/listing-cache:/opt/nim/.cache") and "run1" in cache
    assert facts["credentials"] == [] and "-e" in argv and "NGC_API_KEY" not in argv
    assert len(facts["token"]) == 8 and facts["token"] in facts["run_command"]
    assert "11.4 GB" in facts["what_it_does"] and "480" in facts["what_it_does"]
    assert facts["registry"] == "nvcr.io" and facts["warnings"] == []
    assert "never type it yourself" in facts["instruction"]


def test_command_warns_about_an_image_outside_the_nvidia_registry(capsys: pytest.CaptureFixture[str]) -> None:
    a_run({"image": "registry.example/mirror/vllm-model-free-nim:2.1.7"})
    _, payload = call(capsys, "command", "--run", "run1")
    assert payload["facts"]["registry"] == "registry.example"
    assert "not under nvcr.io/nim/" in payload["facts"]["warnings"][0]


def test_credentials_go_by_name_and_only_where_needed(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    a_run({"pass_hf_token": "true"})
    _, payload = call(capsys, "command", "--run", "run1")
    argv = payload["facts"]["argv"]
    assert payload["facts"]["credentials"] == ["HF_TOKEN"]
    assert ["-e", "HF_TOKEN"] == argv[argv.index("HF_TOKEN") - 1 : argv.index("HF_TOKEN") + 1]
    assert not any("=" in item and item.startswith("HF_TOKEN") for item in argv)
    a_run({"model_path": "ngc://org/team/model:1.0", "pass_hf_token": "true"})
    _, payload = call(capsys, "command", "--run", "run1")
    assert payload["facts"]["credentials"] == ["HF_TOKEN", "NGC_API_KEY"]
    folder = tmp_path / "acme-7b"
    folder.mkdir()
    (folder / "config.json").write_text("{}")
    a_run({"model_path": str(folder)})
    _, payload = call(capsys, "command", "--run", "run1")
    argv = payload["facts"]["argv"]
    assert payload["facts"]["credentials"] == []
    mount = argv.index(f"{folder.resolve()}:{folder.resolve()}:ro")
    assert argv[mount - 1] == "-v"  # only the model, read-only, after the private cache


def test_the_child_environment_holds_only_what_the_listing_needs(monkeypatch: pytest.MonkeyPatch) -> None:
    for name, value in (("HF_TOKEN", "x" * 12), ("OTHER_SECRET", "y"), ("DOCKER_HOST", "unix:///d.sock")):
        monkeypatch.setenv(name, value)
    env = profiles.child_env(["HF_TOKEN"])
    assert set(env) <= {"PATH", "HOME", "DOCKER_HOST", "DOCKER_CONFIG", "DOCKER_CONTEXT", "HF_TOKEN"}
    assert "OTHER_SECRET" not in env and env["HF_TOKEN"] == "x" * 12
    assert "HF_TOKEN" not in profiles.child_env([])


def test_a_listing_runs_after_the_pull_and_records_only_the_check(
    capsys: pytest.CaptureFixture[str], docker: FakeDocker
) -> None:
    a_run()
    code, payload = run_listing(capsys)
    assert code == 0, payload
    # the image was absent: inspect, pull, then (clean up a leftover) and run, in that order
    assert docker.verbs() == ["image inspect", "pull", "rm", "run"]
    assert payload["facts"]["fit_check"]["status"] == "compatible"
    assert payload["facts"]["fit_check"]["gpu_count_seen"] == 1
    assert payload["facts"]["profiles_listed"] == 24 and payload["facts"]["matched_line"]
    record = nd.load_state("run1")["fit_check"]
    assert set(record) == {
        "status", "source", "detail", "suggested_max_model_len", "gpu_count_seen",
        "basis_sha256", "checked_at", "confirmed", "file_sha256",
    }  # fmt: skip
    assert record["source"] == "list-model-profiles" and record["confirmed"] is True
    saved = (nd.run_dir("run1") / "state.json").read_text()
    assert "Free GPUs" not in saved and "d655bc3a" not in saved  # the raw listing is not stored
    assert not (nd.run_dir("run1") / "listing-cache").exists()  # the private cache is removed
    ran = next(line for line in docker.calls() if line.startswith("run "))
    assert "list-model-profiles" in ran and "-d " not in ran


def test_a_present_image_is_not_pulled(capsys: pytest.CaptureFixture[str], docker: FakeDocker) -> None:
    a_run()
    docker.present()
    code, _ = run_listing(capsys)
    assert code == 0 and "pull" not in docker.verbs()


def test_a_pull_that_passes_its_limit_says_to_repeat_the_same_command(
    capsys: pytest.CaptureFixture[str], docker: FakeDocker, monkeypatch: pytest.MonkeyPatch
) -> None:
    a_run()
    docker.write(pull_sleep=5)
    monkeypatch.setattr(profiles, "PULL_SECONDS", 0.3)
    code, payload = run_listing(capsys)
    assert code == 3 and payload["errors"][0]["code"] == "pull_in_progress"
    assert "profiles.py" in payload["errors"][0]["fix"] and "--token" in payload["errors"][0]["fix"]
    assert "run" not in docker.verbs()  # no listing before the image is there
    assert "fit_check" not in nd.load_state("run1")


def test_an_incompatible_pin_stops_the_run_with_the_nims_own_words(
    capsys: pytest.CaptureFixture[str], docker: FakeDocker
) -> None:
    a_run({"model_profile": "vllm-tp2-pp1", "gpus": "device=0,1"})
    code, payload = run_listing(capsys)
    assert (code, payload["errors"][0]["code"]) == (3, "model_does_not_fit")
    assert "incompatible" in payload["errors"][0]["message"]
    assert nd.load_state("run1")["fit_check"]["status"] == "incompatible"


def test_an_unlisted_name_is_profile_not_listed(capsys: pytest.CaptureFixture[str], docker: FakeDocker) -> None:
    a_run({"model_profile": "vllm-bf16-tp1-pp1"})
    code, payload = run_listing(capsys)
    assert (code, payload["errors"][0]["code"]) == (3, "profile_not_listed")
    assert "set model_profile=NAME" in payload["errors"][0]["fix"]


def test_a_blocked_listing_in_approve_moves_the_run_back_to_render(
    capsys: pytest.CaptureFixture[str], docker: FakeDocker
) -> None:
    a_run({"model_profile": "vllm-tp2-pp1"}, state="approve")
    code, payload = run_listing(capsys)
    assert code == 3 and payload["errors"][0]["code"] == "model_does_not_fit"
    assert nd.load_state("run1")["state"] == "render"


def test_a_failed_listing_is_listing_failed_without_an_address(
    capsys: pytest.CaptureFixture[str], docker: FakeDocker
) -> None:
    a_run()
    docker.present()
    docker.listing.write_text("ERROR something broke, contact " + MAIL + "\n")
    docker.write(run_code=1)
    code, payload = run_listing(capsys)
    assert (code, payload["errors"][0]["code"]) == (4, "listing_failed")
    assert "exited with code 1" in payload["errors"][0]["message"]
    assert MAIL not in json.dumps(payload) and "something broke" in json.dumps(payload)


def test_a_listing_that_times_out_removes_its_container(
    capsys: pytest.CaptureFixture[str], docker: FakeDocker, monkeypatch: pytest.MonkeyPatch
) -> None:
    a_run()
    docker.present()
    docker.write(run_sleep=10)
    monkeypatch.setattr(profiles, "LISTING_SECONDS", 0.3)
    code, payload = run_listing(capsys)
    assert (code, payload["errors"][0]["code"]) == (4, "listing_failed")
    removed = [line for line in docker.calls() if line.startswith("rm -f nim-deploy-listing-run1")]
    assert len(removed) == 2  # before the run (a leftover) and after the timeout


def test_listing_token_binds_the_argv(
    capsys: pytest.CaptureFixture[str], docker: FakeDocker, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HF_TOKEN", "x" * 12)
    a_run()
    docker.present()
    _, payload = call(capsys, "command", "--run", "run1")
    token = payload["facts"]["token"]
    state = nd.load_state("run1")
    state["inputs"]["pass_hf_token"] = {"value": "yes", "source": "user"}  # a set after `command`
    nd.save_state(state)
    code, payload = call(capsys, "run", "--run", "run1", "--token", token)
    assert (code, payload["errors"][0]["code"]) == (3, "listing_token_mismatch")
    assert docker.calls() == []  # nothing ran
    _, fresh = call(capsys, "command", "--run", "run1")
    assert fresh["facts"]["token"] != token and fresh["facts"]["credentials"] == ["HF_TOKEN"]
    code, _ = call(capsys, "run", "--run", "run1", "--token", fresh["facts"]["token"])
    assert code == 0


def test_a_token_for_another_run_or_a_guess_is_refused(
    capsys: pytest.CaptureFixture[str], docker: FakeDocker
) -> None:
    a_run()
    code, payload = call(capsys, "run", "--run", "run1", "--token", "deadbeef")
    assert (code, payload["errors"][0]["code"]) == (3, "listing_token_mismatch")
    assert "profiles.py" in payload["errors"][0]["fix"] and docker.calls() == []


def test_a_key_the_run_names_but_the_shell_lacks_stops_before_docker(
    capsys: pytest.CaptureFixture[str], docker: FakeDocker, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("HF_TOKEN", raising=False)
    a_run({"pass_hf_token": "true"})
    code, payload = run_listing(capsys)
    assert (code, payload["errors"][0]["code"]) == (4, "listing_failed")
    assert "HF_TOKEN" in payload["errors"][0]["message"] and docker.calls() == []


def test_the_listing_is_for_a_model_free_docker_run_in_the_early_states(
    capsys: pytest.CaptureFixture[str], docker: FakeDocker
) -> None:
    make_run({**VALUES, "image": "nvcr.io/nim/meta/llama-3.1-8b-instruct:1.8", "model_free": "false"},
             target="docker", state="validate")  # fmt: skip
    code, payload = call(capsys, "command", "--run", "run1")
    assert (code, payload["errors"][0]["code"]) == (3, "wrong_target")
    make_run({**VALUES, "namespace": "ns"}, target="helm", state="validate")
    assert call(capsys, "command", "--run", "run1")[1]["errors"][0]["code"] == "wrong_target"
    a_run(state="apply")
    assert call(capsys, "command", "--run", "run1")[1]["errors"][0]["code"] == "wrong_state"
    a_run({"gpus": ""}, state="validate")
    assert call(capsys, "command", "--run", "run1")[1]["errors"][0]["code"] == "missing_input"


@pytest.mark.parametrize("which", ["missing", "system_link", "no_config"])
@pytest.mark.parametrize("step", ["command", "run"])
def test_the_listing_never_mounts_a_folder_the_run_would_refuse(
    capsys: pytest.CaptureFixture[str], docker: FakeDocker, tmp_path: Path, which: str, step: str
) -> None:
    folder = tmp_path / "model"
    if which == "system_link":
        folder.symlink_to("/etc")
    elif which == "no_config":
        folder.mkdir()
    a_run({"model_path": str(folder)})
    argv = ["command", "--run", "run1"] if step == "command" else ["run", "--run", "run1", "--token", "0" * 8]
    code, payload = call(capsys, *argv)
    assert code == 3 and not payload["ok"]
    codes = {"missing": "local_model_missing", "system_link": "model_source_invalid", "no_config": "local_model_no_config"}
    assert payload["errors"][0]["code"] == codes[which]
    assert docker.calls() == [] and not (which == "missing" and folder.exists())  # nothing ran, nothing created


def test_a_listing_the_user_ran_by_hand_is_recorded_as_a_file(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    a_run()
    saved = tmp_path / "listing.txt"
    saved.write_text(LISTING)
    code, payload = call(capsys, "check", "--run", "run1", "--file", str(saved))
    assert code == 0 and payload["facts"]["fit_check"]["source"] == "file"
    record = nd.load_state("run1")["fit_check"]
    assert record["file_sha256"] and record["detail"].startswith("supplied by the user, not run by the skill")
    code, payload = call(capsys, "check", "--run", "run1", "--file", str(tmp_path / "missing.txt"))
    assert (code, payload["errors"][0]["code"]) == (2, "bad_input")


def test_a_listing_file_is_read_up_to_one_mebibyte(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    a_run()
    big = tmp_path / "big.txt"
    big.write_text("x" * (profiles.READ_CAP + 5000))
    code, payload = call(capsys, "check", "--run", "run1", "--file", str(big))
    assert code == 0 and payload["facts"]["fit_check"]["status"] == "unparsed"


def test_the_check_goes_stale_when_an_input_changes(capsys: pytest.CaptureFixture[str], docker: FakeDocker) -> None:
    import nd_contract

    a_run()
    docker.present()
    run_listing(capsys)
    state = nd.load_state("run1")
    assert nd_contract.fit_view(state)["status"] == "compatible"
    state["inputs"]["gpus"] = {"value": "device=0,1", "source": "user"}
    assert nd_contract.fit_view(state)["status"] == "not_checked"
    assert "changed after the listing" in nd_contract.fit_view(state)["detail"]
