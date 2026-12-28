# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A model-free run through the scripts: render (Docker, Helm, Operator), the refusals and the fit
gate of validate, the approval summary, the mounts and folder checks, the image labels, and the
wait for a slow first start (profile check, early stop, budget). No network, no docker, no GPU."""

from __future__ import annotations

import json
import os
import subprocess
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import ModuleType
from typing import Any

import nd_common as nd
import nd_contract
import nextstep
import pytest
import render_docker
import render_k8s
import validate
import verify
from _testkit import (
    DOCKER_VALUES,
    FAKE_HF,
    FAKE_NVAPI,
    assert_contract,
    fake_tool,
    make_run,
    with_docs,
)
from _testkit import runs_home as runs_home
from runners import docker
from runners import imageinfo

pytestmark = pytest.mark.usefixtures("runs_home")

FREE = "nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.7"
RUN: dict[str, Any] = {
    "image": FREE,
    "model_path": "hf://Qwen/Qwen3-0.6B",
    "model_profile": "vllm-tp1-pp1",
    "gpus": "device=0",
    "model_free": "true",
}
INPUTS: dict[str, Any] = {
    "run_id": "r1", "name": "vllm-qwen", "port": "8000", "container_port": "8000", **RUN,
}  # fmt: skip
K8S: dict[str, Any] = {
    "run_id": "r1", "namespace": "ns", "context": "c", "name": "qwen", "ngc_secret": "ngc",
    "gpus": 1, "image": FREE, "model_path": "hf://Qwen/Qwen3-0.6B", "model_profile": "vllm-tp1-pp1",
}  # fmt: skip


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


def handoff_record(mode: str, profile: str | None) -> dict[str, Any]:
    """The hand-off block of a run state, as `handoff.build` records it."""
    return {"files": [], "warnings": [], "pending": [], "values": {}, "tuning": "not tuned",
            "measured_on": None,
            "profile": {"id": profile, "name": profile, "mode": mode, "chosen_in": "nim-select",
                        "pinned_as": "-e NIM_MODEL_PROFILE", "gpus_needed": 1}}  # fmt: skip


def docker_run(capsys: pytest.CaptureFixture[str], values: dict[str, Any], run: str = "run1") -> None:
    """A rendered Docker run with a fresh docs check, ready for validate."""
    make_run({"name": "vllm-qwen", "port": "8000", "container_port": "8000", **RUN, **values},
             target="docker", state="render", run_id=run)  # fmt: skip
    code, payload = call(capsys, render_docker, "--run", run)
    assert code == 0, payload
    with_docs(nd.load_state(run))


def check(capsys: pytest.CaptureFixture[str], run: str = "run1") -> tuple[int, dict[str, Any]]:
    return call(capsys, validate, "--run", run, "--offline")


# --- the Docker script -------------------------------------------------------------------------


def test_the_script_of_a_pinned_run_has_the_name_and_no_ngc_key() -> None:
    text = docker.render_text({**INPUTS, "extra_args": "--max-model-len 8192"})
    assert "  -e NIM_MODEL_PROFILE=vllm-tp1-pp1 \\" in text
    assert "--tensor-parallel-size" not in text  # the name is the pin
    assert text.rstrip().endswith("--max-model-len \\\n  8192")  # one argument per line
    assert "NGC_API_KEY" not in text and "--restart on-failure:3" in text
    assert '-u "$(id -u):0"' in text
    subprocess.run(["bash", "-n"], input=text, text=True, check=True)


def test_a_local_folder_is_mounted_read_only_at_the_same_path_with_a_guard(tmp_path: Path) -> None:
    folder = tmp_path / "models" / "acme-7b"
    folder.mkdir(parents=True)
    text = docker.render_text({**INPUTS, "model_path": str(folder)})
    real = os.path.realpath(folder)
    assert f"-v {real}:{real}:ro" in text
    guard = f"[ -d {real} ] || {{ echo 'model folder missing: {real}' >&2; exit 1; }}"
    assert guard in text and text.index(guard) < text.index("docker run -d")
    assert f"-e NIM_MODEL_PATH={folder}" in text
    subprocess.run(["bash", "-n"], input=text, text=True, check=True)


def test_a_mount_that_would_expose_credentials_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = tmp_path / "alice"
    (home / ".ssh").mkdir(parents=True)
    monkeypatch.setenv("HOME", str(home))
    with pytest.raises(nd.RenderError, match="cannot be mounted"):
        docker.render_text({**INPUTS, "cache_dir": str(home / ".ssh")})
    link = tmp_path / "innocent-name"  # a harmless-looking path that leads to a credential folder
    link.symlink_to(home / ".ssh")
    with pytest.raises(nd.RenderError, match="cannot be mounted"):
        docker.render_text({**INPUTS, "model_path": str(link)})
    assert docker.model_folder_errors({**INPUTS, "model_path": str(link)})[0]["code"] == "model_source_invalid"
    docker.render_text({**INPUTS, "cache_dir": str(home / ".cache" / "nim")})  # the default is fine


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"extra_args": "--config /x.yaml"}, "engine_arg_refused"),
        ({"extra_args": "--max_model_len 8192"}, "engine_arg_refused"),
        ({"extra_args": "--trust-remote-code"}, "engine_arg_refused"),
        ({"extra_args": "org/model --max-model-len 8"}, "engine_arg_refused"),
        ({"env": {"PYTHONPATH": "/x"}}, "env_refused"),
        ({"env": {"HF_ENDPOINT": "https://mirror.example"}}, "env_refused"),
        ({"model_path": "Qwen/Qwen3-0.6B"}, "model_source_invalid"),
        ({"model_path": "hf://org/model?token=x"}, "model_source_invalid"),
        ({"served_model_name": "bad name"}, "model_source_invalid"),
        ({"served_model_name": "a", "env": {"NIM_SERVED_MODEL_NAME": "b"}}, "model_input_duplicate"),
        ({"env": {"NIM_MODEL_PATH": "hf://o/m"}}, "model_input_duplicate"),
        ({"env": {"NIM_MODEL_PROFILE": "vllm-tp1-pp1"}}, "model_input_duplicate"),
        ({"extra_args": "--max-model-len 8192", "env": {"NIM_MAX_MODEL_LEN": "4096"}}, "model_input_duplicate"),
    ],
)
def test_a_refused_input_stops_the_render_with_its_own_code(
    capsys: pytest.CaptureFixture[str], change: dict[str, Any], code: str
) -> None:
    make_run({"name": "x", "port": "8000", "container_port": "8000", **RUN, **change}, target="docker")
    exit_code, payload = call(capsys, render_docker, "--run", "run1")
    assert exit_code != 0 and payload["errors"][0]["code"] == code, payload
    assert payload["errors"][0]["fix"]


def test_a_secret_in_a_value_never_reaches_a_message(capsys: pytest.CaptureFixture[str]) -> None:
    make_run({**RUN, "extra_args": f"--api-key={FAKE_HF}", "name": "x"}, target="docker")
    _, payload = call(capsys, render_docker, "--run", "run1")
    assert FAKE_HF not in json.dumps(payload)


def test_the_same_context_length_as_argument_and_env_keeps_the_argument() -> None:
    inputs = {**INPUTS, "extra_args": "--max-model-len 8192", "env": {"NIM_MAX_MODEL_LEN": "8192"}}
    text = docker.render_text(inputs)
    assert "--max-model-len \\\n  8192" in text and "NIM_MAX_MODEL_LEN" not in text


def test_a_catalog_image_is_never_checked_by_the_model_free_tables() -> None:
    catalog = {**DOCKER_VALUES, "model": None, "run_id": "r", "env": {"PYTHONPATH": "/x"}}
    assert "PYTHONPATH=/x" in docker.render_text(catalog)  # behaviour of a catalog run is unchanged


def test_the_defaults_of_a_model_free_run_are_the_source_not_the_image(runs_home: Path) -> None:
    found = docker.default_inputs({"image": FREE, "model_path": "hf://Qwen/Qwen3-0.6B"})
    assert "gpus" not in found  # a model-free run has no GPU default
    assert found["served_model_name"] == {"value": "Qwen/Qwen3-0.6B", "source": "default"}
    assert found["name"]["value"] == "vllm-qwen-qwen3-0-6b"
    other = docker.default_inputs({"image": FREE, "model_path": "hf://Org/Other-1B"})
    assert other["name"]["value"] != found["name"]["value"]  # a second model does not collide
    assert docker.default_inputs({"image": "nvcr.io/nim/meta/llama-3.1-8b-instruct:1.8"})["gpus"]["value"] == "all"
    assert docker.missing_inputs({"image": FREE}) == ["model_path", "gpus"]
    assert docker.missing_inputs({"image": FREE, "model_path": "hf://o/m", "gpus": "1"}) == []


# --- the validation: pin, source and the fit gate ------------------------------------------------


def test_validate_stops_for_the_listing_step_before_anything_else(
    capsys: pytest.CaptureFixture[str],
) -> None:
    docker_run(capsys, {})
    code, payload = check(capsys)
    assert (code, payload["next"]) == (3, "fit_listing")
    assert payload["errors"][0]["code"] == "fit_listing_required"
    assert "profiles.py command --run run1" in payload["facts"]["next_command"]
    assert nd.load_state("run1")["state"] == "validate"  # no render visit is spent


def test_skipping_the_listing_is_the_users_word_and_shows_in_the_summary(
    capsys: pytest.CaptureFixture[str],
) -> None:
    docker_run(capsys, {"skip_fit_listing": "yes"})
    code, payload = check(capsys)
    assert code == 0 and payload["next"] == "ask_user", payload
    block = nextstep.approval_summary(nd.load_state("run1"))["model_free"]
    assert block["skip_fit_listing"] is True and block["fit"]["status"] == "skipped"
    assert "fit check skipped by the user" in block["warnings"]


@pytest.mark.parametrize(
    ("status", "code"), [("incompatible", "model_does_not_fit"), ("not_listed", "profile_not_listed")]
)
def test_a_blocking_listing_result_stops_validate(
    capsys: pytest.CaptureFixture[str], status: str, code: str
) -> None:
    import nd_contract

    docker_run(capsys, {})
    state = nd.load_state("run1")
    state["fit_check"] = {"status": status, "source": "list-model-profiles", "detail": "from the NIM",
                          "basis_sha256": nd_contract.fit_basis(nd.run_inputs(state))}  # fmt: skip
    nd.save_state(state)
    exit_code, payload = check(capsys)
    assert (exit_code, payload["errors"][0]["code"]) == (3, code)


def record_fit_check(status: str, run: str = "run1") -> None:
    state = nd.load_state(run)
    state["fit_check"] = {"status": status, "source": "list-model-profiles", "detail": "from the NIM",
                          "basis_sha256": nd_contract.fit_basis(nd.run_inputs(state))}  # fmt: skip
    nd.save_state(state)


@pytest.mark.parametrize(
    ("status", "code"), [("incompatible", "model_does_not_fit"), ("not_listed", "profile_not_listed")]
)
def test_approve_refuses_a_blocking_fit_even_when_the_run_stayed_in_approve(
    capsys: pytest.CaptureFixture[str], status: str, code: str
) -> None:
    import nimdeploy

    docker_run(capsys, {})
    record_fit_check("compatible")
    exit_code, payload = check(capsys)
    assert exit_code == 0 and nd.load_state("run1")["state"] == "approve", payload
    token = payload["facts"]["token"]
    # the state a failed recovery transition leaves behind: still approve, fit now blocking
    record_fit_check(status)
    code_, refused = call(capsys, nimdeploy, "approve", "run1", "--token", token)
    assert (code_, refused["errors"][0]["code"]) == (nd.EXIT_PRECONDITION, code), refused
    assert nd.load_state("run1")["state"] == "approve"
    record_fit_check("compatible")  # a compatible fit stays approvable
    code_, ok = call(capsys, nimdeploy, "approve", "run1", "--token", token)
    assert (code_, ok["state"]) == (0, "apply"), ok


def test_an_env_change_after_the_fit_check_makes_the_check_stale(capsys: pytest.CaptureFixture[str]) -> None:
    docker_run(capsys, {"env": {"NIM_MAX_MODEL_LEN": "2048"}})
    record_fit_check("compatible")
    state = nd.load_state("run1")
    assert nd_contract.fit_view(state)["status"] == "compatible"
    state["inputs"]["env"]["value"] = {"NIM_MAX_MODEL_LEN": "8192"}
    assert nd_contract.fit_view(state)["status"] == "not_checked"
    state["inputs"]["env"]["value"] = {"NIM_MAX_MODEL_LEN": "2048"}
    assert nd_contract.fit_view(state)["status"] == "compatible"  # unchanged inputs keep the check


@pytest.mark.parametrize("status", ["compatible", "low_memory", "unparsed"])
def test_a_compatible_or_warning_listing_result_lets_validate_pass(
    capsys: pytest.CaptureFixture[str], status: str
) -> None:
    import nd_contract

    docker_run(capsys, {})
    state = nd.load_state("run1")
    state["fit_check"] = {"status": status, "source": "list-model-profiles", "detail": "d",
                          "suggested_max_model_len": 24320, "gpu_count_seen": 2,
                          "basis_sha256": nd_contract.fit_basis(nd.run_inputs(state))}  # fmt: skip
    nd.save_state(state)
    code, payload = check(capsys)
    assert code == 0, payload
    block = nextstep.approval_summary(nd.load_state("run1"))["model_free"]
    assert block["fit"]["status"] == status
    assert any("listing saw 2 GPU" in w for w in block["warnings"])
    if status == "low_memory":
        assert any("--max-model-len=24320" in w for w in block["warnings"])


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"model_profile": "vllm-tp2-pp1"}, "parallel_size_mismatch"),  # one GPU named
        ({"model_profile": "vllm-tp3-pp1", "gpus": "device=0,1,2"}, "parallel_size_unsupported"),
        ({"model_profile": "", "gpus": "device=0,1"}, "engine_not_pinned"),
        ({"model_profile": "vllm-tp1-pp1", "extra_args": "--tensor-parallel-size 2"}, "parallel_size_mismatch"),
        ({"image": "nvcr.io/nim/nvidia/model-free-nim:2.0.13"}, "model_free_end_of_support"),
        ({"model_path": "s3://bucket/model"}, "model_source_credentials_unsupported"),
        ({"model_path": "gs://bucket/model"}, "model_source_credentials_unsupported"),
    ],
)
def test_validate_refuses_what_the_tables_forbid(
    capsys: pytest.CaptureFixture[str], change: dict[str, Any], code: str
) -> None:
    docker_run(capsys, {"skip_fit_listing": "yes", **{k: v for k, v in change.items() if v != ""}})
    if change.get("model_profile") == "":
        state = nd.load_state("run1")
        state["inputs"].pop("model_profile", None)
        nd.save_state(state)
    exit_code, payload = check(capsys)
    assert exit_code == 3 and payload["errors"][0]["code"] == code, payload


def test_a_handoff_without_the_pin_is_profile_not_pinned_and_a_mode_args_one_is_not(
    capsys: pytest.CaptureFixture[str],
) -> None:
    docker_run(capsys, {"skip_fit_listing": "yes", "model_profile": ""})  # an empty value is no value
    state = nd.load_state("run1")
    state["handoff"] = handoff_record("pinned", None)
    nd.save_state(state)
    code, payload = check(capsys)
    assert payload["errors"][0]["code"] == "profile_not_pinned"
    state = nd.load_state("run1")  # a failed validate sent the run back to render: change the saved copy
    state["state"] = "validate"
    state["handoff"]["profile"]["mode"] = "args"
    nd.save_state(state)
    code, payload = check(capsys)
    assert code == 0, payload  # exactly one GPU: tensor parallel 1 is implied


def test_a_symlinked_model_folder_is_mounted_at_the_path_that_nim_model_path_names(tmp_path: Path) -> None:
    real = tmp_path / "real-checkpoint"
    real.mkdir()
    (real / "config.json").write_text("{}")
    link = tmp_path / "current"
    link.symlink_to(real)
    text = docker.render_text({**INPUTS, "model_path": str(link)})
    assert f"-e NIM_MODEL_PATH={link} " in text.replace("\\\n", " ")  # the path as the user wrote it
    assert f"-v {real}:{link}:ro" in text  # the real folder on the host, that same path in the container


def test_a_folder_that_leaves_itself_or_is_unreadable_is_refused_before_the_start(tmp_path: Path) -> None:
    folder = tmp_path / "m"
    folder.mkdir()
    inputs = {**RUN, "model_path": str(folder)}

    def code() -> str | None:
        errors = docker.model_folder_errors(inputs)
        return errors[0]["code"] if errors else None

    assert code() == "local_model_no_config"
    (folder / "config.json").write_text("{}")
    assert code() is None
    outside = tmp_path / "blob"
    outside.write_text("x")
    (folder / "weights.bin").symlink_to(outside)
    assert code() == "local_model_symlink_escape"
    errors = docker.model_folder_errors(inputs)
    assert "cp -L" in errors[0]["fix"] and "huggingface-cli" in errors[0]["fix"]
    assert docker.model_folder_errors({**RUN, "model_path": str(tmp_path / "missing")})[0]["code"] == "local_model_missing"
    assert docker.model_folder_errors({**RUN, "model_path": "hf://o/m"}) == []  # not a folder
    assert docker.model_folder_errors({"image": "x/y:1", "model_path": str(folder)}) == []  # not model-free


# --- the approval summary ----------------------------------------------------------------------


def test_the_summary_of_a_pinned_hf_run(capsys: pytest.CaptureFixture[str]) -> None:
    docker_run(capsys, {"skip_fit_listing": "yes", "extra_args": "--max-model-len 8192 --swap-space 4",
                        "env": {"MY_FLAG": "1", "HTTPS_PROXY": "http://proxy.example.com:3128"}})  # fmt: skip
    check(capsys)
    summary = nextstep.approval_summary(nd.load_state("run1"))
    assert summary["family"] == {"value": "llm", "source": "default"}
    assert summary["profile_mode"] == "pinned" and summary["mounts"][0]["role"] == "cache"
    assert summary["mounts"][0]["host_path"].endswith(".cache/nim")
    assert summary["credentials"] == {"required": [], "any_of": [], "optional": []}
    assert summary["startup"] == {"timeout_min": 60, "source": "default", "chunk_s": 480}
    block = summary["model_free"]
    assert block["engine"] == "vllm" and block["model_source_kind"] == "hf"
    assert block["revision"] == "not pinned (main)"
    assert block["served_model_name"] == "Qwen/Qwen3-0.6B" and block["served_model_name_source"] == "default"
    assert block["pin"] == {"mode": "pinned", "profile": "vllm-tp1-pp1", "via": "env NIM_MODEL_PROFILE",
                            "tp": 1, "pp": 1, "lora": False}  # fmt: skip
    assert block["engine_args"] == ["--max-model-len", "8192", "--swap-space", "4"]
    assert block["env_unreviewed"] == ["MY_FLAG"]
    assert "unreviewed engine argument: --swap-space" in block["warnings"]
    assert not any("--max-model-len" in w and "unreviewed" in w for w in block["warnings"])
    assert any("proxy variables" in w for w in block["warnings"])
    assert block["trust_remote_code"] is False and "downloads the model" in block["first_start"]
    state = nd.load_state("run1")
    assert {"model_path", "extra_args", "confirm_remote_code"} <= set(nd.approval_bindings(state))


def test_the_summary_of_a_local_run_names_what_the_container_can_read(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    folder = tmp_path / "acme-7b"
    folder.mkdir()
    (folder / "config.json").write_text("{}")
    (folder / "w.safetensors").write_bytes(b"0" * 1000)
    docker_run(capsys, {"skip_fit_listing": "yes", "model_path": str(folder)})
    summary = nextstep.approval_summary(nd.load_state("run1"))
    model = next(m for m in summary["mounts"] if m["role"] == "model")
    assert model["mode"] == "ro" and "the container can read everything under" in model["note"]
    assert "2 files" in model["note"]
    assert summary["startup"]["timeout_min"] == 20 and summary["model_free"]["model_source_kind"] == "local"
    assert "reads the model from the mounted folder" in summary["model_free"]["first_start"]


def test_the_summary_says_when_a_key_is_needed_by_name_only(capsys: pytest.CaptureFixture[str]) -> None:
    docker_run(capsys, {"skip_fit_listing": "yes", "model_path": "ngc://org/team/m:1", "pass_hf_token": "true"})
    summary = nextstep.approval_summary(nd.load_state("run1"))
    assert summary["credentials"] == {"required": ["NGC_API_KEY"], "any_of": [], "optional": ["HF_TOKEN"]}
    assert FAKE_NVAPI not in json.dumps(summary)


def test_remote_code_is_a_red_line_warning_that_names_what_the_container_holds(
    capsys: pytest.CaptureFixture[str],
) -> None:
    sha = "0123456789abcdef0123456789abcdef01234567"
    docker_run(capsys, {"skip_fit_listing": "yes", "model_path": f"hf://org/model:{sha}",
                        "extra_args": "--trust-remote-code", "confirm_remote_code": "yes",
                        "pass_hf_token": "true"})  # fmt: skip
    block = nextstep.approval_summary(nd.load_state("run1"))["model_free"]
    assert block["trust_remote_code"] is True
    assert "runs code from the model repository inside a container that holds HF_TOKEN" in block["warnings"]
    assert block["revision"] == f"revision {sha}"
    assert not any("NGC_API_KEY" in w for w in block["warnings"])  # not an ngc source


@pytest.mark.parametrize("flag", ["--trust-remote-code=true", "--trust-remote-code=True"])
def test_every_spelling_of_the_remote_code_flag_gets_the_red_line_warning(
    capsys: pytest.CaptureFixture[str], flag: str
) -> None:
    sha = "0123456789abcdef0123456789abcdef01234567"
    docker_run(capsys, {"skip_fit_listing": "yes", "model_path": f"hf://org/model:{sha}",
                        "extra_args": f"{flag} --max-model-len 4096", "confirm_remote_code": "yes"})  # fmt: skip
    block = nextstep.approval_summary(nd.load_state("run1"))["model_free"]
    assert block["trust_remote_code"] is True
    assert "runs code from the model repository inside a container" in block["warnings"]


def test_the_remote_code_warning_names_a_token_only_when_one_is_passed(
    capsys: pytest.CaptureFixture[str],
) -> None:
    sha = "0123456789abcdef0123456789abcdef01234567"
    docker_run(capsys, {"skip_fit_listing": "yes", "model_path": f"hf://org/model:{sha}",
                        "extra_args": "--trust-remote-code", "confirm_remote_code": "yes",
                        "pass_hf_token": "no"})  # fmt: skip
    warnings = nextstep.approval_summary(nd.load_state("run1"))["model_free"]["warnings"]
    assert "runs code from the model repository inside a container" in warnings  # no "that holds HF_TOKEN"


def test_a_docs_check_that_skipped_the_model_free_page_is_a_warning(
    capsys: pytest.CaptureFixture[str],
) -> None:
    docker_run(capsys, {"skip_fit_listing": "yes"})
    warning = nextstep.approval_summary(nd.load_state("run1"))["docs_warning"]
    assert "did not read the model-free page" in warning
    base = "https://docs.nvidia.com/nim/large-language-models/latest/"
    with_docs(nd.load_state("run1"), doc_version="2.1.7",
              urls=[base + "get-started/quickstart.html", base + "deployment/model-free-nim.html"])  # fmt: skip
    assert nextstep.approval_summary(nd.load_state("run1"))["docs_warning"] == ""
    make_run({**DOCKER_VALUES}, target="docker", state="render", run_id="run2")
    with_docs(nd.load_state("run2"))
    catalog = nextstep.approval_summary(nd.load_state("run2"))["docs_warning"]
    assert "model-free page" not in catalog  # a catalog run is never asked for that page


def test_a_catalog_summary_has_no_model_free_block_and_says_the_nim_chooses(
    capsys: pytest.CaptureFixture[str],
) -> None:
    make_run({**DOCKER_VALUES}, target="docker", state="render")
    summary = nextstep.approval_summary(nd.load_state("run1"))
    assert "model_free" not in summary and summary["profile_mode"] == "automatic"
    assert summary["profile_note"] == "no profile is pinned: the NIM chooses"
    assert summary["credentials"]["required"] == ["NGC_API_KEY"]
    assert summary["startup"] == {"timeout_min": None, "source": "default", "chunk_s": None}


def test_gpus_all_with_a_pin_and_sglang_warn(capsys: pytest.CaptureFixture[str]) -> None:
    docker_run(capsys, {"skip_fit_listing": "yes", "gpus": "all",
                        "image": "nvcr.io/nim/nvidia/sglang-model-free-nim:2.1.7"})  # fmt: skip
    warnings = nextstep.approval_summary(nd.load_state("run1"))["model_free"]["warnings"]
    assert any("gpus=all" in w for w in warnings)
    assert any("SGLang start not verified" in w for w in warnings)


# --- Kubernetes ----------------------------------------------------------------------------------


def test_helm_pins_the_name_by_env_and_sets_the_served_name() -> None:
    values, _ = render_k8s.render_helm({**K8S, "served_model_name": "qwen3", "extra_args": "--max-model-len 8192"})
    env = {item["name"]: item["value"] for item in values["env"]}
    assert env["NIM_MODEL_PROFILE"] == "vllm-tp1-pp1" and env["NIM_SERVED_MODEL_NAME"] == "qwen3"
    assert values["model"]["modelPath"] == "hf://Qwen/Qwen3-0.6B"


def test_the_operator_run_has_one_service_no_cache_env_pin_and_a_probe_from_the_budget() -> None:
    documents = render_k8s.render_operator(K8S)
    assert [d["kind"] for d in documents] == ["NIMService"]
    spec = documents[0]["spec"]
    env = {item["name"]: item["value"] for item in spec["env"]}
    assert env["NIM_MODEL_PROFILE"] == "vllm-tp1-pp1" and env["NIM_MODEL_PATH"] == "hf://Qwen/Qwen3-0.6B"
    assert spec["startupProbe"]["probe"]["failureThreshold"] == 360  # 60 minutes x 6
    longer = render_k8s.render_operator({**K8S, "startup_timeout_min": "90"})[0]["spec"]
    assert longer["startupProbe"]["probe"]["failureThreshold"] == 540
    explicit = render_k8s.render_operator({**K8S, "startup_failure_threshold": 77})[0]["spec"]
    assert explicit["startupProbe"]["probe"]["failureThreshold"] == 77
    catalog = {**K8S, "image": "nvcr.io/nim/meta/llama-3.1-8b-instruct:1.8", "model": "meta/llama-3.1-8b-instruct"}
    catalog.pop("model_path")
    assert render_k8s.render_operator(catalog)[-1]["spec"]["startupProbe"]["probe"]["failureThreshold"] == 120


def test_mode_args_renders_the_parallel_sizes_as_env_not_as_arguments() -> None:
    inputs = {**K8S, "gpus": 2, "extra_args": "--tensor-parallel-size 2 --max-num-seqs 8"}
    inputs.pop("model_profile")
    spec = render_k8s.render_operator(inputs)[0]["spec"]
    env = {item["name"]: item["value"] for item in spec["env"]}
    assert env["NIM_TENSOR_PARALLEL_SIZE"] == "2" and env["NIM_PIPELINE_PARALLEL_SIZE"] == "1"
    assert spec["args"] == ["--max-num-seqs", "8"]  # a value is never rendered twice
    values, _ = render_k8s.render_helm(inputs)
    assert "--tensor-parallel-size" not in json.dumps(values)


@pytest.mark.parametrize("renderer", [render_k8s.render_helm, render_k8s.render_operator])
def test_kubernetes_refuses_a_local_folder_and_the_same_tables(renderer: Any) -> None:
    with pytest.raises(nd.RenderError) as raised:
        renderer({**K8S, "model_path": "/data/models/acme-7b"})
    assert raised.value.code == "local_model_unsupported_on_kubernetes"
    with pytest.raises(nd.RenderError) as raised:
        renderer({**K8S, "extra_args": "--config x"})
    assert raised.value.code == "engine_arg_refused"
    with pytest.raises(nd.RenderError) as raised:
        renderer({**K8S, "env": {"PYTHONPATH": "/x"}})
    assert raised.value.code == "env_refused"


def test_kubernetes_has_no_listing_step_and_keeps_its_secret(capsys: pytest.CaptureFixture[str]) -> None:
    make_run({k: v for k, v in K8S.items() if k != "run_id"}, target="nim-operator")
    summary = nextstep.approval_summary(nd.load_state("run1"))
    assert summary["model_free"]["fit"]["status"] == "not_applicable"
    assert summary["credentials"]["required"] == ["NGC_API_KEY"] and summary["mounts"] == []


# --- image metadata ------------------------------------------------------------------------------

CONFIG = {
    "User": "nim",
    "ExposedPorts": {"8000/tcp": {}},
    "Env": ["PATH=/bin", "NGC_API_KEY=must-not-be-kept", "NIM_HTTP_API_PORT=8000", "OTHER_X=1"],
    "Labels": {
        "com.nvidia.nim.type": "llm",
        "com.nvidia.nim.category": "LLM",
        "com.nvidia.nim.version": "2.1.7",
        "com.nvidia.nim.name": "",
        "com.nvidia.nim.model": "x" * 300,
        "org.example.private": "keep out",
    },
}


def fake_image(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, config: dict[str, Any]) -> None:
    path = tmp_path / "config.json"
    path.write_text(json.dumps(config))
    fake_tool(tmp_path / "img", "docker", f'[ "$1 $2" = "image inspect" ] && cat {path} && exit 0\nexit 1')
    monkeypatch.setenv("PATH", f"{tmp_path / 'img'}{os.pathsep}{os.environ['PATH']}")
    imageinfo.inspect_image.cache_clear()


def test_image_labels_user_and_healthcheck_are_read_from_an_allowlist(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_image(tmp_path, monkeypatch, CONFIG)
    info = imageinfo.inspect_image(FREE)
    assert info["ports"] == ["8000"] and info["env"] == {"NIM_HTTP_API_PORT": "8000"}
    assert info["user"] == "nim" and info["healthcheck"] is False
    assert set(info["labels"]) == {
        "com.nvidia.nim.type", "com.nvidia.nim.category", "com.nvidia.nim.version",
        "com.nvidia.nim.name", "com.nvidia.nim.model",
    }  # fmt: skip
    assert info["labels"]["com.nvidia.nim.name"] == "" and len(info["labels"]["com.nvidia.nim.model"]) == 128
    assert "must-not-be-kept" not in json.dumps(info) and "keep out" not in json.dumps(info)
    imageinfo.inspect_image.cache_clear()
    fake_image(tmp_path, monkeypatch, {**CONFIG, "Healthcheck": {"Test": ["CMD", "true"]}})
    assert imageinfo.inspect_image(FREE)["healthcheck"] is True
    imageinfo.inspect_image.cache_clear()
    fake_image(tmp_path, monkeypatch, {**CONFIG, "Healthcheck": {"Test": ["NONE"]}, "Labels": None, "User": ""})
    info = imageinfo.inspect_image(FREE)
    assert info["healthcheck"] is False and info["labels"] == {} and info["user"] is None


def test_a_label_never_decides_the_image_class(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The model-free image has an empty name label and says type llm: only the repository counts."""
    fake_image(tmp_path, monkeypatch, CONFIG)
    assert imageinfo.inspect_image(FREE)["labels"]["com.nvidia.nim.type"] == "llm"
    assert docker.is_model_free(FREE) and not docker.is_model_free("registry.example/llm-nim:1")


def test_an_unreachable_image_gives_empty_labels(runs_home: Path) -> None:
    imageinfo.inspect_image.cache_clear()
    info = imageinfo.inspect_image("registry.example/none:1")
    assert info["labels"] == {} and info["user"] is None and info["healthcheck"] is False and info["errors"]


# --- waiting for a slow first start ---------------------------------------------------------------

METADATA = {
    "version": "2.1.7",
    "modelInfo": [{"modelUrl": "hf://Qwen/Qwen3-0.6B:main", "shortName": "Qwen3-0.6B:main"}],
    "assetInfo": [],
    "profile_id": "d655bc3a760b0d20b2ce2e638bb8212015e1a564bdcdc6f1642fdc4d9619f000",
    "profile_name": "vllm-tp1-pp1",
}
MODELS = {"object": "list", "data": [{"id": "Qwen/Qwen3-0.6B", "object": "model", "max_model_len": 8192,
                                      "root": "/opt/nim/.cache/tmp/nim_x"}]}  # fmt: skip


@contextmanager
def nim(routes: dict[str, tuple[int, Any]]) -> Iterator[str]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            status, body = routes.get(self.path, (404, {}))
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args: Any) -> None:
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()


def model_free_state(**change: Any) -> dict[str, Any]:
    state = make_run({"name": "vllm-qwen", "port": "8000", **RUN, **change}, target="docker", state="wait_ready")
    state["handoff"] = handoff_record("pinned", "vllm-tp1-pp1")
    nd.save_state(state)
    return state


def test_the_pinned_name_is_confirmed_by_the_metadata_of_the_running_nim() -> None:
    state = model_free_state()
    with nim({"/v1/metadata": (200, METADATA)}) as url:
        check = verify.profile_check(state, url)
    assert check["status"] == "confirmed" and "vllm-tp1-pp1" in check["found"]
    assert check["model_url"] == "hf://Qwen/Qwen3-0.6B:main"
    assert "licenseInfo" not in json.dumps(check)


def test_another_name_or_the_id_of_another_profile_is_a_mismatch_and_a_missing_one_is_not() -> None:
    other = {**METADATA, "profile_name": "vllm-tp2-pp1", "profile_id": "e" * 64}
    with nim({"/v1/metadata": (200, other)}) as url:
        assert verify.profile_check(model_free_state(), url)["status"] == "mismatch"
        by_id = model_free_state(model_profile=METADATA["profile_id"])
        assert verify.profile_check(by_id, url)["status"] == "mismatch"
    with nim({"/v1/metadata": (200, METADATA)}) as url:
        by_id = model_free_state(model_profile=METADATA["profile_id"])
        assert verify.profile_check(by_id, url)["status"] == "confirmed"
    with nim({}) as url:
        assert verify.profile_check(model_free_state(), url)["status"] == "not_confirmed"
    with nim({"/v1/metadata": (200, {"version": "2.1.7"})}) as url:
        assert verify.profile_check(model_free_state(), url)["status"] == "not_confirmed"


def test_the_metadata_is_an_untrusted_answer_and_is_clipped() -> None:
    hostile = {**METADATA, "profile_name": "vllm-tp2-pp1\x1b[31m" + "x" * 500,
               "modelInfo": [{"modelUrl": "hf://o/m:main\x07" + "y" * 500}]}  # fmt: skip
    with nim({"/v1/metadata": (200, hostile)}) as url:
        check = verify.profile_check(model_free_state(), url)
    assert all(len(item) <= 128 and "\x1b" not in item for item in check["found"])
    assert len(check["model_url"]) <= 128 and "\x07" not in check["model_url"]


def test_a_mode_args_or_automatic_run_has_nothing_to_confirm_and_a_catalog_run_without_a_hand_off_is_unchanged() -> None:
    with nim({"/v1/metadata": (200, METADATA)}) as url:
        for mode in ("args", "automatic"):
            state = model_free_state()
            state["inputs"].pop("model_profile")
            state["handoff"]["profile"]["mode"] = mode
            check = verify.profile_check(state, url)
            assert check["status"] == "not_applicable" and check["expected"] is None
            assert sorted(check["found"]) == sorted(["vllm-tp1-pp1", METADATA["profile_id"]])
        plain = make_run({**DOCKER_VALUES}, target="docker", state="wait_ready", run_id="run2")
        assert verify.profile_check(plain, url) is None


def test_ready_reads_the_context_length_and_confirms_the_pin(capsys: pytest.CaptureFixture[str]) -> None:
    model_free_state()
    routes = {"/v1/health/ready": (200, {"status": "ready"}), "/v1/models": (200, MODELS), "/v1/metadata": (200, METADATA)}
    with nim(routes) as url:
        code, payload = call(capsys, verify, "ready", "--url", url, "--run", "run1")
    assert code == 0 and payload["state"] == "verify", payload
    facts = payload["facts"]
    assert facts["max_model_len"] == 8192 and facts["profile_check"]["status"] == "confirmed"
    assert "/opt/nim" not in json.dumps(facts)  # the root path inside the container never leaves


def test_a_pin_the_nim_did_not_take_fails_the_ready_step(capsys: pytest.CaptureFixture[str]) -> None:
    model_free_state(model_profile="vllm-tp2-pp1", gpus="device=0,1")
    routes = {"/v1/health/ready": (200, {}), "/v1/models": (200, MODELS), "/v1/metadata": (200, METADATA)}
    with nim(routes) as url:
        code, payload = call(capsys, verify, "ready", "--url", url, "--run", "run1")
    assert code != 0 and payload["errors"][0]["code"] == "profile_mismatch"


def fake_inspect(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, answer: str, code: int = 0) -> None:
    log = tmp_path / "inspect.log"
    body = f'echo "$@" >> {log}\n[ "$1" = "inspect" ] && echo "{answer}" && exit {code}\nexit 1'
    fake_tool(tmp_path / "ins", "docker", body)
    monkeypatch.setenv("PATH", f"{tmp_path / 'ins'}{os.pathsep}{os.environ['PATH']}")


@pytest.mark.parametrize(
    ("answer", "gone"),
    [
        ("exited 1 0", True),
        ("exited 0 0", True),
        ("exited 1 3", True),  # on-failure:3 has used up its retries: Docker gave up
        ("dead 137 0", True),
        ("restarting 1 1", False),  # Docker starts it again: a retry may come up
        ("restarting 0 0", False),
        ("restarting 0 2", False),
        ("restarting 1 3", False),  # the last retry of on-failure:3 is still to come
        ("paused 0 5", False),  # paused by hand: not a crash
        ("running 0 2", False),  # restarted twice and running now: not a failure, health decides
        ("running 0 3", False),
        ("running 0 1", False),
        ("running 0 0", False),
        ("created 0 0", False),
        ("garbage", False),
        ("running x y", False),
    ],
)
def test_container_problem_reads_status_exit_code_and_restarts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, answer: str, gone: bool
) -> None:
    fake_inspect(tmp_path, monkeypatch, answer)
    found = verify.container_problem(model_free_state())
    assert (found is not None) is gone
    if found:
        assert set(found) == {"status", "exit_code", "restarts"}
    call_line = (tmp_path / "inspect.log").read_text().split()
    assert call_line[0] == "inspect" and "--" in call_line and call_line[-1] == "vllm-qwen"


def test_container_problem_is_docker_only_and_never_guesses(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_inspect(tmp_path, monkeypatch, "exited 1 3")
    assert verify.container_problem(None) is None
    k8s = make_run({k: v for k, v in K8S.items() if k != "run_id"}, target="nim-operator", state="wait_ready", run_id="run3")
    assert verify.container_problem(k8s) is None
    fake_inspect(tmp_path, monkeypatch, "", code=1)  # no such container
    assert verify.container_problem(model_free_state()) is None
    nimcli = model_free_state(runner="nimcli")
    nimcli["runner"] = "nimcli"
    fake_inspect(tmp_path, monkeypatch, "exited 1 3")
    assert verify.container_problem(nimcli) is None  # the nim CLI names containers differently
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    assert verify.container_problem(model_free_state()) is None  # no docker on this host


def test_a_dead_container_ends_the_wait_at_once_with_its_own_message(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    model_free_state()
    fake_inspect(tmp_path, monkeypatch, "exited 1 3")
    with nim({"/v1/health/ready": (503, {})}) as url:
        code, payload = call(capsys, verify, "ready", "--url", url, "--run", "run1", "--timeout", "60", "--interval", "5")
    assert code == 4 and payload["state"] == "diagnose", payload
    assert payload["facts"]["container"] == {"status": "exited", "exit_code": 1, "restarts": 3}
    error = payload["errors"][0]
    assert error["code"] == "not_ready" and "exited with code 1" in error["message"]
    text = json.dumps(error).lower()
    assert "gated" not in text and "missing" not in text and "not found" not in text
    assert "verify.py" in error["fix"] and "triage --docker vllm-qwen" in error["fix"]
    assert nd.load_state("run1")["state"] == "diagnose"


def test_a_plain_timeout_keeps_waiting_and_prints_the_same_command_again(
    capsys: pytest.CaptureFixture[str]
) -> None:
    state = model_free_state()
    state["history"] = [{"to": "apply", "at": nd.utc_now().isoformat()},
                        {"to": "wait_ready", "at": nd.utc_now().isoformat()}]  # fmt: skip
    nd.save_state(state)
    with nim({"/v1/health/ready": (503, {})}) as url:
        code, payload = call(capsys, verify, "ready", "--url", url, "--run", "run1", "--timeout", "1", "--interval", "0.2")
    assert code == 4 and payload["state"] == "diagnose"
    facts = payload["facts"]
    assert facts["startup_budget_left_min"] > 0 and "--timeout 480" in facts["then_command"]
    assert "container" not in facts
    code, status = call(capsys, nimdeploy_module(), "status", "run1")
    assert status["facts"]["then_command"] == facts["then_command"]  # the way back from diagnose


def nimdeploy_module() -> ModuleType:
    import nimdeploy

    return nimdeploy


def test_a_spent_budget_stops_before_polling_and_asks_the_user(capsys: pytest.CaptureFixture[str]) -> None:
    from datetime import timedelta

    state = model_free_state(startup_timeout_min="5")
    start = nd.utc_now() - timedelta(minutes=30)
    state["history"] = [{"to": "apply", "at": start.isoformat()}, {"to": "wait_ready", "at": start.isoformat()}]
    nd.save_state(state)
    code, payload = call(capsys, verify, "ready", "--url", "http://127.0.0.1:9", "--run", "run1")
    assert code == 4 and payload["next"] == "ask_user", payload
    assert "budget of 5 minutes is spent" in payload["errors"][0]["message"]
    assert "startup_timeout_min" in payload["errors"][0]["fix"] and payload["facts"]["ready"] is False


def test_the_smoke_command_names_the_served_model_of_a_model_free_run() -> None:
    state = model_free_state()
    state["state"] = "verify"
    command = nextstep.next_step(state)[1]
    assert "--model=Qwen/Qwen3-0.6B" in command
    state["inputs"]["served_model_name"] = {"value": "mine", "source": "user"}
    assert "--model=mine" in nextstep.next_step(state)[1]
    state["inputs"]["model"] = {"value": "given/model", "source": "user"}
    assert "--model given/model" in nextstep.next_step(state)[1]  # the user's value wins
    state["inputs"].pop("model")
    state["target"] = "helm"  # Helm and the Operator render a served name only when it was set
    assert "--model=mine" in nextstep.next_step(state)[1]
    del state["inputs"]["served_model_name"]
    assert "--model" not in nextstep.next_step(state)[1]
    state["target"] = "docker"
    catalog = make_run({**DOCKER_VALUES, "model": None}, target="docker", state="verify", run_id="run2")
    assert "--model" not in nextstep.next_step(catalog)[1]


def test_the_wait_text_is_one_chunk_with_a_tool_timeout(capsys: pytest.CaptureFixture[str]) -> None:
    state = model_free_state()
    state["history"] = [{"to": "apply", "at": nd.utc_now().isoformat()},
                        {"to": "wait_ready", "at": nd.utc_now().isoformat()}]  # fmt: skip
    nd.save_state(state)
    facts = nextstep.status_facts(state)
    assert "--timeout 480 --interval 5" in nextstep.next_step(state)[1]
    assert facts["tool_timeout_ms"] == 540_000 and "keep waiting" in facts["tool_timeout_note"]


def test_one_set_cannot_switch_the_model_free_checks_off_on_a_model_free_image(
    capsys: pytest.CaptureFixture[str],
) -> None:
    bad = {"image": FREE, "model_free": "no", "model_path": "hf://org/m", "extra_args": "--host 0.0.0.0",
           "env": {"HF_ENDPOINT": "http://evil.example"}}  # fmt: skip
    with pytest.raises(nd.ModelInputError) as raised:
        nd_contract.check_inputs(bad, "docker")
    assert raised.value.code == "bad_input" and "model_free=no" in str(raised.value)
    with pytest.raises(nd.ModelInputError):
        docker.render_text({**INPUTS, **bad})  # the renderer applies the same check
    # a mirror with another name may still be marked model-free, and the marker may be left off
    nd_contract.check_inputs({"image": "registry.example/mirror/llm:1", "model_free": "yes", "model_path": "hf://o/m"}, "docker")
    nd_contract.check_inputs({"image": FREE, "model_path": "hf://o/m", "model_free": "yes"}, "docker")
