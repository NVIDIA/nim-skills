#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Helpers imported by nimbench.py to compare saved runs and format reports.

A baseline is used only when its manifest matches: tool versions and image digests, mode, family,
lengths, loads, repeats, seeds, test sets, items hash, temperature and token limit. A mismatch
is refused with the names of the fields that differ. Speed is compared per load with the
nim-tune rules (three repeats, under 2% is noise, overlapping repeat ranges are noise).
Accuracy uses the paired difference on the same items and the three-way verdict
pass, fail or inconclusive; a native suite uses a 5-point margin and passes only from 100 paired
items, and a BioNeMo golden run compares its recorded values by tolerance. Which numbers decide a
speed verdict depends on the family (nb_families.py). The report holds numbers only: no prompts, no
answers.
The CLI requires --metrics and prints the key metric names as JSON under facts.key_metrics.
Use nimbench.py compare to compare folders or write a report.
Exit codes: 0 ok, 2 bad input. Never prompts. Stdlib only.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import nb_accuracy
import nb_common
import nb_families
import nb_perf
import nb_stats
import nb_suites
from nb_common import ContractParser, emit, error

# the speed numbers that decide a load's verdict for a chat NIM; key_metrics(family) has the others
KEY_METRICS = nb_families.key_metrics("llm")
LOWER_IS_BETTER = dict(nb_families.DIRECTION)
NO_VERDICT = "no verdict"
MODES = ("perf", "accuracy")


def manifest_diff(
    a: dict[str, Any],
    b: dict[str, Any],
    fields: tuple[str, ...],
    defaults: dict[str, Any] | None = None,
) -> list[str]:
    """The names of the fields that differ between two manifest sections.

    A field a manifest does not have compares as its legacy value (`family` llm or vlm when it has
    images, `endpoint_type` chat, or gym for an accuracy manifest), so a baseline written before the
    families existed still matches a new run of the same kind.
    """
    legacy = nb_families.MATCH_DEFAULTS if defaults is None else defaults

    def value(section: dict[str, Any], field: str) -> Any:
        if field in section:
            return section[field]
        # a speed manifest with images written before the families existed was a vision run
        if field == "family" and (section.get("images_per_request") or 0) > 0:
            return "vlm"
        return legacy.get(field)

    return [f for f in fields if value(a, f) != value(b, f)]


def lower_is_better(metric_key: str) -> bool:
    """Whether a smaller value is better. A name the skill does not know reads as a latency."""
    return nb_families.lower_is_better(metric_key)


def usable_values(entry: Any, key: str) -> list[float] | None:
    """The repeat values of one metric of a summary load, or None when it is absent or malformed."""
    metrics = entry.get("metrics") if isinstance(entry, dict) else None
    metric = metrics.get(key) if isinstance(metrics, dict) else None
    values = metric.get("values") if isinstance(metric, dict) else None
    if not isinstance(values, list) or not values:
        return None
    if any(type(v) not in (int, float) or v != v for v in values):  # a bool or a NaN is no value
        return None
    return values


def no_shared_metric(load: str, missing: Sequence[str]) -> dict[str, str]:
    """The refusal for a load whose two summaries share none of the family's deciding metrics."""
    return error(
        "baseline_mismatch",
        f"baseline shares no deciding speed metric at load {load} ({', '.join(missing)}): "
        "no speed verdict is possible (perf)",
        "Run the baseline again with this setup, or report without a verdict",
    )


def measured_deployment(manifest: dict[str, Any], mode: str) -> str | None:
    deployment = (manifest.get(mode) or {}).get("deployment")
    return deployment.get("sha256") if isinstance(deployment, dict) else None


def current_summary(folder: Path, manifest: dict[str, Any], mode: str) -> dict[str, Any] | None:
    """A summary can be replaced before its corresponding manifest is saved."""
    try:
        summary = nb_common.read_json(folder / mode / "summary.json")
    except (OSError, ValueError):
        return None
    if isinstance(summary, dict) and summary.get("deployment") == measured_deployment(manifest, mode):
        return summary
    return None


def compare_perf(
    cand_manifest: dict[str, Any], base_manifest: dict[str, Any], cand_dir: Path, base_dir: Path
) -> tuple[dict[str, Any] | None, list[dict[str, str]]]:
    """Speed verdicts per load, or a refusal when the setups differ.

    A load whose summaries share none of the family's deciding metrics has no measured verdict: it
    reads `not_comparable`, names the missing metrics and refuses like a mismatch, because a
    baseline summary is an input the user can hand over, and a matching manifest does not prove it.
    """
    candidate, baseline = cand_manifest["perf"], base_manifest["perf"]
    diff = manifest_diff(candidate, baseline, nb_perf.MATCH_FIELDS)
    # Docker performance runs made before docker_network was recorded used host networking.
    if candidate.get("client_target") == baseline.get("client_target") == "docker":
        if candidate.get("docker_network", "host") != baseline.get("docker_network", "host"):
            diff.append("docker_network")
    if diff:
        return None, [mismatch("perf", diff)]
    try:
        cand = nb_common.read_json(cand_dir / "perf" / "summary.json")["loads"]
        base = nb_common.read_json(base_dir / "perf" / "summary.json")["loads"]
        loads_ok = isinstance(cand, dict) and isinstance(base, dict)
    except (OSError, ValueError, KeyError, TypeError):
        loads_ok = False
    if not loads_ok:
        return None, [
            error(
                "bad_input",
                "a perf/summary.json has no loads to compare",
                "Give run folders that hold the summary of a finished speed run",
            )
        ]
    # a readable summary must belong to the deployment its own manifest names
    if (
        current_summary(cand_dir, cand_manifest, "perf") is None
        or current_summary(base_dir, base_manifest, "perf") is None
    ):
        return None, [mismatch("perf", ["summary deployment"])]
    family = cand_manifest["perf"].get("family", "llm")
    deciding = nb_families.key_metrics(family)
    loads: dict[str, Any] = {}
    problems: list[dict[str, str]] = []
    for load in sorted(set(cand) & set(base), key=int):
        metrics: dict[str, Any] = {}
        cand_metrics = cand[load].get("metrics") if isinstance(cand[load], dict) else None
        for key in cand_metrics if isinstance(cand_metrics, dict) else ():
            cand_values, base_values = usable_values(cand[load], key), usable_values(base[load], key)
            if cand_values is not None and base_values is not None:
                metrics[key] = nb_stats.speed_verdict(base_values, cand_values, lower_is_better(key))
        verdicts = [metrics[k]["verdict"] for k in deciding if k in metrics]
        if not verdicts:
            missing = [k for k in deciding if k not in metrics]
            loads[load] = {
                "verdict": "not_comparable",
                "why": f"no deciding metric is in both runs: {', '.join(missing)}",
                "missing": missing,
                "metrics": metrics,
            }
            problems.append(no_shared_metric(load, missing))
            continue
        if "worse" in verdicts:
            overall = "worse"
        elif "better" in verdicts:
            overall = "better"
        else:
            overall = "same" if all(v == "same" for v in verdicts) else "within_noise"
        loads[load] = {"verdict": overall, "metrics": metrics}
    return {"loads": loads}, problems


def current_scores(folder: Path, manifest: dict[str, Any], name: str) -> dict[str, Any] | None:
    """A test set's scores from the folder's last accuracy plan, or None.

    A set that failed (`answers_truncated`, `tool_failed`) writes no scores.json, and a file
    left by an earlier plan in the same folder is not this run's score.
    """
    try:
        summary = current_summary(folder, manifest, "accuracy")
        if summary is None or not isinstance(summary.get("sets"), dict):
            return None
        entry = summary["sets"].get(name)
        if not isinstance(entry, dict):
            return None
        scores = nb_common.read_json(folder / "accuracy" / name / "scores.json")
    except (OSError, ValueError):
        return None
    if not isinstance(scores, dict):
        return None
    deployment = measured_deployment(manifest, "accuracy")
    if entry.get("deployment") != deployment or scores.get("deployment") != deployment:
        return None
    items_hash = scores.get("items_hash")
    rewards = scores.get("rewards")
    if not isinstance(items_hash, str) or not items_hash.strip():
        return None
    if not isinstance(rewards, list) or not rewards:
        return None
    if any(type(value) not in (int, float) or not 0 <= value <= 1 for value in rewards):
        return None
    if entry.get("plan_id") and entry["plan_id"] != scores.get("plan_id"):
        return None
    plans = manifest.get("plan_ids", {})
    if not isinstance(plans, dict):
        return None
    plan = plans.get("accuracy")
    if plan and scores.get("plan_id") != plan:
        return None
    return scores


def native_verdict(
    name: str,
    paired: dict[str, float],
    margin: float,
) -> tuple[str, str | None]:
    """The verdict of a native suite: the paired rule, but a `pass` needs 100 paired items.

    With fewer items even a perfect run cannot rule out a drop of 300 / items points.
    """
    verdict = nb_stats.accuracy_verdict(paired["low"], paired["high"], margin, items=paired["items"])
    items = int(paired["items"])
    if items >= nb_accuracy.NATIVE_MIN_PASS_ITEMS or verdict == "fail":
        return verdict, None
    return "inconclusive", (
        f"under {nb_accuracy.NATIVE_MIN_PASS_ITEMS} items: a perfect run cannot rule out a drop of "
        f"{300 / items:.1f} points"
    )


def compare_accuracy(
    cand_manifest: dict[str, Any],
    base_manifest: dict[str, Any],
    cand_dir: Path,
    base_dir: Path,
    margin: float | None,
) -> tuple[dict[str, Any] | None, list[dict[str, str]]]:
    """Accuracy verdicts per test set, paired on the same items.

    `margin` None means the default of each set: 1 point for a Gym set, 5 for a native suite.
    """
    # an accuracy manifest written before the families existed was a Gym run
    diff = manifest_diff(
        cand_manifest["accuracy"],
        base_manifest["accuracy"],
        nb_accuracy.MATCH_FIELDS,
        {**nb_families.MATCH_DEFAULTS, "endpoint_type": "gym"},
    )
    if diff:
        return None, [mismatch("accuracy", diff)]
    sets: dict[str, Any] = {}
    problems: list[dict[str, str]] = []
    for name in cand_manifest["accuracy"]["sets"]:
        cand = current_scores(cand_dir, cand_manifest, name)
        base = current_scores(base_dir, base_manifest, name)
        if cand is None or base is None:
            sides = [side for side, found in (("run", cand), ("baseline", base)) if found is None]
            sets[name] = {"verdict": NO_VERDICT, "why": f"no scores in the {' and '.join(sides)}"}
            continue
        if cand["items_hash"] != base["items_hash"]:
            problems.append(mismatch("accuracy", [f"items_hash of {name}"]))
            continue
        native = name in nb_accuracy.NATIVE_SETS
        used = margin if margin is not None else (
            nb_accuracy.NATIVE_MARGIN_POINTS if native else nb_stats.DEFAULT_MARGIN_POINTS
        )
        if name == "bio_golden":
            verdict, why = nb_suites.bio_compare(cand, base)
            sets[name] = {"verdict": verdict, "why": why}
            continue
        paired = nb_stats.paired_difference(base["rewards"], cand["rewards"])
        why = None
        if native:
            verdict, why = native_verdict(name, paired, used)
        else:
            verdict = nb_stats.accuracy_verdict(
                paired["low"], paired["high"], used, items=paired["items"]
            )
        sets[name] = {**paired, "margin": used, "verdict": verdict}
        if why:
            sets[name]["why"] = why
        elif paired["items"] < nb_stats.MIN_VERDICT_ITEMS:
            sets[name]["why"] = f"under {nb_stats.MIN_VERDICT_ITEMS} items"
    return {"sets": sets}, problems


def mismatch(mode: str, fields: list[str]) -> dict[str, str]:
    return error(
        "baseline_mismatch",
        f"baseline differs in: {', '.join(fields)} ({mode})",
        "Run the baseline again with this setup, or report without a verdict",
    )


def compare_dirs(
    cand_dir: Path, base_dir: Path, margin: float | None, modes: tuple[str, ...] = MODES
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """Compare each of `modes` both folders have. Returns the verdicts and the refusals."""
    try:
        cand_m = nb_common.read_json(cand_dir / "manifest.json")
        base_m = nb_common.read_json(base_dir / "manifest.json")
    except (OSError, ValueError) as exc:
        return {}, [error("bad_input", f"cannot read a manifest: {exc}", "Give a run folder")]
    verdicts: dict[str, Any] = {}
    problems: list[dict[str, str]] = []
    if "perf" in modes and "perf" in cand_m and "perf" in base_m:
        result, errors = compare_perf(cand_m, base_m, cand_dir, base_dir)
        problems += errors
        if result:
            verdicts["perf"] = result
    if "accuracy" in modes and "accuracy" in cand_m and "accuracy" in base_m:
        result, errors = compare_accuracy(cand_m, base_m, cand_dir, base_dir, margin)
        problems += errors
        if result:
            verdicts["accuracy"] = result
    if not verdicts and not problems:
        problems.append(
            error(
                "bad_input",
                "the two folders share no mode",
                "Compare folders that ran the same mode",
            )
        )
    return verdicts, problems


def floor_verdict(low: float, high: float, floor: float, items: float) -> str:
    """A native suite against an absolute floor the user named: pass, fail or inconclusive.

    A straddle is never a pass, and under 30 items there is no verdict.
    """
    if items < nb_stats.MIN_VERDICT_ITEMS:
        return "inconclusive"
    if low >= floor:
        return "pass"
    return "fail" if high < floor else "inconclusive"


def workload_line(family: str, plan: dict[str, Any]) -> str:
    """One line that says what was measured: family, endpoint type and the family's workload."""
    parts = [f"family {family}", f"endpoint type {plan.get('endpoint_type', 'chat')}"]
    if family == "embedding":
        parts += [
            f"shape {plan.get('shape')}",
            f"{plan.get('items_per_request')} inputs of {plan.get('isl')} tokens per request",
            f"input type {plan.get('input_type')}",
            f"truncate {plan.get('truncate')}",
        ]
    elif family == "reranking":
        parts += [
            f"{plan.get('passages')} passages of {plan.get('passage_tokens')} tokens per request",
            f"query of {plan.get('query_tokens')} tokens",
            f"truncate {plan.get('truncate')}",
        ]
    elif family == "bionemo":
        parts += [
            f"NIM {plan.get('nim')}",
            f"{plan.get('gpus')} GPU(s)",
            f"{plan.get('warmup_requests')} warm-up request, not counted",
            f"request timeout {plan.get('request_timeout_s')} s",
        ]
    else:
        parts += [f"{plan.get('isl')} input and {plan.get('osl')} output tokens"]
        if plan.get("images_per_request"):
            parts += [
                f"{plan['images_per_request']} image(s) per request, "
                f"{plan.get('image_width')} x {plan.get('image_height')} {plan.get('image_format')}, "
                f"source {plan.get('image_source')}"
            ]
    parts += [f"loads {', '.join(str(v) for v in plan.get('loads', []))}"]
    parts += [f"{plan.get('repeats')} repeats"]
    if plan.get("requests_per_load") and plan.get("repeats"):
        spec = plan.get("baseline")
        sides = 2 if isinstance(spec, dict) and spec.get("kind") == "endpoint" else 1
        traffic = nb_perf.traffic_limits(plan, sides)
        parts += [
            f"{traffic['measured_requests']} measured requests"
            + (f" and {traffic['warmup_requests']} warm-up requests" if traffic["warmup_requests"] else "")
            + f", at most {traffic['upper_limit_with_retries']} sent if every run is retried"
        ]
    if plan.get("tokenizer"):
        parts += [f"tokenizer {plan['tokenizer']}" + (" (lengths are approximate)" if plan["tokenizer"] == "builtin" else "")]
    return "Workload: " + ", ".join(parts) + "."


def perf_rows(
    family: str, plan: dict[str, Any], summary: dict[str, Any], verdicts: dict[str, Any]
) -> list[str]:
    """The speed table of a family, one row per load."""
    columns = nb_families.row(family)["columns"]
    unit = "passages/s" if family == "reranking" else "inputs/s"
    headers = {
        "chat": ["TTFT avg", "TTFT p99", "ITL avg", "ITL p99", "tokens/s"],
        "retrieval": ["latency avg", "latency p99", unit, "input tokens/s"],
        "bionemo": ["p50", "max", "requests/s", "shed"],
    }[columns]
    lines = [
        "",
        "## Speed",
        "",
        "| load | " + " | ".join(headers) + " | verdict |",
        "|---" * (len(headers) + 2) + "|",
    ]

    def mean(m: dict[str, Any], key: str, fmt: str) -> str:
        return format(m[key]["mean"], fmt) if key in m else "n/a"

    for load, entry in sorted(summary["loads"].items(), key=lambda kv: int(kv[0])):
        m = entry["metrics"]
        verdict = verdicts.get("perf", {}).get("loads", {}).get(load, {}).get("verdict", "no baseline")
        if columns == "chat":
            cells = [
                mean(m, "ttft_avg", ".1f"),
                mean(m, "ttft_p99", ".1f"),
                mean(m, "itl_avg", ".2f"),
                mean(m, "itl_p99", ".2f"),
                mean(m, "otps_avg", ".1f"),
            ]
        elif columns == "retrieval":
            cells = [
                mean(m, "e2e_avg", ".1f"),
                mean(m, "e2e_p99", ".1f"),
                mean(m, "ips_avg", ".1f"),
                mean(m, "itps_avg", ".1f"),
            ]
        else:
            cells = [
                mean(m, "e2e_p50", ".1f"),
                mean(m, "e2e_max", ".1f"),
                mean(m, "rps_avg", ".3f"),
                mean(m, "shed_avg", ".1f"),
            ]
        lines.append(f"| {load} | " + " | ".join(cells) + f" | {verdict.replace('_', ' ')} |")
    for load, entry in sorted(verdicts.get("perf", {}).get("loads", {}).items(), key=lambda kv: int(kv[0])):
        if entry.get("verdict") == "not_comparable":
            lines.append(f"\nLoad {load} has no speed verdict: {entry.get('why', 'the runs share no deciding metric')}.")
    return lines


def native_notes(name: str, entry: dict[str, Any], floor: float | None) -> list[str]:
    """What the report says under one native suite: the score against chance, and what it cannot see."""
    lines = ["", f"### {name} (suite {entry.get('suite_version', '?')})"]
    if entry.get("recorded"):
        for key, value in sorted(entry["recorded"].items()):
            lines.append(
                f"- {key}: min {value['min']}, mean {value['mean']}, max {value['max']} "
                "(recorded, not a score)"
            )
        lines.append(
            "The structure checks cover the shape of the NIM's response, not whether a fold or a "
            "molecule is scientifically right. The values are the NIM's own confidence."
        )
        return lines
    chance = entry.get("chance")
    statement = entry.get("chance_statement") or nb_suites.chance_sentence(entry["low"], chance, entry["high"])
    lines.append(
        f"{entry['score']} ({entry['low']} to {entry['high']}); chance level {chance}. {statement}"
    )
    secondary = entry.get("secondary") or {}
    for key, value in sorted(secondary.items()):
        if key in ("by_kind", "control", "lift"):
            continue
        lines.append(f"- {key}: {value['score']} ({value['low']} to {value['high']})")
    for kind, value in sorted((secondary.get("by_kind") or {}).items()):
        lines.append(f"- {kind}: {value['score']} ({value['low']} to {value['high']})")
    if "control" in secondary:
        control, lift = secondary["control"], secondary.get("lift", {})
        lines.append(
            f"- blank-image control: {control['score']} ({control['low']} to {control['high']}); "
            f"lift {lift.get('score')} ({lift.get('low')} to {lift.get('high')}) points"
        )
        if lift and lift.get("low", 0) <= 0:
            lines.append("The answers do not depend on the image: the lift range includes zero.")
        elif lift:
            lines.append("The answers depend on the image: the lift range is above zero.")
    lines.append(nb_suites.gross_break_sentence(int(entry["items"])))
    if floor is not None:
        lines.append(f"Floor named by the user: {floor:g} percent.")
    return lines


def report_md(manifest: dict[str, Any], out: Path, verdicts: dict[str, Any]) -> str:
    """The report: numbers only. It names no prompt and no answer."""
    labels = {"perf": "Speed", "accuracy": "Accuracy"}
    default_target = (manifest.get("endpoint", "?"), manifest.get("model", "?"))
    targets = {
        mode: (section.get("endpoint", default_target[0]), section.get("model", default_target[1]))
        for mode in labels
        if isinstance(section := manifest.get(mode), dict)
    }
    first_target = next(iter(targets.values()), default_target)
    mixed_targets = any(target != first_target for target in targets.values())
    plans = manifest.get("plan_ids", {})
    if mixed_targets:
        lines = ["# nim-benchmark report", "", f"Plans: {plans}"]
    else:
        endpoint, model = first_target
        lines = [f"# nim-benchmark report: {model}", "", f"Endpoint: {endpoint}   Plan: {plans}"]
    has_handoff = False
    for mode, (endpoint, model) in targets.items():
        label = labels[mode]
        if mixed_targets:
            lines.append(f"{label} endpoint: {endpoint}, model: {model}")
        deployment = manifest[mode].get("deployment")
        if isinstance(deployment, dict):
            has_handoff = True
            lines.append(
                f"{label} handoff: nim-deploy run {deployment.get('deploy_run')} "
                f"({deployment.get('target')}): image {deployment.get('image')}, "
                f"profile {deployment.get('model_profile') or 'not pinned'} "
                f"({deployment.get('profile_check') or 'not checked'})"
            )
    if has_handoff:
        lines.extend([
            "",
            "Handoff details come from intake. The serving instance may change at the same URL and model.",
        ])
    plan = manifest.get("perf") if isinstance(manifest.get("perf"), dict) else {}
    family = plan.get("family", "llm")
    summary = current_summary(out, manifest, "perf")
    if summary is not None:
        if plan:
            lines += ["", workload_line(family, plan)]
        lines += perf_rows(family, plan, summary, verdicts)
        for item in summary.get("incomplete", []):
            lines.append(
                f"\nLoad {item['load']} is incomplete: {item['counted']} of "
                f"{item['needed']} repeats counted. It has no verdict."
            )
        if family == "vlm":
            for load, entry in sorted(summary["loads"].items(), key=lambda kv: int(kv[0])):
                server = entry["metrics"].get("prompt_tokens_server_avg")
                if server:
                    lines.append(
                        f"\nAt load {load} the server counted {server['mean']:.0f} input tokens per "
                        "request, text and images together."
                    )
                    break
        if nb_families.row(family)["uses_salt"]:
            lines.append(f"\nTimes are in ms. Cache salt: {summary.get('cache_salt', '?')}.")
        else:
            lines.append("\nTimes are in ms. A cache salt does not apply to this family.")
    summary = current_summary(out, manifest, "accuracy")
    if summary is not None:
        accuracy = manifest.get("accuracy") if isinstance(manifest.get("accuracy"), dict) else {}
        floor = accuracy.get("floor")
        lines += [
            "",
            "## Accuracy",
            "",
            "| test set | items | score % | 95% range | verdict |",
            "|---|---|---|---|---|",
        ]
        compared = verdicts.get("accuracy", {}).get("sets", {})
        for name, entry in summary["sets"].items():
            found = compared.get(name)
            verdict = "no baseline" if not found else found["verdict"]
            if (
                not found
                and floor is not None
                and name in nb_accuracy.NATIVE_SETS
                and name != "bio_golden"
            ):
                verdict = floor_verdict(entry["low"], entry["high"], float(floor), entry["items"])
                verdict += f" (against the floor {float(floor):g})"
            if found and found["verdict"] == "inconclusive":
                verdict = "inconclusive (not proven)"
            if found and "why" in found:
                verdict += f": {found['why']}"
            lines.append(
                f"| {name} | {int(entry['items'])} | {entry['score']} | "
                f"{entry['low']} to {entry['high']} | {verdict} |"
            )
        for name in compared:
            if name not in summary["sets"]:
                lines.append(f"\nTest set {name} has no score in this run. It has no verdict.")
        for name, entry in summary["sets"].items():
            if name in nb_accuracy.NATIVE_SETS:
                lines += native_notes(name, entry, None if floor is None else float(floor))
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> None:
    parser = ContractParser(
        description="Comparison helpers for nim-benchmark. Run it to print the key metrics.",
        epilog="Example: python3 scripts/nb_compare.py --metrics",
    )
    parser.add_argument(
        "--metrics", action="store_true", required=True, help="print the speed verdict metric names as JSON"
    )
    parser.parse_args(argv)
    emit(True, "metrics", "done", {"key_metrics": list(KEY_METRICS)})


if __name__ == "__main__":
    main()
