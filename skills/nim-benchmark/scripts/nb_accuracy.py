#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""nb_accuracy: accuracy mode. Plans, runs and checks test sets against one endpoint.

Two kinds of test set. The Gym sets (text, and vision with a judge) run in a NeMo Gym container.
The native suites (an embedding or reranking NIM, a vision-language NIM with no judge, a BioNeMo
NIM) are authored by this skill and run from this machine by nb_native.py: no Docker, no Gym image.

NeMo Gym needs Python 3.13.14 or newer, so it runs in its own pinned container (Docker only).
For each test set the script runs `gym eval run`, then reads the rollout lines and the aggregate
metrics file and checks them: the counts must agree, and answers cut off by the token limit
must stay rare. It turns the rewards into one score per set with its 95% range and an items
hash, so two runs can be compared item by item. A rerun with the same plan id skips test sets
that already finished.
Run it to print the defaults: python3 scripts/nb_accuracy.py --defaults.
Exit codes: 0 ok, 2 bad input. Never prompts. Logs go to stderr. Stdlib only.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import nb_common
import nb_native
import nb_stats
import nb_suites
from nb_common import ContractParser, emit, error

# test set name -> default item limit (None runs every item)
SETS: dict[str, int | None] = {
    "gsm8k": None,
    "ifeval": None,
    "mmlu_pro": 2000,
    "labbench2_vlm": None,
    "gdp_pdf": None,
    # native suites: the value is the number of items (bio_golden: the number of requests)
    "embed_pairs": 32,
    "embed_retrieval": 40,
    "rerank_top1": 40,
    "vlm_synthetic": 100,
    "bio_golden": 6,
}
TEXT_SETS = ("gsm8k", "ifeval", "mmlu_pro")
GYM_SETS = ("gsm8k", "ifeval", "mmlu_pro", "labbench2_vlm", "gdp_pdf")
NATIVE_SETS = ("embed_pairs", "embed_retrieval", "rerank_top1", "vlm_synthetic", "bio_golden")
# the native suites a family may run, and the ones it runs when none is named
FAMILY_SETS = {
    "embedding": ("embed_pairs", "embed_retrieval"),
    "reranking": ("rerank_top1",),
    "vlm": ("vlm_synthetic",),
    "bionemo": ("bio_golden",),
}
# at most this many generated items for the vision suite; the authored suites have a fixed size
# the smallest suite that can be built: a rerank query needs the right passage, a hard negative
# and three other countries' passages, so four queries at least
MIN_ITEMS = {"embed_pairs": 1, "embed_retrieval": 1, "rerank_top1": 4, "vlm_synthetic": 1, "bio_golden": 1}
MAX_ITEMS = {"embed_pairs": 32, "embed_retrieval": 40, "rerank_top1": 40, "vlm_synthetic": 512, "bio_golden": 100}
NATIVE_MARGIN_POINTS = 5.0
NATIVE_MIN_PASS_ITEMS = 100  # a pass needs this many paired items: a perfect run at 40 cannot rule out 7.5 points
# Test sets that read images. Gym grades both with a separate LLM judge: a second model that
# sees the prompts, the images and the answers, so the user must name it. hle_diamond is left
# out on purpose: Gym lets the model under test judge itself, which is unfair between endpoints.
VISION_SETS = ("labbench2_vlm", "gdp_pdf")
JUDGED_SETS = frozenset(VISION_SETS)
DEFAULT_TEMPERATURE = 0.0
DEFAULT_MAX_TOKENS = 4096
DEFAULT_CONCURRENCY = 32
TRUNCATION_LIMIT = 0.05  # more cut-off answers than this share make a score invalid
PINNED = re.compile(r"@sha256:[0-9a-f]{64}$")
ROLLOUTS = "rollouts.jsonl"
AGGREGATE = "rollouts_aggregate_metrics.json"
# fields that must match for two runs to be compared
MATCH_FIELDS = (
    "gym_image",
    "sets",
    "limits",
    "repeats",
    "temperature",
    "max_output_tokens",
    "judge",
    "family",
    "endpoint_type",
    "suite_version",
    "nim",
    "request_set_sha256",
    "request_timeout_s",
)


def is_pinned(image: str) -> bool:
    """An image counts as pinned only with a sha256 digest, never a moving tag."""
    return bool(PINNED.search(image))


def build_plan(
    *,
    endpoint_v1: str,
    model: str,
    sets: list[str],
    limit: int | None,
    full: bool,
    repeats: int,
    temperature: float,
    max_tokens: int,
    key_env: str | None,
    image: str | None,
    judge: dict[str, str] | None = None,
    judge_key_env: str | None = None,
    family: str = "llm",
    items: int | None = None,
    nim: str | None = None,
    request_set_sha256: str | None = None,
    request_timeout_s: int | None = None,
) -> dict[str, Any]:
    """Everything an accuracy run will do. Its hash is the plan id the user approves.

    `judge` is {"endpoint": the /v1 URL, "model": name} for the sets that need an LLM judge.
    A native suite has no Gym image: `image` is None when every set is native. `items` is the
    size of the native suites (the number of requests for bio_golden).
    """
    limits: dict[str, int | None] = {}
    for name in sets:
        if name in NATIVE_SETS:
            limits[name] = items if items is not None else SETS[name]
        else:
            limits[name] = None if full else (limit if limit is not None else SETS[name])
    native = [name for name in sets if name in NATIVE_SETS]
    plan: dict[str, Any] = {
        "mode": "accuracy",
        "family": family,
        "endpoint_type": "native" if len(native) == len(sets) else "gym",
        "endpoint": endpoint_v1,
        "model": model,
        "sets": sets,
        "limits": limits,
        "repeats": repeats,
        "temperature": temperature,
        "max_output_tokens": max_tokens,
        "concurrency": DEFAULT_CONCURRENCY,
        "gym_image": image,
        "key_env": key_env,
        "judge": judge,
        "judge_key_env": judge_key_env,
    }
    if native:
        plan["suite_version"] = {name: nb_suites.SUITE_VERSIONS[name] for name in native}
    if "bio_golden" in sets:
        plan.update(
            {"nim": nim, "request_set_sha256": request_set_sha256, "request_timeout_s": request_timeout_s}
        )
    return plan


def gym_argv(plan: dict[str, Any], name: str, set_dir: Path, container: str) -> list[str]:
    """The docker command that runs one test set. The key is a reference, never a value."""
    argv = ["docker", "run", "--rm", "--name", container]
    argv += ["--network", plan.get("docker_network", "bridge")]
    argv += ["-v", f"{set_dir.resolve()}:/out", "-e", "HF_TOKEN"]
    for variable in (plan["key_env"], plan.get("judge_key_env")):
        if variable:
            argv += ["-e", variable]
    key = (
        f"+policy_api_key=${{oc.env:{plan['key_env']}}}"
        if plan["key_env"]
        else "+policy_api_key=EMPTY"
    )
    argv += [plan["gym_image"], "eval", "run", "--benchmark", name]
    argv += ["--model", plan["model"], "--model-url", plan["endpoint"], key]
    judge = plan.get("judge") if name in JUDGED_SETS else None
    if judge:
        judge_key = (
            f"+judge_api_key=${{oc.env:{plan['judge_key_env']}}}"
            if plan.get("judge_key_env")
            else "+judge_api_key=EMPTY"
        )
        argv += [
            f"+judge_base_url={judge['endpoint']}",
            f"+judge_model_name={judge['model']}",
            judge_key,
        ]
    limit = plan["limits"][name]
    if limit is not None:
        argv += ["--limit", str(limit)]
    argv += ["--num-repeats", str(plan["repeats"])]
    argv += ["--temperature", str(plan["temperature"])]
    argv += ["--max-output-tokens", str(plan["max_output_tokens"])]
    argv += ["--concurrency", str(plan["concurrency"]), "--output", f"/out/{ROLLOUTS}"]
    return argv


def read_rollouts(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line in path.read_text().splitlines():
        if line.strip():
            row = json.loads(line)
            if not isinstance(row, dict):
                raise ValueError("a rollout line is not a JSON object")
            rows.append(row)
    return rows


def is_truncated(row: dict[str, Any]) -> bool:
    """True when the model hit the output token limit before it finished."""
    response = row.get("response")
    if not isinstance(response, dict):
        return False
    details = response.get("incomplete_details")
    reason = details.get("reason") if isinstance(details, dict) else None
    return reason == "max_output_tokens"


def rewards_by_task(rows: list[dict[str, Any]]) -> dict[int, float]:
    """Average each task's rewards across repeats, rejecting invalid rollouts."""
    grouped: dict[int, list[float]] = {}
    for row in rows:
        if "_ng_task_index" not in row or "reward" not in row:
            raise ValueError("a rollout has no _ng_task_index or reward")
        try:
            task = int(row["_ng_task_index"])
        except (TypeError, ValueError, OverflowError):
            raise ValueError("a rollout has an invalid _ng_task_index") from None
        raw_reward = row["reward"]
        try:
            reward = float(raw_reward)
        except (TypeError, ValueError, OverflowError):
            raise ValueError("a rollout reward must be a number between 0 and 1") from None
        if isinstance(raw_reward, bool) or not 0 <= reward <= 1:
            raise ValueError("a rollout reward must be a number between 0 and 1")
        grouped.setdefault(task, []).append(reward)
    return {task: sum(vals) / len(vals) for task, vals in sorted(grouped.items())}


def items_hash(rows: list[dict[str, Any]]) -> str | None:
    """Hash the test items for paired comparison when all inputs are identifiable."""
    seen: dict[int, Any] = {}
    for row in rows:
        task = int(row["_ng_task_index"])
        params = row.get("responses_create_params")
        if not isinstance(params, dict) or not params.get("input"):
            return None
        item = params["input"]
        if task in seen and item != seen[task]:
            return None
        seen[task] = item
    return nb_common.sha256_text(nb_common.canonical_json(sorted(seen.items())))


def check_results(
    rows: list[dict[str, Any]], aggregate: Any, limit: int | None, repeats: int
) -> tuple[str, str]:
    """Judge one test set's output: ('ok' | 'tool_failed' | 'answers_truncated', why)."""
    if not rows:
        return "tool_failed", "no rollout lines"
    try:
        rewards = rewards_by_task(rows)
    except ValueError as exc:
        return "tool_failed", str(exc)
    entry = aggregate[0] if isinstance(aggregate, list) and aggregate else None
    metrics = entry.get("agent_metrics") if isinstance(entry, dict) else None
    if not isinstance(metrics, dict) or "task_count" not in metrics:
        return "tool_failed", "the aggregate metrics file has no task_count"
    task_count = metrics["task_count"]
    if type(task_count) not in (int, float):
        return "tool_failed", "task_count must be a numeric count"
    if task_count != len(rewards):
        return "tool_failed", f"task_count {task_count} but {len(rewards)} tasks ran"
    if limit is not None and len(rewards) > limit:
        return "tool_failed", f"{len(rewards)} tasks ran, more than the limit {limit}"
    if len(rows) != len(rewards) * repeats:
        return "tool_failed", f"{len(rows)} rollouts for {len(rewards)} tasks x {repeats} repeats"
    counts = Counter(int(row["_ng_task_index"]) for row in rows)
    if any(count != repeats for count in counts.values()):
        return "tool_failed", f"not every task has {repeats} rollouts"
    rollout_count = metrics.get("rollout_count", len(rows))
    if type(rollout_count) not in (int, float) or rollout_count != len(rows):
        return "tool_failed", "rollout_count does not match the rollout lines"
    cut = sum(is_truncated(r) for r in rows) / len(rows)
    if cut > TRUNCATION_LIMIT:
        return "answers_truncated", f"{100 * cut:.1f}% of answers hit the output token limit"
    return "ok", ""


def _execute_set(
    plan: dict[str, Any], set_dir: Path, name: str
) -> tuple[dict[str, Any] | None, list[dict[str, str]]]:
    """Run Gym and calculate a score; the caller owns cleanup and publishing."""
    container = f"nim-benchmark-{plan.get('plan_id', 'run')}-{name}"
    try:
        done_proc = nb_common.run_command(
            gym_argv(plan, name, set_dir, container), timeout=6 * 3600
        )
    except subprocess.TimeoutExpired:
        problems = [error(
            "tool_failed", f"{name}: NeMo Gym timed out",
            "Check the Gym client and endpoint health before retrying.",
        )]
        try:
            stopped = nb_common.run_command(["docker", "rm", "-f", container], timeout=60).returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            stopped = False
        if not stopped:
            # Internal control code: run_plan emits tool_failed and halts further load.
            problems.append(error(
                "client_not_stopped", f"{name}: Gym may still run in container {container}",
                f"Stop benchmark container {container} before any rerun.",
            ))
        return None, problems
    nb_common.write_text(set_dir / "gym.log", done_proc.stdout + done_proc.stderr)
    rollouts, aggregate = set_dir / ROLLOUTS, set_dir / AGGREGATE
    log = f"Read {set_dir}/gym.log"
    if not rollouts.exists() or not aggregate.exists():
        return None, [
            error("tool_failed", f"{name}: NeMo Gym wrote no rollouts or metrics", log)
        ]
    try:
        rows = read_rollouts(rollouts)
        verdict, why = check_results(
            rows, nb_common.read_json(aggregate), plan["limits"][name], plan["repeats"]
        )
    except ValueError as exc:
        return None, [error("tool_failed", f"{name}: {exc}", log)]
    if verdict != "ok":
        return None, [error(verdict, f"{name}: {why}", log)]
    item_identity = items_hash(rows)
    if item_identity is None:
        return None, [error("tool_failed", f"{name}: missing or inconsistent rollout inputs", log)]
    rewards = rewards_by_task(rows)
    summary = {
        "plan_id": plan.get("plan_id"),
        **nb_stats.score_summary(list(rewards.values())),
        "truncated_share": round(sum(is_truncated(r) for r in rows) / len(rows), 4),
        "items_hash": item_identity,
        "rewards": [rewards[t] for t in sorted(rewards)],
    }
    if plan.get("deployment"):
        summary["deployment"] = plan["deployment"]
    return summary, []


def cached_scores(scores: Path, plan: dict[str, Any]) -> dict[str, Any] | None:
    """The scores of a set that already finished under this plan id, or None.

    A file that is unreadable, from another plan or malformed is not reused.
    """
    try:
        done = nb_common.read_json(scores) if scores.exists() else None
        if (
            isinstance(done, dict)
            and done.get("plan_id") == plan.get("plan_id")
            # Scores measured on another nim-deploy deployment are not this one's.
            and done.get("deployment") == plan.get("deployment")
            and all(
                type(done.get(key)) in (int, float) and abs(done[key]) < float("inf")
                for key in ("items", "score", "low", "high", "truncated_share")
            )
            and isinstance(done.get("items_hash"), str) and done["items_hash"]
            and isinstance(done.get("rewards"), list) and done["rewards"]
            and all(type(v) in (int, float) and 0 <= v <= 1 for v in done["rewards"])
            and done["items"] == len(done["rewards"])
            and 0 <= done["truncated_share"] <= 1
        ):
            return done
    except (OSError, ValueError):
        pass  # unreadable or malformed cached output is not reused
    return None


def run_native(
    plan: dict[str, Any],
    scores: Path,
    set_dir: Path,
    name: str,
    cached: dict[str, Any] | None,
    fix: str,
) -> tuple[dict[str, Any] | None, list[dict[str, str]]]:
    """Resume or run a native suite from this machine. It never touches Docker or Gym."""
    if cached is not None:
        return cached, []
    try:
        scores.unlink(missing_ok=True)
    except OSError:
        return None, [error("tool_failed", f"{name}: initial cleanup failed for scores.json", fix)]
    summary, problems = nb_native.run_native_set(plan, plan.get("plan_id"), set_dir, name)
    if problems or summary is None:
        return None, problems
    try:
        nb_common.write_json(scores, summary)
    except OSError:
        return None, [error("tool_failed", f"{name}: cannot write scores.json", fix)]
    return summary, []


def run_set(
    plan: dict[str, Any], out: Path, name: str
) -> tuple[dict[str, Any] | None, list[dict[str, str]]]:
    """Resume or run a set, publishing scores only after privacy cleanup succeeds."""
    set_dir = out / "accuracy" / name
    scores = set_dir / "scores.json"
    fix = f"Restore write/delete access to {set_dir}, remove leftover raw files, and retry {name}."
    summary: dict[str, Any] | None = None
    problems: list[dict[str, str]] = []
    try:
        set_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        return None, [error("tool_failed", f"{name}: cannot create the output folder", fix)]
    summary = cached_scores(scores, plan)
    if name in NATIVE_SETS:
        return run_native(plan, scores, set_dir, name, summary, fix)
    cached = summary is not None
    if not cached:
        for filename in (ROLLOUTS, AGGREGATE, "scores.json", "gym.log"):
            try:
                (set_dir / filename).unlink(missing_ok=True)
            except OSError:
                problems.append(error("tool_failed", f"{name}: initial cleanup failed for {filename}", fix))
        if problems:
            return None, problems
    try:
        if not cached:
            summary, problems = _execute_set(plan, set_dir, name)
    except (OSError, subprocess.TimeoutExpired) as exc:
        problems.append(error(
            "tool_failed", f"{name}: cannot run or save Gym results ({type(exc).__name__})",
            f"Check the Docker client and output-folder permissions for {set_dir}, then retry {name}.",
        ))
    finally:
        if name in VISION_SETS:
            try:
                (set_dir / ROLLOUTS).unlink(missing_ok=True)
            except OSError:
                problems.append(error("tool_failed", f"{name}: final rollout cleanup failed", fix))
    if problems:
        return None, problems
    if summary is not None and not cached:
        try:
            nb_common.write_json(scores, summary)
        except OSError:
            return None, [error("tool_failed", f"{name}: cannot write scores.json", fix)]
    return summary, []


def run_plan(plan: dict[str, Any], out: Path) -> dict[str, Any]:
    """Run sets independently, but halt if a client may still be sending load."""
    results: dict[str, Any] = {}
    problems: list[dict[str, str]] = []
    client_not_stopped = False
    for name in plan["sets"]:
        summary, errors = run_set(plan, out, name)
        client_not_stopped = any(e["code"] == "client_not_stopped" for e in errors)
        problems += [
            {**e, "code": "tool_failed"} if e["code"] == "client_not_stopped" else e
            for e in errors
        ]
        if summary is not None:
            results[name] = {k: v for k, v in summary.items() if k != "rewards"}
        if client_not_stopped:
            break
    return {"sets": results, "problems": problems, "client_not_stopped": client_not_stopped}


def main(argv: list[str] | None = None) -> None:
    parser = ContractParser(
        description="Accuracy mode helpers for nim-benchmark. Run it to print the defaults.",
        epilog="Example: python3 scripts/nb_accuracy.py --defaults",
    )
    parser.add_argument("--defaults", action="store_true", help="print the default test sets")
    parser.parse_args(argv)
    emit(
        True,
        "defaults",
        "done",
        {
            "sets": list(TEXT_SETS),
            "vision_sets": list(VISION_SETS),
            "limits": SETS,
            "temperature": DEFAULT_TEMPERATURE,
            "max_output_tokens": DEFAULT_MAX_TOKENS,
            "pass_margin_points": nb_stats.DEFAULT_MARGIN_POINTS,
        },
    )


if __name__ == "__main__":
    main()
