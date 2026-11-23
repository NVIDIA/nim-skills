# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""scripts/write_recommended.py on the results of a real (fake-docker) campaign run."""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

TESTS = Path(__file__).resolve().parent
SCRIPTS = TESTS.parent / "scripts"
SCRIPT = SCRIPTS / "write_recommended.py"
sys.path.insert(0, str(SCRIPTS))
import targets  # noqa: E402
import write_recommended as wr  # noqa: E402


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# the docker campaign test already holds the fake docker host and the AIPerf stand-in
docker_tests = _load("docker_campaign_fixture", TESTS / "test_docker_target.py")
DIGEST = "sha256:" + "ab" * 32
PROFILE = "tensorrt_llm-h100-bf16-tp2-pp1-throughput"
STAMP = "2026-10-29T08:00:00Z"


DOCKER_BLOCK: dict[str, Any] = {
    "image": "nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.4",
    "gpus": "2,3",
    "env": {
        "NIM_MODEL_PATH": "hf://org/m",
        "NIM_SERVED_MODEL_NAME": "m",
        "NIM_MODEL_PROFILE": PROFILE,
    },
    "env_from_host": ["NGC_API_KEY"],
}
UNPINNED_BLOCK: dict[str, Any] = {
    **DOCKER_BLOCK,
    "env": {k: v for k, v in DOCKER_BLOCK["env"].items() if k != "NIM_MODEL_PROFILE"},
}


def measure(tmp: Path, **over: Any) -> Path:
    """Run a two-candidate docker campaign to the end: the untuned NIM and a tuned one."""
    fields: dict[str, Any] = {
        "docker": DOCKER_BLOCK,
        "model": "meta/llama-3.1-8b-instruct",
        "model_profile": PROFILE,
        "image_digest": DIGEST,
        "sla": {"metric": "ttft_p99", "max_ms": 500},
        "candidates": [
            {"id": "before", "gpus": 2},
            {"id": "mnt4096", "gpus": 2, "args": ["--max-num-batched-tokens", "4096"]},
        ],
    }
    fields.update(over)
    fields = {k: v for k, v in fields.items() if v is not None}  # None leaves the key out
    path, env = docker_tests.setup(tmp, **fields)
    code, _ = docker_tests.go(tmp, path, env)
    assert code == 0
    return tmp


@pytest.fixture(scope="module")
def finished(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A finished two-candidate docker campaign: the untuned NIM and --max-num-batched-tokens."""
    return measure(tmp_path_factory.mktemp("campaign"))


@pytest.fixture
def run_dir(finished: Path, tmp_path: Path) -> Path:
    shutil.copytree(finished, tmp_path / "run")
    return tmp_path / "run"


def edit_campaign(run_dir: Path, **changes: Any) -> None:
    path = run_dir / "campaign.json"
    c = json.loads(path.read_text())
    for key, value in changes.items():
        if value is None:
            c.pop(key, None)
        else:
            c[key] = value
    path.write_text(json.dumps(c))


def write(run_dir: Path, *extra: str) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            str(run_dir / "campaign.json"),
            "--out",
            str(run_dir / "r"),
            "--created-at",
            STAMP,
            *extra,
        ],
        env={
            **os.environ,
            "NIM_TUNE_DOCKER": str(run_dir / "docker"),
            "FAKE_DB": str(run_dir / "db.json"),
        },
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        timeout=120,
        check=False,
    )
    out = json.loads(proc.stdout)
    assert set(out) == {"ok", "state", "next", "facts", "errors"}
    return proc.returncode, out


def written(run_dir: Path) -> dict[str, Any]:
    result: dict[str, Any] = json.loads((run_dir / "r/final/recommended_config.json").read_text())
    return result


def codes(out: dict[str, Any]) -> list[str]:
    return [e["code"] for e in out["errors"]]


def test_winner_is_written_and_matches_the_schema(run_dir: Path) -> None:
    edit_campaign(run_dir, gpu_name="NVIDIA H100 NVL")
    code, out = write(run_dir)
    assert code == 0 and out["state"] == "written" and out["next"] == "done"
    record = written(run_dir)
    assert record == {
        "apiVersion": "nim-tune/v1",
        "kind": "RecommendedConfig",
        "created_at": STAMP,
        "campaign": "d1",
        "model": "meta/llama-3.1-8b-instruct",
        "image": "nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.4",
        "image_digest": DIGEST,
        "model_profile": PROFILE,
        "target": "docker",
        "gpus": 2,
        "gpu_name": "NVIDIA H100 NVL",
        "replicas": 1,
        "args": ["--max-num-batched-tokens", "4096"],
        "env": DOCKER_BLOCK["env"],
        "env_from_host": ["NGC_API_KEY"],
        "baseline_won": False,
        "verdict": record["verdict"],
    }
    assert 0 < len(record["verdict"]) <= 300
    schema = json.loads(wr.SCHEMA.read_text())
    assert wr.schema_errors(record, schema) == []
    assert set(record) == set(schema["required"]) | {"image_digest"}


def test_an_env_file_is_refused_because_its_contents_are_never_read(tmp_path: Path) -> None:
    secrets = tmp_path.parent / (tmp_path.name + "-secrets.env")
    secrets.write_text("HF_TOKEN=placeholder\n")
    run_dir = measure(tmp_path, docker={**DOCKER_BLOCK, "env_file": str(secrets)})
    code, out = write(run_dir)
    assert code == 3 and codes(out) == ["env_file_unrecorded"]
    fix = out["errors"][0]["fix"]
    assert "docker.env" in fix and "env_from_host" in fix and "--env-file-secrets-only" in fix
    assert not (run_dir / "r/final/recommended_config.json").exists()


def test_a_secrets_only_env_file_is_written_with_a_warning(tmp_path: Path) -> None:
    secrets = tmp_path.parent / (tmp_path.name + "-secrets.env")
    secrets.write_text("HF_TOKEN=placeholder\n")
    run_dir = measure(tmp_path, docker={**DOCKER_BLOCK, "env_file": str(secrets)})
    code, out = write(run_dir, "--env-file-secrets-only")
    assert code == 0
    assert any("env_file" in w and "not recorded" in w for w in out["facts"]["warnings"])
    assert "HF_TOKEN" not in json.dumps(written(run_dir))


def test_a_campaign_changed_after_the_measurement_is_refused(run_dir: Path) -> None:
    c = json.loads((run_dir / "campaign.json").read_text())
    c["docker"]["env"]["NIM_KV_CACHE_PERCENT"] = "0.9"
    c["candidates"][1]["args"] = ["--max-num-batched-tokens", "8192"]
    edit_campaign(run_dir, docker=c["docker"], candidates=c["candidates"])
    code, out = write(run_dir)
    assert code == 3 and codes(out) == ["campaign_changed"]
    message = out["errors"][0]["message"]
    assert "mnt4096" in message and "args" in message and "docker.env" in message
    assert not (run_dir / "r/final/recommended_config.json").exists()


def test_the_baseline_is_bound_to_its_measurement_too(run_dir: Path) -> None:
    for src in (run_dir / "r/before").glob("c*-r*"):
        for csv in src.iterdir():
            shutil.copy(csv, run_dir / "r/mnt4096" / src.name / csv.name)
    c = json.loads((run_dir / "campaign.json").read_text())
    c["candidates"][0]["gpus"] = 1
    edit_campaign(run_dir, candidates=c["candidates"])
    code, out = write(run_dir)
    assert (code, codes(out)) == (3, ["campaign_changed"])
    assert "before" in out["errors"][0]["message"]


def test_results_without_the_recorded_settings_are_refused(run_dir: Path) -> None:
    state_path = run_dir / "r/campaign_state.json"
    state = json.loads(state_path.read_text())
    del state["candidates"]["mnt4096"]["measured"]
    state_path.write_text(json.dumps(state))
    code, out = write(run_dir)
    assert code == 3 and codes(out) == ["measured_config_unrecorded"]


def test_a_campaign_without_gpu_name_writes_null_and_warns(run_dir: Path) -> None:
    code, out = write(run_dir)
    assert code == 0 and written(run_dir)["gpu_name"] is None
    assert any("gpu_name is null" in w for w in out["facts"]["warnings"])


def test_the_runner_refuses_an_empty_gpu_name(run_dir: Path) -> None:
    edit_campaign(run_dir, gpu_name=" ")
    code, out = write(run_dir)
    assert code == 2 and codes(out) == ["bad_field_type"]


def test_the_two_schema_copies_are_identical() -> None:
    consumer = TESTS.parents[1] / "nim-deploy" / "references" / "tune-result.schema.json"
    if not consumer.exists():
        pytest.skip("nim-deploy is not installed next to nim-tune")
    assert consumer.read_bytes() == wr.SCHEMA.read_bytes()


def test_the_schema_catches_a_bad_file() -> None:
    schema = json.loads(wr.SCHEMA.read_text())
    problems = wr.schema_errors(
        {"apiVersion": "nim-tune/v2", "args": "x", "gpus": 0, "extra": 1}, schema
    )
    text = " ".join(problems)
    assert "apiVersion" in text and "$.args" in text and "$.gpus" in text
    assert "unknown field 'extra'" in text and "missing 'model'" in text


def test_dry_run_writes_nothing(run_dir: Path) -> None:
    code, out = write(run_dir, "--dry-run")
    assert code == 0 and out["facts"]["written"] is False
    assert not (run_dir / "r/final/recommended_config.json").exists()


def test_baseline_win_has_no_args_and_the_base_env(run_dir: Path) -> None:
    # the candidate's runs become the untuned NIM's numbers: nothing is separable, so it loses
    for src in (run_dir / "r/before").glob("c*-r*"):
        for csv in src.iterdir():
            shutil.copy(csv, run_dir / "r/mnt4096" / src.name / csv.name)
    code, out = write(run_dir)
    assert code == 0 and out["facts"]["baseline_won"] is True
    record = written(run_dir)
    # the same kind of env as a candidate win (test above): the base env it was measured with
    base_env = DOCKER_BLOCK["env"]
    assert record["args"] == [] and record["baseline_won"] is True
    assert (
        record["env"]
        == base_env
        == json.loads((run_dir / "campaign.json").read_text())["docker"]["env"]
    )
    assert wr.schema_errors(record, json.loads(wr.SCHEMA.read_text())) == []


def test_a_winner_inside_the_noise_is_not_promoted(run_dir: Path) -> None:
    comparisons = [
        {"case": "x", "metric": "ttft_p99", "verdict": "within_noise"},
        {"case": "x", "metric": "otps_avg", "verdict": "within_noise"},
    ]
    assert wr.separated(comparisons, "x", "ttft_p99") == (
        "x is not better than the untuned NIM outside the repeat spread"
    )
    comparisons.append({"case": "x", "metric": "ttft_p99", "verdict": "worse"})
    assert wr.separated(comparisons, "x", "ttft_p99") == (
        "x is worse than the untuned NIM on ttft_p99"
    )
    comparisons[-1]["verdict"] = "better"
    assert wr.separated(comparisons, "x", "ttft_p99") is None


def test_no_profile_is_an_error_never_a_guess(tmp_path: Path) -> None:
    run_dir = measure(tmp_path, docker=UNPINNED_BLOCK, model_profile=None)
    code, out = write(run_dir)
    assert code == 3 and codes(out) == ["profile_unknown"]
    assert "model_profile" in out["errors"][0]["fix"]
    assert not (run_dir / "r/final/recommended_config.json").exists()


def test_a_profile_label_without_a_pin_in_the_measured_env_is_refused(tmp_path: Path) -> None:
    # model_profile is only a label: the runner does not use it, so the NIM may have auto-selected
    run_dir = measure(tmp_path, docker=UNPINNED_BLOCK)
    code, out = write(run_dir)
    assert code == 3 and codes(out) == ["profile_not_pinned"]
    assert "NIM_MODEL_PROFILE" in out["errors"][0]["fix"] and "label" in out["errors"][0]["message"]
    assert not (run_dir / "r/final/recommended_config.json").exists()


def test_a_candidate_env_pin_counts_as_measured_evidence(tmp_path: Path) -> None:
    pinned = {"id": "mnt4096", "gpus": 2, "args": ["--max-num-batched-tokens", "4096"]}
    pinned["env"] = {"NIM_MODEL_PROFILE": PROFILE}
    pinned["engagement_pattern"] = "max-num-batched-tokens"
    candidates = [{"id": "before", "gpus": 2}, pinned]
    run_dir = measure(tmp_path, docker=UNPINNED_BLOCK, candidates=candidates)
    code, _ = write(run_dir)
    assert code == 0 and written(run_dir)["model_profile"] == PROFILE


def test_the_profile_comes_from_the_pinned_env(tmp_path: Path) -> None:
    run_dir = measure(tmp_path)
    edit_campaign(run_dir, model_profile=None)  # a label, not part of what was measured
    code, _ = write(run_dir)
    assert code == 0 and written(run_dir)["model_profile"] == PROFILE


def test_two_profiles_conflict(tmp_path: Path) -> None:
    other = {**DOCKER_BLOCK, "env": {**DOCKER_BLOCK["env"], "NIM_MODEL_PROFILE": "other-profile"}}
    run_dir = measure(tmp_path, docker=other)
    code, out = write(run_dir)
    assert code == 3 and codes(out) == ["profile_conflict"]
    assert "other-profile" in out["errors"][0]["message"] and PROFILE in out["errors"][0]["message"]


def test_no_digest_is_an_error_unless_the_user_allows_it(
    run_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_NO_DIGEST", "1")
    code, out = write(run_dir)
    assert code == 3 and codes(out) == ["image_digest_unknown"]
    assert "RepoDigests" in out["errors"][0]["fix"]
    code, out = write(run_dir, "--allow-unpinned-image")
    assert code == 0 and written(run_dir)["image_digest"] is None
    assert out["facts"]["warnings"]


def test_a_digest_in_the_image_reference_matches_the_measured_image(tmp_path: Path) -> None:
    pinned = {**DOCKER_BLOCK, "image": DOCKER_BLOCK["image"] + "@" + DIGEST}
    run_dir = measure(tmp_path, docker=pinned, image_digest=None)
    code, _ = write(run_dir)
    record = written(run_dir)
    assert code == 0 and record["image_digest"] == DIGEST and "@" not in record["image"]


def test_two_digests_conflict(tmp_path: Path) -> None:
    pinned = {**DOCKER_BLOCK, "image": DOCKER_BLOCK["image"] + "@sha256:" + "cd" * 32}
    run_dir = measure(tmp_path, docker=pinned)
    code, out = write(run_dir)
    assert code == 3 and codes(out) == ["image_digest_conflict"]


@pytest.mark.parametrize("source", ["campaign", "reference"])
@pytest.mark.parametrize("flag", [(), ("--allow-unpinned-image",)])
def test_docker_inspection_failure_never_uses_a_supplied_digest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, source: str, flag: tuple[str, ...]
) -> None:
    # An unavailable measured image must refuse the hand-off, even with a supplied digest.
    docker = {**DOCKER_BLOCK, "image": DOCKER_BLOCK["image"] + "@" + DIGEST}
    run_dir = measure(
        tmp_path,
        docker=docker if source == "reference" else DOCKER_BLOCK,
        image_digest=DIGEST if source == "campaign" else None,
    )
    monkeypatch.setenv("FAKE_IMAGE_INSPECT_FAIL", "1")
    code, out = write(run_dir, *flag)
    assert code == 3 and codes(out) == ["image_digest_unavailable"]
    assert not (run_dir / "r/final/recommended_config.json").exists()


def test_docker_digest_is_obtained_without_campaign_metadata(run_dir: Path) -> None:
    # Only the immutable image ID from the saved container may be inspected.
    edit_campaign(run_dir, image_digest=None)
    code, _ = write(run_dir)
    assert code == 0 and written(run_dir)["image_digest"] == DIGEST
    calls = json.loads((run_dir / "db.json").read_text())["calls"]
    assert ["image", "inspect"] in calls
    assert ["inspect", "sha256:" + "ef" * 32] in calls


def test_campaign_digest_must_match_the_measured_container(run_dir: Path) -> None:
    # A supplied digest remains a consistency check, never the source of the pin.
    edit_campaign(run_dir, image_digest="sha256:" + "cd" * 32)
    code, out = write(run_dir)
    assert code == 3 and codes(out) == ["image_digest_conflict"]


@pytest.mark.parametrize("contents", [None, "[]", '[{"Config": {"Image": "tag:1"}}]'])
def test_missing_container_evidence_refuses_the_docker_handoff(
    run_dir: Path, contents: str | None
) -> None:
    # Campaign metadata cannot stand in for missing measured container evidence.
    for path in (run_dir / "r/mnt4096").glob("*.pod.json"):
        if contents is None:
            path.unlink()
        else:
            path.write_text(contents)
    code, out = write(run_dir, "--allow-unpinned-image")
    assert code == 3 and codes(out) == ["image_digest_unavailable"]


def test_the_cluster_reported_digest_is_found(tmp_path: Path) -> None:
    pod = {"status": {"containerStatuses": [{"imageID": f"nvcr.io/nim/x@{DIGEST}"}]}}
    (tmp_path / "c1").mkdir()
    (tmp_path / "c1" / "p.pod.json").write_text(json.dumps(pod))
    assert wr.pod_digests(tmp_path, "c1") == {DIGEST}
    pod["status"]["containerStatuses"][0]["imageID"] = "sha256:abc"  # an id, not a digest
    (tmp_path / "c1" / "p.pod.json").write_text(json.dumps(pod))
    assert wr.pod_digests(tmp_path, "c1") == set()


def test_the_model_must_be_named(run_dir: Path) -> None:
    edit_campaign(run_dir, model=None)
    code, out = write(run_dir)
    assert code == 3 and codes(out) == ["model_unknown"]


def test_an_untagged_image_is_refused(tmp_path: Path) -> None:
    untagged = {**DOCKER_BLOCK, "image": "nvcr.io/nim/nvidia/vllm-model-free-nim"}
    run_dir = measure(tmp_path, docker=untagged)
    code, out = write(run_dir)
    assert code == 3 and codes(out) == ["image_untagged"]


def test_no_case_within_the_target_gives_no_recommendation(run_dir: Path) -> None:
    edit_campaign(run_dir, sla={"metric": "ttft_p99", "max_ms": 1})
    code, out = write(run_dir)
    assert code == 3 and codes(out) == ["no_recommendation"]


def test_a_campaign_without_a_target_is_refused(run_dir: Path) -> None:
    edit_campaign(run_dir, sla=None)
    code, out = write(run_dir)
    assert code == 3 and codes(out) == ["sla_missing"]


def test_missing_results_say_how_to_get_them(run_dir: Path) -> None:
    shutil.rmtree(run_dir / "r")
    code, out = write(run_dir)
    assert code == 3 and codes(out) == ["results_unreadable"]


def test_unengaged_or_unchecked_winners_are_not_promoted(run_dir: Path) -> None:
    state_path = run_dir / "r/campaign_state.json"
    state = json.loads(state_path.read_text())
    state["candidates"]["mnt4096"]["needs_accuracy_check"] = True
    state_path.write_text(json.dumps(state))
    code, out = write(run_dir)
    assert code == 3 and codes(out) == ["accuracy_check_needed"]
    code, _ = write(run_dir, "--accuracy-checked")
    assert code == 0
    state["candidates"]["mnt4096"]["engagement"] = {"p": {"state": "unconfirmed"}}
    state_path.write_text(json.dumps(state))
    code, out = write(run_dir, "--accuracy-checked")
    assert code == 3 and codes(out) == ["winner_not_engaged"]


def test_the_runner_refuses_a_bad_digest_or_profile_field(run_dir: Path) -> None:
    edit_campaign(run_dir, image_digest="latest", model_profile="")
    code, out = write(run_dir)
    assert code == 2 and set(codes(out)) == {"bad_image_digest", "bad_field_type"}


def test_the_nim_operator_record_gives_image_env_and_secret_names(tmp_path: Path) -> None:
    # the rendered NIMService the runner saves as deploy.json (targets.render)
    deployed = {
        "spec": {
            "image": {"repository": "nvcr.io/nim/meta/llama-3.1-8b-instruct", "tag": "1.8.0"},
            "env": [
                {"name": "NIM_SERVED_MODEL_NAME", "value": "m"},
                {"name": "HF_TOKEN", "valueFrom": {"secretKeyRef": {"name": "hf", "key": "t"}}},
            ],
        }
    }
    (tmp_path / "c1").mkdir()
    (tmp_path / "c1" / "deploy.json").write_text(json.dumps(deployed))
    image, env, secrets = wr.operator_config(tmp_path, "c1")
    assert image == "nvcr.io/nim/meta/llama-3.1-8b-instruct:1.8.0"
    assert env == {"NIM_SERVED_MODEL_NAME": "m"} and secrets == ["HF_TOKEN"]


def test_a_failed_candidate_is_never_hidden_behind_a_baseline_win(run_dir: Path) -> None:
    state_path = run_dir / "r/campaign_state.json"
    state = json.loads(state_path.read_text())
    state["candidates"]["mnt4096"].update(status="failed", kind="config", reason="x")
    state_path.write_text(json.dumps(state))
    code, out = write(run_dir)
    assert code == 3 and codes(out) == ["candidate_not_measured"]
    assert "mnt4096 (failed)" in out["errors"][0]["message"]


@pytest.mark.parametrize(
    "refs, expected",
    [
        (
            [
                "nvcr.io/nim/nvidia/vllm-model-free-nim@" + DIGEST,
                "mirror.example/nim@sha256:" + "cd" * 32,
            ],
            DIGEST,
        ),
        (["mirror.example/nim@" + DIGEST], None),
    ],
)
def test_docker_handoff_uses_only_the_configured_repository(
    run_dir: Path, monkeypatch: pytest.MonkeyPatch, refs: list[str], expected: str | None
) -> None:
    """Unrelated image aliases cannot supply a deployment digest or cause conflicts."""
    monkeypatch.setenv("FAKE_REPO_DIGESTS", json.dumps(refs))
    code, out = write(run_dir)
    if expected:
        assert code == 0 and written(run_dir)["image_digest"] == expected
    else:
        assert code == 3 and codes(out) == ["image_digest_unknown"]


@pytest.mark.parametrize(
    "image, ref, expected",
    [
        ("docker.io/library/ubuntu:24.04", "ubuntu", True),
        ("docker.io/nvidia/nim:1", "nvidia/nim", True),
        ("nvidia/nim:1", "index.docker.io/nvidia/nim", True),
        ("registry.example:5000/nim:1", "registry.example:5000/nim", True),
        ("registry.example:5000/nim:1", "registry.example/nim", False),
    ],
)
def test_measured_repository_matching_accepts_equivalent_docker_names(
    run_dir: Path, monkeypatch: pytest.MonkeyPatch, image: str, ref: str, expected: bool
) -> None:
    """Docker Hub aliases match; a different registry or port cannot provide a digest."""
    c = json.loads((run_dir / "campaign.json").read_text())
    c["docker"]["image"] = image
    monkeypatch.setattr(
        targets.DockerTarget,
        "docker",
        lambda self, *args: subprocess.CompletedProcess(
            args, 0, json.dumps([{"RepoDigests": [ref + "@" + DIGEST]}]), ""
        ),
    )
    assert wr.docker_digests(c, run_dir / "r", "mnt4096") == ({DIGEST} if expected else set())


@pytest.mark.parametrize("allow_unpinned", [False, True])
@pytest.mark.parametrize("separate_record", [False, True])
@pytest.mark.parametrize("missing_refs", [[], ["mirror.example/nim@" + DIGEST]])
def test_a_partial_measured_digest_never_pins_a_recommendation(
    run_dir: Path, monkeypatch: pytest.MonkeyPatch, allow_unpinned: bool,
    separate_record: bool, missing_refs: list[str]
) -> None:
    """One container's digest cannot cover another measured container's missing evidence."""
    folder = run_dir / "r/mnt4096"
    path = next(folder.glob("*.pod.json"))
    boxes = json.loads(path.read_text())
    different_id = "sha256:" + "12" * 32
    other = {**boxes[0], "Image": different_id}
    if separate_record:
        (folder / "another.pod.json").write_text(json.dumps([other]))
    else:
        path.write_text(json.dumps([*boxes, other]))
    monkeypatch.setenv("FAKE_REPO_DIGESTS_BY_IMAGE", json.dumps({different_id: missing_refs}))
    code, result = write(run_dir, *(["--allow-unpinned-image"] if allow_unpinned else []))
    assert code == 3 and codes(result) == ["image_digest_unavailable"]
    assert "measured container" in result["errors"][0]["message"]
    assert not (run_dir / "r/final/recommended_config.json").exists()
