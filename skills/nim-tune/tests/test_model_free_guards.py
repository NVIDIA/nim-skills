# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Two guards of a model-free campaign.

Its `model` is the NIM_MODEL_PATH it runs, so a result never names one model and carries the
environment of another (and a NIM_MODEL_PATH the runner cannot read is refused, as nothing could
be compared). And `"model_free": false` never switches the model-free checks off for an image the
image rule recognises: the flag only adds checks, for an image the rule does not know."""

from __future__ import annotations

import copy
import importlib.util
import json
import shutil
import sys
from pathlib import Path
from typing import Any

import pytest

TESTS = Path(__file__).resolve().parent
SCRIPTS = TESTS.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))
import tune_source as ts  # noqa: E402


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# the kits of the model-free tests (docker and Kubernetes campaigns) and of the result writer
MF = _load("model_free_fixture_guards", TESTS / "test_model_free.py")
WR = _load("write_recommended_fixture_guards", TESTS / "test_write_recommended.py")
D, K = MF.D, MF.K
rc, targets = MF.rc, MF.targets
codes = MF.codes
OTHER = "hf://Other/Thing"
MIRROR = "registry.example/team/my-nim:1"  # a repository the image rule does not recognise


def review(tmp: Path, docker: dict[str, Any] | None = None, **over: Any) -> dict[str, Any]:
    """`model_free_review` of a docker campaign file, read the way the runner reads it."""
    over.setdefault("candidates", [{"id": "before", "gpus": 2}])
    path, _ = D.setup(tmp, docker=docker or MF.docker_block(tmp), **over)
    c, errors = rc.load_campaign(path)
    assert errors == [], errors
    result: dict[str, Any] = rc.model_free_review(c, planning=True)
    return result


def hostile(tmp: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """A model-free docker block and candidates that break four refusals at once: a host that
    gets the token, remote code asked for by a variable and by an argument, and an extra mount."""
    block = MF.docker_block(tmp, extra_run_args=["-v", "/srv/extra:/extra"])
    block["env"].update({"HF_ENDPOINT": "https://hf-mirror.example", "NIM_TRUST_CUSTOM_CODE": "1"})
    cands = [{"id": "before", "gpus": 2, "args": ["--trust-remote-code"]}]
    return block, cands


def edit(path: Path, **fields: Any) -> None:
    """Change top-level fields of a campaign file."""
    c = json.loads(path.read_text())
    c.update(fields)
    path.write_text(json.dumps(c))


# --- the model is the NIM_MODEL_PATH ----------------------------------------------------------


def test_a_model_other_than_nim_model_path_is_an_error_of_the_review(tmp_path: Path) -> None:
    """`model` and `NIM_MODEL_PATH` name two models: the review used to report nothing."""
    assert review(tmp_path, model="hf://org/m")["errors"] == []  # the NIM_MODEL_PATH of the block
    out = review(tmp_path, model=OTHER)
    assert codes(out) == ["model_source_mismatch"]
    # a recommendation would name one model and carry the environment of another: say so, and
    # never echo either value (a source can look like a credential)
    error = out["errors"][0]
    assert "NIM_MODEL_PATH" in error["message"] and "exact NIM_MODEL_PATH" in error["fix"]
    shown = json.dumps(out["errors"])
    assert OTHER not in shown and "hf://org/m" not in shown


def test_the_model_conflict_rule() -> None:
    assert rc.model_conflict("hf://org/m", "hf://org/m") is None
    error = rc.model_conflict(OTHER, "hf://org/m")
    assert error and error["code"] == "model_source_mismatch"
    assert OTHER not in json.dumps(error) and "hf://org/m" not in json.dumps(error)
    # nothing to compare: no model (a campaign that only measures) or no known source
    assert rc.model_conflict(None, "hf://org/m") is None
    assert rc.model_conflict(OTHER, None) is None
    assert rc.model_conflict(7, "hf://org/m") is None  # a model of the wrong type is the loader's error


def test_the_dry_run_refuses_a_model_other_than_nim_model_path(tmp_path: Path) -> None:
    code, out = MF.dry(tmp_path, model=OTHER)
    assert code == 2 and out["state"] == "error" and codes(out) == ["model_source_mismatch"]
    assert not (tmp_path / "r").exists()  # nothing was written and nothing was started
    assert MF.dry(tmp_path, model="hf://org/m")[0] == 0
    # a campaign with no model only measures: the result writer asks for it (model_unknown)
    code, out = MF.dry(tmp_path)
    assert code == 0 and "model_source_mismatch" not in json.dumps(out)


def test_the_model_is_the_source_exactly_for_a_folder_too(tmp_path: Path) -> None:
    model = MF.make_model(tmp_path / "models" / "acme-7b")
    block = MF.docker_block(tmp_path, model_dir=str(model.parent))
    block["env"]["NIM_MODEL_PATH"] = str(model)
    assert MF.dry(tmp_path, block, model=str(model))[0] == 0
    code, out = MF.dry(tmp_path, block, model="/data/models/other")
    assert code == 2 and codes(out) == ["model_source_mismatch"]
    # exact: another revision or another case is another source
    for source, model_name in (("hf://org/m:main", "hf://org/m"), ("hf://org/m", "hf://Org/m"),
                               ("hf://org/m", "hf://org/m:main")):  # fmt: skip
        found = review(tmp_path, MF.with_env(tmp_path, NIM_MODEL_PATH=source), model=model_name)
        assert codes(found) == ["model_source_mismatch"], (source, model_name)


def test_the_operator_base_model_is_compared_with_the_campaign_model(tmp_path: Path) -> None:
    path = MF.k8s_campaign(tmp_path)  # the base NIMService runs hf://Qwen/Qwen3-0.6B
    out_dir = str(tmp_path / "r")
    edit(path, model=OTHER)
    code, out = K.run(tmp_path, str(path), "--out", out_dir, "--dry-run")
    assert code == 2 and codes(out) == ["model_source_mismatch"]
    # the approved run reads the base again: the same refusal, with nothing created
    code, out = K.run(tmp_path, str(path), "--out", out_dir, "--approved", K.rc.plan_id(path))
    assert code == 2 and codes(out) == ["model_source_mismatch"]
    edit(path, model="hf://Qwen/Qwen3-0.6B")
    assert K.run(tmp_path, str(path), "--out", out_dir, "--dry-run")[0] == 0


def test_a_catalog_nim_keeps_a_model_that_is_not_its_nim_model_path(tmp_path: Path) -> None:
    """The check is for model-free campaigns: a catalog NIM names the model as nim-select does."""
    block = {"image": "nvcr.io/nim/meta/llama-3.1-8b-instruct:1.8.0", "gpus": "2,3",
             "env": {"NIM_MODEL_PATH": "/opt/nim/workspace/model-store"},
             "env_from_host": ["NGC_API_KEY"]}  # fmt: skip
    assert review(tmp_path, block, model="meta/llama-3.1-8b-instruct")["errors"] == []
    code, out = MF.dry(tmp_path, block, model="meta/llama-3.1-8b-instruct")
    assert code == 0 and "model_free" not in out["facts"]


# --- a source the runner cannot read ----------------------------------------------------------

REFERENCE = {"configMapKeyRef": {"name": "model-source", "key": "NIM_MODEL_PATH"}}


def source_by_reference(tmp: Path, **fields: Any) -> Path:
    """A Kubernetes campaign whose base NIMService sets NIM_MODEL_PATH with valueFrom."""
    path = MF.k8s_campaign(tmp)
    base = MF.nimservice()
    base["spec"]["env"] = [
        {"name": e["name"], "valueFrom": REFERENCE} if e["name"] == "NIM_MODEL_PATH" else e
        for e in base["spec"]["env"]
    ]
    (tmp / "base.json").write_text(json.dumps(base))
    edit(path, **fields)
    return path


def test_the_model_source_problem_rule() -> None:
    assert rc.model_source_problem({"NIM_MODEL_PATH": "hf://org/m"}) is None
    # a token by reference is how a secret reaches the NIM: no problem
    assert rc.model_source_problem({"NIM_MODEL_PATH": "hf://org/m", "HF_TOKEN": None}) is None
    assert rc.model_source_problem(None) is None  # the base manifest has not been read yet
    missing = rc.model_source_problem({"HF_TOKEN": None})
    assert missing and missing["code"] == "model_source_missing"
    unreadable = rc.model_source_problem({"NIM_MODEL_PATH": None})
    assert unreadable and unreadable["code"] == "model_source_unreadable"
    assert "valueFrom" in unreadable["message"] and "plain value" in unreadable["fix"]
    # shared_env reads a valueFrom as None: the case the problem is for
    base = MF.nimservice()
    assert rc.shared_env({"target": "nim-operator"}, base)["NIM_MODEL_PATH"] == "hf://Qwen/Qwen3-0.6B"
    base["spec"]["env"][0] = {"name": "NIM_MODEL_PATH", "valueFrom": REFERENCE}
    assert rc.shared_env({"target": "nim-operator"}, base)["NIM_MODEL_PATH"] is None
    # an entry with neither a value nor a reference is no readable source either
    base["spec"]["env"][0] = {"name": "NIM_MODEL_PATH"}
    assert rc.shared_env({"target": "nim-operator"}, base)["NIM_MODEL_PATH"] is None


def test_the_plan_refuses_a_model_source_the_runner_cannot_read(tmp_path: Path) -> None:
    """A source set by valueFrom is not readable here: the source checks and the comparison with
    `model` would be skipped, and a result could name a model nobody showed the NIM ran."""
    out_dir = tmp_path / "r"
    # whatever `model` says: the right value, another one, or none
    for fields in ({}, {"model": "hf://Qwen/Qwen3-0.6B"}, {"model": OTHER}):
        path = source_by_reference(tmp_path, **fields)
        code, out = K.run(tmp_path, str(path), "--out", str(out_dir), "--dry-run")
        assert code == 2 and out["state"] == "error", fields
        assert codes(out) == ["model_source_unreadable"], fields
    error = out["errors"][0]
    assert "NIM_MODEL_PATH" in error["message"] and "valueFrom" in error["message"]
    assert "plain value" in error["fix"] and "spec.env" in error["fix"]
    assert not out_dir.exists()  # nothing was written and nothing was created
    # the same base with the source written out (the token stays a reference) plans as before
    path = MF.k8s_campaign(tmp_path)
    assert K.run(tmp_path, str(path), "--out", str(out_dir), "--dry-run")[0] == 0
    # only a model-free NIM names its model in NIM_MODEL_PATH: another base is not looked at
    path = source_by_reference(tmp_path)
    base = json.loads((tmp_path / "base.json").read_text())
    base["spec"]["image"] = {"repository": "nvcr.io/nim/meta/llama-3.1-8b-instruct", "tag": "1.8.0"}
    (tmp_path / "base.json").write_text(json.dumps(base))
    code, out = K.run(tmp_path, str(path), "--out", str(out_dir), "--dry-run")
    assert code == 0 and "model_free" not in out["facts"]


def test_the_approved_run_refuses_a_model_source_the_runner_cannot_read(tmp_path: Path) -> None:
    """The dry run is only a rule of the agent: the approved run refuses the same."""
    out_dir = tmp_path / "r"
    path = source_by_reference(tmp_path, model="hf://Qwen/Qwen3-0.6B")
    code, out = K.run(tmp_path, str(path), "--out", str(out_dir), "--approved", K.rc.plan_id(path))
    assert code == 2 and codes(out) == ["model_source_unreadable"]
    assert not out_dir.exists()  # nothing was written and nothing was created in the cluster


# --- the result writer ------------------------------------------------------------------------


def measured(tmp: Path, **over: Any) -> Path:
    """A finished model-free docker campaign whose `model` is its NIM_MODEL_PATH."""
    block = copy.deepcopy(WR.DOCKER_BLOCK)
    block["env"] = {"NIM_MODEL_PATH": "hf://org/m", "NIM_SERVED_MODEL_NAME": "m",
                    "NIM_MODEL_PROFILE": MF.PIN}  # fmt: skip
    fields: dict[str, Any] = {"docker": block, "model": "hf://org/m", "model_profile": MF.PIN}
    fields.update(over)
    return WR.measure(tmp, **fields)


@pytest.fixture(scope="module")
def finished(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return measured(tmp_path_factory.mktemp("guards"))


@pytest.fixture
def run_dir(finished: Path, tmp_path: Path) -> Path:
    shutil.copytree(finished, tmp_path / "run")
    return tmp_path / "run"


def test_the_writer_refuses_a_model_that_is_not_the_nim_model_path_it_measured(run_dir: Path) -> None:
    """The campaign file is edited after the run: the result would name one model and carry the
    environment (NIM_MODEL_PATH) of another."""
    code, out = WR.write(run_dir)
    assert code == 0 and WR.written(run_dir)["model"] == "hf://org/m"
    WR.edit_campaign(run_dir, model=OTHER)
    code, out = WR.write(run_dir)
    assert code == 3 and WR.codes(out) == ["model_source_mismatch"]
    assert OTHER not in json.dumps(out) and "NIM_MODEL_PATH" in out["errors"][0]["fix"]
    # the earlier result is gone too: nim-deploy --from never reads it as current
    assert not (run_dir / "r/final/recommended_config.json").exists()


def test_the_writer_keeps_the_check_when_model_free_is_false(run_dir: Path) -> None:
    """`false` is no way round it: the image rule still says the measured NIM is model-free."""
    WR.edit_campaign(run_dir, model=OTHER, model_free=False)
    code, out = WR.write(run_dir)
    assert code == 3 and WR.codes(out) == ["model_source_mismatch"]


def test_the_writer_checks_a_mirror_that_the_flag_marks_as_model_free(tmp_path: Path) -> None:
    block = {**copy.deepcopy(WR.DOCKER_BLOCK), "image": MIRROR}
    block["env"] = {"NIM_MODEL_PATH": "hf://org/m", "NIM_SERVED_MODEL_NAME": "m",
                    "NIM_MODEL_PROFILE": MF.PIN}  # fmt: skip
    run_dir = measured(tmp_path, docker=block, model_free=True)
    WR.edit_campaign(run_dir, model=OTHER)
    # the fake host reports the digest of another repository for a mirror: the digest stays null
    code, out = WR.write(run_dir, "--allow-unpinned-image")
    assert code == 3 and WR.codes(out) == ["model_source_mismatch"]
    WR.edit_campaign(run_dir, model="hf://org/m")
    code, out = WR.write(run_dir, "--allow-unpinned-image")
    assert code == 0 and WR.written(run_dir)["model"] == "hf://org/m"


def test_the_writer_leaves_a_catalog_nim_alone(tmp_path: Path) -> None:
    block = {"image": "nvcr.io/nim/meta/llama-3.1-8b-instruct:1.8.0", "gpus": "2,3",
             "env": {"NIM_MODEL_PATH": "/opt/nim/workspace/model-store", "NIM_MODEL_PROFILE": WR.PROFILE},
             "env_from_host": ["NGC_API_KEY"]}  # fmt: skip
    run_dir = WR.measure(tmp_path, docker=block, model="meta/llama-3.1-8b-instruct")
    code, out = WR.write(run_dir, "--allow-unpinned-image")
    assert code == 0, WR.codes(out)
    assert WR.written(run_dir)["model"] == "meta/llama-3.1-8b-instruct"


def save_env(run_dir: Path, *source: dict[str, Any]) -> None:
    """Write the NIMService the runner saved for each case: the environment of the guards, with
    SOURCE as the NIM_MODEL_PATH entry (none leaves it out)."""
    env = [{"name": "NIM_SERVED_MODEL_NAME", "value": "m"},
           {"name": "NIM_MODEL_PROFILE", "value": MF.PIN}, *source]  # fmt: skip
    for cid in ("before", "mnt4096"):
        saved = run_dir / "r" / cid / "deploy.json"
        deployed = json.loads(saved.read_text())
        deployed["spec"]["env"] = env
        saved.write_text(json.dumps(deployed))


def test_the_writer_refuses_a_source_the_measured_nim_took_from_a_reference(
    run_dir: Path, tmp_path: Path
) -> None:
    """The NIMService that ran set NIM_MODEL_PATH with valueFrom: its value was never read, so
    `model` was never compared with it and the result would name a model nobody showed it ran."""
    WR.operator_run(run_dir, f"nvcr.io/nim/nvidia/vllm-model-free-nim@{WR.DIGEST}")
    save_env(run_dir, {"name": "NIM_MODEL_PATH", "value": "hf://org/m"})
    code, out = WR.write(run_dir)
    assert code == 0, WR.codes(out)  # a plain source that is the campaign's model is written
    assert WR.written(run_dir)["env"]["NIM_MODEL_PATH"] == "hf://org/m"
    save_env(run_dir, {"name": "NIM_MODEL_PATH", "valueFrom": REFERENCE})
    for model in ("hf://org/m", OTHER):  # a `model` that happens to be right cannot be proved
        WR.edit_campaign(run_dir, model=model)
        code, out = WR.write(run_dir)
        assert code == 3 and WR.codes(out) == ["model_source_unreadable"], model
        assert "plain value" in out["errors"][0]["fix"]
        # the earlier result is gone too: nim-deploy --from never reads it as current
        assert not (run_dir / "r/final/recommended_config.json").exists()
    # no NIM_MODEL_PATH at all in what ran: nothing to compare either
    save_env(run_dir)
    code, out = WR.write(run_dir)
    assert code == 3 and WR.codes(out) == ["model_source_missing"]
    assert not (run_dir / "r/final/recommended_config.json").exists()
    # a catalog NIM needs no NIM_MODEL_PATH: only a model-free result names its source
    block = {"image": "nvcr.io/nim/meta/llama-3.1-8b-instruct:1.8.0", "gpus": "2,3",
             "env": {"NIM_MODEL_PROFILE": WR.PROFILE}, "env_from_host": ["NGC_API_KEY"]}  # fmt: skip
    (tmp_path / "catalog").mkdir()
    catalog = WR.measure(tmp_path / "catalog", docker=block, model="meta/llama-3.1-8b-instruct")
    code, out = WR.write(catalog, "--allow-unpinned-image")
    assert code == 0, WR.codes(out)
    assert "NIM_MODEL_PATH" not in WR.written(catalog)["env"]


# --- "model_free": false -----------------------------------------------------------------------


def test_model_free_false_does_not_switch_the_review_off(tmp_path: Path) -> None:
    """With `false` the review of a hostile campaign used to report no error at all."""
    block, cands = hostile(tmp_path)
    unset = review(tmp_path, block, candidates=cands)
    assert sorted(codes(unset)) == ["engine_arg_refused", "env_refused", "env_refused",
                                    "model_dir_extra_mount"]  # fmt: skip
    for flag in (True, False):
        found = review(tmp_path, block, candidates=cands, model_free=flag)
        expected = sorted([*codes(unset), *([] if flag else ["bad_input"])])
        assert sorted(codes(found)) == expected, flag


def test_model_free_false_is_refused_on_a_model_free_image_like_nim_deploy_does(tmp_path: Path) -> None:
    code, out = MF.dry(tmp_path, model_free=False)
    assert code == 2 and out["state"] == "error" and codes(out) == ["bad_input"]
    error = out["errors"][0]
    assert '"model_free": false is refused for a model-free image' in error["message"]
    assert "source, argument and env checks" in error["message"]
    assert "Leave model_free out" in error["fix"] and "catalog image" in error["fix"]
    assert not (tmp_path / "r").exists()  # nothing was written and nothing was started
    # unset and true plan as before
    assert MF.dry(tmp_path)[0] == 0 and MF.dry(tmp_path, model_free=True)[0] == 0


def test_the_hostile_campaign_is_refused_whatever_model_free_says(tmp_path: Path) -> None:
    block, cands = hostile(tmp_path)
    expected = ["engine_arg_refused", "env_refused", "env_refused", "model_dir_extra_mount"]
    code, out = MF.dry(tmp_path, block, candidates=cands)
    assert code == 2 and sorted(codes(out)) == expected
    for flag, extra in ((True, []), (False, ["bad_input"])):
        code, out = MF.dry(tmp_path, block, candidates=cands, model_free=flag)
        assert code == 2 and sorted(codes(out)) == sorted([*expected, *extra]), flag
    # the live run is refused the same way: the plan is not needed to see it
    path, env = D.setup(tmp_path, docker=block, candidates=cands, model_free=False)
    code, out = D.go(tmp_path, path, env)
    assert code == 2 and "env_refused" in codes(out) and "bad_input" in codes(out)
    assert not (tmp_path / "r").exists()


def test_every_model_free_repository_spelling_refuses_false(tmp_path: Path) -> None:
    images = (
        "nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.7",
        "nvcr.io/nim/nvidia/vllm-model-free-nim-experimental:2.1.7",
        "nvcr.io/nim/nvidia/model-free-nim-pb6:2.1.4",
        "nvcr.io/nim/nvidia/vllm-model-free-nim@sha256:" + "ab" * 32,
        "nvcr.io/nim/nvidia/sglang-model-free-nim:2.1.7",  # also refused as an unsupported engine
        "nvcr.io/nim/nvidia/model-free-nim:2.0.13",  # also refused as end of support
    )
    for image in images:
        found = review(tmp_path, MF.docker_block(tmp_path, image=image), model_free=False)
        assert "bad_input" in codes(found), image
    # a repository the rule does not recognise: `false` says what the rule says, and is accepted
    mirror = MF.docker_block(tmp_path, image=MIRROR)
    assert review(tmp_path, mirror, model_free=False)["errors"] == []
    assert review(tmp_path, mirror)["errors"] == []


def test_the_flag_still_adds_the_checks_for_an_image_the_rule_does_not_recognise(tmp_path: Path) -> None:
    mirror = MF.docker_block(tmp_path, image=MIRROR)
    mirror["env"].pop("NIM_MODEL_PATH")
    assert MF.dry(tmp_path, mirror)[0] == 0  # not a model-free repository: no model-free rules
    code, out = MF.dry(tmp_path, mirror, model_free=True)
    assert code == 2 and codes(out) == ["model_source_missing"]
    assert MF.dry(tmp_path, mirror, model_free=False)[0] == 0


def test_the_operator_base_is_checked_when_model_free_is_false(tmp_path: Path) -> None:
    path = MF.k8s_campaign(tmp_path, env={"HF_ENDPOINT": "https://hf-mirror.example"})
    out_dir = str(tmp_path / "r")
    code, out = K.run(tmp_path, str(path), "--out", out_dir, "--dry-run")
    assert code == 2 and codes(out) == ["env_refused"]
    edit(path, model_free=False)
    code, out = K.run(tmp_path, str(path), "--out", out_dir, "--dry-run")
    assert code == 2 and sorted(codes(out)) == ["bad_input", "env_refused"]
    code, out = K.run(tmp_path, str(path), "--out", out_dir, "--approved", K.rc.plan_id(path))
    assert code == 2 and sorted(codes(out)) == ["bad_input", "env_refused"]
    assert not (tmp_path / "r").exists()  # nothing was written and nothing was created


def test_the_image_rule_and_the_flag_in_one_place() -> None:
    free, other = "nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.7", MIRROR
    assert ts.is_model_free_campaign(free, None) is True
    assert ts.is_model_free_campaign(free, True) is True
    assert ts.is_model_free_campaign(free, False) is True  # the flag never turns the rule off
    assert ts.is_model_free_campaign(other, None) is False
    assert ts.is_model_free_campaign(other, True) is True  # it only adds an image the rule lacks
    assert ts.is_model_free_campaign(other, False) is False
    assert ts.is_model_free_campaign(None, None) is False and ts.is_model_free_campaign(7, True) is True
    # only a real `true` adds: a truthy value of another type does not
    for odd in (1, "true", "yes", [1]):
        assert ts.is_model_free_campaign(other, odd) is False, odd
    # the runner reads the flag through that rule (the Docker target: the next test)
    c = {"target": "docker", "model_free": False, "docker": {"image": free}}
    assert rc.is_model_free(c) is True
    assert rc.is_model_free({**c, "docker": {"image": other}}) is False
    assert rc.is_model_free({**c, "model_free": True, "docker": {"image": other}}) is True


def docker_target(tmp: Path, image: str, flag: bool | None, **docker: Any) -> Any:
    c: dict[str, Any] = {
        "name": "d1",
        "name_prefix": "p",
        "docker": {"image": image, "gpus": "0,1", **docker},
    }
    c["docker"].setdefault("env", {})
    if flag is not None:
        c["model_free"] = flag
    return targets.DockerTarget(c, tmp, lambda m: None)


def test_the_docker_target_follows_the_same_rule(tmp_path: Path) -> None:
    free = "nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.7"
    for flag in (None, True, False):
        assert docker_target(tmp_path, free, flag).model_free() is True, flag
    assert docker_target(tmp_path, MIRROR, None).model_free() is False
    assert docker_target(tmp_path, MIRROR, True).model_free() is True
    assert docker_target(tmp_path, MIRROR, False).model_free() is False


def test_a_system_folder_as_the_cache_is_refused_whatever_model_free_says(tmp_path: Path) -> None:
    for flag in (None, False):
        t = docker_target(tmp_path, "nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.7", flag, cache_dir="/etc")
        with pytest.raises(targets.PreconditionError) as caught:
            t.check_model_mounts()
        assert caught.value.code == "dry_run_failed" and "system folder" in str(caught.value), flag
    # the cache folder rule belongs to a model-free campaign: another image keeps its old behaviour
    for flag in (None, False):
        docker_target(tmp_path, MIRROR, flag, cache_dir="/etc").check_model_mounts()
