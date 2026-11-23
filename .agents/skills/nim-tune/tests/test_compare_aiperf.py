# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Contract test for scripts/compare_aiperf.py: one JSON object and a documented exit code."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "compare_aiperf.py"
HEADER = "Metric,avg,min,max,sum,p1,p5,p10,p25,p50,p75,p90,p95,p99,std\n"


def write_run(
    root: Path, case: str, conc: int, rep: int, ttft: float, itl: float, otps: float
) -> None:
    d = root / case / f"c{conc}-r{rep}"
    d.mkdir(parents=True)
    (d / "profile_export_aiperf.csv").write_text(
        HEADER
        + f"Time to First Token (ms),{ttft},,,,,,,,,,,,{ttft * 2},\n"
        + f"Inter Token Latency (ms),{itl},,,,,,,,,,,,{itl * 1.1},\n"
        + "HTTP Blocked (ms),0,0,0,0,0,0,0,0,0,0,0,0,0,0\n"
        + "\nMetric,Value\n"
        + f"Output Token Throughput (tokens/sec),{otps}\n"
    )


def run(*args: str) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        timeout=60,
        check=False,
    )
    out = json.loads(proc.stdout)
    assert set(out) == {"ok", "state", "next", "facts", "errors"}
    return proc.returncode, out


def test_separated_ranges_are_better_and_overlap_is_noise(tmp_path: Path) -> None:
    for r, (t, i) in enumerate([(120, 8.2), (90, 8.4), (115, 8.3)], 1):
        write_run(tmp_path, "before", 8, r, t, i, 900)
    for r, (t, i) in enumerate([(60, 8.1), (58, 8.5), (62, 8.3)], 1):
        write_run(tmp_path, "tp2x2", 8, r, t, i, 1800)
    code, out = run(
        str(tmp_path), "--baseline", "before", "--gpus", "before=4", "--gpus", "tp2x2=4"
    )
    assert code == 0 and out["next"] == "decide"
    got = {c["metric"]: c["verdict"] for c in out["facts"]["comparisons"]}
    assert got["ttft_avg"] == "better" and got["ttft_p99"] == "better"
    assert got["itl_avg"] == "within_noise"
    assert got["otps_avg"] == "better"
    assert out["facts"]["cases"]["tp2x2"]["8"]["otps_per_gpu"] == 450.0


def test_too_few_repeats_blocks_the_decision(tmp_path: Path) -> None:
    write_run(tmp_path, "before", 8, 1, 100, 8, 900)
    write_run(tmp_path, "cand", 8, 1, 90, 8, 950)
    code, out = run(str(tmp_path), "--baseline", "before")
    assert code == 3 and out["next"] == "measure_more"
    assert {e["code"] for e in out["errors"]} == {"too_few_repeats"}


def test_missing_baseline_is_a_precondition(tmp_path: Path) -> None:
    write_run(tmp_path, "cand", 8, 1, 90, 8, 950)
    code, out = run(str(tmp_path), "--baseline", "before")
    assert code == 3 and out["errors"][0]["code"] == "baseline_missing"


def test_bad_usage_is_contract_json(tmp_path: Path) -> None:
    code, out = run(str(tmp_path))
    assert code == 2 and out["errors"][0]["code"] == "bad_usage"


def write_log(root: Path, case: str, conc: int, rep: int, ttft: float, err_rate: float) -> None:
    """An AIPerf console log with only the final summary table (no CSV), as when a copy fails."""
    d = root / case / f"c{conc}-r{rep}"
    d.mkdir(parents=True)
    bar = "│"
    rows = [
        ("Time to First Token (ms)", ttft, ttft * 2),
        ("Inter Token Latency (ms)", 5.0, 5.5),
        ("Output Token Throughput (tokens/sec)", 1000.0, None),
        ("Request Error Rate (%)", err_rate, None),
    ]
    lines = ["NVIDIA AIPerf | LLM Metrics"]
    for name, avg, p99 in rows:
        p = "N/A" if p99 is None else f"{p99:,.2f}"
        cells = [name, f"{avg:,.2f}", "1", "2", p, "1", "1", "0"]
        lines.append(bar + bar.join(cells) + bar)
    lines.append("└" + "-" * 10)
    (d / "aiperf.log").write_text("\n".join(lines) + "\n")


def test_console_log_fallback_sla_boundary_and_error_rejection(tmp_path: Path) -> None:
    for conc, t in ((8, 100.0), (32, 300.0), (128, 900.0)):
        for r in (1, 2, 3):
            write_log(tmp_path, "before", conc, r, t, 0.0)
            write_log(tmp_path, "tp1x4", conc, r, t / 3, 0.0)
    write_log(tmp_path, "tp1x4", 8, 4, 10.0, 2.5)  # failed requests: never counted
    report = tmp_path / "final" / "before_after.md"
    code, out = run(
        str(tmp_path),
        "--baseline",
        "before",
        "--sla",
        "ttft_p99<=700",
        "--report",
        str(report),
    )
    # the rejected run is reported, so the agent repeats it before deciding
    assert code == 3 and out["next"] == "measure_more"
    assert [e["code"] for e in out["errors"]] == ["run_had_request_errors"]
    assert out["facts"]["rejected_runs"] == ["tp1x4/c8-r4"]
    assert out["facts"]["cases"]["tp1x4"]["8"]["repeats"] == 3
    b = out["facts"]["sla_boundary"]
    assert b["before"]["max_concurrency"] == 32 and b["before"]["first_failing"] == 128
    assert b["tp1x4"]["max_concurrency"] == 128
    assert out["facts"]["picks"][2]["sla"]["pick"] == "tp1x4"
    assert "Highest load within the target" in report.read_text()


def test_different_measurement_setups_are_refused(tmp_path: Path) -> None:
    for case, osl in (("before", 256), ("tp2x2", 512)):
        for r in (1, 2, 3):
            write_run(tmp_path, case, 8, r, 100, 8, 900)
        (tmp_path / case / "manifest.json").write_text(json.dumps({"workload": {"osl": osl}}))
    code, out = run(str(tmp_path), "--baseline", "before")
    assert code == 5 and out["state"] == "refused"
    assert out["errors"][0]["code"] == "manifest_mismatch"


def test_plateau_tie_goes_to_lower_itl_then_simpler(tmp_path: Path) -> None:
    # "a" and "b" are within 3% on throughput; "b" has the lower ITL p99 so it wins the pick
    for case, otps, itl in (("before", 900, 8.0), ("a", 2000, 5.0), ("b", 1950, 4.0)):
        for r in (1, 2, 3):
            write_run(tmp_path, case, 8, r, 100, itl, otps)
    code, out = run(str(tmp_path), "--baseline", "before", "--sla", "ttft_p99<=1000")
    assert code == 0
    assert out["facts"]["picks"][0]["sla"]["pick"] == "b"
    assert out["facts"]["recommendation"]["case"] == "b"
    # same TTFT everywhere, so only the highest-throughput case is on the Pareto front
    assert out["facts"]["picks"][0]["pareto"] == ["a"]


def test_excluded_cases_are_never_ranked(tmp_path: Path) -> None:
    for r in (1, 2, 3):
        write_run(tmp_path, "before", 8, r, 100 + r, 8.0, 900)
        write_run(tmp_path, "crashed", 8, r, 10 + r, 4.0, 5000)  # fast, but failed later
    code, out = run(str(tmp_path), "--baseline", "before", "--exclude", "crashed")
    assert code == 0 and set(out["facts"]["cases"]) == {"before"}
    assert out["facts"]["picks"][0]["best"]["otps_avg"]["case"] == "before"


def test_a_tiny_change_is_noise_even_with_tight_ranges(tmp_path: Path) -> None:
    for r in (1, 2, 3):
        write_run(tmp_path, "before", 8, r, 100.0 + r * 0.01, 8.0, 1000 + r * 0.1)
        write_run(tmp_path, "x", 8, r, 99.0 + r * 0.01, 8.0, 1010 + r * 0.1)  # -1%, +1%
    _, out = run(str(tmp_path), "--baseline", "before")
    got = {c["metric"]: c["verdict"] for c in out["facts"]["comparisons"]}
    assert got["ttft_avg"] == "within_noise" and got["otps_avg"] == "within_noise"


def test_every_decision_metric_needs_the_full_repeat_count(tmp_path: Path) -> None:
    for r in (1, 2, 3):
        write_run(tmp_path, "before", 8, r, 100, 8.0, 900)
        write_run(tmp_path, "x", 8, r, 50, 8.0, 900)
    csv = tmp_path / "x" / "c8-r2" / "profile_export_aiperf.csv"
    csv.write_text(
        csv.read_text().replace("Time to First Token (ms),50", "Time to First Token (ms),nan")
    )
    code, out = run(str(tmp_path), "--baseline", "before")
    assert code == 3
    assert any("ttft_avg" in e["message"] for e in out["errors"] if e["code"] == "too_few_repeats")


def test_an_excluded_cases_failed_requests_do_not_block(tmp_path: Path) -> None:
    for conc, t in ((8, 100.0), (32, 300.0)):
        for r in (1, 2, 3):
            write_log(tmp_path, "before", conc, r, t, 0.0)
    write_log(tmp_path, "crashed", 8, 1, 10.0, 5.0)  # failed requests, and the case is excluded
    code, out = run(str(tmp_path), "--baseline", "before", "--exclude", "crashed")
    assert code == 0 and out["facts"]["rejected_runs"] == []
