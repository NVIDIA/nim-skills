#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""compare_aiperf: compare NIM candidates with the baseline across AIPerf repeats.

Reads ROOT/CASE/cCONC-rREPEAT/profile_export_aiperf.csv, or that run's AIPerf console log
(aiperf.log) when the CSV is missing. For each case and concurrency it reports
the mean, min and max across repeats of TTFT, ITL and request latency (average and p99) and output
and request throughput. For each candidate it compares every metric with the baseline at the same
concurrency: `better` or `worse` only when the candidate's min-max range does not overlap the
baseline's, otherwise `within_noise`. It then picks, per load, the best case for each metric and,
with --sla, the case with the most output tokens/s per GPU whose worst repeat meets the target.
With --sla it also reports each case's highest measured load that meets the target. A run with
any request error is rejected, and cases whose manifest.json records a different measurement
setup (workload, AIPerf version, node or client) are refused. --report writes the
before-and-after table as Markdown.

Prints one JSON object: {"ok", "state", "next", "facts", "errors": [{"code", "message", "fix"}]}.
Exit codes: 0 ok, 2 bad input, 3 precondition failed, 4 external tool failed, 5 refused.
Never prompts. Logs go to stderr. Stdlib only.
"""

from __future__ import annotations

import argparse
import contextlib
import csv
import json
import re
import statistics
import sys
from pathlib import Path
from typing import Any, NoReturn

EXIT_OK, EXIT_INPUT, EXIT_PRECONDITION, EXIT_EXTERNAL, EXIT_REFUSED = 0, 2, 3, 4, 5
CSV_NAME = "profile_export_aiperf.csv"
LOG_NAME = "aiperf.log"
RUN_DIR = re.compile(r"^c(\d+)-r(\d+)$")
# AIPerf metric row -> (key, lower is better)
METRICS = {
    "Time to First Token (ms)": ("ttft", True),
    "Inter Token Latency (ms)": ("itl", True),
    "Request Latency (ms)": ("e2e", True),
    "Output Token Throughput (tokens/sec)": ("otps", False),
    "Request Throughput (requests/sec)": ("rps", False),
}
ERROR_ROW = "Request Error Rate (%)"
STATS = ("avg", "p99")
# manifest.json keys that must match across cases for a like-for-like comparison
MEASUREMENT_KEYS = ("workload", "aiperf_version", "node", "client")
LATENCY = ("ttft_avg", "ttft_p99", "itl_avg", "itl_p99")
SLA = re.compile(r"^(ttft|itl|e2e)_(avg|p99)<=(\d+(?:\.\d+)?)$")


class ContractParser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        emit(
            False,
            "error",
            "fix_errors",
            errors=[
                {
                    "code": "bad_usage",
                    "message": message,
                    "fix": "Run with --help and fix the arguments.",
                }
            ],
            code=EXIT_INPUT,
        )


def emit(
    ok: bool,
    state: str,
    next_: str,
    facts: dict[str, Any] | None = None,
    errors: list[dict[str, str]] | None = None,
    code: int | None = None,
) -> NoReturn:
    payload = {
        "ok": ok,
        "state": state,
        "next": next_,
        "facts": facts or {},
        "errors": errors or [],
    }
    sys.stdout.write(json.dumps(payload, sort_keys=True) + "\n")
    raise SystemExit(code if code is not None else (EXIT_OK if ok else EXIT_INPUT))


def read_csv(path: Path) -> dict[str, float]:
    """Return {'ttft_avg': .., 'ttft_p99': .., ...} from one AIPerf CSV export."""
    out: dict[str, float] = {}
    header: list[str] | None = None
    with path.open(newline="") as f:
        for row in csv.reader(f):
            if row and row[0] in ("Metric", "Endpoint"):
                header = row
                continue
            if row and header is not None and row[0] == ERROR_ROW and len(row) > 1:
                with contextlib.suppress(ValueError):
                    out["error_rate"] = float(row[1])
                continue
            if not row or header is None or row[0] not in METRICS:
                continue
            key = METRICS[row[0]][0]
            cells = dict(zip(header, row, strict=False))
            if header[:2] == ["Metric", "Value"]:
                cells = {"avg": row[1]}
            for stat in STATS:
                with contextlib.suppress(ValueError):
                    out[f"{key}_{stat}"] = float(cells.get(stat) or "nan")
    return out


def read_log(path: Path) -> dict[str, float]:
    """Return the same keys from the final 'LLM Metrics' table of an AIPerf console log."""
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    starts = [i for i, line in enumerate(lines) if line.strip() == "NVIDIA AIPerf | LLM Metrics"]
    out: dict[str, float] = {}
    if not starts:
        return out
    for line in lines[starts[-1] :]:
        if line.startswith("\u2514"):
            break
        cells = [c.strip() for c in line.split("\u2502")[1:-1]]
        if len(cells) == 8 and cells[0] == ERROR_ROW:
            with contextlib.suppress(ValueError):
                out["error_rate"] = float(cells[1])
        # console columns: Metric, avg, min, max, p99, p90, p50, std
        if len(cells) == 8 and cells[0] in METRICS:
            key = METRICS[cells[0]][0]
            for stat, cell in (("avg", cells[1]), ("p99", cells[4])):
                with contextlib.suppress(ValueError):
                    out[f"{key}_{stat}"] = float(cell.replace(",", ""))
    return out


def collect(
    root: Path, rejected: list[str] | None = None
) -> dict[str, dict[int, list[dict[str, float]]]]:
    """Group runs by case and load. Runs with request errors go to `rejected`, not the results."""
    runs: dict[str, dict[int, list[dict[str, float]]]] = {}
    for run_dir in sorted(p for p in root.glob("*/c*-r*") if p.is_dir()):
        m = RUN_DIR.match(run_dir.name)
        if not m:
            continue
        if (run_dir / CSV_NAME).is_file():
            values = read_csv(run_dir / CSV_NAME)
        elif (run_dir / LOG_NAME).is_file():
            values = read_log(run_dir / LOG_NAME)
        else:
            continue
        if values.pop("error_rate", 0.0) > 0:
            if rejected is not None:
                rejected.append(str(run_dir.relative_to(root)))
            continue
        if values:
            case = run_dir.parent.name
            runs.setdefault(case, {}).setdefault(int(m[1]), []).append(values)
    return runs


def summarize(reps: list[dict[str, float]], gpus: int) -> dict[str, Any]:
    out: dict[str, Any] = {"repeats": len(reps), "gpus": gpus}
    keys = sorted({k for r in reps for k in r})
    for k in keys:
        vals = [r[k] for r in reps if k in r and r[k] == r[k]]
        if vals:
            # n: how many repeats really measured this metric (a missing or NaN value is not one)
            out[k] = {
                "mean": round(statistics.mean(vals), 3),
                "min": min(vals),
                "max": max(vals),
                "n": len(vals),
            }
    if "otps_avg" in out:
        out["otps_per_gpu"] = round(out["otps_avg"]["mean"] / gpus, 1)
    return out


MIN_EFFECT = 0.02  # a change smaller than 2% of the baseline is noise, however tight the ranges


def verdict(base: dict[str, float], cand: dict[str, float], lower_better: bool) -> str:
    """better or worse only when the repeat ranges do not overlap and the means differ by 2% or
    more; anything else is within_noise."""
    if base["mean"] and abs(cand["mean"] / base["mean"] - 1) < MIN_EFFECT:
        return "within_noise"
    if cand["min"] > base["max"]:
        return "worse" if lower_better else "better"
    if cand["max"] < base["min"]:
        return "better" if lower_better else "worse"
    return "within_noise"


PLATEAU = 0.03  # throughput within 3% of the best is a tie
LOAD_TIE = 0.10  # highest loads within 10% of the best are a tie (the search's own resolution)


def rank(
    stats: dict[str, dict[str, Any]], simplicity: dict[str, int], throughput_key: str
) -> str | None:
    """Most tokens/s per GPU, treating anything within 3% of the best as a tie; ties go to the
    lower ITL p99, then the candidate with fewer changed settings, then the name."""
    if not stats:
        return None
    best = max(float(s.get(throughput_key) or 0.0) for s in stats.values())
    plateau = [
        c for c, s in stats.items() if float(s.get(throughput_key) or 0.0) >= best * (1 - PLATEAU)
    ]

    def itl(c: str) -> float:
        v = stats[c].get("itl_p99")
        return float(v["mean"]) if isinstance(v, dict) else float("inf")

    return min(plateau, key=lambda c: (itl(c), simplicity.get(c, 0), c))


def pareto(here: dict[str, dict[str, Any]]) -> list[str]:
    """Cases no other case beats on both tokens/s per GPU (higher) and TTFT p99 (lower)."""
    pts = {
        c: (float(s.get("otps_per_gpu") or 0.0), float(s["ttft_p99"]["mean"]))
        for c, s in here.items()
        if "ttft_p99" in s
    }
    return sorted(
        c
        for c, (tput, lat) in pts.items()
        if not any(
            (t2 >= tput and l2 <= lat) and (t2 > tput or l2 < lat)
            for o, (t2, l2) in pts.items()
            if o != c
        )
    )


def pick(
    cases: dict[str, dict[int, dict[str, Any]]],
    baseline: str,
    sla: tuple[str, float] | None,
    simplicity: dict[str, int] | None = None,
) -> list[dict[str, Any]]:
    """Per load: the best case for each latency metric and for tokens/s per GPU, plus the SLA pick.

    `tie_with` lists cases whose min-max range overlaps the winner's, so they are not separable.
    """
    picks: list[dict[str, Any]] = []
    loads = sorted({conc for by in cases.values() for conc in by})
    for conc in loads:
        here = {c: by[conc] for c, by in cases.items() if conc in by}
        entry: dict[str, Any] = {"concurrency": conc, "best": {}}
        for k in (*LATENCY, "otps_avg"):
            have = {c: s[k] for c, s in here.items() if k in s}
            if not have:
                continue
            lower = k != "otps_avg"
            win = (min if lower else max)(have, key=lambda c: have[c]["mean"])
            w = have[win]
            ties = sorted(
                c
                for c, v in have.items()
                if c != win and not (v["min"] > w["max"] or v["max"] < w["min"])
            )
            entry["best"][k] = {"case": win, "mean": w["mean"], "tie_with": ties}
        if sla:
            metric, limit = sla
            ok = {c: s for c, s in here.items() if metric in s and s[metric]["max"] <= limit}
            entry["sla"] = {
                "metric": metric,
                "max": limit,
                "meets": sorted(ok),
                "pick": rank(ok, simplicity or {}, "otps_per_gpu"),
            }
        entry["pareto"] = pareto(here)
        entry["baseline_present"] = baseline in here
        picks.append(entry)
    return picks


def sla_boundary(
    cases: dict[str, dict[int, dict[str, Any]]], sla: tuple[str, float]
) -> dict[str, dict[str, Any]]:
    """Per case: the highest load whose worst repeat meets the target, and the next load."""
    metric, limit = sla
    out: dict[str, dict[str, Any]] = {}
    for case, by in cases.items():
        passing = [c for c, s in by.items() if metric in s and s[metric]["max"] <= limit]
        best = max(passing) if passing else None
        above = [c for c in by if best is None or c > best]
        out[case] = {
            "max_concurrency": best,
            "otps_per_gpu": by[best].get("otps_per_gpu") if best is not None else None,
            "first_failing": min(above) if above else None,
        }
    return out


def recommend(
    boundary: dict[str, dict[str, Any]],
    cases: dict[str, dict[int, dict[str, Any]]],
    simplicity: dict[str, int],
) -> dict[str, Any] | None:
    """Objective: the highest load within the target wins; at equal load, the
    3% throughput plateau, then ITL p99, then the simpler configuration."""
    passing = {c: b for c, b in boundary.items() if b["max_concurrency"]}
    if not passing:
        return None
    top = max(b["max_concurrency"] for b in passing.values())
    # loads within the search resolution are not separable; let throughput and latency decide
    at_top = {
        c: cases[c][b["max_concurrency"]]
        for c, b in passing.items()
        if b["max_concurrency"] >= top * (1 - LOAD_TIE)
    }
    win = str(rank(at_top, simplicity, "otps_per_gpu"))
    return {
        "case": win,
        "max_concurrency": boundary[win]["max_concurrency"],
        "otps_per_gpu": boundary[win]["otps_per_gpu"],
    }


def check_manifests(root: Path, cases: list[str]) -> list[dict[str, str]]:
    """Refuse a comparison across different measurement setups (a measurement fingerprint)."""
    seen: dict[str, tuple[str, dict[str, Any]]] = {}
    errors: list[dict[str, str]] = []
    for case in cases:
        path = root / case / "manifest.json"
        if not path.is_file():
            continue
        try:
            data = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(
                {
                    "code": "manifest_unreadable",
                    "message": f"{path}: {exc}",
                    "fix": "Fix or remove the manifest.",
                }
            )
            continue
        for key in MEASUREMENT_KEYS:
            if key not in data:
                continue
            first = seen.setdefault(key, (case, data[key]))
            if first[1] != data[key]:
                errors.append(
                    {
                        "code": "manifest_mismatch",
                        "message": f"{key} differs between {first[0]} and {case}",
                        "fix": "Re-measure both cases with the same workload, AIPerf version, "
                        "node and client in one series.",
                    }
                )
    return errors


def report_md(
    cases: dict[str, dict[int, dict[str, Any]]],
    baseline: str,
    comparisons: list[dict[str, Any]],
    picks: list[dict[str, Any]],
    boundary: dict[str, dict[str, Any]] | None = None,
    recommendation: dict[str, Any] | None = None,
) -> str:
    verdicts = {(c["case"], c["concurrency"], c["metric"]): c for c in comparisons}

    def cell(case: str, conc: int, k: str, digits: int) -> str:
        s = cases[case][conc].get(k)
        if s is None:
            return "-"
        text = f"{s['mean']:.{digits}f}"
        v = verdicts.get((case, conc, k))
        if v and v["change_pct"] is not None:
            text += f" ({v['change_pct']:+.0f}%, {v['verdict'].replace('_', ' ')})"
        return text

    out = [
        "# Before and after",
        "",
        f"Baseline: `{baseline}`. Each cell is the mean of the repeats; tuned rows show the change "
        "from the baseline at the same load and the verdict (better or worse only when the "
        "min-max ranges across repeats do not overlap).",
        "",
        "| Concurrent | Case | Repeats | TTFT avg ms | TTFT p99 ms | ITL avg ms | ITL p99 ms "
        "| Tokens/s per GPU |",
        "|---|---|---|---|---|---|---|---|",
    ]
    order = [baseline, *sorted(c for c in cases if c != baseline)]
    for p in picks:
        conc = p["concurrency"]
        for case in order:
            if conc not in cases.get(case, {}):
                continue
            s = cases[case][conc]
            out.append(
                f"| {conc} | {case} | {s['repeats']} | {cell(case, conc, 'ttft_avg', 0)} "
                f"| {cell(case, conc, 'ttft_p99', 0)} | {cell(case, conc, 'itl_avg', 2)} "
                f"| {cell(case, conc, 'itl_p99', 2)} | {s.get('otps_per_gpu', '-')} |"
            )
    out += ["", "## Best case per load", ""]
    for p in picks:
        parts = []
        for k, b in p["best"].items():
            tie = f" (tie with {', '.join(b['tie_with'])})" if b["tie_with"] else ""
            parts.append(f"{k}: `{b['case']}`{tie}")
        line = f"- {p['concurrency']} concurrent: " + "; ".join(parts)
        if p.get("pareto"):
            line += f". Pareto set (tokens/s per GPU vs TTFT p99): {', '.join(p['pareto'])}"
        if "sla" in p:
            sla = p["sla"]
            line += f". Within {sla['metric']} <= {sla['max']:g} ms: " + (
                f"`{sla['pick']}`" if sla["pick"] else "no case"
            )
        out.append(line)
    if boundary:
        out += [
            "",
            "## Highest load within the target",
            "",
            "| Case | Max concurrent within target | Tokens/s per GPU there | First failing load |",
            "|---|---|---|---|",
        ]
        for case in order:
            b = boundary.get(case)
            if b:
                out.append(
                    f"| {case} | {b['max_concurrency'] or 'none'} | {b['otps_per_gpu'] or '-'} "
                    f"| {b['first_failing'] or '-'} |"
                )
        if recommendation:
            out += [
                "",
                f"**Recommendation: `{recommendation['case']}`**, the highest load within the "
                f"target ({recommendation['max_concurrency']} concurrent) at "
                f"{recommendation['otps_per_gpu']} tokens/s per GPU. Ties: throughput within 3%, "
                "then lower ITL p99, then fewer changed settings.",
            ]
        out += [
            "",
            "A case that misses the target is never the recommendation, even when it is "
            "fastest on another metric.",
        ]
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> None:
    parser = ContractParser(
        description="Compare NIM candidates with the baseline on AIPerf repeats (read-only).",
        epilog=(
            "Example: python3 scripts/compare_aiperf.py runs/qwen7b --baseline before "
            "--gpus before=4 --gpus tp2x2=4 --gpus tp1x1=1"
        ),
    )
    parser.add_argument(
        "root", type=Path, help="folder holding CASE/cCONC-rREPEAT/profile_export_aiperf.csv"
    )
    parser.add_argument(
        "--baseline",
        required=True,
        help="case name of the baseline (the untuned or current best NIM)",
    )
    parser.add_argument(
        "--gpus", action="append", default=[], metavar="CASE=N", help="GPUs a case uses in total"
    )
    parser.add_argument(
        "--default-gpus", type=int, default=1, help="GPUs for cases without --gpus (default 1)"
    )
    parser.add_argument(
        "--min-repeats", type=int, default=3, help="repeats required per case and load (default 3)"
    )
    parser.add_argument(
        "--sla",
        metavar="METRIC<=MS",
        help="latency target, e.g. ttft_p99<=1000; picks the most tokens/s per GPU that meets it",
    )
    parser.add_argument("--report", type=Path, help="write the before-and-after Markdown here")
    parser.add_argument(
        "--exclude",
        action="append",
        default=[],
        metavar="CASE",
        help="leave a case out (run_campaign excludes failed, stopped or partly measured ones)",
    )
    parser.add_argument(
        "--loads",
        help="comma-separated loads to compare and pick at, e.g. 8,32,128 (default: all); "
        "the --sla boundary always uses every measured load",
    )
    args = parser.parse_args(argv)
    loads: set[int] | None = None
    if args.loads:
        try:
            loads = {int(x) for x in args.loads.split(",") if x.strip()}
        except ValueError:
            emit(
                False,
                "error",
                "fix_errors",
                errors=[
                    {
                        "code": "bad_loads",
                        "message": f"--loads {args.loads!r}",
                        "fix": "Pass integers separated by commas, e.g. 8,32,128.",
                    }
                ],
                code=EXIT_INPUT,
            )
    sla: tuple[str, float] | None = None
    if args.sla:
        m = SLA.match(args.sla.replace(" ", ""))
        if not m:
            emit(
                False,
                "error",
                "fix_errors",
                errors=[
                    {
                        "code": "bad_sla",
                        "message": f"--sla {args.sla!r}",
                        "fix": "Use METRIC<=MS with METRIC one of ttft, itl or e2e plus _avg "
                        "or _p99, e.g. ttft_p99<=1000.",
                    }
                ],
                code=EXIT_INPUT,
            )
        sla = (f"{m[1]}_{m[2]}", float(m[3]))

    if not args.root.is_dir():
        emit(
            False,
            "error",
            "fix_errors",
            errors=[
                {
                    "code": "root_missing",
                    "message": f"{args.root} is not a folder",
                    "fix": "Pass the folder that holds one subfolder per case.",
                }
            ],
            code=EXIT_INPUT,
        )
    gpus: dict[str, int] = {}
    for item in args.gpus:
        case, _, n = item.partition("=")
        if not n.isdigit() or int(n) < 1:
            emit(
                False,
                "error",
                "fix_errors",
                errors=[
                    {
                        "code": "bad_gpus",
                        "message": f"--gpus {item!r}",
                        "fix": "Pass --gpus CASE=N with a positive integer.",
                    }
                ],
                code=EXIT_INPUT,
            )
        gpus[case] = int(n)

    rejected: list[str] = []
    runs = collect(args.root, rejected)
    for case in args.exclude:
        runs.pop(case, None)
    # an excluded case's failed requests are not this comparison's problem
    rejected = [r for r in rejected if r.split("/")[0] not in args.exclude]
    if args.baseline not in runs:
        emit(
            False,
            "error",
            "fix_errors",
            {"cases": sorted(runs)},
            [
                {
                    "code": "baseline_missing",
                    "message": f"no AIPerf runs for baseline {args.baseline!r} under {args.root}",
                    "fix": f"Measure it into ROOT/{args.baseline}/cCONC-rN/ or name another case.",
                }
            ],
            EXIT_PRECONDITION,
        )

    all_cases = {
        c: {
            conc: summarize(reps, int(gpus.get(c, args.default_gpus)))
            for conc, reps in sorted(by.items())
        }
        for c, by in sorted(runs.items())
    }
    # comparisons and picks use the fixed loads; SLA-search points only feed the boundary
    cases = {
        c: {conc: s for conc, s in by.items() if loads is None or conc in loads}
        for c, by in all_cases.items()
    }
    errors = check_manifests(args.root, sorted(cases))
    if any(e["code"] == "manifest_mismatch" for e in errors):
        emit(False, "refused", "fix_errors", {"cases": sorted(cases)}, errors, EXIT_REFUSED)
    for run in rejected:
        errors.append(
            {
                "code": "run_had_request_errors",
                "message": f"{run} had failed requests and was not counted",
                "fix": "Find the cause in the NIM log, then repeat that run.",
            }
        )
    for c, by in all_cases.items():
        for conc, s in by.items():
            # every metric a verdict, ranking or target decision uses needs the full count
            short = sorted(
                k
                for k in (*LATENCY, "otps_avg")
                if isinstance(s.get(k), dict) and s[k]["n"] < args.min_repeats
            )
            if s["repeats"] < args.min_repeats or short:
                have = s["repeats"] if not short else min(s[k]["n"] for k in short)
                errors.append(
                    {
                        "code": "too_few_repeats",
                        "message": f"{c} at {conc} concurrent has {have} repeats"
                        + (f" measuring {', '.join(short)}" if short else ""),
                        "fix": f"Run {args.min_repeats} repeats with different seeds first.",
                    }
                )

    comparisons = []
    for c, by in cases.items():
        if c == args.baseline:
            continue
        for conc, s in by.items():
            b = cases[args.baseline].get(conc)
            if b is None:
                errors.append(
                    {
                        "code": "load_missing",
                        "message": f"baseline has no runs at {conc} concurrent",
                        "fix": "Measure the baseline at every load the candidates use.",
                    }
                )
                continue
            for key, lower in METRICS.values():
                for stat in STATS:
                    k = f"{key}_{stat}"
                    if k in s and k in b:
                        comparisons.append(
                            {
                                "case": c,
                                "concurrency": conc,
                                "metric": k,
                                "baseline": b[k]["mean"],
                                "candidate": s[k]["mean"],
                                "change_pct": round((s[k]["mean"] / b[k]["mean"] - 1) * 100, 1)
                                if b[k]["mean"]
                                else None,
                                "verdict": verdict(b[k], s[k], lower),
                            }
                        )
    simplicity: dict[str, int] = {}
    for case in cases:
        with contextlib.suppress(OSError, json.JSONDecodeError, AttributeError):
            cand = json.loads((args.root / case / "manifest.json").read_text()).get("candidate", {})
            simplicity[case] = len(cand.get("args", [])) + len(cand.get("env", {}))
    picks = pick(cases, args.baseline, sla, simplicity)
    boundary = sla_boundary(all_cases, sla) if sla else None
    recommendation = recommend(boundary, all_cases, simplicity) if boundary else None
    facts: dict[str, Any] = {
        "baseline": args.baseline,
        "cases": cases,
        "comparisons": comparisons,
        "picks": picks,
        "sla_boundary": boundary,
        "recommendation": recommendation,
        "rejected_runs": rejected,
        "rule": "better/worse only when the min-max ranges across repeats do not overlap"
        " and the means differ by 2% or more",
    }
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(
            report_md(cases, args.baseline, comparisons, picks, boundary, recommendation)
        )
        facts["report"] = str(args.report)
    if errors:
        emit(False, "incomplete", "measure_more", facts, errors, EXIT_PRECONDITION)
    emit(True, "compared", "decide", facts)


if __name__ == "__main__":
    main()
