# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Tests for scripts/nb_compare.py: baseline matching, verdicts and the report."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import nb_accuracy  # noqa: E402
import nb_common  # noqa: E402
import nb_compare  # noqa: E402
import nb_families  # noqa: E402
import nb_perf  # noqa: E402
import nb_stats  # noqa: E402
import nb_suites  # noqa: E402

PERF_SECTION: dict[str, Any] = {
    "aiperf_version": "0.13.0",
    "client_image": "python:3.12-slim",
    "isl": 1024,
    "osl": 256,
    "loads": [8],
    "repeats": 3,
    "seeds": [801, 802, 803],
    "tokenizer": "tok",
    "requests_per_load": {"8": 80},
    "extra_inputs": {"ignore_eos": True},
}
ACC_SECTION: dict[str, Any] = {
    "gym_image": "img@sha256:" + "cd" * 32,
    "sets": ["gsm8k"],
    "limits": {"gsm8k": None},
    "repeats": 1,
    "temperature": 0.0,
    "max_output_tokens": 4096,
    "judge": None,
}


def metrics(ttft: list[float], itl: list[float], otps: list[float]) -> dict[str, Any]:
    def stat(values: list[float]) -> dict[str, Any]:
        return {
            "mean": sum(values) / len(values),
            "min": min(values),
            "max": max(values),
            "values": values,
        }

    return {
        "ttft_avg": stat(ttft),
        "ttft_p99": stat(ttft),
        "itl_avg": stat(itl),
        "itl_p99": stat(itl),
        "otps_avg": stat(otps),
    }


def make_perf_run(
    folder: Path, ttft: list[float], itl: list[float], otps: list[float], **section: Any
) -> Path:
    manifest = {"model": "m", "endpoint": "http://x", "perf": {**PERF_SECTION, **section}}
    nb_common.write_json(folder / "manifest.json", manifest)
    summary = {"loads": {"8": {"repeats": 3, "metrics": metrics(ttft, itl, otps)}}}
    nb_common.write_json(folder / "perf" / "summary.json", {**summary, "incomplete": []})
    return folder


def make_acc_run(
    folder: Path, rewards: list[float], items_hash: str = "h1", **section: Any
) -> Path:
    manifest = {"model": "m", "accuracy": {**ACC_SECTION, **section}}
    nb_common.write_json(folder / "manifest.json", manifest)
    scores = {"items_hash": items_hash, "rewards": rewards, "plan_id": "p"}
    nb_common.write_json(folder / "accuracy" / "gsm8k" / "scores.json", scores)
    entry = {"items": len(rewards), "score": 90.0, "low": 88.0, "high": 92.0}
    nb_common.write_json(folder / "accuracy" / "summary.json", {"sets": {"gsm8k": entry}})
    return folder


@pytest.mark.parametrize("other_target", ["local", "kubernetes"])
def test_perf_rejects_mixed_client_targets(tmp_path: Path, other_target: str) -> None:
    candidate = make_perf_run(tmp_path / "candidate", [50] * 3, [20] * 3, [100] * 3,
                              client_target="docker", docker_network="bridge")
    baseline = make_perf_run(tmp_path / "baseline", [100] * 3, [20] * 3, [100] * 3,
                             client_target=other_target)
    verdict, errors = nb_compare.compare_perf(
        nb_common.read_json(candidate / "manifest.json"),
        nb_common.read_json(baseline / "manifest.json"),
        candidate,
        baseline,
    )
    assert verdict is None
    assert errors[0]["code"] == "baseline_mismatch"
    assert "client_target" in errors[0]["message"]


def test_manifest_diff_names_only_the_fields_that_differ() -> None:
    a, b = {"x": 1, "y": 2, "z": 3}, {"x": 1, "y": 9, "z": 3}
    assert nb_compare.manifest_diff(a, b, ("x", "y", "z")) == ["y"]
    assert nb_compare.manifest_diff(a, a, ("x", "y", "z")) == []


def test_accuracy_does_not_mix_deployment_generations(tmp_path: Path) -> None:
    folder = make_acc_run(tmp_path / "run", [1.0])
    manifest = nb_common.read_json(folder / "manifest.json")
    manifest["accuracy"]["deployment"] = {"sha256": "first"}
    manifest["plan_ids"] = {"accuracy": "p"}
    summary_path = folder / "accuracy" / "summary.json"
    summary = nb_common.read_json(summary_path)
    summary["deployment"] = summary["sets"]["gsm8k"]["deployment"] = "first"
    nb_common.write_json(summary_path, summary)
    scores_path = folder / "accuracy" / "gsm8k" / "scores.json"
    scores = nb_common.read_json(scores_path)
    scores["deployment"] = "first"
    nb_common.write_json(scores_path, scores)
    assert nb_compare.current_scores(folder, manifest, "gsm8k") == scores
    scores["deployment"] = "second"  # same plan ID, new deployment
    nb_common.write_json(scores_path, scores)
    assert nb_compare.current_scores(folder, manifest, "gsm8k") is None
    summary["deployment"] = summary["sets"]["gsm8k"]["deployment"] = "second"
    nb_common.write_json(summary_path, summary)
    assert nb_compare.current_summary(folder, manifest, "accuracy") is None
    assert "## Accuracy" not in nb_compare.report_md(manifest, folder, {})


def test_perf_does_not_mix_deployment_generations(tmp_path: Path) -> None:
    cand = make_perf_run(
        tmp_path / "c", [40, 41, 42], [2.0, 2.0, 2.1], [600, 610, 620],
        deployment={"sha256": "first"},
    )
    base = make_perf_run(tmp_path / "b", [80, 81, 82], [4.0, 4.1, 4.2], [300, 305, 310])
    manifest = nb_common.read_json(cand / "manifest.json")
    summary_path = cand / "perf" / "summary.json"
    summary = nb_common.read_json(summary_path)
    summary["deployment"] = "first"
    nb_common.write_json(summary_path, summary)
    verdicts, problems = nb_compare.compare_dirs(cand, base, 1.0)
    assert not problems and verdicts["perf"]["loads"]["8"]["verdict"] == "better"
    assert "## Speed" in nb_compare.report_md(manifest, cand, verdicts)

    summary["deployment"] = "second"
    nb_common.write_json(summary_path, summary)
    verdicts, problems = nb_compare.compare_dirs(cand, base, 1.0)
    assert "perf" not in verdicts
    assert [problem["code"] for problem in problems] == ["baseline_mismatch"]
    assert "## Speed" not in nb_compare.report_md(manifest, cand, verdicts)


def test_perf_refuses_a_stale_baseline_deployment(tmp_path: Path) -> None:
    cand = make_perf_run(tmp_path / "c", [40, 41, 42], [2, 2, 2], [600, 610, 620])
    base = make_perf_run(
        tmp_path / "b", [80, 81, 82], [4, 4, 4], [300, 305, 310],
        deployment={"sha256": "first"},
    )
    summary_path = base / "perf" / "summary.json"
    summary = nb_common.read_json(summary_path)
    summary["deployment"] = "first"
    nb_common.write_json(summary_path, summary)
    verdicts, problems = nb_compare.compare_dirs(cand, base, 1.0)
    assert not problems and "perf" in verdicts

    summary["deployment"] = "second"
    nb_common.write_json(summary_path, summary)
    verdicts, problems = nb_compare.compare_dirs(cand, base, 1.0)
    assert "perf" not in verdicts
    assert [problem["code"] for problem in problems] == ["baseline_mismatch"]


def test_lower_is_better_follows_the_metric_name() -> None:
    assert nb_compare.lower_is_better("ttft_p99") and nb_compare.lower_is_better("e2e_avg")
    assert not nb_compare.lower_is_better("otps_avg") and not nb_compare.lower_is_better("rps_avg")


def test_every_key_metric_is_a_metric_the_runs_write() -> None:
    written = set(nb_perf.summarize_run(json.loads((FIXTURE).read_text())))
    assert set(nb_compare.KEY_METRICS) <= written


FIXTURE = Path(__file__).resolve().parent / "fixtures" / "aiperf_export_1_4.json"


def test_a_faster_candidate_is_better(tmp_path: Path) -> None:
    cand = make_perf_run(tmp_path / "c", [40, 41, 42], [2.0, 2.0, 2.1], [600, 610, 620])
    base = make_perf_run(tmp_path / "b", [80, 81, 82], [4.0, 4.1, 4.2], [300, 305, 310])
    verdicts, problems = nb_compare.compare_dirs(cand, base, 1.0)
    assert problems == []
    assert verdicts["perf"]["loads"]["8"]["verdict"] == "better"
    assert verdicts["perf"]["loads"]["8"]["metrics"]["ttft_p99"]["change_pct"] == -49.38


def test_a_slower_candidate_is_worse_and_one_worse_metric_decides(tmp_path: Path) -> None:
    cand = make_perf_run(tmp_path / "c", [40, 41, 42], [2.0, 2.0, 2.1], [300, 305, 310])
    base = make_perf_run(tmp_path / "b", [40, 41, 42], [2.0, 2.0, 2.1], [600, 610, 620])
    verdicts, _ = nb_compare.compare_dirs(cand, base, 1.0)
    assert verdicts["perf"]["loads"]["8"]["verdict"] == "worse"  # only throughput fell


def test_equal_runs_are_the_same(tmp_path: Path) -> None:
    cand = make_perf_run(tmp_path / "c", [40, 41, 42], [2.0, 2.0, 2.1], [600, 610, 620])
    base = make_perf_run(tmp_path / "b", [40, 41, 42], [2.0, 2.0, 2.1], [600, 610, 620])
    verdicts, _ = nb_compare.compare_dirs(cand, base, 1.0)
    assert verdicts["perf"]["loads"]["8"]["verdict"] == "same"


def test_overlapping_repeats_are_within_noise(tmp_path: Path) -> None:
    cand = make_perf_run(tmp_path / "c", [40, 50, 60], [2.0, 2.5, 3.0], [600, 650, 700])
    base = make_perf_run(tmp_path / "b", [45, 55, 62], [2.2, 2.6, 3.1], [590, 640, 690])
    verdicts, _ = nb_compare.compare_dirs(cand, base, 1.0)
    assert verdicts["perf"]["loads"]["8"]["verdict"] == "within_noise"


def test_a_baseline_with_another_setup_is_refused_with_the_field_names(tmp_path: Path) -> None:
    cand = make_perf_run(tmp_path / "c", [40, 41, 42], [2, 2, 2], [600, 610, 620])
    base = make_perf_run(
        tmp_path / "b", [40, 41, 42], [2, 2, 2], [600, 610, 620], aiperf_version="0.12.0", osl=128
    )
    verdicts, problems = nb_compare.compare_dirs(cand, base, 1.0)
    assert verdicts == {}
    assert problems[0]["code"] == "baseline_mismatch"
    assert "aiperf_version, osl" in problems[0]["message"]


def test_endpoint_url_and_model_may_differ(tmp_path: Path) -> None:
    cand = make_perf_run(tmp_path / "c", [40, 41, 42], [2, 2, 2], [600, 610, 620])
    base = make_perf_run(tmp_path / "b", [40, 41, 42], [2, 2, 2], [600, 610, 620])
    manifest = json.loads((base / "manifest.json").read_text())
    manifest.update({"endpoint": "http://other", "model": "other-model"})
    (base / "manifest.json").write_text(json.dumps(manifest))
    assert nb_compare.compare_dirs(cand, base, 1.0)[1] == []


def rewards(wrong: int, total: int = 1000) -> list[float]:
    return [0.0 if i < wrong else 1.0 for i in range(total)]


def test_equal_accuracy_passes(tmp_path: Path) -> None:
    cand = make_acc_run(tmp_path / "c", rewards(100))
    base = make_acc_run(tmp_path / "b", rewards(100))
    verdicts, problems = nb_compare.compare_dirs(cand, base, 1.0)
    assert problems == [] and verdicts["accuracy"]["sets"]["gsm8k"]["verdict"] == "pass"


def test_a_real_drop_fails(tmp_path: Path) -> None:
    cand = make_acc_run(tmp_path / "c", rewards(130))
    base = make_acc_run(tmp_path / "b", rewards(100))
    sets = nb_compare.compare_dirs(cand, base, 1.0)[0]["accuracy"]["sets"]
    assert sets["gsm8k"]["verdict"] == "fail" and sets["gsm8k"]["difference"] == -3.0


def test_a_small_drop_with_a_wide_range_is_inconclusive(tmp_path: Path) -> None:
    cand = make_acc_run(tmp_path / "c", rewards(108))
    base = make_acc_run(tmp_path / "b", rewards(100))
    sets = nb_compare.compare_dirs(cand, base, 1.0)[0]["accuracy"]["sets"]
    assert sets["gsm8k"]["verdict"] == "inconclusive"
    assert sets["gsm8k"]["low"] < -1.0 < sets["gsm8k"]["high"]


def test_another_margin_changes_the_verdict(tmp_path: Path) -> None:
    cand = make_acc_run(tmp_path / "c", rewards(108))
    base = make_acc_run(tmp_path / "b", rewards(100))
    sets = nb_compare.compare_dirs(cand, base, 3.0)[0]["accuracy"]["sets"]
    assert sets["gsm8k"]["verdict"] == "pass"


def test_different_items_are_refused(tmp_path: Path) -> None:
    cand = make_acc_run(tmp_path / "c", rewards(100), items_hash="h1")
    base = make_acc_run(tmp_path / "b", rewards(100), items_hash="h2")
    verdicts, problems = nb_compare.compare_dirs(cand, base, 1.0)
    assert verdicts["accuracy"] == {"sets": {}}
    assert "items_hash of gsm8k" in problems[0]["message"]


def test_another_gym_image_or_temperature_is_refused(tmp_path: Path) -> None:
    cand = make_acc_run(tmp_path / "c", rewards(100))
    base = make_acc_run(tmp_path / "b", rewards(100), temperature=0.7, repeats=4)
    _verdicts, problems = nb_compare.compare_dirs(cand, base, 1.0)
    assert "repeats, temperature" in problems[0]["message"]
    assert set(nb_accuracy.MATCH_FIELDS) >= {"gym_image", "temperature", "max_output_tokens"}


def test_unreadable_or_unrelated_folders_are_bad_input(tmp_path: Path) -> None:
    _v, problems = nb_compare.compare_dirs(tmp_path / "none", tmp_path / "other", 1.0)
    assert problems[0]["code"] == "bad_input"
    cand = make_perf_run(tmp_path / "c", [1, 2, 3], [1, 2, 3], [1, 2, 3])
    base = make_acc_run(tmp_path / "b", rewards(10))
    _v, problems = nb_compare.compare_dirs(cand, base, 1.0)
    assert "share no mode" in problems[0]["message"]


def test_the_report_has_numbers_and_never_the_raw_text(tmp_path: Path) -> None:
    run = make_perf_run(tmp_path / "r", [40, 41, 42], [2, 2, 2], [600, 610, 620])
    make_acc_run(run, rewards(100))
    manifest = json.loads((run / "manifest.json").read_text())
    text = nb_compare.report_md(manifest, run, {})
    assert "## Speed" in text and "## Accuracy" in text and "no baseline" in text
    assert "| 8 | 41.0 |" in text and "| gsm8k | 1000 | 90.0 | 88.0 to 92.0 |" in text
    assert "prompt" not in text.lower() and "answer" not in text.lower()


def test_the_report_says_inconclusive_is_not_proven(tmp_path: Path) -> None:
    run = make_acc_run(tmp_path / "r", rewards(100))
    verdicts = {"accuracy": {"sets": {"gsm8k": {"verdict": "inconclusive"}}}}
    text = nb_compare.report_md({"model": "m"}, run, verdicts)
    assert "inconclusive (not proven)" in text


def test_an_incomplete_load_is_listed_without_a_verdict(tmp_path: Path) -> None:
    run = make_perf_run(tmp_path / "r", [40, 41, 42], [2, 2, 2], [600, 610, 620])
    summary = json.loads((run / "perf" / "summary.json").read_text())
    summary["incomplete"] = [{"load": 32, "counted": 2, "needed": 3}]
    (run / "perf" / "summary.json").write_text(json.dumps(summary))
    text = nb_compare.report_md({"model": "m"}, run, {})
    assert "Load 32 is incomplete: 2 of 3 repeats counted" in text


def test_script_prints_the_key_metrics() -> None:
    proc = subprocess.run(
        [sys.executable, str(SCRIPTS / "nb_compare.py"), "--metrics"],
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        timeout=60,
        check=False,
    )
    assert json.loads(proc.stdout)["facts"]["key_metrics"] == ["ttft_p99", "itl_p99", "otps_avg"]


def test_metrics_cli_requires_the_metrics_flag() -> None:
    proc = subprocess.run(
        [sys.executable, str(SCRIPTS / "nb_compare.py")],
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        timeout=60,
        check=False,
    )
    payload = json.loads(proc.stdout)
    assert (proc.returncode, payload["errors"][0]["code"]) == (nb_common.EXIT_INPUT, "bad_input")
    assert "--metrics" in payload["errors"][0]["message"]


def test_a_baseline_graded_by_another_judge_is_refused(tmp_path: Path) -> None:
    judge = {"endpoint": "http://judge:8000/v1", "model": "a"}
    cand = make_acc_run(tmp_path / "c", rewards(100), judge=judge)
    base = make_acc_run(tmp_path / "b", rewards(100), judge={**judge, "model": "b"})
    verdicts, problems = nb_compare.compare_dirs(cand, base, 1.0)
    assert verdicts == {} and "judge" in problems[0]["message"]
    same = make_acc_run(tmp_path / "s", rewards(100), judge=judge)
    assert nb_compare.compare_dirs(cand, same, 1.0)[1] == []


def test_runs_with_different_images_are_refused(tmp_path: Path) -> None:
    cand = make_perf_run(
        tmp_path / "c", [40, 41, 42], [2, 2, 2], [600, 610, 620], images_per_request=2
    )
    base = make_perf_run(
        tmp_path / "b", [40, 41, 42], [2, 2, 2], [600, 610, 620], images_per_request=1
    )
    _v, problems = nb_compare.compare_dirs(cand, base, 1.0)
    assert "images_per_request" in problems[0]["message"]


def test_a_set_with_no_scores_on_either_side_gets_no_verdict(tmp_path: Path) -> None:
    sets = ["gsm8k", "ifeval"]
    limits = {"gsm8k": None, "ifeval": None}
    cand = make_acc_run(tmp_path / "c", rewards(100), sets=sets, limits=limits)
    base = make_acc_run(tmp_path / "b", rewards(100), sets=sets, limits=limits)
    verdicts, problems = nb_compare.compare_dirs(cand, base, 1.0)  # ifeval failed on both
    assert problems == []
    found = verdicts["accuracy"]["sets"]
    assert found["gsm8k"]["verdict"] == "pass"
    assert found["ifeval"] == {
        "verdict": "no verdict",
        "why": "no scores in the run and baseline",
    }
    (base / "accuracy" / "gsm8k" / "scores.json").unlink()
    found = nb_compare.compare_dirs(cand, base, 1.0)[0]["accuracy"]["sets"]
    assert found["gsm8k"]["why"] == "no scores in the baseline"
    text = nb_compare.report_md({"model": "m"}, cand, {"accuracy": {"sets": found}})
    assert "no verdict: no scores in the baseline" in text
    assert "Test set ifeval has no score in this run. It has no verdict." in text


def test_scores_left_by_an_earlier_plan_are_not_compared(tmp_path: Path) -> None:
    cand = make_acc_run(tmp_path / "c", rewards(100))
    base = make_acc_run(tmp_path / "b", rewards(100))
    manifest = json.loads((cand / "manifest.json").read_text())
    manifest["plan_ids"] = {"accuracy": "newer-plan"}  # the rerun failed and wrote no scores
    (cand / "manifest.json").write_text(json.dumps(manifest))
    found = nb_compare.compare_dirs(cand, base, 1.0)[0]["accuracy"]["sets"]
    assert found["gsm8k"] == {"verdict": "no verdict", "why": "no scores in the run"}


def test_a_set_with_too_few_items_is_inconclusive(tmp_path: Path) -> None:
    cand = make_acc_run(tmp_path / "c", [1.0])
    base = make_acc_run(tmp_path / "b", [1.0])
    found = nb_compare.compare_dirs(cand, base, 1.0)[0]["accuracy"]["sets"]["gsm8k"]
    assert found["verdict"] == "inconclusive" and found["why"] == "under 30 items"
    text = nb_compare.report_md({"model": "m"}, cand, {"accuracy": {"sets": {"gsm8k": found}}})
    assert "inconclusive (not proven): under 30 items" in text


def test_compare_dirs_can_be_held_to_one_mode(tmp_path: Path) -> None:
    cand = make_acc_run(tmp_path / "c", rewards(100))
    base = make_acc_run(tmp_path / "b", rewards(100), temperature=0.7)
    for folder in (cand, base):
        manifest = json.loads((folder / "manifest.json").read_text())
        manifest["perf"] = PERF_SECTION
        (folder / "manifest.json").write_text(json.dumps(manifest))
        nb_common.write_json(folder / "perf" / "summary.json", {"loads": {}, "incomplete": []})
    verdicts, problems = nb_compare.compare_dirs(cand, base, 1.0, ("perf",))
    assert problems == [] and set(verdicts) == {"perf"}  # the old accuracy is not compared
    _v, problems = nb_compare.compare_dirs(cand, base, 1.0)
    assert problems[0]["code"] == "baseline_mismatch"


@pytest.mark.parametrize("summary", [None, {}, {"sets": {}}, {"sets": None}, {"sets": {"gsm8k": None}}, {"sets": {"gsm8k": {"plan_id": "different"}}}])
def test_a_score_is_not_evidence_without_a_successful_set_summary(tmp_path: Path, summary: Any) -> None:
    """An undeletable cached score cannot count after its set failed privacy cleanup."""
    cand = make_acc_run(tmp_path / "c", [1.0] * 1000)
    base = make_acc_run(tmp_path / "b", [1.0] * 1000)
    path = cand / "accuracy/summary.json"
    if summary is None:
        path.unlink()
    else:
        path.write_text(json.dumps(summary))
    verdicts, _problems = nb_compare.compare_dirs(cand, base, 1.0)
    assert verdicts["accuracy"]["sets"]["gsm8k"]["verdict"] == "no verdict"


INVALID_SCORE_HASHES: list[Any] = [None, 123, [], {}, False, "", " \t\n"]
INVALID_SCORE_REWARDS: list[Any] = [
    None, "1.0", 1, {}, [], [None], ["1.0"], [True], [[1.0]],
    [float("nan")], [float("inf")], [float("-inf")], [-0.1], [1.1],
]


@pytest.mark.parametrize("side", ["candidate", "baseline"])
@pytest.mark.parametrize(
    "bad_scores",
    [{}, {"items_hash": "h1"}, {"rewards": [1.0]}]
    + [{"items_hash": h, "rewards": [1.0]} for h in INVALID_SCORE_HASHES]
    + [{"items_hash": "h1", "rewards": r} for r in INVALID_SCORE_REWARDS],
)
def test_invalid_score_fields_produce_no_verdict(
    tmp_path: Path, side: str, bad_scores: dict[str, Any]
) -> None:
    """Missing or malformed comparison inputs must not crash or yield an accuracy verdict."""
    cand = make_acc_run(tmp_path / "candidate", [1.0] * 1000)
    base = make_acc_run(tmp_path / "baseline", [1.0] * 1000)
    folder = cand if side == "candidate" else base
    nb_common.write_json(folder / "accuracy/gsm8k/scores.json", {"plan_id": "p", **bad_scores})
    verdicts, problems = nb_compare.compare_dirs(cand, base, 1.0)
    assert problems == []
    assert verdicts["accuracy"]["sets"]["gsm8k"]["verdict"] == "no verdict"


@pytest.mark.parametrize("values", [[0, 1] * 500, [0.0, 0.5, 1.0] * 334])
def test_valid_numeric_rewards_remain_comparable(tmp_path: Path, values: list[float]) -> None:
    """Valid binary and partial-credit rewards retain the normal paired comparison."""
    cand = make_acc_run(tmp_path / "candidate", values)
    base = make_acc_run(tmp_path / "baseline", values)
    verdicts, problems = nb_compare.compare_dirs(cand, base, 1.0)
    assert problems == []
    assert verdicts["accuracy"]["sets"]["gsm8k"]["verdict"] == "pass"


# --- families ---------------------------------------------------------------------------------


def retrieval_metrics(e2e_p99: list[float], ips: list[float]) -> dict[str, Any]:
    def stat(values: list[float]) -> dict[str, Any]:
        return {"mean": sum(values) / len(values), "min": min(values), "max": max(values), "values": values}

    return {
        "e2e_avg": stat([v / 2 for v in e2e_p99]),
        "e2e_p99": stat(e2e_p99),
        "rps_avg": stat([v / 32 for v in ips]),
        "itps_avg": stat([v * 400 for v in ips]),
        "ips_avg": stat(ips),
    }


def make_family_run(folder: Path, family: str, metrics_by_load: dict[str, Any], **section: Any) -> Path:
    base = {
        **PERF_SECTION,
        "family": family,
        "endpoint_type": nb_families.endpoint_type(family),
        "loads": [int(k) for k in metrics_by_load],
        "requests_per_load": {k: 40 for k in metrics_by_load},
    }
    if family == "embedding":
        base.update({"shape": "passage", "items_per_request": 32, "input_type": "passage", "truncate": "END", "isl": 512})
        base.pop("osl")
    if family == "reranking":
        base.update({"passages": 40, "passage_tokens": 256, "query_tokens": 32, "truncate": "END"})
        base.pop("osl")
        base.pop("isl")
    if family == "bionemo":
        base.update({"nim": "openfold2", "gpus": 1, "warmup_requests": 1, "request_timeout_s": 600, "tokenizer": None})
        for key in ("osl", "isl", "aiperf_version", "client_image"):
            base.pop(key)
    manifest = {"model": "m", "endpoint": "http://x", "perf": {**base, **section}}
    nb_common.write_json(folder / "manifest.json", manifest)
    loads = {k: {"repeats": 3, "metrics": m} for k, m in metrics_by_load.items()}
    nb_common.write_json(folder / "perf" / "summary.json", {"loads": loads, "incomplete": [], "cache_salt": "not_applicable"})
    return folder


def test_family_mismatch_is_baseline_mismatch(tmp_path: Path) -> None:
    load = {"1": retrieval_metrics([10.0, 11.0, 12.0], [100.0, 101.0, 102.0])}
    embed = make_family_run(tmp_path / "e", "embedding", load)
    rerank = make_family_run(tmp_path / "r", "reranking", load)
    _verdicts, problems = nb_compare.compare_dirs(embed, rerank, 1.0)
    assert problems[0]["code"] == "baseline_mismatch" and "family" in problems[0]["message"]
    assert "endpoint_type" in problems[0]["message"]
    chat = make_perf_run(tmp_path / "c", [40, 41, 42], [2, 2, 2], [600, 610, 620])
    _verdicts, problems = nb_compare.compare_dirs(embed, chat, 1.0)
    assert problems[0]["code"] == "baseline_mismatch" and "family" in problems[0]["message"]


def test_another_workload_of_one_family_is_refused(tmp_path: Path) -> None:
    load = {"1": retrieval_metrics([10.0, 11.0, 12.0], [100.0, 101.0, 102.0])}
    a = make_family_run(tmp_path / "a", "embedding", load)
    b = make_family_run(tmp_path / "b", "embedding", load, items_per_request=64)
    c = make_family_run(tmp_path / "c", "embedding", load, shape="query", input_type="query")
    for other, field in ((b, "items_per_request"), (c, "shape")):
        _v, problems = nb_compare.compare_dirs(a, other, 1.0)
        assert field in problems[0]["message"]


def test_old_manifest_without_family_matches_a_new_llm_run(tmp_path: Path) -> None:
    old = make_perf_run(tmp_path / "old", [40, 41, 42], [2, 2, 2], [600, 610, 620])
    new = make_perf_run(
        tmp_path / "new", [40, 41, 42], [2, 2, 2], [600, 610, 620], family="llm", endpoint_type="chat"
    )
    verdicts, problems = nb_compare.compare_dirs(new, old, 1.0)
    assert not problems and verdicts["perf"]["loads"]["8"]["verdict"] == "same"
    # and a baseline that is a vision-language run is still another run
    vlm = make_perf_run(tmp_path / "v", [40, 41, 42], [2, 2, 2], [600, 610, 620], family="vlm")
    assert nb_compare.compare_dirs(new, vlm, 1.0)[1][0]["code"] == "baseline_mismatch"


def test_match_fields_default_normalisation() -> None:
    """An absent key compares as its legacy value; every other absent key is None on both sides."""
    assert nb_compare.manifest_diff({}, {"family": "llm", "endpoint_type": "chat"}, ("family", "endpoint_type")) == []
    assert nb_compare.manifest_diff({}, {"family": "embedding"}, ("family",)) == ["family"]
    assert nb_compare.manifest_diff({"shape": None}, {}, ("shape",)) == []
    assert nb_compare.manifest_diff({"suite_version": None}, {}, nb_accuracy.MATCH_FIELDS) == []
    assert {"family", "endpoint_type", "suite_version"} <= set(nb_accuracy.MATCH_FIELDS)
    assert {"family", "endpoint_type"} <= set(nb_perf.MATCH_FIELDS)
    assert nb_compare.manifest_diff({}, {"family": "embedding"}, ("family",), defaults={"family": "embedding"}) == []


def test_embedding_verdict_worse_on_p99_only(tmp_path: Path) -> None:
    base = make_family_run(tmp_path / "b", "embedding", {"1": retrieval_metrics([10.0, 10.1, 10.2], [100.0, 100.5, 101.0])})
    cand = make_family_run(tmp_path / "c", "embedding", {"1": retrieval_metrics([20.0, 20.2, 20.4], [100.0, 100.5, 101.0])})
    verdicts, problems = nb_compare.compare_dirs(cand, base, 1.0)
    load = verdicts["perf"]["loads"]["1"]
    assert not problems and load["verdict"] == "worse"
    assert load["metrics"]["e2e_p99"]["verdict"] == "worse" and load["metrics"]["ips_avg"]["verdict"] == "same"
    assert load["metrics"]["itps_avg"]["verdict"] == "same"  # shown, and it does not decide here
    better = nb_compare.compare_dirs(base, cand, 1.0)[0]["perf"]["loads"]["1"]
    assert better["verdict"] == "better"


def test_throughput_decides_a_retriever_verdict_in_the_right_direction(tmp_path: Path) -> None:
    base = make_family_run(tmp_path / "b", "reranking", {"1": retrieval_metrics([10.0, 10.1, 10.2], [100.0, 100.5, 101.0])})
    cand = make_family_run(tmp_path / "c", "reranking", {"1": retrieval_metrics([10.0, 10.1, 10.2], [50.0, 50.5, 51.0])})
    assert nb_compare.compare_dirs(cand, base, 1.0)[0]["perf"]["loads"]["1"]["verdict"] == "worse"


def test_bionemo_verdicts_use_p50_and_requests_per_second(tmp_path: Path) -> None:
    def stat(values: list[float]) -> dict[str, Any]:
        return {"mean": sum(values) / 3, "min": min(values), "max": max(values), "values": values}

    def bio(p50: list[float], rps: list[float]) -> dict[str, Any]:
        return {"e2e_avg": stat(p50), "e2e_p50": stat(p50), "e2e_max": stat([v * 3 for v in p50]), "rps_avg": stat(rps), "shed_avg": stat([0.0] * 3)}

    base = make_family_run(tmp_path / "b", "bionemo", {"1": bio([60.0, 61.0, 62.0], [16 / 1000, 16.1 / 1000, 16.2 / 1000])})
    cand = make_family_run(tmp_path / "c", "bionemo", {"1": bio([90.0, 91.0, 92.0], [11 / 1000, 11.1 / 1000, 11.2 / 1000])})
    verdicts, problems = nb_compare.compare_dirs(cand, base, 1.0)
    assert not problems and verdicts["perf"]["loads"]["1"]["verdict"] == "worse"


def test_unknown_metric_name_does_not_raise(tmp_path: Path) -> None:
    mine = retrieval_metrics([10.0, 11.0, 12.0], [100.0, 101.0, 102.0])
    mine["brand_new_avg"] = mine["e2e_avg"]
    base = make_family_run(tmp_path / "b", "embedding", {"1": mine})
    cand = make_family_run(tmp_path / "c", "embedding", {"1": mine})
    verdicts, problems = nb_compare.compare_dirs(cand, base, 1.0)
    assert not problems and verdicts["perf"]["loads"]["1"]["metrics"]["brand_new_avg"]["verdict"] == "same"
    assert nb_compare.lower_is_better("brand_new_avg")


def report_of(folder: Path, verdicts: dict[str, Any] | None = None) -> str:
    manifest = json.loads((folder / "manifest.json").read_text())
    return nb_compare.report_md(manifest, folder, verdicts or {})


def test_report_columns_per_family(tmp_path: Path) -> None:
    load = {"4": retrieval_metrics([10.0, 11.0, 12.0], [100.0, 101.0, 102.0])}
    embed = report_of(make_family_run(tmp_path / "e", "embedding", load))
    assert "| load | latency avg | latency p99 | inputs/s | input tokens/s | verdict |" in embed
    rerank = report_of(make_family_run(tmp_path / "r", "reranking", load))
    assert "| load | latency avg | latency p99 | passages/s | input tokens/s | verdict |" in rerank
    assert "TTFT" not in embed and "TTFT" not in rerank and "tokens/s | verdict" in embed
    assert "Cache salt" not in embed and "does not apply" in embed
    chat = report_of(make_perf_run(tmp_path / "c", [40, 41, 42], [2, 2, 2], [600, 610, 620]))
    assert "| load | TTFT avg | TTFT p99 | ITL avg | ITL p99 | tokens/s | verdict |" in chat

    def stat(v: float) -> dict[str, Any]:
        return {"mean": v, "min": v, "max": v, "values": [v] * 3}

    bio = {"2": {"e2e_avg": stat(60.0), "e2e_p50": stat(59.0), "e2e_max": stat(75.0), "rps_avg": stat(0.0333), "shed_avg": stat(2.0)}}
    text = report_of(make_family_run(tmp_path / "b", "bionemo", bio))
    assert "| load | p50 | max | requests/s | shed | verdict |" in text
    assert "| 2 | 59.0 | 75.0 | 0.033 | 2.0 | no baseline |" in text


def test_a_missing_optional_metric_is_n_a_in_the_report(tmp_path: Path) -> None:
    mine = retrieval_metrics([10.0, 11.0, 12.0], [100.0, 101.0, 102.0])
    del mine["itps_avg"]
    text = report_of(make_family_run(tmp_path / "e", "embedding", {"4": mine}))
    assert "n/a | no baseline |" in text


def test_report_prints_the_workload_and_image_settings(tmp_path: Path) -> None:
    load = {"4": retrieval_metrics([10.0, 11.0, 12.0], [100.0, 101.0, 102.0])}
    embed = report_of(make_family_run(tmp_path / "e", "embedding", load, tokenizer="builtin"))
    assert "Workload: family embedding, endpoint type nim_embeddings, shape passage" in embed
    assert "32 inputs of 512 tokens per request" in embed and "input type passage, truncate END" in embed
    assert "tokenizer builtin (lengths are approximate)" in embed
    rerank = report_of(make_family_run(tmp_path / "r", "reranking", load))
    assert "40 passages of 256 tokens per request" in rerank and "query of 32 tokens" in rerank
    assert "approximate" not in rerank
    bio = report_of(make_family_run(tmp_path / "b", "bionemo", {"1": {"e2e_avg": {"mean": 1, "min": 1, "max": 1, "values": [1] * 3}, "e2e_p50": {"mean": 1, "min": 1, "max": 1, "values": [1] * 3}, "e2e_max": {"mean": 1, "min": 1, "max": 1, "values": [1] * 3}, "rps_avg": {"mean": 1, "min": 1, "max": 1, "values": [1] * 3}, "shed_avg": {"mean": 0, "min": 0, "max": 0, "values": [0] * 3}}}))
    assert "NIM openfold2, 1 GPU(s), 1 warm-up request, not counted, request timeout 600 s" in bio
    vision = make_perf_run(
        tmp_path / "v", [40, 41, 42], [2, 2, 2], [600, 610, 620],
        family="vlm", endpoint_type="chat", images_per_request=2, image_width=224, image_height=224,
        image_format="jpeg", image_source="noise",
    )  # fmt: skip
    summary = json.loads((vision / "perf" / "summary.json").read_text())
    summary["loads"]["8"]["metrics"]["prompt_tokens_server_avg"] = {"mean": 1480.0, "min": 1480.0, "max": 1480.0, "values": [1480.0] * 3}
    (vision / "perf" / "summary.json").write_text(json.dumps(summary))
    text = report_of(vision)
    assert "2 image(s) per request, 224 x 224 jpeg, source noise" in text
    assert "the server counted 1480 input tokens per request, text and images together" in text
    assert "family vlm, endpoint type chat, 1024 input and 256 output tokens" in text
    # a text run says no image settings, and the report keeps its old shape
    plain = report_of(make_perf_run(tmp_path / "t", [40, 41, 42], [2, 2, 2], [600, 610, 620]))
    assert "Workload: family llm" in plain and "image" not in plain.split("## Speed")[0].lower().replace("images", "")


# --- native suites ------------------------------------------------------------------------------


def make_native_run(folder: Path, name: str, rewards: list[float], family: str = "embedding", **entry: Any) -> Path:
    section = {
        "gym_image": None,
        "sets": [name],
        "limits": {name: len(rewards)},
        "repeats": 1,
        "temperature": 0.0,
        "max_output_tokens": 64,
        "judge": None,
        "family": family,
        "endpoint_type": "native",
        "suite_version": {name: nb_suites.SUITE_VERSIONS[name]},
    }
    nb_common.write_json(folder / "manifest.json", {"model": "m", "accuracy": section})
    nb_common.write_json(folder / "accuracy" / name / "scores.json", {"items_hash": "h1", "rewards": rewards, "plan_id": "p"})
    summary = {
        "items": len(rewards),
        **nb_stats.score_summary(rewards),
        "chance": nb_suites.chance_level(name),
        "suite_version": nb_suites.SUITE_VERSIONS[name],
        **entry,
    }
    nb_common.write_json(folder / "accuracy" / "summary.json", {"sets": {name: summary}})
    return folder


MIXED = ([1.0] * 9 + [0.0]) * 10  # 100 items, 90 right


def test_under_30_items_is_inconclusive(tmp_path: Path) -> None:
    rewards = ([1.0] * 9 + [0.0]) * 2  # 20 items
    cand = make_native_run(tmp_path / "c", "embed_pairs", rewards)
    base = make_native_run(tmp_path / "b", "embed_pairs", rewards)
    verdicts, problems = nb_compare.compare_dirs(cand, base, None)
    found = verdicts["accuracy"]["sets"]["embed_pairs"]
    assert not problems and found["verdict"] == "inconclusive" and found["margin"] == 5.0
    assert found["why"] == "under 100 items: a perfect run cannot rule out a drop of 15.0 points"


def test_pass_needs_100_items_against_a_baseline(tmp_path: Path) -> None:
    same_40 = ([1.0] * 9 + [0.0]) * 4
    cand = make_native_run(tmp_path / "c40", "embed_pairs", same_40)
    base = make_native_run(tmp_path / "b40", "embed_pairs", same_40)
    found = nb_compare.compare_dirs(cand, base, None)[0]["accuracy"]["sets"]["embed_pairs"]
    assert found["verdict"] == "inconclusive" and "under 100 items" in found["why"] and "7.5 points" in found["why"]
    cand = make_native_run(tmp_path / "c100", "embed_pairs", MIXED)
    base = make_native_run(tmp_path / "b100", "embed_pairs", MIXED)
    found = nb_compare.compare_dirs(cand, base, None)[0]["accuracy"]["sets"]["embed_pairs"]
    assert found["verdict"] == "pass" and "why" not in found and found["margin"] == 5.0
    # a collapse is still flagged at 40 items: `fail` needs no more items than the paired rule gives
    collapsed = make_native_run(tmp_path / "x40", "embed_pairs", [1.0, 0.0] * 20)
    base40 = make_native_run(tmp_path / "y40", "embed_pairs", [1.0] * 40)
    found = nb_compare.compare_dirs(collapsed, base40, None)[0]["accuracy"]["sets"]["embed_pairs"]
    assert found["verdict"] == "fail"


def test_a_gym_set_keeps_its_one_point_margin_and_30_item_rule(tmp_path: Path) -> None:
    cand = make_acc_run(tmp_path / "c", rewards(100))
    base = make_acc_run(tmp_path / "b", rewards(100))
    found = nb_compare.compare_dirs(cand, base, None)[0]["accuracy"]["sets"]["gsm8k"]
    assert found["margin"] == 1.0 and found["verdict"] in ("pass", "inconclusive")


def test_no_baseline_prints_numbers_and_no_verdict(tmp_path: Path) -> None:
    folder = make_native_run(tmp_path / "r", "embed_pairs", MIXED, chance_statement="The range is above chance.")
    text = report_of(folder)
    assert "| embed_pairs | 100 | 90.0 |" in text and "| no baseline |" in text
    for verdict in ("| pass", "| fail", "inconclusive"):
        assert verdict not in text


def test_floor_option(tmp_path: Path) -> None:
    folder = make_native_run(tmp_path / "r", "embed_pairs", MIXED)
    manifest = json.loads((folder / "manifest.json").read_text())
    for floor, verdict in ((80.0, "pass"), (95.0, "fail"), (88.0, "inconclusive")):
        manifest["accuracy"]["floor"] = floor
        text = nb_compare.report_md(manifest, folder, {})
        assert f"| {verdict} (against the floor {floor:g}) |" in text, (floor, text)
        assert f"Floor named by the user: {floor:g} percent." in text
    assert nb_compare.floor_verdict(95, 100, 90, 20) == "inconclusive"  # under 30 items: no verdict
    assert nb_compare.floor_verdict(95, 100, 95, 100) == "pass"  # at the floor counts


def test_native_score_prints_its_chance_level(tmp_path: Path) -> None:
    text = report_of(make_native_run(tmp_path / "r", "embed_pairs", MIXED))
    assert "### embed_pairs (suite qc-data-1)" in text
    assert "chance level 50.0. The range is above chance." in text
    low = make_native_run(tmp_path / "l", "embed_retrieval", [1.0] + [0.0] * 39)
    assert "The range includes chance: this check could not tell the NIM from a random one." in report_of(low)
    below = make_native_run(tmp_path / "w", "rerank_top1", [0.0] * 40, family="reranking")
    assert "The range is below chance" in report_of(below)


def test_gross_break_sentence_under_native_sets(tmp_path: Path) -> None:
    text = report_of(make_native_run(tmp_path / "r", "embed_pairs", ([1.0] * 9 + [0.0]) * 4))
    assert nb_suites.gross_break_sentence(40) in text
    assert "This check catches gross breaks only. With 40 items" in text and "does not see a change of precision" in text
    # a Gym set gets no such sentence
    assert "gross breaks" not in report_of(make_acc_run(tmp_path / "g", rewards(100)))


def test_vlm_control_arm_is_in_the_report(tmp_path: Path) -> None:
    secondary = {
        "control": {"score": 4.0, "low": 1.0, "high": 9.0, "items": 100.0},
        "lift": {"score": 80.0, "low": 70.0, "high": 90.0},
        "by_kind": {"count": {"score": 95.0, "low": 80.0, "high": 99.0}},
    }
    text = report_of(make_native_run(tmp_path / "s", "vlm_synthetic", MIXED, family="vlm", secondary=secondary))
    assert "blank-image control: 4.0 (1.0 to 9.0); lift 80.0 (70.0 to 90.0) points" in text
    assert "The answers depend on the image" in text
    secondary["lift"] = {"score": 1.0, "low": -4.0, "high": 6.0}
    blind = report_of(make_native_run(tmp_path / "b", "vlm_synthetic", MIXED, family="vlm", secondary=secondary))
    assert "The answers do not depend on the image: the lift range includes zero." in blind


def test_report_prints_min_mean_max_for_bionemo_recorded_values(tmp_path: Path) -> None:
    recorded = {"plddt_mean": {"min": 70.1, "mean": 71.2, "max": 73.0}}
    text = report_of(make_native_run(tmp_path / "r", "bio_golden", [1.0] * 6, family="bionemo", recorded=recorded, chance=None))
    assert "plddt_mean: min 70.1, mean 71.2, max 73.0 (recorded, not a score)" in text
    assert "not whether a fold or a molecule is scientifically right" in text
    assert "chance level" not in text


def test_bionemo_golden_compares_by_tolerance_not_by_the_paired_rule(tmp_path: Path) -> None:
    def run(folder: Path, mean: float, rewards: list[float]) -> Path:
        made = make_native_run(folder, "bio_golden", rewards, family="bionemo")
        scores = json.loads((made / "accuracy" / "bio_golden" / "scores.json").read_text())
        scores["recorded"] = {"plddt_mean": {"min": mean, "mean": mean, "max": mean}}
        nb_common.write_json(made / "accuracy" / "bio_golden" / "scores.json", scores)
        return made

    base = run(tmp_path / "b", 80.0, [1.0] * 6)
    near = nb_compare.compare_dirs(run(tmp_path / "n", 81.5, [1.0] * 6), base, None)[0]
    assert near["accuracy"]["sets"]["bio_golden"]["verdict"] == "pass"
    far = nb_compare.compare_dirs(run(tmp_path / "f", 70.0, [1.0] * 6), base, None)[0]
    assert far["accuracy"]["sets"]["bio_golden"]["verdict"] == "fail"
    gate = nb_compare.compare_dirs(run(tmp_path / "g", 80.0, [1.0] * 5 + [0.0]), base, None)[0]
    assert gate["accuracy"]["sets"]["bio_golden"]["verdict"] == "fail"


def test_another_suite_version_or_family_is_a_baseline_mismatch(tmp_path: Path) -> None:
    cand = make_native_run(tmp_path / "c", "embed_pairs", MIXED)
    base = make_native_run(tmp_path / "b", "embed_pairs", MIXED)
    manifest = json.loads((base / "manifest.json").read_text())
    manifest["accuracy"]["suite_version"] = {"embed_pairs": "qc-data-2"}
    nb_common.write_json(base / "manifest.json", manifest)
    _v, problems = nb_compare.compare_dirs(cand, base, None)
    assert problems[0]["code"] == "baseline_mismatch" and "suite_version" in problems[0]["message"]


def test_an_old_gym_accuracy_baseline_matches_a_new_gym_run(tmp_path: Path) -> None:
    """A Gym baseline written before the families existed has no family or endpoint type."""
    old = make_acc_run(tmp_path / "old", [1.0] * 40 + [0.0] * 10)
    new = make_acc_run(
        tmp_path / "new", [1.0] * 40 + [0.0] * 10, family="llm", endpoint_type="gym"
    )
    _verdicts, problems = nb_compare.compare_dirs(new, old, 1.0)
    assert problems == []
    plan = nb_accuracy.build_plan(
        endpoint_v1="http://x/v1", model="m", sets=["gsm8k"], limit=None, full=False, repeats=1,
        temperature=0.0, max_tokens=4096, key_env=None, image="img@sha256:" + "cd" * 32,
    )
    legacy = {k: v for k, v in plan.items() if k not in ("family", "endpoint_type")}
    assert nb_compare.manifest_diff(
        plan, legacy, nb_accuracy.MATCH_FIELDS, {**nb_families.MATCH_DEFAULTS, "endpoint_type": "gym"}
    ) == []
    # a native-suite run is still another run than that old Gym baseline
    native = make_acc_run(tmp_path / "nat", [1.0] * 50, family="embedding", endpoint_type="native")
    assert nb_compare.compare_dirs(native, old, 1.0)[1][0]["code"] == "baseline_mismatch"


def test_an_old_vision_speed_baseline_matches_a_new_vlm_run(tmp_path: Path) -> None:
    """A speed manifest with images written before the families existed has no family key."""
    vision = {"images_per_request": 1, "image_width": 512, "image_height": 512, "image_format": "png", "image_source": "synthetic"}
    old = make_perf_run(tmp_path / "old", [40, 41, 42], [2, 2, 2], [600, 610, 620], **vision)
    new = make_perf_run(
        tmp_path / "new", [40, 41, 42], [2, 2, 2], [600, 610, 620], family="vlm", endpoint_type="chat", **vision
    )
    verdicts, problems = nb_compare.compare_dirs(new, old, 1.0)
    assert not problems and verdicts["perf"]["loads"]["8"]["verdict"] == "same"
    # a text-only new run is not that vision baseline, and the other way round
    text = make_perf_run(tmp_path / "text", [40, 41, 42], [2, 2, 2], [600, 610, 620], family="llm", endpoint_type="chat")
    assert nb_compare.compare_dirs(text, old, 1.0)[1][0]["code"] == "baseline_mismatch"
    assert nb_compare.compare_dirs(old, text, 1.0)[1][0]["code"] == "baseline_mismatch"


# --- a baseline that shares no deciding metric --------------------------------------------------

def only(metrics_: dict[str, Any], *keys: str) -> dict[str, Any]:
    return {k: v for k, v in metrics_.items() if k in keys}


def test_a_load_with_no_shared_deciding_metric_is_not_comparable(tmp_path: Path) -> None:
    """An empty verdict list is not `same`: all() of nothing is True, and no verdict was measured."""
    full = metrics([40, 41, 42], [2, 2, 2], [600, 610, 620])
    cand = make_perf_run(tmp_path / "c", [40, 41, 42], [2, 2, 2], [600, 610, 620])
    base = make_perf_run(tmp_path / "b", [40, 41, 42], [2, 2, 2], [600, 610, 620])
    # the baseline summary holds only metrics that decide nothing
    summary = {"loads": {"8": {"repeats": 3, "metrics": only(full, "ttft_avg", "itl_avg")}}, "incomplete": []}
    nb_common.write_json(base / "perf" / "summary.json", summary)
    verdicts, problems = nb_compare.compare_dirs(cand, base, 1.0)
    load = verdicts["perf"]["loads"]["8"]
    assert load["verdict"] == "not_comparable"
    assert load["missing"] == ["ttft_p99", "itl_p99", "otps_avg"] and "ttft_p99" in load["why"]
    assert [p["code"] for p in problems] == ["baseline_mismatch"]
    assert "no deciding speed metric at load 8" in problems[0]["message"] and "ttft_p99" in problems[0]["message"]
    text = nb_compare.report_md(json.loads((cand / "manifest.json").read_text()), cand, verdicts)
    assert "not comparable" in text and "Load 8 has no speed verdict" in text and "| same |" not in text


def test_partly_shared_deciding_metrics_still_decide(tmp_path: Path) -> None:
    full = metrics([40, 41, 42], [2, 2, 2], [600, 610, 620])
    cand = make_perf_run(tmp_path / "c", [40, 41, 42], [2, 2, 2], [600, 610, 620])
    base = make_perf_run(tmp_path / "b", [40, 41, 42], [2, 2, 2], [600, 610, 620])
    nb_common.write_json(
        base / "perf" / "summary.json",
        {"loads": {"8": {"repeats": 3, "metrics": only(full, "ttft_p99", "otps_avg")}}, "incomplete": []},
    )
    verdicts, problems = nb_compare.compare_dirs(cand, base, 1.0)
    assert problems == [] and verdicts["perf"]["loads"]["8"]["verdict"] == "same"


@pytest.mark.parametrize(
    "broken",
    [
        {"ttft_p99": {"mean": 1}, "itl_p99": {"values": []}, "otps_avg": {"values": ["x", None]}},
        {"ttft_p99": 5, "itl_p99": None, "otps_avg": [1, 2]},
        {"ttft_p99": {"values": [True, False]}, "itl_p99": {"values": [float("nan")]}},
    ],
)
def test_a_baseline_summary_with_malformed_metrics_is_not_comparable(tmp_path: Path, broken: dict[str, Any]) -> None:
    cand = make_perf_run(tmp_path / "c", [40, 41, 42], [2, 2, 2], [600, 610, 620])
    base = make_perf_run(tmp_path / "b", [40, 41, 42], [2, 2, 2], [600, 610, 620])
    nb_common.write_json(base / "perf" / "summary.json", {"loads": {"8": {"repeats": 3, "metrics": broken}}})
    verdicts, problems = nb_compare.compare_dirs(cand, base, 1.0)
    assert verdicts["perf"]["loads"]["8"]["verdict"] == "not_comparable"
    assert problems and problems[0]["code"] == "baseline_mismatch"


@pytest.mark.parametrize("text", ['{"loads": []}', '{"nothing": 1}', "[1]", "not json"])
def test_a_baseline_summary_that_is_no_summary_is_bad_input(tmp_path: Path, text: str) -> None:
    cand = make_perf_run(tmp_path / "c", [40, 41, 42], [2, 2, 2], [600, 610, 620])
    base = make_perf_run(tmp_path / "b", [40, 41, 42], [2, 2, 2], [600, 610, 620])
    (base / "perf" / "summary.json").write_text(text)
    verdicts, problems = nb_compare.compare_dirs(cand, base, 1.0)
    assert "perf" not in verdicts and [p["code"] for p in problems] == ["bad_input"]


def test_not_comparable_is_reported_by_the_compare_command_and_exits_as_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    import nimbench

    full = metrics([40, 41, 42], [2, 2, 2], [600, 610, 620])
    cand = make_perf_run(tmp_path / "c", [40, 41, 42], [2, 2, 2], [600, 610, 620])
    base = make_perf_run(tmp_path / "b", [40, 41, 42], [2, 2, 2], [600, 610, 620])
    nb_common.write_json(
        base / "perf" / "summary.json",
        {"loads": {"8": {"repeats": 3, "metrics": only(full, "ttft_avg")}}, "incomplete": []},
    )
    with pytest.raises(SystemExit) as stop:
        nimbench.main(["compare", str(cand), "--baseline", str(base)])
    done = json.loads(capsys.readouterr().out)
    assert stop.value.code == nimbench.EXIT_REFUSED and done["state"] == "baseline_mismatch"
    assert done["facts"]["verdicts"]["perf"]["loads"]["8"]["verdict"] == "not_comparable"
    assert "not comparable" in (cand / "report.md").read_text()


# --- the traffic a plan can send ----------------------------------------------------------------

def test_the_workload_line_shows_warm_up_and_a_retry_inclusive_limit() -> None:
    plan = {"family": "bionemo", "nim": "openfold2", "gpus": 1, "warmup_requests": 1, "request_timeout_s": 600,
            "loads": [1], "repeats": 3, "requests_per_load": {"1": 8}}  # fmt: skip
    # 8 measured x 3 repeats = 24; 1 warm-up per repeat = 3 more; a retried run sends its requests again
    assert nb_perf.traffic_limits(plan) == {
        "measured_requests": 24, "warmup_requests": 3, "requests_without_retry": 27, "upper_limit_with_retries": 54,
    }  # fmt: skip
    assert nb_perf.traffic_limits(plan, 2)["upper_limit_with_retries"] == 108
    line = nb_compare.workload_line("bionemo", plan)
    assert "24 measured requests and 3 warm-up requests, at most 54 sent if every run is retried" in line
    two = nb_compare.workload_line("bionemo", {**plan, "baseline": {"kind": "endpoint"}})
    assert "48 measured requests and 6 warm-up requests, at most 108 sent" in two
    # a plan with no warm-up (AIPerf families) names none; a cache-salted run may start one run over
    chat = {"family": "llm", "isl": 8, "osl": 8, "loads": [1, 4], "repeats": 3, "requests_per_load": {"1": 40, "4": 40}}
    assert nb_perf.traffic_limits(chat)["warmup_requests"] == 0
    assert nb_perf.traffic_limits(chat)["upper_limit_with_retries"] == 2 * 240 + 40
    assert "warm-up requests" not in nb_compare.workload_line("llm", chat)
    # the figures sit outside the plan: the plan id and the stored plan keep their fields
    assert "upper_limit_with_retries" not in json.dumps(nb_perf.load_summary(plan))
