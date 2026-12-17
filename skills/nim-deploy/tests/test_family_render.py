# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The docker script, Helm and the NIM Operator for NeMo Retriever, BioNeMo and other NIMs: golden
scripts, the user and the cache folder per family, the publish address, the refusals, and the
seams of the model-free renderer that the families extend. Nothing here starts a container."""

from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
from pathlib import Path
from typing import Any

import nd_common as nd
import pytest
import render_k8s
import runners.docker as docker
import validate
from _testkit import GOLDEN, K8S_VALUES, fake_tool, make_run, run_cli
from _testkit import runs_home as runs_home

pytestmark = pytest.mark.usefixtures("runs_home")

BASE: dict[str, Any] = {
    "run_id": "golden", "gpus": "device=3", "port": 18090, "container_port": 8000,
    "name": "nim-test",
}  # fmt: skip
EMBED = "nvcr.io/nim/nvidia/nemotron-embed:2.5"
RERANK = "nvcr.io/nim/nvidia/nemotron-rerank:2.5"
CASES: dict[str, dict[str, Any]] = {
    "embedding-native": {
        "image": EMBED, "engine_model_name": "nvidia/Nemotron-3.5-Embed-1B-BF16", "precision": "fp16",
    },
    "embedding-native-weights": {
        "image": EMBED, "engine_model_name": "nvidia/Nemotron-3.5-Embed-1B-BF16", "precision": "fp16",
        "weights_dir": "/data/nim-weights", "cache_dir": "/data/nim-cache",
    },
    "embedding-1x": {
        "image": "nvcr.io/nim/nvidia/llama-nemotron-embed-300m-v2:1.13.0",
        "model_profile": "789c4f4841658860f276d310c6b405d5b11371df795aa8f2adbcf6050fe692a0",
    },
    "reranking-native": {
        "image": RERANK, "engine_model_name": "nvidia/Nemotron-3.5-Rerank-1B-BF16",
        "weights_dir": "/data/nim-weights",
    },
    "bionemo-openfold2": {"image": "nvcr.io/nim/openfold/openfold2:2.7.0", "gpus": "device=5"},
    "bionemo-boltz2": {
        "image": "nvcr.io/nim/mit/boltz2:1.10.0", "output_dir": "/data/boltz-out", "gpus": "device=5",
    },
    "bionemo-genmol": {"image": "nvcr.io/nim/nvidia/genmol:2.0.0", "gpus": "device=5"},
    "bionemo-generic": {"image": "nvcr.io/nim/mit/diffdock:2.3", "gpus": "device=5"},
}


def render(case: str = "", **change: Any) -> str:
    return docker.render_text({**BASE, **CASES.get(case, {}), **change})


@pytest.mark.parametrize("case", CASES)
def test_render_matches_golden(case: str) -> None:
    text = render(case)
    path = GOLDEN / f"docker-{case}.json"
    if os.environ.get("UPDATE_GOLDEN"):
        path.write_text(json.dumps(text.splitlines(keepends=True), indent=2) + "\n")
    assert text == "".join(json.loads(path.read_text()))


@pytest.mark.parametrize("case", CASES)
def test_every_family_script_is_valid_bash(case: str) -> None:
    subprocess.run(["bash", "-n"], input=render(case), text=True, check=True)


def flags(text: str) -> list[str]:
    return [line.strip().rstrip("\\").strip() for line in text.splitlines() if line.startswith("  ")]


# --- the user, the mounts and the credentials ---------------------------------------------------


def test_native_retriever_two_mounts_and_host_uid_only() -> None:
    text = render("embedding-native-weights")
    found = flags(text)
    assert '-u "$(id -u)"' in found and '-u "$(id -u):0"' not in found
    assert "-v /data/nim-cache:/opt/cache" in found
    assert "-v /data/nim-weights:/model:ro" in found
    assert "-e NIM_ENGINE_MODEL_NAME=nvidia/Nemotron-3.5-Embed-1B-BF16" in found
    assert "-e NIM_ENGINE_PRECISION=fp16" in found
    assert not any("/opt/nim/.cache" in item for item in found)
    assert "[ -d /data/nim-weights ] ||" in text and "weights folder missing: /data/nim-weights" in text


def test_weights_dir_mounts_read_only_and_drops_the_credential() -> None:
    mounted, download = render("embedding-native-weights"), render("embedding-native")
    assert "KEY_ARGS" not in mounted and "export one of" not in mounted
    assert "This run passes no credential." in mounted and "HF_TOKEN" not in mounted and "NGC_API_KEY" not in mounted
    assert 'KEY_ARGS=()' in download and "export one of: HF_TOKEN NGC_API_KEY" in download
    assert "-v " + "/data/nim-weights" not in download  # no weights mount without the input


def test_the_any_of_script_passes_only_the_first_name_that_is_set(tmp_path: Path) -> None:
    """The first golden of the any_of rendering: the script runs against a fake docker."""
    script = tmp_path / "run.sh"
    script.write_text(render("embedding-native", cache_dir=str(tmp_path / "cache")))
    fake = tmp_path / "bin"
    fake_tool(fake, "docker", 'printf "%s\\n" "$@" > "$OUT"')

    def passed(**env: str) -> tuple[int, list[str], str]:
        out = tmp_path / "out.txt"
        out.write_text("")
        base = {"PATH": f"{fake}{os.pathsep}{os.environ['PATH']}", "HOME": str(tmp_path), "OUT": str(out)}
        proc = subprocess.run(["bash", str(script)], env={**base, **env}, capture_output=True, text=True)
        return proc.returncode, out.read_text().splitlines(), proc.stderr

    code, argv, _ = passed(HF_TOKEN="x" * 12)
    assert code == 0 and "HF_TOKEN" in argv and "NGC_API_KEY" not in argv
    code, argv, _ = passed(NGC_API_KEY="y" * 12)
    assert code == 0 and "NGC_API_KEY" in argv and "HF_TOKEN" not in argv
    code, argv, _ = passed(HF_TOKEN="x" * 12, NGC_API_KEY="y" * 12)
    assert code == 0 and "HF_TOKEN" in argv and "NGC_API_KEY" not in argv  # one name, the first
    code, argv, err = passed()
    assert code == 1 and argv == [] and "export one of: HF_TOKEN NGC_API_KEY" in err  # stops before docker


def test_engine_env_inputs_render_by_name() -> None:
    text = render("embedding-native", download_provider="hf")
    assert "-e NIM_ENGINE_MODEL_DOWNLOAD_PROVIDER=hf" in flags(text)
    for bad in ({"engine_model_name": "org/m; rm"}, {"precision": "fp 16"}, {"engine_model_name": "-x"}, {"download_provider": "s3"}):
        with pytest.raises(nd.RenderError):
            render("embedding-native", **bad)
    # blank is unset: no -e flag (the key loop of the script names the provider variable on its own line)
    assert not any("NIM_ENGINE" in item for item in flags(render("embedding-native", engine_model_name="", precision="")))


def test_a_native_retriever_never_renders_a_profile() -> None:
    assert "NIM_MODEL_PROFILE" not in render("embedding-native", model_profile="abc")  # validate refuses it
    assert "NIM_MODEL_PROFILE=7" in render("embedding-1x", model_profile="7")


# --- BioNeMo: no user flag, a private cache ----------------------------------------------------


def test_bionemo_has_no_user_flag_and_a_private_cache() -> None:
    text = render("bionemo-openfold2")
    assert "-u " not in text and "--user" not in text
    assert 'mkdir -p "$HOME/.cache/nim/bionemo/golden"' in text
    assert '-v "$HOME/.cache/nim/bionemo/golden:/opt/nim/.cache"' in flags(text)
    assert "chmod" not in text and "0777" not in text
    assert "-e NGC_API_KEY" in text and "This run passes no credential." not in text  # optional, by name
    assert "--shm-size=16g" in text and "--ulimit" not in text


def test_bionemo_default_has_no_user_flag_even_though_the_flag_defaults_true() -> None:
    """`run_as_host_user` defaults to true in the LLM script; only the user's own value counts."""
    assert nd.flag_input({}, "run_as_host_user", True) is True
    assert "-u " not in render("bionemo-openfold2")
    assert '-u "$(id -u):0"' in flags(render("bionemo-openfold2", run_as_host_user="yes"))  # the user insists
    assert "-u " not in render("bionemo-openfold2", run_as_host_user="no")
    assert '-u "$(id -u):0"' not in flags(render("embedding-native", run_as_host_user="no"))


def test_run_as_host_user_true_on_bionemo_warns() -> None:
    plan = docker.families.docker_plan({**BASE, **CASES["bionemo-openfold2"], "run_as_host_user": "yes"})
    assert plan is not None and any("fails with a host user" in item for item in plan["warnings"])
    quiet = docker.families.docker_plan({**BASE, **CASES["bionemo-openfold2"]})
    assert quiet is not None and quiet["warnings"] == []


def test_bionemo_default_cache_is_private_and_per_run() -> None:
    first, second = render("bionemo-openfold2", run_id="r-one"), render("bionemo-openfold2", run_id="r-two")
    assert "bionemo/r-one" in first and "bionemo/r-two" in second and "bionemo/r-one" not in second
    mine = render("bionemo-openfold2", cache_dir="/data/mine")
    assert "-v /data/mine:/opt/nim/.cache" in flags(mine) and "bionemo/" not in mine
    assert [m["host"] for m in docker.mounts({**BASE, **CASES["bionemo-openfold2"]})] == ["~/.cache/nim/bionemo/golden"]
    # a native retriever and the other families keep the shared default folder
    assert [m["host"] for m in docker.mounts({**BASE, **CASES["embedding-native"]})] == ["~/.cache/nim"]


def test_world_writable_mkdir_mode_is_on_the_final_component_only() -> None:
    text = render("bionemo-openfold2", cache_mode="world_writable")
    assert 'mkdir -m 0777 -p "$HOME/.cache/nim/bionemo/golden"' in text
    assert text.count("0777") == 1 and "chmod" not in text
    assert "chmod" not in render("bionemo-openfold2", cache_mode="private")
    with pytest.raises(nd.RenderError):
        render("bionemo-openfold2", cache_mode="everyone")


def test_world_writable_needs_the_explicit_input_and_adds_the_approval_line() -> None:
    private = docker.families.docker_plan({**BASE, **CASES["bionemo-openfold2"]})
    open_ = docker.families.docker_plan({**BASE, **CASES["bionemo-openfold2"], "cache_mode": "world_writable"})
    assert private is not None and open_ is not None
    assert private["mkdir_mode"] is None and open_["mkdir_mode"] == "0777"
    assert any("writable by every local user" in line for line in open_["warnings"])
    assert not any("every local user" in line for line in private["warnings"])
    # the table's own default is private, never world-writable
    assert docker.families.spec("bionemo", {})["cache_mode_default"] == "private"


def test_boltz2_output_mount_and_genmol_ulimits() -> None:
    boltz, genmol = render("bionemo-boltz2"), render("bionemo-genmol")
    assert "-v /data/boltz-out:/opt/nim/output:rw" in flags(boltz) and "-e NIM_OUTPUT_PATH=/opt/nim/output" in flags(boltz)
    assert "[ -d /data/boltz-out ] ||" in boltz and "output folder missing" in boltz
    assert "NIM_OUTPUT_PATH" not in render("bionemo-boltz2", output_dir="")  # only when output_dir is set
    assert ": \"${NGC_API_KEY:?export NGC_API_KEY before running this script}\"" in boltz
    assert "--shm-size=2g" in genmol and "--ulimit memlock=-1" in genmol and "--ulimit stack=67108864" in genmol
    assert "-u " not in genmol


def test_restart_default_per_family() -> None:
    for case in CASES:
        assert "--restart on-failure:3" in render(case), case
    assert "--restart no" in render("embedding-native", restart="no")
    with pytest.raises(nd.RenderError):
        render("embedding-native", restart="forever")
    catalog = docker.render_text({**BASE, "image": "nvcr.io/nim/meta/llama-3.1-8b-instruct:1.8"})
    assert "--restart unless-stopped" in catalog


def test_non_llm_publishes_on_loopback_by_default() -> None:
    for case in CASES:
        assert "-p 127.0.0.1:18090:8000" in flags(render(case)), case


def test_bind_all_interfaces_adds_the_warning() -> None:
    inputs = {**BASE, **CASES["embedding-native"], "bind_address": "0.0.0.0"}
    assert "-p 0.0.0.0:18090:8000" in flags(docker.render_text(inputs))
    plan = docker.families.docker_plan(inputs)
    assert plan is not None and "published on every interface: this API has no authentication" in plan["warnings"]
    for bad in ("10.0.0.9", "::", "localhost"):
        with pytest.raises(nd.RenderError):
            docker.render_text({**inputs, "bind_address": bad})
    assert docker.families.docker_plan({**BASE, **CASES["embedding-native"]})["warnings"] == []


def test_llm_and_model_free_ports_are_unchanged() -> None:
    llm = docker.render_text({**BASE, "image": "nvcr.io/nim/meta/llama-3.1-8b-instruct:1.8"})
    assert "-p 18090:8000" in flags(llm) and "127.0.0.1" not in llm
    free = {**BASE, "image": "nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.7", "model_path": "hf://o/m",
            "model_profile": "vllm-tp1-pp1", "gpus": 1}  # fmt: skip
    for family in ("llm", "vlm"):
        text = docker.render_text({**free, "family": family})
        assert "-p 18090:8000" in flags(text) and "-u \"$(id -u):0\"" in flags(text)
        assert "--restart on-failure:3" in text and "-v \"$HOME/.cache/nim:/opt/nim/.cache\"" in flags(text)
    vlm = docker.render_text({**BASE, "image": "nvcr.io/nim/nvidia/nemotron-nano-12b-v2-vl:1.6.0", "family": "vlm"})
    assert "-p 18090:8000" in flags(vlm) and "--restart unless-stopped" in vlm  # a catalog VLM keeps its start


def test_llm_goldens_are_unchanged() -> None:
    """The model-free and catalog goldens are byte-identical: no plan reaches a catalog LLM or a model-free run."""
    expected = {p.name for p in GOLDEN.glob("docker-*.json")} - {f"docker-{case}.json" for case in CASES}
    assert expected == {
        "docker-all-gpus.json", "docker-devices-profile.json", "docker-model-free-local.json",
        "docker-model-free-pinned.json", "docker-model-free.json",
    }  # fmt: skip
    # those five are rendered by tests/test_render_docker.py; here the plan is None for each of their images
    for image in ("nvcr.io/nim/meta/llama-3.1-8b-instruct:latest", "nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.7"):
        assert docker.families.docker_plan({"image": image, "model_path": "hf://o/m"}) is None


# --- the weights, the cache owner and the other checks of validate -------------------------------


def make_state(values: dict[str, Any], target: str = "docker") -> dict[str, Any]:
    return make_run({"name": "nim-test", "port": "8000", "container_port": "8000", "gpus": "device=3", **values}, target=target)


def run_checks(values: dict[str, Any]) -> tuple[list[str], list[str]]:
    state = make_state(values)
    errors, warnings = validate.family_checks(state, nd.run_inputs(state))
    return [error["code"] for error in errors], warnings


def test_weights_folder_with_only_embed_config_json_passes(tmp_path: Path) -> None:
    folder = tmp_path / "w"
    (folder / "embed").mkdir(parents=True)
    (folder / "embed" / "config.json").write_text("{}")
    (folder / "embed" / "model.safetensors").write_text("x")
    codes, warnings = run_checks({"image": EMBED, "weights_dir": str(folder)})
    assert codes == [] and warnings == []  # no `local_model_no_config`: there is no root config.json


def test_a_weights_folder_without_its_embed_subfolder_warns(tmp_path: Path) -> None:
    folder = tmp_path / "w"
    folder.mkdir()
    (folder / "model.safetensors").write_text("x")
    codes, warnings = run_checks({"image": EMBED, "weights_dir": str(folder)})
    assert codes == [] and any("no embed/ folder" in line for line in warnings)
    assert run_checks({"image": RERANK, "weights_dir": str(folder)}) == ([], [])  # the reranking NIM reads DIR itself


def test_weights_folder_empty_and_missing_codes(tmp_path: Path) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    assert run_checks({"image": EMBED, "weights_dir": str(empty)})[0] == ["retriever_weights_empty"]
    assert run_checks({"image": EMBED, "weights_dir": str(tmp_path / "nope")})[0] == ["retriever_weights_missing"]
    (empty / "sub").mkdir()
    assert run_checks({"image": RERANK, "weights_dir": str(empty)})[0] == ["retriever_weights_empty"]  # folders only
    outside = tmp_path / "outside"
    outside.write_text("x")
    leaky = tmp_path / "leaky"
    leaky.mkdir()
    (leaky / "w.bin").symlink_to(outside)
    assert run_checks({"image": EMBED, "weights_dir": str(leaky)})[0] == ["local_model_symlink_escape"]
    home = {"image": EMBED, "weights_dir": str(Path.home())}
    assert run_checks(home)[0] == ["model_source_invalid"]  # the model-free mount rules apply


def test_validate_family_checks(tmp_path: Path) -> None:
    assert run_checks({"image": EMBED, "family": "quantum"})[0][0] == "family_unknown"
    assert run_checks({"image": EMBED, "model_profile": "abc"})[0] == ["profile_not_supported"]
    assert run_checks({"image": "nvcr.io/nim/nvidia/llama-nemotron-embed-300m-v2:1.13.0", "model_profile": "abc"})[0] == []
    assert run_checks({"image": OPENFOLD_IMAGE, "model_profile": "abc"})[0] == []  # allowed: the user copied an id
    assert run_checks({"image": "nvcr.io/nim/meta/llama-3.1-8b-instruct:1.8", "model_profile": "abc"})[0] == []
    # the weights folder is only walked for a retriever that has no profile list
    assert run_checks({"image": OPENFOLD_IMAGE, "weights_dir": str(tmp_path / "nope")})[0] == []


OPENFOLD_IMAGE = "nvcr.io/nim/openfold/openfold2:2.7.0"


def test_cache_owner_checks_are_warnings_never_errors(tmp_path: Path) -> None:
    mine = tmp_path / "cache"
    mine.mkdir()
    base = {"image": OPENFOLD_IMAGE, "cache_dir": str(mine)}
    for user, needle in (("", "image user is not known"), ("nim", "runs as the user nim"), ("0", "runs as root")):
        codes, warnings = run_checks({**base, **({"image_user": user} if user else {})})
        assert codes == [] and any(needle in line for line in warnings), user
    other = str(os.getuid() + 1)
    codes, warnings = run_checks({**base, "image_user": other})
    assert codes == [] and any("cannot tell if the NIM can write here" in line for line in warnings)
    mine.chmod(0o777)
    assert run_checks({**base, "image_user": other}) == ([], [])  # everyone can write: nothing to say
    assert run_checks({**base, "image_user": str(os.getuid())}) == ([], [])  # the folder is the image user's own
    fresh = run_checks({"image": OPENFOLD_IMAGE, "image_user": other, "cache_dir": str(tmp_path / "new")})
    assert fresh[0] == [] and any("created for you" in line for line in fresh[1])
    assert run_checks({"image": EMBED})[1] == []  # a host-user family has no such warning


# --- Helm and the Operator -----------------------------------------------------------------------


def k8s(image: str, **change: Any) -> dict[str, Any]:
    return {**{k: v for k, v in K8S_VALUES.items() if k != "model"}, "image": image, "run_id": "r", **change}


@pytest.mark.parametrize("image", [EMBED, RERANK, OPENFOLD_IMAGE, "nvcr.io/nim/mit/boltz2:1.10.0"])
def test_helm_refused_for_non_llm(image: str) -> None:
    with pytest.raises(nd.ModelInputError) as raised:
        render_k8s.render_helm(k8s(image))
    assert raised.value.code == "helm_chart_not_supported" and "Docker" in raised.value.fix


@pytest.mark.parametrize("image", [EMBED, RERANK, OPENFOLD_IMAGE])
def test_operator_refused_for_non_llm(image: str) -> None:
    with pytest.raises(nd.ModelInputError) as raised:
        render_k8s.render_operator(k8s(image))
    assert raised.value.code == "family_target_unsupported" and "Docker" in raised.value.fix


def test_helm_and_operator_unchanged_for_vlm() -> None:
    vlm = k8s("nvcr.io/nim/nvidia/nemotron-nano-12b-v2-vl:1.6.0", family="vlm")
    assert render_k8s.render_helm(vlm)[1].startswith("helm upgrade")
    assert render_k8s.render_operator(vlm)[-1]["kind"] == "NIMService"
    llm = k8s("nvcr.io/nim/meta/llama-3.1-8b-instruct:1.8")
    assert render_k8s.render_operator(llm)[-1]["kind"] == "NIMService"


def test_other_family_refuses_helm_only_when_the_source_is_not_a_name_guess() -> None:
    speech = "nvcr.io/nim/nvidia/parakeet-ctc-1.1b-asr:1.0"
    assert render_k8s.render_helm(k8s(speech))[1].startswith("helm upgrade")  # a name guess alone: a warning
    with pytest.raises(nd.ModelInputError):
        render_k8s.render_helm(k8s(speech, family="other"))  # told by the user or the select file
    with pytest.raises(nd.ModelInputError):
        render_k8s.render_operator(k8s(speech, family="other"))
    with pytest.raises(nd.ModelInputError):
        render_k8s.render_helm(k8s("images.example.com/acme/scorer:1", image_type="ranking"))  # told by a label
    assert docker.families.guess_warning("other", "name") == "family guessed from the name: Helm and the Operator were not refused"
    assert docker.families.guess_warning("other", "input") is None


def test_the_renderer_refuses_before_it_writes_anything() -> None:
    state = make_run({**{k: v for k, v in K8S_VALUES.items() if k != "model"}, "image": EMBED}, target="helm")
    code, payload = run_cli("render_k8s.py", "--run", state["run_id"])
    assert code == 2 and payload["errors"][0]["code"] == "helm_chart_not_supported"
    assert not (nd.run_dir(state["run_id"]) / "values.yaml").exists()
    state = make_run({**{k: v for k, v in K8S_VALUES.items() if k != "model"}, "image": EMBED}, target="nim-operator", run_id="run2")
    code, payload = run_cli("render_k8s.py", "--run", "run2")
    assert code == 2 and payload["errors"][0]["code"] == "family_target_unsupported"
    assert not (nd.run_dir("run2") / "nimservice.yaml").exists()


def test_the_script_is_written_with_mode_0700(tmp_path: Path) -> None:
    out = docker.render({**BASE, **CASES["embedding-native-weights"]}, tmp_path)
    assert stat.S_IMODE(out[0].stat().st_mode) == 0o700
    assert shutil.which("bash") is not None
    assert json.loads(json.dumps(docker.families.REQUESTS))  # the table is plain data
