# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The pin of a run must say the same thing everywhere it is read.

1. An engine argument and an env variable can both name a parallel size. The approval summary shows
   the argument (arguments win over env), so a disagreement is refused (`parallel_size_mismatch`)
   and the Kubernetes render writes the size the summary shows, never the other value.
2. A select file that is not model-free keeps its profile pin: `profile_mode` args or automatic, and
   with it a missing `model_profile`, belong to a model-free hand-off only. The file is hostile input.
"""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path
from types import ModuleType
from typing import Any

import engineargs as ea
import handoff
import modelsource
import nd_common as nd
import nd_contract
import nimdeploy
import pytest
import render_docker
import render_k8s
import validate
from _testkit import TESTS, assert_contract, make_run, with_docs
from _testkit import runs_home as runs_home

pytestmark = pytest.mark.usefixtures("runs_home")

FREE = "nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.7"
MISMATCH = "parallel_size_mismatch"
ARG_TP4 = "--tensor-parallel-size 4"
ENV_TP2 = {"NIM_TENSOR_PARALLEL_SIZE": "2"}
# the review repro: an argument says 4, the env says 2, and the run names four GPUs
K8S: dict[str, Any] = {
    "namespace": "ns", "context": "c", "name": "qwen", "ngc_secret": "ngc", "gpus": 4,
    "image": FREE, "model_path": "hf://Qwen/Qwen3-0.6B", "placement": "none",
    "extra_args": ARG_TP4, "env": ENV_TP2,
}  # fmt: skip
DOCKER: dict[str, Any] = {
    "name": "vllm-qwen", "port": "8000", "container_port": "8000", "image": FREE,
    "model_path": "hf://Qwen/Qwen3-0.6B", "gpus": "device=0,1,2,3", "model_free": "true",
    "skip_fit_listing": "yes", "extra_args": ARG_TP4, "env": ENV_TP2,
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


# --- an argument and an env variable that name the same size ------------------------------------


@pytest.mark.parametrize(
    ("inputs", "gpus", "mode", "expected"),
    [
        # the review repro: the argument says 4, the env says 2
        ({"extra_args": ARG_TP4, "env": ENV_TP2}, 4, None, [MISMATCH]),
        ({"extra_args": ARG_TP4, "env": ENV_TP2}, 4, "args", [MISMATCH]),
        ({"extra_args": "--tensor-parallel-size=2", "env": {"NIM_TENSOR_PARALLEL_SIZE": "4"}}, 2, "args", [MISMATCH]),
        ({"extra_args": "-tp 2", "env": {"NIM_TENSOR_PARALLEL_SIZE": "two"}}, 2, None, [MISMATCH]),
        # the pipeline size is read the same way
        ({"extra_args": "--tensor-parallel-size 2 --pipeline-parallel-size 1",
          "env": {"NIM_PIPELINE_PARALLEL_SIZE": "2"}}, 2, "args", [MISMATCH]),
        # a profile name, a profile id and the automatic mode do not hide it
        ({"model_profile": "vllm-tp4-pp1", "extra_args": ARG_TP4, "env": ENV_TP2}, 4, "pinned", [MISMATCH]),
        ({"model_profile": "d655bc3a" + "0" * 56, "extra_args": ARG_TP4, "env": ENV_TP2}, 4, "pinned", [MISMATCH]),
        ({"extra_args": ARG_TP4, "env": ENV_TP2}, 4, "automatic", [MISMATCH]),
        # the same value in both places, one place, or an unrelated argument: fine
        ({"extra_args": ARG_TP4, "env": {"NIM_TENSOR_PARALLEL_SIZE": "4"}}, 4, "args", []),
        ({"extra_args": ARG_TP4}, 4, "args", []),
        ({"env": ENV_TP2}, 2, "args", []),
        ({"extra_args": "--max-num-seqs 8", "env": ENV_TP2}, 2, "args", []),
        ({"model_profile": "vllm-tp2-pp1", "env": ENV_TP2}, 2, "pinned", []),
    ],
)  # fmt: skip
def test_an_env_and_an_argument_that_disagree_are_a_parallel_size_mismatch(
    inputs: dict[str, Any], gpus: int, mode: str | None, expected: list[str]
) -> None:
    assert [code for code, _, _ in ea.pin_issues(inputs, gpus, mode)] == expected


def test_the_disagreement_names_both_places_and_how_to_fix_it() -> None:
    ((code, message, fix),) = ea.pin_issues({"extra_args": ARG_TP4, "env": ENV_TP2}, 4, None)
    assert code == MISMATCH
    for word in ("tensor", "extra_args", "NIM_TENSOR_PARALLEL_SIZE", "4", "2"):
        assert word in message
    assert "once" in fix and "NIM_TENSOR_PARALLEL_SIZE" in fix


def rendered(kind: str, inputs: dict[str, Any]) -> tuple[dict[str, str], list[str]]:
    """(env by name, arguments) of the Helm values or of the Operator NIMService."""
    if kind == "helm":
        values, _ = render_k8s.render_helm(inputs)
        env, args = values.get("env", []), values.get("customArgs", [])
    else:
        spec = render_k8s.render_operator(inputs)[-1]["spec"]
        env, args = spec.get("env", []), spec.get("args", [])
    return {item["name"]: item["value"] for item in env if "value" in item}, args


@pytest.mark.parametrize("kind", ["helm", "operator"])
def test_the_kubernetes_render_writes_the_size_the_summary_shows(kind: str) -> None:
    env, args = rendered(kind, K8S)
    assert ea.engine_pin(K8S).tp == 4  # the summary: arguments win over env
    assert env["NIM_TENSOR_PARALLEL_SIZE"] == "4" and env["NIM_PIPELINE_PARALLEL_SIZE"] == "1"
    assert "--tensor-parallel-size" not in args  # a value is never rendered twice
    both = {**K8S, "extra_args": "--tensor-parallel-size 2 --pipeline-parallel-size 1",
            "env": {"NIM_PIPELINE_PARALLEL_SIZE": "2"}}  # fmt: skip
    env, args = rendered(kind, both)
    assert env["NIM_TENSOR_PARALLEL_SIZE"] == "2" and env["NIM_PIPELINE_PARALLEL_SIZE"] == "1"
    assert args == []


@pytest.mark.parametrize("kind", ["helm", "operator"])
def test_the_kubernetes_render_of_one_source_is_unchanged(kind: str) -> None:
    from_args = {**K8S, "env": {"NIM_MAX_MODEL_LEN": "8192"}}
    env, _ = rendered(kind, from_args)
    assert env["NIM_TENSOR_PARALLEL_SIZE"] == "4" and env["NIM_MAX_MODEL_LEN"] == "8192"
    from_env = {**K8S, "gpus": 2, "extra_args": "--max-num-seqs 8", "env": ENV_TP2}
    env, args = rendered(kind, from_env)
    assert env["NIM_TENSOR_PARALLEL_SIZE"] == "2" and args == ["--max-num-seqs", "8"]


@pytest.mark.parametrize("kind", ["helm", "operator"])
def test_the_kubernetes_render_keeps_the_arguments_and_env_of_a_run_with_a_profile(kind: str) -> None:
    """Only a run pinned by arguments alone gets its sizes as env and loses the size arguments (the
    cases above). With a model_profile the profile is the pin, the env NIM_MODEL_PROFILE, and the
    arguments and the env are rendered as given (references/model-free.md)."""
    named = {**K8S, "gpus": 2, "model_profile": "vllm-tp2-pp1", "env": {},
             "extra_args": "--tensor-parallel-size 2 --max-num-seqs 8"}  # fmt: skip
    env, args = rendered(kind, named)
    assert env["NIM_MODEL_PROFILE"] == "vllm-tp2-pp1" and "NIM_TENSOR_PARALLEL_SIZE" not in env
    assert args == ["--tensor-parallel-size", "2", "--max-num-seqs", "8"]
    sized = {**named, "extra_args": "--max-num-seqs 8", "env": ENV_TP2}
    env, args = rendered(kind, sized)
    assert env["NIM_TENSOR_PARALLEL_SIZE"] == "2" and "NIM_PIPELINE_PARALLEL_SIZE" not in env
    assert args == ["--max-num-seqs", "8"]


@pytest.mark.parametrize("target", ["docker", "helm", "nim-operator"])
def test_validate_refuses_an_env_and_an_argument_that_disagree(
    capsys: pytest.CaptureFixture[str], target: str
) -> None:
    make_run(DOCKER if target == "docker" else K8S, target=target, state="render")
    code, payload = call(capsys, render_docker if target == "docker" else render_k8s, "--run", "run1")
    assert code == 0, payload
    with_docs(nd.load_state("run1"))
    code, payload = call(capsys, validate, "--run", "run1", "--offline")
    assert (code, payload["next"]) == (3, "ask_user"), payload
    error = payload["errors"][0]
    assert error["code"] == MISMATCH and "NIM_TENSOR_PARALLEL_SIZE" in error["message"]
    assert "once" in error["fix"]


@pytest.mark.parametrize("target", ["docker", "helm", "nim-operator"])
def test_validate_accepts_the_same_size_in_both_places(
    capsys: pytest.CaptureFixture[str], target: str
) -> None:
    same = {"env": {"NIM_TENSOR_PARALLEL_SIZE": "4"}}
    make_run({**(DOCKER if target == "docker" else K8S), **same}, target=target, state="render")
    code, payload = call(capsys, render_docker if target == "docker" else render_k8s, "--run", "run1")
    assert code == 0, payload
    with_docs(nd.load_state("run1"))
    code, payload = call(capsys, validate, "--run", "run1", "--offline")
    assert code == 0 and payload["ok"], payload


def test_the_docker_cases_do_not_read_the_home_folder_of_whoever_runs_them(tmp_path: Path) -> None:
    """The Docker cases name no cache_dir, so the render checks ~/.cache/nim under HOME. A model-free
    run refuses that folder when HOME is a container folder such as /root, so HOME is a folder of
    the test (set by the runs_home fixture before anything renders)."""
    home = Path(os.environ["HOME"])
    assert home.parent == tmp_path and home.is_dir() and not any(home.iterdir())
    assert modelsource.mount_problem("~/.cache/nim", must_exist=False) is None


# --- a select file that is not model-free pins its profile --------------------------------------

SELECT = json.loads((TESTS / "fixtures" / "select-host.json").read_text())
FREE_SELECT = json.loads((TESTS / "fixtures" / "select-model-free-hf.json").read_text())


def select_file(tmp_path: Path, base: dict[str, Any], drop: tuple[str, ...] = (), **change: Any) -> str:
    data = copy.deepcopy(base)
    for key in drop:
        data["handoff"].pop(key, None)
    data["handoff"].update(change)
    path = tmp_path / "select.json"
    path.write_text(json.dumps(data))
    return str(path)


def checked(path: str) -> None:
    handoff.check_select(path, json.loads(Path(path).read_text()))


@pytest.mark.parametrize("mode", ["automatic", "args"])
def test_a_catalog_select_without_a_profile_is_refused_whatever_its_mode(
    tmp_path: Path, mode: str
) -> None:
    path = select_file(tmp_path, SELECT, drop=("model_profile",), profile_mode=mode)
    with pytest.raises(handoff.HandoffError) as raised:
        checked(path)
    assert (raised.value.code, raised.value.exit_code) == ("select_no_profile", nd.EXIT_PRECONDITION)
    with pytest.raises(handoff.HandoffError) as raised:  # the same through the whole build
        handoff.build([path], "docker", "docker", {})
    assert raised.value.code == "select_no_profile"


@pytest.mark.parametrize("mode", ["automatic", "args"])
def test_a_catalog_select_cannot_switch_the_pin_off_with_a_mode_either(
    tmp_path: Path, mode: str
) -> None:
    """The mode is recorded, and `pin_required` reads it: a profile that stays in the file is not
    enough when the file says nothing is pinned."""
    path = select_file(tmp_path, SELECT, profile_mode=mode)
    with pytest.raises(handoff.HandoffError) as raised:
        checked(path)
    assert raised.value.code == "handoff_invalid" and "profile_mode" in str(raised.value)
    assert raised.value.exit_code == nd.EXIT_INPUT


@pytest.mark.parametrize("mode", [None, "pinned", "weird", 7, ""])
def test_a_catalog_select_that_pins_is_accepted_and_stays_pinned(tmp_path: Path, mode: Any) -> None:
    extra = {} if mode is None else {"profile_mode": mode}
    path = select_file(tmp_path, SELECT, **extra)
    checked(path)  # unknown or absent means pinned: the profile is required and present
    plan = handoff.build([path], "docker", "docker", {})
    assert plan.record["profile"]["mode"] == "pinned"
    assert plan.record["profile"]["id"] == SELECT["handoff"]["model_profile"]
    assert nd_contract.pin_required({"handoff": {"profile": plan.record["profile"]}})


@pytest.mark.parametrize("mode", ["args", "automatic"])
def test_a_model_free_select_may_still_pin_by_its_arguments_or_nothing(
    tmp_path: Path, mode: str
) -> None:
    path = select_file(tmp_path, FREE_SELECT, model_profile=None, profile_mode=mode)
    checked(path)
    plan = handoff.build([path], "docker", "docker", {})
    assert plan.record["profile"]["mode"] == mode and plan.record["profile"]["id"] is None
    assert not nd_contract.pin_required({"handoff": {"profile": plan.record["profile"]}})


def test_a_model_free_select_without_a_profile_still_needs_a_mode_that_allows_it(tmp_path: Path) -> None:
    for extra in ({}, {"profile_mode": "pinned"}, {"profile_mode": "weird"}):
        path = select_file(tmp_path, FREE_SELECT, model_profile=None, **extra)
        with pytest.raises(handoff.HandoffError) as raised:
            checked(path)
        assert raised.value.code == "select_no_profile"


def test_new_refuses_a_catalog_select_that_drops_its_profile(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    path = select_file(tmp_path, SELECT, drop=("model_profile",), profile_mode="automatic")
    code, payload = call(capsys, nimdeploy, "new", "--target", "docker", "--from", path)
    assert (code, payload["next"], payload["errors"][0]["code"]) == (3, "ask_user", "select_no_profile")
    assert list((nd.runs_root() / "runs").glob("*")) == []  # no run was made
