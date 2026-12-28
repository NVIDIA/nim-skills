# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A model-free NIM campaign: the source, the pin by profile name, the shared cache, the model
folder, the refusal tables, the served name and the Operator base. A fake docker and a fake kubectl
stand in for the hosts; nothing here needs a network, a GPU or a clock."""

from __future__ import annotations

import copy
import importlib.util
import json
import os
import secrets
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

TESTS = Path(__file__).resolve().parent
SCRIPTS = TESTS.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))
import write_recommended as wr  # noqa: E402


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


D = _load("docker_campaign_fixture_mf", TESTS / "test_docker_target.py")
K = _load("k8s_campaign_fixture_mf", TESTS / "test_run_campaign.py")
rc, targets = D.rc, D.targets
FIXTURES = TESTS / "fixtures"
IMAGE = "nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.7"
PIN = "vllm-tp2-pp1"
SHA = "0123456789abcdef0123456789abcdef01234567"
MAC = "/" + "Users"  # a macOS home prefix, built here so no line holds a personal path


def codes(out: dict[str, Any]) -> list[str]:
    return [e["code"] for e in out["errors"]]


def docker_block(tmp: Path, **over: Any) -> dict[str, Any]:
    """A model-free docker block: a pinned profile, a shared cache folder that exists."""
    (tmp / "cache").mkdir(exist_ok=True)
    block: dict[str, Any] = {
        "image": IMAGE,
        "gpus": "2,3",
        "env": {
            "NIM_MODEL_PATH": "hf://org/m",
            "NIM_SERVED_MODEL_NAME": "m",
            "NIM_MODEL_PROFILE": PIN,
        },
        "env_from_host": ["HF_TOKEN"],
        "cache_dir": str(tmp / "cache"),
    }
    block.update(over)
    return block


def dry(
    tmp: Path, docker: dict[str, Any] | None = None, *extra: str, **over: Any
) -> tuple[int, dict[str, Any]]:
    """The dry run of a two-GPU model-free docker campaign (one baseline unless told)."""
    over.setdefault("candidates", [{"id": "before", "gpus": 2}])
    path, env = D.setup(tmp, docker=docker or docker_block(tmp), **over)
    return D.go(tmp, path, env, "--dry-run", *extra)


def with_env(tmp: Path, **env: str | None) -> dict[str, Any]:
    """A docker block whose shared env is the default one changed by ENV (None drops a name)."""
    block = docker_block(tmp)
    block["env"] = {k: v for k, v in {**block["env"], **env}.items() if v is not None}
    return block


# --- the source -----------------------------------------------------------------------------


def test_model_free_requires_a_model_source(tmp_path: Path) -> None:
    code, out = dry(tmp_path, with_env(tmp_path, NIM_MODEL_PATH=None))
    assert code == 2 and codes(out) == ["model_source_missing"]
    assert "NIM_MODEL_PATH" in out["errors"][0]["fix"]


def test_source_in_every_place_is_checked_before_any_file_is_written(tmp_path: Path) -> None:
    bad = ["http://host/x", "org/model", "hf://org/m?file=a", "hf://org/m#x", "../models/m"]
    for value in bad:
        code, out = dry(tmp_path, with_env(tmp_path, NIM_MODEL_PATH=value))
        assert code == 2 and codes(out) == ["model_source_invalid"], value
        assert value not in json.dumps(out)  # the value is never echoed back
    assert not (tmp_path / "r").exists()
    cand = [{"id": "before", "gpus": 2, "env": {"NIM_MODEL_PATH": "file:///data/x"}}]
    code, out = dry(tmp_path, candidates=cand)
    assert codes(out) == ["model_source_invalid"] and "candidate before" in out["errors"][0]["message"]
    # a credential-shaped source is refused as such, wherever its grammar passes
    token = "hf_" + secrets.token_hex(12)
    code, out = dry(tmp_path, with_env(tmp_path, NIM_MODEL_PATH=f"hf://org/{token}"))
    assert codes(out) == ["model_source_invalid"] and "credential" in out["errors"][0]["message"]
    assert token not in json.dumps(out)
    # the base NIMService of a Kubernetes campaign: the same rule, read at the dry run
    path = k8s_campaign(tmp_path, env={"NIM_MODEL_PATH": "ftp://x/y"})
    code, out = K.run(tmp_path, str(path), "--out", str(tmp_path / "r"), "--dry-run")
    assert code == 2 and codes(out) == ["model_source_invalid"]


def test_a_credential_in_the_cache_or_the_args_is_still_refused_first(tmp_path: Path) -> None:
    cand = [{"id": "before", "gpus": 2, "args": ["--api-key", secrets.token_hex(12)]}]
    code, out = dry(tmp_path, candidates=cand)
    assert code == 2 and "literal_secret" in codes(out)


def test_positional_model_is_refused_in_candidates_and_base_args(tmp_path: Path) -> None:
    for first in ("hf://org/m", "/data/models/m", "ngc://org/m:1"):
        cand = [{"id": "before", "gpus": 2}, {"id": "a", "gpus": 2, "args": [first, "--dtype", "auto"]}]
        code, out = dry(tmp_path, candidates=cand)
        assert code == 2 and codes(out) == ["model_source_positional"], first
        assert "NIM_MODEL_PATH" in out["errors"][0]["fix"]
    cand = [{"id": "before", "gpus": 2, "args": ["serve", "--dtype", "auto"]}]
    code, out = dry(tmp_path, candidates=cand)
    assert codes(out) == ["engine_arg_refused"] and "not an option" in out["errors"][0]["message"]
    path = k8s_campaign(tmp_path, args=["hf://org/m", "--max-num-seqs", "64"])
    code, out = K.run(tmp_path, str(path), "--out", str(tmp_path / "r"), "--dry-run")
    assert code == 2 and codes(out) == ["model_source_positional"]
    assert "base manifest" in out["errors"][0]["message"]


def test_sglang_model_free_image_is_refused(tmp_path: Path) -> None:
    for image in ("nvcr.io/nim/nvidia/sglang-model-free-nim:2.1.7", "r.example/sglang-model-free-nim-experimental:1"):
        code, out = dry(tmp_path, docker_block(tmp_path, image=image))
        assert code == 2 and codes(out) == ["backend_unsupported"], image
        assert "nim-deploy" in out["errors"][0]["fix"]


def test_end_of_support_repository_is_refused(tmp_path: Path) -> None:
    image = "nvcr.io/nim/nvidia/model-free-nim:2.0.13"
    code, out = dry(tmp_path, docker_block(tmp_path, image=image))
    assert code == 2 and codes(out) == ["model_free_end_of_support"]
    assert "vllm-model-free-nim" in out["errors"][0]["fix"]
    # the -pb6 variant is a different repository: not the end-of-support one
    code, out = dry(tmp_path, docker_block(tmp_path, image="nvcr.io/nim/nvidia/model-free-nim-pb6:2.1.4"))
    assert code == 0


def test_the_model_free_flag_adds_the_rules_to_an_image_but_never_removes_them(tmp_path: Path) -> None:
    mirror = docker_block(tmp_path, image="registry.example/team/my-nim:1")
    mirror["env"].pop("NIM_MODEL_PATH")
    assert dry(tmp_path, mirror)[0] == 0  # not a model-free repository: no model-free rules
    code, out = dry(tmp_path, mirror, model_free=True)
    assert code == 2 and codes(out) == ["model_source_missing"]
    plain = with_env(tmp_path, NIM_MODEL_PATH=None)
    # a model-free repository: `false` is refused and every rule still runs (the guards tests)
    code, out = dry(tmp_path, plain, model_free=False)
    assert code == 2 and sorted(codes(out)) == ["bad_input", "model_source_missing"]
    code, out = dry(tmp_path, plain, model_free="yes")
    assert code == 2 and codes(out) == ["bad_field_type"]


# --- the served name ------------------------------------------------------------------------


def test_served_name_mismatch_is_an_error_and_unset_is_a_warning(tmp_path: Path) -> None:
    code, out = dry(tmp_path, with_env(tmp_path, NIM_SERVED_MODEL_NAME="qwen7b"))
    assert code == 2 and codes(out) == ["served_name_mismatch"]
    assert "workload.model" in out["errors"][0]["fix"]
    cand = [{"id": "before", "gpus": 2, "env": {"NIM_SERVED_MODEL_NAME": "other"}}]
    assert codes(dry(tmp_path, candidates=cand)[1]) == ["served_name_mismatch"]
    code, out = dry(tmp_path, with_env(tmp_path, NIM_SERVED_MODEL_NAME="bad name"))
    assert codes(out) == ["served_name_mismatch"]
    code, out = dry(tmp_path, with_env(tmp_path, NIM_SERVED_MODEL_NAME=None))
    assert code == 0 and [w["code"] for w in out["facts"]["warnings"]] == ["served_name_unset"]
    assert "NIM_SERVED_MODEL_NAME" in out["facts"]["warnings"][0]["fix"]
    code, out = dry(tmp_path)
    assert code == 0 and "warnings" not in out["facts"]


# --- the pin by profile NAME ----------------------------------------------------------------


def test_model_free_without_the_profile_pin_warns(tmp_path: Path) -> None:
    code, out = dry(tmp_path, with_env(tmp_path, NIM_MODEL_PROFILE=None))
    assert code == 0 and out["state"] == "planned"  # never a load refusal: old campaigns run
    warning = out["facts"]["warnings"][0]
    assert warning["code"] == "model_free_unpinned" and "facts.handoff.model_profile" in warning["fix"]
    # a pin in the baseline candidate alone is measured evidence: model_free_unpinned stays out
    cand = [{"id": "before", "gpus": 2, "env": {"NIM_MODEL_PROFILE": PIN}}]
    code, out = dry(tmp_path, with_env(tmp_path, NIM_MODEL_PROFILE=None), candidates=cand)
    assert code == 0 and "model_free_unpinned" not in [w["code"] for w in out["facts"].get("warnings", [])]


def test_profile_name_times_gpus_is_checked_at_load(tmp_path: Path) -> None:
    cand = [{"id": "before", "gpus": 2}, {"id": "one", "gpus": 1, "args": ["--max-num-seqs", "64"]}]
    code, out = dry(tmp_path, candidates=cand)
    assert code == 2 and codes(out) == ["parallel_size_mismatch"]
    message = out["errors"][0]["message"]
    assert "candidate one" in message and "tp 2 x pp 1" in message
    # tp x pp = 4 on two GPUs
    code, out = dry(tmp_path, with_env(tmp_path, NIM_MODEL_PROFILE="vllm-tp2-pp2"))
    assert codes(out) == ["parallel_size_mismatch"]
    # a LoRA name has the same layout; an id or a name that does not parse skips the check
    assert dry(tmp_path, with_env(tmp_path, NIM_MODEL_PROFILE="vllm-tp2-pp1-feat_lora"))[0] == 0
    assert dry(tmp_path, with_env(tmp_path, NIM_MODEL_PROFILE="ab" * 32))[0] == 0
    # the check runs on the file before anything is deployed, so no run folder exists
    assert not (tmp_path / "r").exists()


def test_candidate_may_not_change_the_pin(tmp_path: Path) -> None:
    refused = [
        {"args": ["--tensor-parallel-size", "4"]},
        {"args": ["--tensor_parallel_size=4"]},
        {"args": ["-tp", "4"]},
        {"args": ["--pipeline-parallel-size", "1"]},
        {"args": ["-pp=1"]},
        {"args": ["--enable-lora"]},
        {"env": {"NIM_TENSOR_PARALLEL_SIZE": "4"}},
        {"env": {"NIM_PIPELINE_PARALLEL_SIZE": "1"}},
        {"env": {"NIM_MODEL_PROFILE": "vllm-tp1-pp1"}},
    ]
    for change in refused:
        cand = [{"id": "before", "gpus": 2}, {"id": "x", "gpus": 2, **change}]
        code, out = dry(tmp_path, candidates=cand)
        assert code == 2 and "profile_selection_in_candidate" in codes(out), change
        fix = next(e["fix"] for e in out["errors"] if e["code"] == "profile_selection_in_candidate")
        assert "profile selection" in fix
    # the same pin again is no change; a setting is fine
    cand = [{"id": "before", "gpus": 2}, {"id": "x", "gpus": 2, "env": {"NIM_MODEL_PROFILE": PIN},
                                          "args": ["--max-num-seqs", "64"]}]  # fmt: skip
    assert dry(tmp_path, candidates=cand)[0] == 0


def test_a_candidate_env_pin_counts_as_measured_evidence_in_a_model_free_campaign(tmp_path: Path) -> None:
    cand = [{"id": "before", "gpus": 2, "env": {"NIM_MODEL_PROFILE": PIN}}, {"id": "x", "gpus": 2}]
    code, out = dry(tmp_path, with_env(tmp_path, NIM_MODEL_PROFILE=None), candidates=cand)
    assert code == 0 and codes(out) == []


def test_without_a_shared_pin_two_candidate_pins_must_be_the_same(tmp_path: Path) -> None:
    """A baseline on vllm-tp2-pp1 (2 GPUs) and a candidate on vllm-tp1-pp1 (1 GPU) is no tuning."""
    block = with_env(tmp_path, NIM_MODEL_PROFILE=None)
    two, one = {"NIM_MODEL_PROFILE": "vllm-tp2-pp1"}, {"NIM_MODEL_PROFILE": "vllm-tp1-pp1"}
    cand = [{"id": "before", "gpus": 2, "env": two}, {"id": "x", "gpus": 1, "env": one}]
    code, out = dry(tmp_path, block, candidates=cand)
    assert code == 2 and codes(out) == ["profile_selection_in_candidate"], out["errors"]
    message = out["errors"][0]["message"]
    assert "candidate x" in message and "vllm-tp1-pp1" in message and "vllm-tp2-pp1" in message
    # the same layout in GPUs is no excuse: the profile itself differs
    cand = [{"id": "before", "gpus": 2, "env": two}, {"id": "x", "gpus": 2, "env": one}]
    code, out = dry(tmp_path, block, candidates=cand)
    assert code == 2 and "profile_selection_in_candidate" in codes(out)
    # a pin on one side only stays measured evidence (the NIM chooses the other side's profile)
    for cand in (
        [{"id": "before", "gpus": 2, "env": two}, {"id": "x", "gpus": 2}],
        [{"id": "before", "gpus": 2}, {"id": "x", "gpus": 2, "env": two}],
    ):
        assert dry(tmp_path, block, candidates=cand)[0] == 0
    # the same pin in both is accepted, and so are two unpinned candidates (warned, never refused)
    cand = [{"id": "before", "gpus": 2, "env": two}, {"id": "x", "gpus": 2, "env": dict(two)}]
    assert dry(tmp_path, block, candidates=cand)[0] == 0
    cand = [{"id": "before", "gpus": 2}, {"id": "x", "gpus": 2}]
    code, out = dry(tmp_path, block, candidates=cand)
    assert code == 0 and out["facts"]["warnings"][0]["code"] == "model_free_unpinned"


def test_without_a_shared_pin_each_candidate_pin_is_checked_against_its_gpus(tmp_path: Path) -> None:
    block = with_env(tmp_path, NIM_MODEL_PROFILE=None)
    one = {"NIM_MODEL_PROFILE": "vllm-tp1-pp1"}
    # the baseline's own pin against its GPUs, and a candidate's, as the shared pin is
    code, out = dry(tmp_path, block, candidates=[{"id": "before", "gpus": 2, "env": one}])
    assert code == 2 and codes(out) == ["parallel_size_mismatch"]
    assert "candidate before" in out["errors"][0]["message"] and "vllm-tp1-pp1" in out["errors"][0]["message"]
    cand = [{"id": "before", "gpus": 1, "env": one}, {"id": "x", "gpus": 2, "env": dict(one)}]
    code, out = dry(tmp_path, block, candidates=cand)
    assert code == 2 and codes(out) == ["parallel_size_mismatch"]
    assert "candidate x" in out["errors"][0]["message"]
    cand = [{"id": "before", "gpus": 1, "env": one}, {"id": "x", "gpus": 1, "env": dict(one)}]
    assert dry(tmp_path, block, candidates=cand)[0] == 0
    # an id that does not parse has no layout to check against the GPUs, as the shared pin has
    # none; the candidate still keeps the baseline's GPUs (the next test)
    opaque = {"NIM_MODEL_PROFILE": "ab" * 32}
    cand = [{"id": "before", "gpus": 2, "env": opaque}, {"id": "x", "gpus": 2, "env": dict(opaque)}]
    assert dry(tmp_path, block, candidates=cand)[0] == 0
    cand = [{"id": "before", "gpus": 2, "env": opaque}, {"id": "x", "gpus": 1, "env": dict(opaque)}]
    code, out = dry(tmp_path, block, candidates=cand)
    assert code == 2 and codes(out) == ["profile_selection_in_candidate"]
    assert "candidate x" in out["errors"][0]["message"]


def test_an_opaque_pin_does_not_let_a_candidate_change_its_gpus(tmp_path: Path) -> None:
    """An id that does not parse gives no layout to check against the GPUs, but another GPU count
    is another layout: profile selection, never tuning."""
    opaque = "ab" * 32
    shared = with_env(tmp_path, NIM_MODEL_PROFILE=opaque)
    tune = ["--max-num-seqs", "64"]
    # the shared pin: a candidate on fewer or more GPUs than the baseline is refused
    for before, other in ((2, 1), (1, 2)):
        cand = [{"id": "before", "gpus": before}, {"id": "x", "gpus": other, "args": tune}]
        code, out = dry(tmp_path, shared, candidates=cand)
        assert code == 2 and codes(out) == ["profile_selection_in_candidate"], (before, other)
        error = out["errors"][0]
        assert "candidate x" in error["message"] and f"gpus {other} but the baseline" in error["message"]
        assert f"baseline has gpus {before}" in error["message"]
        assert "baseline's gpus" in error["fix"] and "profile selection" in error["fix"]
    assert not (tmp_path / "r").exists()  # refused before anything is written or started
    # the same GPUs and the same pin: one setting changes, as before
    cand = [{"id": "before", "gpus": 2}, {"id": "x", "gpus": 2, "args": tune}]
    assert dry(tmp_path, shared, candidates=cand)[0] == 0
    # the baseline is the reference wherever it stands in the list
    cand = [{"id": "x", "gpus": 1, "args": tune}, {"id": "before", "gpus": 2}]
    code, out = dry(tmp_path, shared, candidates=cand)
    assert code == 2 and codes(out) == ["profile_selection_in_candidate"]
    # a pin in each candidate's own env, or on one side only (the other side is the NIM's pick)
    block = with_env(tmp_path, NIM_MODEL_PROFILE=None)
    pinned = {"NIM_MODEL_PROFILE": opaque}
    for before, other in (({"env": pinned}, {"env": dict(pinned)}), ({"env": pinned}, {}), ({}, {"env": pinned})):
        cand = [{"id": "before", "gpus": 2, **before}, {"id": "x", "gpus": 1, **other}]
        code, out = dry(tmp_path, block, candidates=cand)
        assert code == 2 and codes(out) == ["profile_selection_in_candidate"], (before, other)
        cand = [{"id": "before", "gpus": 2, **before}, {"id": "x", "gpus": 2, **other}]
        assert dry(tmp_path, block, candidates=cand)[0] == 0, (before, other)
    # a candidate that also moves the pin is refused once, for the pin
    cand = [{"id": "before", "gpus": 2}, {"id": "x", "gpus": 1, "env": {"NIM_MODEL_PROFILE": "cd" * 32}}]
    code, out = dry(tmp_path, shared, candidates=cand)
    assert codes(out) == ["profile_selection_in_candidate"]
    assert "sets NIM_MODEL_PROFILE" in out["errors"][0]["message"]
    # where the rule does not apply: without any pin nothing declares a layout (the NIM picks the
    # profile, the plan warns, and the result writer refuses the run)
    other_gpus = [{"id": "before", "gpus": 2}, {"id": "x", "gpus": 1}]
    code, out = dry(tmp_path, with_env(tmp_path, NIM_MODEL_PROFILE=None), candidates=other_gpus)
    assert code == 0 and out["facts"]["warnings"][0]["code"] == "model_free_unpinned"
    # a pin whose name parses: the profile's own layout decides, once
    code, out = dry(tmp_path, candidates=other_gpus)
    assert code == 2 and codes(out) == ["parallel_size_mismatch"]
    # a catalog NIM compares cases on other GPUs per GPU, and so does the Kubernetes campaign of
    # the loader tests (a catalog NIM on 2 and on 4 GPUs)
    catalog = {"image": "nvcr.io/nim/meta/llama-3.1-8b-instruct:1.8.0", "gpus": "2,3",
               "env": {"NIM_MODEL_PROFILE": opaque}, "env_from_host": ["NGC_API_KEY"]}  # fmt: skip
    code, out = dry(tmp_path, catalog, candidates=other_gpus)
    assert code == 0 and "model_free" not in out["facts"]
    code, out = K.run(tmp_path, str(K.campaign(tmp_path)), "--out", str(tmp_path / "r"), "--dry-run")
    assert code == 0 and "model_free" not in out["facts"]
    # a candidate with no gpus has nothing to compare (the loader refuses it on its own)
    docker = {"image": IMAGE, "env": {"NIM_MODEL_PATH": "hf://org/m", "NIM_MODEL_PROFILE": opaque}}
    c = {"target": "docker", "baseline": "before", "docker": docker,
         "candidates": [{"id": "before", "gpus": 2}, {"id": "x"}]}  # fmt: skip
    assert rc.model_free_review(c)["errors"] == []


def test_an_opaque_pin_on_the_operator_keeps_the_baselines_gpus(tmp_path: Path) -> None:
    path = k8s_campaign(tmp_path, env={"NIM_MODEL_PROFILE": "ab" * 32})  # budget 2
    out_dir = str(tmp_path / "r")
    c = json.loads(path.read_text())
    c["candidates"] = [{"id": "before", "gpus": 2}, {"id": "seqs", "gpus": 1, "args": ["--max-num-seqs", "64"]}]
    path.write_text(json.dumps(c))
    code, out = K.run(tmp_path, str(path), "--out", out_dir, "--dry-run")
    assert code == 2 and codes(out) == ["profile_selection_in_candidate"]
    # the approved run reads the base again and refuses the same, with nothing created
    code, out = K.run(tmp_path, str(path), "--out", out_dir, "--approved", K.rc.plan_id(path))
    assert code == 2 and codes(out) == ["profile_selection_in_candidate"]
    assert not (tmp_path / "r").exists()
    c["candidates"][1]["gpus"] = 2
    path.write_text(json.dumps(c))
    assert K.run(tmp_path, str(path), "--out", out_dir, "--dry-run")[0] == 0


# --- the shared cache -----------------------------------------------------------------------


def test_remote_source_without_cache_dir_is_refused_and_override_passes(tmp_path: Path) -> None:
    for source in ("hf://org/m", "ngc://org/team/m:1", "s3://bucket/m", "gs://bucket/m"):
        block = docker_block(tmp_path)
        block["env"]["NIM_MODEL_PATH"] = source
        del block["cache_dir"]
        code, out = dry(tmp_path, block)
        assert code == 2 and codes(out) == ["model_cache_missing"], source
        assert "allow_cold_start" in out["errors"][0]["fix"]
        assert dry(tmp_path, {**block, "allow_cold_start": True})[0] == 0
    assert dry(tmp_path, docker_block(tmp_path, allow_cold_start="yes"))[1]["errors"][0]["code"] == "bad_field_type"


def test_a_local_model_needs_no_cache_dir(tmp_path: Path) -> None:
    model = make_model(tmp_path / "models" / "acme-7b")
    block = docker_block(tmp_path, model_dir=str(model.parent))
    block["env"]["NIM_MODEL_PATH"] = str(model)
    del block["cache_dir"]
    assert dry(tmp_path, block)[0] == 0


def test_a_cache_dir_that_is_a_system_folder_is_refused(tmp_path: Path) -> None:
    for folder in ("/etc", "/usr"):
        code, out = dry(tmp_path, docker_block(tmp_path, cache_dir=folder))
        assert code == 2 and codes(out) == ["dry_run_failed"], folder  # the input is at fault
        assert "system folder" in out["errors"][0]["message"]
        assert "dedicated folder" in out["errors"][0]["fix"]


# --- the dry run's facts --------------------------------------------------------------------


def test_model_free_dry_run_facts_show_source_pin_cache_and_served_name(tmp_path: Path) -> None:
    code, out = dry(tmp_path)
    assert code == 0
    facts = out["facts"]["model_free"]
    assert facts["engine"] == "vllm" and facts["source"] == "hf://org/m"
    assert facts["source_kind"] == "hf" and facts["served_name"] == "m"
    assert facts["profile"] == {"name": PIN, "tp": 2, "pp": 1, "lora": False}
    assert facts["model_cache"] == str(tmp_path / "cache")
    # a first start downloads the model: the plan advises the longer ready timeout
    assert "--ready-timeout 3600" in facts["ready_timeout_advice"]
    code, out = dry(tmp_path, None, "--ready-timeout", "3600")
    assert out["facts"]["model_free"]["ready_timeout_advice"] is None
    # an unreviewed argument and variable are listed, never silent
    cand = [{"id": "before", "gpus": 2, "args": ["--swap-space", "4"], "env": {"MY_FLAG": "1"}}]
    code, out = dry(tmp_path, candidates=cand)
    assert out["facts"]["model_free"]["unreviewed_args"] == ["--swap-space"]
    assert out["facts"]["model_free"]["unreviewed_env"] == ["MY_FLAG"]
    # a local folder needs no download
    model = make_model(tmp_path / "models" / "acme-7b")
    block = docker_block(tmp_path, model_dir=str(model.parent))
    block["env"]["NIM_MODEL_PATH"] = str(model)
    out = dry(tmp_path, block)[1]
    assert out["facts"]["model_free"]["source_kind"] == "local"
    assert out["facts"]["model_free"]["ready_timeout_advice"] is None
    assert out["facts"]["model_free"]["model_dir"] == str(model.parent)


def test_old_campaigns_without_the_new_fields_are_unchanged(tmp_path: Path) -> None:
    """A catalog NIM keeps every rule it had: nothing here is checked as model-free."""
    block = {
        "image": "nvcr.io/nim/meta/llama-3.1-8b-instruct:1.8.0",
        "gpus": "2,3",
        "env": {"NIM_PASSTHROUGH_ARGS": "x", "PYTHONPATH": "/x", "NIM_MODEL_PROFILE": "ab" * 32},
        "env_from_host": ["NGC_API_KEY"],
    }
    cand = [{"id": "before", "gpus": 2, "args": ["--model", "x", "--tensor-parallel-size", "2"]}]
    code, out = dry(tmp_path, block, candidates=cand)
    assert code == 0 and "model_free" not in out["facts"] and "warnings" not in out["facts"]
    # the documented model-free example of campaign.md (a pin is optional) still plans
    example = {
        "image": IMAGE,
        "gpus": "2,3",
        "env": {"NIM_MODEL_PATH": "hf://org/m", "NIM_SERVED_MODEL_NAME": "m"},
        "env_from_host": ["NGC_API_KEY", "HF_TOKEN"],
        "cache_dir": str(tmp_path / "cache"),
        "user": "1000:0",
    }
    (tmp_path / "cache").mkdir()
    assert dry(tmp_path, example)[0] == 0


# --- the refusal tables in a campaign -------------------------------------------------------


def test_refused_arguments_and_variables_are_refused_in_a_campaign(tmp_path: Path) -> None:
    for args in (["--config", "/x.yaml"], ["--config=/x.yaml"], ["--SERVED-MODEL-NAME", "a"],
                 ["--served-model-name=a"], ["--tokenizer", "x"], ["--chat-template", "x"],
                 ["--root-path", "/x"], ["--ssl-ciphers", "k"], ["--serv", "a"],
                 ["--my-plugin", "1"]):  # fmt: skip
        cand = [{"id": "before", "gpus": 2, "args": args}]
        code, out = dry(tmp_path, candidates=cand)
        assert code == 2 and codes(out) == ["engine_arg_refused"], args
        assert "full flag" in out["errors"][0]["fix"]
    for name in ("PYTHONPATH", "NIM_PASSTHROUGH_ARGS", "HF_ENDPOINT", "ld_preload", "HF_HOME"):
        code, out = dry(tmp_path, with_env(tmp_path, **{name: "/x"}))
        assert code == 2 and codes(out) == ["env_refused"], name
        cand = [{"id": "before", "gpus": 2, "env": {name: "/x"}}]
        assert codes(dry(tmp_path, candidates=cand)[1]) == ["env_refused"], name
    # the same refusal on the base NIMService of a Kubernetes campaign: its spec.env and spec.args
    path = k8s_campaign(tmp_path, env={"PYTHONPATH": "/x"}, args=["--config", "/x"])
    code, out = K.run(tmp_path, str(path), "--out", str(tmp_path / "r"), "--dry-run")
    assert code == 2 and sorted(codes(out)) == ["engine_arg_refused", "env_refused"]


def test_remote_code_needs_confirmation_a_pinned_revision_and_shows_in_the_plan(tmp_path: Path) -> None:
    flag = [{"id": "before", "gpus": 2, "args": ["--trust-remote-code"]}]
    for token in ("--trust-remote-code", "--trust-remote-code=true", "--trust-remote"):
        cand = [{"id": "before", "gpus": 2, "args": [token]}]
        code, out = dry(tmp_path, candidates=cand)
        assert code == 2 and codes(out) == ["engine_arg_refused"], token
        assert "40-hex" in out["errors"][0]["fix"]
    code, out = dry(tmp_path, with_env(tmp_path, NIM_TRUST_CUSTOM_CODE="true"))
    assert codes(out) == ["env_refused"]
    assert dry(tmp_path, with_env(tmp_path, NIM_TRUST_CUSTOM_CODE="false"))[0] == 0
    # confirmed but not pinned to a commit: still refused
    assert codes(dry(tmp_path, candidates=flag, confirm_remote_code=True)[1]) == ["engine_arg_refused"]
    # an opposite flag is no refusal
    cand = [{"id": "before", "gpus": 2, "args": ["--no-trust-remote-code"]}]
    assert dry(tmp_path, candidates=cand)[0] == 0
    # confirmed and pinned: accepted, and the plan says what runs
    block = with_env(tmp_path, NIM_MODEL_PATH=f"hf://org/m:{SHA}")
    code, out = dry(tmp_path, block, candidates=flag, confirm_remote_code=True)
    assert code == 0 and "run code from the model repository" in out["facts"]["model_free"]["remote_code"]
    assert dry(tmp_path, block, confirm_remote_code="yes")[1]["errors"][0]["code"] == "bad_field_type"


# --- the model folder (Docker) --------------------------------------------------------------


def make_model(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "config.json").write_text("{}")
    (root / "model.safetensors").write_bytes(b"\0" * 8)
    return root


def local_block(tmp: Path, **over: Any) -> tuple[dict[str, Any], Path]:
    model = make_model(tmp / "models" / "acme-7b")
    block = docker_block(tmp, model_dir=str(model.parent), **over)
    block["env"]["NIM_MODEL_PATH"] = str(model)
    block["env"]["NIM_SERVED_MODEL_NAME"] = "m"
    return block, model


def target_for(tmp: Path, **docker: Any) -> Any:
    c = {"name": "d1", "name_prefix": "p", "docker": {"image": IMAGE, "gpus": "0,1", **docker}}
    c["docker"].setdefault("env", {})
    return targets.DockerTarget(c, tmp, lambda m: None)


def test_model_dir_is_mounted_read_only_before_the_image(tmp_path: Path) -> None:
    folder = str(tmp_path / "models")
    t = target_for(tmp_path, model_dir=folder, cache_dir="/data/cache")
    argv = t.describe({"id": "x", "gpus": 1, "env": {}, "args": ["--max-num-seqs", "8"]})["docker"]
    mount = f"{folder}:{folder}:ro"
    assert argv[argv.index(mount) - 1] == "-v"
    assert argv.index("/data/cache:/opt/nim/.cache") < argv.index(mount) < argv.index(IMAGE)
    assert argv[-3:] == [IMAGE, "--max-num-seqs", "8"]
    none = target_for(tmp_path).describe({"id": "x", "gpus": 1, "env": {}, "args": []})["docker"]
    assert not any(a.endswith(":ro") for a in none)  # no model folder, no mount


def test_model_dir_is_part_of_the_fingerprint(tmp_path: Path) -> None:
    cand = {"id": "x", "gpus": 1, "env": {}, "args": []}
    a = target_for(tmp_path, model_dir="/data/a").describe(cand)["fingerprint"]
    b = target_for(tmp_path, model_dir="/data/b").describe(cand)["fingerprint"]
    plain = target_for(tmp_path).describe(cand)["fingerprint"]
    assert len({a, b, plain}) == 3


def test_missing_model_dir_is_refused_in_the_dry_run(tmp_path: Path) -> None:
    block, model = local_block(tmp_path)
    block["model_dir"] = str(tmp_path / "gone")
    block["env"]["NIM_MODEL_PATH"] = str(tmp_path / "gone" / "acme-7b")
    code, out = dry(tmp_path, block)
    assert code == 3 and codes(out) == ["local_model_missing"]
    assert "gone" in out["errors"][0]["message"]


def test_model_path_outside_model_dir_is_refused(tmp_path: Path) -> None:
    block, model = local_block(tmp_path)
    other = make_model(tmp_path / "other" / "acme-7b")
    block["env"]["NIM_MODEL_PATH"] = str(other)
    code, out = dry(tmp_path, block)
    assert code == 2 and codes(out) == ["local_model_not_mounted"]
    # a sibling folder that merely starts with the same name is not inside it
    twin = make_model(tmp_path / "models-extra" / "acme-7b")
    block["env"]["NIM_MODEL_PATH"] = str(twin)
    assert codes(dry(tmp_path, block)[1]) == ["local_model_not_mounted"]
    # a folder and no model_dir at all
    block, model = local_block(tmp_path)
    del block["model_dir"]
    code, out = dry(tmp_path, block)
    assert code == 2 and codes(out) == ["local_model_not_mounted"]
    # model_dir is the parent or the model itself
    block, model = local_block(tmp_path)
    block["model_dir"] = str(model)
    assert dry(tmp_path, block)[0] == 0


def test_model_dir_must_be_a_safe_folder(tmp_path: Path) -> None:
    for value in ("/etc", "/usr/local/models", "relative/models", "/data", MAC + "/alice/.ssh/m",
                  "/opt/nim/models", "/data/mo del", "/"):  # fmt: skip
        block, _ = local_block(tmp_path)
        block["model_dir"] = value
        code, out = dry(tmp_path, block)
        assert code == 2 and "model_dir_invalid" in codes(out), value
    block, _ = local_block(tmp_path)
    block["model_dir"] = 7
    assert codes(dry(tmp_path, block)[1]) == ["bad_field_type"]


def test_extra_run_args_volume_is_refused_with_model_dir(tmp_path: Path) -> None:
    for extra in (["-v", "/a:/b"], ["--volume", "/a:/b"], ["--volume=/a:/b"], ["-v/a:/b"],
                  ["--mount=type=bind,src=/a,dst=/b"], ["--mount", "type=bind,src=/a,dst=/b"]):  # fmt: skip
        block, _ = local_block(tmp_path, extra_run_args=extra)
        code, out = dry(tmp_path, block)
        assert code == 2 and codes(out) == ["model_dir_extra_mount"], extra
        assert "docker.model_dir" in out["errors"][0]["fix"]
    # a model-free campaign never mounts a folder the checks did not see
    code, out = dry(tmp_path, docker_block(tmp_path, extra_run_args=["-v", "/a:/b"]))
    assert codes(out) == ["model_dir_extra_mount"]
    # a catalog campaign keeps the freedom it had
    block = {"image": "nvcr.io/nim/meta/llama-3.1-8b-instruct:1.8.0", "gpus": "2,3",
             "env": {}, "env_from_host": ["NGC_API_KEY"], "extra_run_args": ["-v", "/a:/b"]}  # fmt: skip
    assert dry(tmp_path, block)[0] == 0


def test_owned_run_args_still_refuse_gpus_and_env_with_a_model_mount(tmp_path: Path) -> None:
    for extra in (["--gpus", "all"], ["-e", "A=b"], ["--env=A=b"], ["--privileged"]):
        block, _ = local_block(tmp_path, extra_run_args=extra)
        code, out = dry(tmp_path, block)
        assert code == 2 and "bad_run_args" in codes(out), extra


def test_local_model_symlink_escape_is_refused_in_the_dry_run(tmp_path: Path) -> None:
    block, model = local_block(tmp_path)
    outside = tmp_path / "secret-store"
    outside.mkdir()
    (outside / "w.bin").write_text("x")
    (model / "weights.bin").symlink_to(outside / "w.bin")  # a link the container cannot follow
    code, out = dry(tmp_path, block)
    assert code == 3 and codes(out) == ["local_model_symlink_escape"]
    assert "weights.bin" in out["errors"][0]["message"]
    # a Hugging Face cache snapshot, mounted alone, fails the same way
    snapshot = tmp_path / "hub" / "snapshots" / "rev"
    snapshot.mkdir(parents=True)
    (tmp_path / "hub" / "blobs").mkdir()
    (tmp_path / "hub" / "blobs" / "abc").write_text("{}")
    (snapshot / "config.json").symlink_to("../../blobs/abc")
    block = docker_block(tmp_path, model_dir=str(snapshot))
    block["env"]["NIM_MODEL_PATH"] = str(snapshot)
    assert codes(dry(tmp_path, block)[1]) == ["local_model_symlink_escape"]
    assert not (tmp_path / "r").exists()


def test_local_model_without_a_regular_config_is_refused_in_the_dry_run(tmp_path: Path) -> None:
    block, model = local_block(tmp_path)
    (model / "config.json").unlink()
    code, out = dry(tmp_path, block)
    assert code == 3 and codes(out) == ["local_model_no_config"]
    os.mkfifo(model / "config.json")
    code, out = dry(tmp_path, block)
    assert code == 3 and codes(out) == ["local_model_not_regular"]


def test_local_model_credential_folder_is_refused_even_through_a_link(tmp_path: Path) -> None:
    home_ssh = tmp_path / "home" / ".ssh"
    make_model(home_ssh / "keys")
    link = tmp_path / "models"
    link.symlink_to(home_ssh)
    block = docker_block(tmp_path, model_dir=str(link))
    block["env"]["NIM_MODEL_PATH"] = str(link / "keys")
    code, out = dry(tmp_path, block)
    assert code == 2 and codes(out) == ["model_dir_invalid"] and "credentials" in out["errors"][0]["message"]


def test_a_huge_model_folder_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    block, model = local_block(tmp_path)
    for i in range(6):
        (model / f"shard-{i}.bin").write_bytes(b"")
    monkeypatch.setattr(targets.ts, "MAX_ENTRIES", 5)
    t = targets.DockerTarget({"name": "d1", "name_prefix": "p", "docker": block}, tmp_path, lambda m: None)
    with pytest.raises(targets.PreconditionError) as caught:
        t.check_model_mounts()
    assert caught.value.code == "local_model_too_large"


def test_a_model_folder_that_vanished_is_never_created_by_docker(tmp_path: Path) -> None:
    block, model = local_block(tmp_path)
    t = targets.DockerTarget({"name": "d1", "name_prefix": "p", "docker": block}, tmp_path, lambda m: None)

    def no_docker(*args: str, **kwargs: Any) -> Any:
        pytest.fail(f"docker was called with a missing model folder: {args}")

    t.docker = no_docker  # type: ignore[method-assign]
    os.rename(model, tmp_path / "moved")
    os.rename(model.parent, tmp_path / "moved-parent")
    got = t.deploy({"id": "x", "gpus": 1, "env": {}, "args": []})
    assert got is not None and got[0] == "config" and "missing" in got[1]


def remote_target(tmp: Path, **over: Any) -> Any:
    """A DockerTarget for a remote host (`ssh`) whose model folder is /srv/models."""
    docker = {"image": IMAGE, "gpus": "0,1", "ssh": "alice@gpu-host", "model_dir": "/srv/models"}
    c = {"name": "d1", "name_prefix": "p", "docker": {**docker, "env": {}, **over}}
    return targets.DockerTarget(c, tmp, lambda m: None)


def fake_host(monkeypatch: pytest.MonkeyPatch, status: int, calls: list[list[str]] | None = None) -> None:
    """Every host command answers STATUS (124 is what a timeout gives), nothing runs."""

    def run(argv: list[str], *rest: Any, **kw: Any) -> subprocess.CompletedProcess[str]:
        if calls is not None:
            calls.append(argv)
        return subprocess.CompletedProcess(argv, status, "", "ssh: connection reset" if status else "")

    monkeypatch.setattr(targets, "run_cmd", run)


def test_only_exit_status_1_of_the_host_probe_means_the_folder_is_absent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(targets.time, "sleep", lambda s: None)  # the pauses between tries
    cand = {"id": "x", "gpus": 1, "env": {}, "args": []}
    t = remote_target(tmp_path)
    # status 1: the folder is absent, a config error (a retry cannot fix it)
    fake_host(monkeypatch, 1)
    got = t.deploy(cand)
    assert got is not None and got[0] == "config" and "missing" in got[1]
    with pytest.raises(targets.PreconditionError) as caught:
        t.check_model_mounts()
    assert caught.value.code == "local_model_missing"
    # a dropped ssh connection (255), a timeout (124), any other status: a host-command failure,
    # raised once every try failed: no failure result of the candidate, and never "missing"
    for status in (255, 124, 2, 126, 127):
        fake_host(monkeypatch, status)
        with pytest.raises(targets.KubeError) as raised:
            t.deploy(cand)
        assert "missing" not in str(raised.value) and str(status) in str(raised.value), status
        t = remote_target(tmp_path)  # a fresh target: the mounts are checked once per plan
        with pytest.raises(targets.KubeError) as err:
            t.check_model_mounts()
        assert not isinstance(err.value, targets.PreconditionError), status
        assert "could not test" in str(err.value) and str(status) in str(err.value)
    # the probe is ssh's own, tried again after a failure: nothing else asked the host
    calls: list[list[str]] = []
    fake_host(monkeypatch, 255, calls)
    with pytest.raises(targets.KubeError):
        remote_target(tmp_path).deploy(cand)
    assert [c[-1] for c in calls] == ["test -d /srv/models"] * len(targets.RETRY_WAITS)


def test_a_remote_model_folder_with_a_config_passes_the_host_probes_the_target_allows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[list[str]] = []
    fake_host(monkeypatch, 0, calls)  # the folder and its config.json are there
    remote_target(tmp_path).check_model_mounts()
    assert [c[-1] for c in calls] == ["test -d /srv/models", "test -f /srv/models/config.json"]
    # the host runs only these fixed read-only `test` forms: any other probe is refused unsent
    with pytest.raises(targets.KubeError, match="unsupported probe"):
        remote_target(tmp_path).host_argv(["test", "-e", "/srv/models"])
    assert len(calls) == 2


def test_a_failed_config_probe_and_a_failed_cache_probe_are_not_a_missing_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    t = remote_target(tmp_path, cache_dir="/srv/cache")
    t.aiperf_package = lambda: None  # type: ignore[method-assign]
    t.docker = lambda *a, **k: subprocess.CompletedProcess(a, 0, "27.0\n", "")  # type: ignore[method-assign]
    cand = {"id": "x", "gpus": 1, "env": {}, "args": []}
    fake_host(monkeypatch, 255)
    with pytest.raises(targets.KubeError) as err:
        t.dry_run(cand)
    assert "could not test" in str(err.value) and "missing" not in str(err.value)
    fake_host(monkeypatch, 1)  # status 1: the cache folder is absent
    with pytest.raises(targets.KubeError) as err:
        t.dry_run(cand)
    assert "docker.cache_dir /srv/cache is missing" in str(err.value)


def test_local_model_campaign_runs_and_mounts_the_folder(tmp_path: Path) -> None:
    block, model = local_block(tmp_path)
    path, env = D.setup(tmp_path, docker=block, candidates=[{"id": "before", "gpus": 2}])
    code, out = D.go(tmp_path, path, env)
    assert code == 0, out["errors"]
    spec = json.loads((tmp_path / "r" / "before" / "deploy.json").read_text())["docker"]
    assert f"{model.parent}:{model.parent}:ro" in spec
    assert f"NIM_MODEL_PATH={model}" in spec and f"NIM_MODEL_PROFILE={PIN}" in spec


# --- the Operator base NIMService -----------------------------------------------------------


def nimservice(**spec: Any) -> dict[str, Any]:
    """The hand-written model-free NIMService (the shape nim-deploy renders), with SPEC changes."""
    base: dict[str, Any] = json.loads((FIXTURES / "nimservice-model-free.json").read_text())
    for key, value in spec.items():
        if value is None:
            base["spec"].pop(key, None)
        else:
            base["spec"][key] = value
    return base


def k8s_campaign(
    tmp: Path, env: dict[str, str] | None = None, args: list[str] | None = None, **spec: Any
) -> Path:
    """A Kubernetes campaign over the model-free base, with its spec.env and spec.args changed."""
    path = K.campaign(
        tmp,
        gpu_budget=2,
        workload={"model": "Qwen/Qwen3-0.6B", "tokenizer": "Qwen/Qwen3-0.6B"},
        candidates=[{"id": "before", "gpus": 1}, {"id": "seqs", "gpus": 1, "args": ["--max-num-seqs", "64"]}],
    )
    base = nimservice(**spec)
    if env:
        kept = [e for e in base["spec"]["env"] if e["name"] not in env]
        base["spec"]["env"] = [*kept, *({"name": k, "value": v} for k, v in env.items())]
    if args is not None:
        base["spec"]["args"] = args
    (tmp / "base.json").write_text(json.dumps(base))
    return path


def test_operator_base_from_nim_deploy_keeps_the_pin_env(tmp_path: Path) -> None:
    base = nimservice()
    cand = {"id": "seqs", "gpus": 1, "replicas": 1, "args": ["--max-num-seqs", "64"], "env": {}}
    c = {"name": "t1", "namespace": "ns", "name_prefix": "nimtune-me"}
    rendered = targets.render(c, base, cand)
    env = {e["name"]: e.get("value") for e in rendered["spec"]["env"]}
    assert env["NIM_MODEL_PROFILE"] == "vllm-tp1-pp1"  # targets.render replaces args, keeps env
    assert env["NIM_MODEL_PATH"] == "hf://Qwen/Qwen3-0.6B"
    assert rendered["spec"]["args"] == ["--max-num-seqs", "64"]
    # what was deployed is what the result writer reads: the pin is the measured evidence
    (tmp_path / "seqs").mkdir()
    (tmp_path / "seqs" / "deploy.json").write_text(json.dumps(rendered))
    image, measured, secret_names = wr.operator_config(tmp_path, "seqs")
    assert image == "nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.7"
    assert measured["NIM_MODEL_PROFILE"] == "vllm-tp1-pp1" and secret_names == ["HF_TOKEN"]
    # a plan over this base: no refusal, and the review knows it is a model-free NIM
    code, out = K.run(tmp_path, str(k8s_campaign(tmp_path)), "--out", str(tmp_path / "r"), "--dry-run")
    assert code == 0 and out["facts"]["model_free"]["profile"]["name"] == "vllm-tp1-pp1"
    assert out["facts"]["model_free"]["source"] == "hf://Qwen/Qwen3-0.6B"


RENDER_OPERATOR = """
import json, sys
sys.path.insert(0, sys.argv[1])
import render_k8s
docs = render_k8s.render_operator(json.loads(sys.argv[2]))
print(json.dumps(docs))
"""


def test_operator_manifest_rendered_by_nim_deploy_keeps_the_pin_env(tmp_path: Path) -> None:
    """The renderer next to this skill (when installed) makes the base the campaign starts from."""
    scripts = TESTS.parents[1] / "nim-deploy" / "scripts"
    if not (scripts / "render_k8s.py").exists():
        pytest.skip("nim-deploy is not installed next to nim-tune")
    inputs = {
        "run_id": "r1", "image": IMAGE, "namespace": "nim-service", "context": "ctx",
        "name": "qwen3-mf", "ngc_secret": "ngc-api-secret", "gpus": 1, "pull_secret": "ngc-secret",
        "model_path": "hf://Qwen/Qwen3-0.6B", "model_profile": "vllm-tp1-pp1",
        "served_model_name": "Qwen/Qwen3-0.6B", "hf_token_secret": "hf-token",
    }  # fmt: skip
    done = subprocess.run(  # a separate process: nim-deploy's modules never enter this one
        [sys.executable, "-I", "-c", RENDER_OPERATOR, str(scripts), json.dumps(inputs)],
        capture_output=True, text=True, timeout=60,
    )  # fmt: skip
    assert done.returncode == 0, done.stderr[-400:]
    base = next(d for d in json.loads(done.stdout) if d["kind"] == "NIMService")
    cand = {"id": "seqs", "gpus": 1, "replicas": 1, "args": ["--max-num-seqs", "64"], "env": {}}
    rendered = targets.render({"name": "t1", "namespace": "ns", "name_prefix": "nimtune-me"}, base, cand)
    env = {e["name"]: e.get("value") for e in rendered["spec"]["env"]}
    assert env["NIM_MODEL_PROFILE"] == "vllm-tp1-pp1" and env["NIM_MODEL_PATH"] == "hf://Qwen/Qwen3-0.6B"
    assert rendered["spec"]["args"] == ["--max-num-seqs", "64"]
    (tmp_path / "seqs").mkdir()
    (tmp_path / "seqs" / "deploy.json").write_text(json.dumps(rendered))
    _, measured, _names = wr.operator_config(tmp_path, "seqs")
    assert measured["NIM_MODEL_PROFILE"] == "vllm-tp1-pp1"
    # the base that nim-deploy made has no spec.args, so no candidate drops anything
    assert not base["spec"].get("args")


def test_operator_base_with_spec_args_warns_that_candidates_drop_them(tmp_path: Path) -> None:
    path = k8s_campaign(tmp_path, args=["--max-model-len", "8192"])
    code, out = K.run(tmp_path, str(path), "--out", str(tmp_path / "r"), "--dry-run")
    assert code == 0
    dropped = [w for w in out["facts"]["warnings"] if w["code"] == "base_args_dropped"]
    assert dropped and "spec.env" in dropped[0]["fix"] and "8192" in dropped[0]["message"]


def test_operator_base_with_per_service_pvc_warns(tmp_path: Path) -> None:
    def warned(**spec: Any) -> list[str]:
        path = k8s_campaign(tmp_path, **spec)
        code, out = K.run(tmp_path, str(path), "--out", str(tmp_path / "r"), "--dry-run")
        assert code == 0, out["errors"]
        return [w["code"] for w in out["facts"].get("warnings", [])]

    # a volume the service creates is deleted with it: every candidate downloads again
    assert "model_cache_not_shared" in warned()
    pvc = {"name": "shared", "create": False}
    assert "model_cache_not_shared" not in warned(storage={"pvc": pvc})
    assert "model_cache_not_shared" not in warned(storage={"nimCache": {"name": "cache"}})
    assert "model_cache_not_shared" in warned(storage=None)


def test_operator_campaign_without_a_pin_warns(tmp_path: Path) -> None:
    base = nimservice()
    base["spec"]["env"] = [e for e in base["spec"]["env"] if e["name"] != "NIM_MODEL_PROFILE"]
    path = k8s_campaign(tmp_path)
    (tmp_path / "base.json").write_text(json.dumps(base))
    code, out = K.run(tmp_path, str(path), "--out", str(tmp_path / "r"), "--dry-run")
    assert code == 0 and "model_free_unpinned" in [w["code"] for w in out["facts"]["warnings"]]


def test_operator_pin_must_match_the_gpus_of_every_candidate(tmp_path: Path) -> None:
    path = K.campaign(
        tmp_path,
        gpu_budget=4,
        workload={"model": "Qwen/Qwen3-0.6B", "tokenizer": "Qwen/Qwen3-0.6B"},
        candidates=[{"id": "before", "gpus": 2}],
    )
    (tmp_path / "base.json").write_text(json.dumps(nimservice()))
    code, out = K.run(tmp_path, str(path), "--out", str(tmp_path / "r"), "--dry-run")
    assert code == 2 and codes(out) == ["parallel_size_mismatch"]
    # the K8s default campaign has no model-free image: untouched
    code, out = K.run(tmp_path, str(K.campaign(tmp_path)), "--out", str(tmp_path / "r"), "--dry-run")
    assert code == 0 and "model_free" not in out["facts"]


# --- the result ----------------------------------------------------------------------------


def test_model_free_result_pins_the_profile_name(tmp_path: Path) -> None:
    results = _load("write_recommended_tests_mf", TESTS / "test_write_recommended.py")
    block = copy.deepcopy(results.DOCKER_BLOCK)
    block["env"] = {"NIM_MODEL_PATH": "hf://org/m", "NIM_SERVED_MODEL_NAME": "m", "NIM_MODEL_PROFILE": PIN}
    run_dir = results.measure(tmp_path, docker=block, model="hf://org/m", model_profile=PIN)
    code, out = results.write(run_dir)
    assert code == 0 and out["state"] == "written", results.codes(out)
    record = results.written(run_dir)
    assert record["model_profile"] == PIN and record["model"] == "hf://org/m"
    assert record["env"] == block["env"] and record["args"] == ["--max-num-batched-tokens", "4096"]
    golden = json.loads((FIXTURES / "recommended-model-free.json").read_text())
    assert set(record) == set(golden)  # the golden has every key the writer writes
    assert wr.schema_errors(record, json.loads(wr.SCHEMA.read_text())) == []


def test_model_free_campaign_without_the_profile_pin_writes_no_result(tmp_path: Path) -> None:
    """The writer's refusal is the one on main: an unpinned NIM is never written down."""
    results = _load("write_recommended_tests_mf2", TESTS / "test_write_recommended.py")
    block = copy.deepcopy(results.UNPINNED_BLOCK)
    run_dir = results.measure(tmp_path, docker=block, model_profile=None)
    code, out = results.write(run_dir)
    assert code == 3 and results.codes(out) == ["profile_unknown"]


def test_the_golden_result_validates_against_both_schema_copies() -> None:
    golden = json.loads((FIXTURES / "recommended-model-free.json").read_text())
    schemas = [wr.SCHEMA, TESTS.parents[1] / "nim-deploy" / "references" / "tune-result.schema.json"]
    for schema in schemas:
        if schema.exists():
            assert wr.schema_errors(golden, json.loads(schema.read_text())) == [], schema
    assert golden["model_profile"] == "vllm-tp1-pp1" and golden["model"] == "hf://Qwen/Qwen3-0.6B"
    assert set(golden["env"]) == {"NIM_MODEL_PATH", "NIM_SERVED_MODEL_NAME", "NIM_MODEL_PROFILE"}
    assert golden["env"]["NIM_MODEL_PROFILE"] == golden["model_profile"]
    assert golden["args"] == ["--max-num-seqs", "64"]
    assert not any(v.startswith("/") for v in golden["env"].values())  # no host path in a result


def test_tune_golden_equals_the_nim_deploy_copy() -> None:
    copy_ = TESTS.parents[1] / "nim-deploy" / "tests" / "fixtures" / "tune-model-free.json"
    if not copy_.exists():
        pytest.skip("nim-deploy is not installed next to nim-tune, or holds no copy yet")
    assert copy_.read_bytes() == (FIXTURES / "recommended-model-free.json").read_bytes()


# --- review fixes: what the approved run, an underscore, a candidate model and a mount skip ------


def test_the_operator_base_is_reviewed_on_the_approved_run_too(tmp_path: Path) -> None:
    """The dry run is only a rule of the agent: the approved run must refuse what it refuses."""
    path = k8s_campaign(tmp_path, env={"PYTHONPATH": "/x", "HF_ENDPOINT": "http://h.example"}, args=["--config", "/x"])
    out_dir = tmp_path / "r"
    code, out = K.run(tmp_path, str(path), "--out", str(out_dir), "--approved", K.rc.plan_id(path))
    assert code == 2 and sorted(codes(out)) == ["engine_arg_refused", "env_refused", "env_refused"]
    assert not out_dir.exists()  # nothing was written and nothing was created in the cluster
    # a clean base still reaches the approved run (the plan check comes first)
    good = k8s_campaign(tmp_path)
    code, out = K.run(tmp_path, str(good), "--out", str(out_dir), "--approved", "wrong")
    assert code == 5 and codes(out) == ["not_approved"]


def test_an_option_with_underscores_is_refused(tmp_path: Path) -> None:
    for args in (["--max_num_seqs", "64"], ["--max_model_len=8192"], ["--gpu_memory_utilization", "0.5"]):
        cand = [{"id": "before", "gpus": 2, "args": args}]
        code, out = dry(tmp_path, candidates=cand)
        assert code == 2 and codes(out) == ["engine_arg_refused"], args
        assert "underscores" in out["errors"][0]["message"] and "-" in out["errors"][0]["fix"]
    fix = dry(tmp_path, candidates=[{"id": "before", "gpus": 2, "args": ["--max_num_seqs", "1"]}])[1]["errors"][0]["fix"]
    assert "--max-num-seqs" in fix
    cand = [{"id": "before", "gpus": 2, "args": ["--max-num-seqs", "64"]}]
    assert dry(tmp_path, candidates=cand)[0] == 0
    # the base manifest of a Kubernetes campaign is checked the same way
    path = k8s_campaign(tmp_path, args=["--max_num_seqs", "8"])
    code, out = K.run(tmp_path, str(path), "--out", str(tmp_path / "r"), "--dry-run")
    assert code == 2 and codes(out) == ["engine_arg_refused"]


def test_capital_letters_in_a_long_option_are_refused(tmp_path: Path) -> None:
    for args in (["--Max-Num-Seqs", "64"], ["--MAX-MODEL-LEN=8192"], ["--Gpu-Memory-Utilization=0.5"]):
        cand = [{"id": "before", "gpus": 2, "args": args}]
        code, out = dry(tmp_path, candidates=cand)
        assert code == 2 and codes(out) == ["engine_arg_refused"], args
        assert "capital letters" in out["errors"][0]["message"]
        assert "lower case" in out["errors"][0]["fix"]
    # a capital in a value is no problem (short flags are left alone: tests/test_tune_source.py)
    cand = [{"id": "before", "gpus": 2, "args": ["--dtype", "Auto"]}]
    assert dry(tmp_path, candidates=cand)[0] == 0
    path = k8s_campaign(tmp_path, args=["--Max-Num-Seqs", "8"])
    code, out = K.run(tmp_path, str(path), "--out", str(tmp_path / "r"), "--dry-run")
    assert code == 2 and codes(out) == ["engine_arg_refused"]


def test_remote_code_is_refused_in_every_spelling_but_the_exact_one_even_when_confirmed(
    tmp_path: Path,
) -> None:
    flag = [{"id": "before", "gpus": 2, "args": ["--trust-remote-code"]}]
    block = with_env(tmp_path, NIM_MODEL_PATH=f"hf://org/m:{SHA}")
    assert dry(tmp_path, block, candidates=flag, confirm_remote_code=True)[0] == 0
    for token in ("--trust-remote", "--trust-remote-co", "--TRUST-REMOTE-CODE", "--Trust-Remote-Code=1",
                  "--trust_remote_code"):  # fmt: skip
        cand = [{"id": "before", "gpus": 2, "args": [token]}]
        code, out = dry(tmp_path, block, candidates=cand, confirm_remote_code=True)
        assert code == 2 and codes(out) == ["engine_arg_refused"], token
        assert "remote_code" not in out.get("facts", {}).get("model_free", {}), token


def test_a_candidate_may_not_change_the_model(tmp_path: Path) -> None:
    """A candidate's NIM_MODEL_PATH is checked like the shared one and may not differ from it, so
    the remote-code rule (confirmation and a pinned commit) cannot be bypassed by a swap."""
    block = with_env(tmp_path, NIM_MODEL_PATH=f"hf://org/m:{SHA}")
    cand = [
        {"id": "before", "gpus": 2},
        {"id": "x", "gpus": 2, "env": {"NIM_MODEL_PATH": "hf://evil/other"}, "args": ["--trust-remote-code"]},
    ]
    code, out = dry(tmp_path, block, candidates=cand, confirm_remote_code=True)
    assert code == 2 and codes(out) == ["model_source_invalid"]
    assert "differs from the shared one" in out["errors"][0]["message"]
    assert "hf://evil/other" not in json.dumps(out["errors"])
    # the same value again is no change
    cand[1]["env"] = {"NIM_MODEL_PATH": f"hf://org/m:{SHA}"}
    assert dry(tmp_path, block, candidates=cand, confirm_remote_code=True)[0] == 0


def test_a_refused_name_in_env_from_host_is_refused(tmp_path: Path) -> None:
    for name in ("PYTHONPATH", "HF_ENDPOINT", "LD_PRELOAD", "NIM_TRUST_CUSTOM_CODE"):
        block = docker_block(tmp_path, env_from_host=["HF_TOKEN", name])
        code, out = dry(tmp_path, block)
        assert code == 2 and codes(out) == ["env_refused"], name
        assert "docker.env_from_host" in out["errors"][0]["message"]
    assert dry(tmp_path, docker_block(tmp_path, env_from_host=["HF_TOKEN", "NGC_API_KEY"]))[0] == 0


def test_a_model_after_the_end_of_options_or_as_a_value_is_refused(tmp_path: Path) -> None:
    for args in (["--", "hf://o/m"], ["--max-num-seqs", "64", "--", "/models/x"],
                 ["--max-num-seqs", "64", "hf://o/m"], ["--max-num-seqs=1", "s3://b/k"]):  # fmt: skip
        cand = [{"id": "before", "gpus": 2, "args": args}]
        code, out = dry(tmp_path, candidates=cand)
        assert code == 2 and codes(out) == ["model_source_positional"], args
    cand = [{"id": "before", "gpus": 2, "args": ["--max-num-seqs", "64", "--enable-prefix-caching"]}]
    assert dry(tmp_path, candidates=cand)[0] == 0


def test_every_option_that_adds_a_mount_is_refused(tmp_path: Path) -> None:
    for extra in (["--volumes-from=x"], ["--volumes-from", "x"], ["--tmpfs=/x"], ["--mount", "type=bind,src=/a,dst=/b"],
                  ["-v/a:/b"], ["--volume=/a:/b"]):  # fmt: skip
        code, out = dry(tmp_path, docker_block(tmp_path, extra_run_args=extra))
        assert code == 2 and codes(out) == ["model_dir_extra_mount"], extra
    assert dry(tmp_path, docker_block(tmp_path, extra_run_args=["--volume-driver=x"]))[0] == 0

