# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""references/quality.md and the verdicts of the native suites. What the page says a baseline
comparison can return is worked out from the code (`nb_compare.native_verdict`, the item counts of
`nb_accuracy`), so the page cannot go stale again: it once carried a table of simulated pass rates
at 40 items, but a `pass` needs 100 paired items and the embedding and reranking suites never have
that many."""

from __future__ import annotations

import re
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))

import nb_accuracy  # noqa: E402
import nb_compare  # noqa: E402

QUALITY = (SKILL / "references" / "quality.md").read_text(encoding="utf-8")
MARGIN = nb_accuracy.NATIVE_MARGIN_POINTS
# the shapes a paired range takes: identical answers (a zero-width range), a gain, a straddle, a loss
RANGES = (
    {"low": 0.0, "high": 0.0},
    {"low": 0.0, "high": 2.0},
    {"low": 1.0, "high": 9.0},
    {"low": -3.0, "high": 3.0},
    {"low": -7.5, "high": 7.5},
    {"low": -4.0, "high": -1.0},
    {"low": -20.0, "high": -10.0},
)


def verdicts(name: str, items: int) -> set[str]:
    """Every verdict `native_verdict` gives a suite compared with a baseline, over RANGES."""
    return {nb_compare.native_verdict(name, {**paired, "items": float(items)}, MARGIN)[0] for paired in RANGES}


def cannot_pass() -> list[str]:
    """The suites compared by the paired rule whose biggest run has fewer items than a `pass` needs."""
    return [
        name
        for name in nb_accuracy.NATIVE_SETS
        if name != "bio_golden" and nb_accuracy.MAX_ITEMS[name] < nb_accuracy.NATIVE_MIN_PASS_ITEMS  # bio_golden has its own rule
    ]


def statistics_section() -> str:
    return " ".join(QUALITY.split("\n## Statistics\n", 1)[1].split("\n## ", 1)[0].split())


def never_pass_sentence() -> str:
    found = [s for s in re.split(r"(?<=\.)\s+", statistics_section()) if "never return `pass`" in s]
    assert len(found) == 1, "Statistics needs one sentence that names the suites that never return `pass`"
    return found[0]


def test_quality_md_says_which_suites_can_never_pass_against_a_baseline() -> None:
    # what the code does: `--items` only shrinks a suite, and a `pass` needs NATIVE_MIN_PASS_ITEMS paired items
    assert cannot_pass() == ["embed_pairs", "embed_retrieval", "rerank_top1"]
    for name in cannot_pass():
        for items in range(nb_accuracy.MIN_ITEMS[name], nb_accuracy.MAX_ITEMS[name] + 1):
            assert "pass" not in verdicts(name, items), (name, items)
        assert "fail" in verdicts(name, nb_accuracy.MAX_ITEMS[name])  # a large drop is still seen
    # what the page says about them
    sentence = never_pass_sentence()
    named = {name for name in re.findall(r"`(\w+)`", sentence) if name in nb_accuracy.NATIVE_SETS}
    assert named == set(cannot_pass())
    assert str(nb_accuracy.NATIVE_MIN_PASS_ITEMS) in sentence  # the paired items a `pass` needs
    assert "`--items`" in sentence and "compared with itself" in sentence
    for name in cannot_pass():
        assert f"{nb_accuracy.MAX_ITEMS[name]} items" in sentence, name  # the size it has
    section = statistics_section()
    assert "`fail`" in section and "inconclusive (not proven)" in section and "never" in section


def test_quality_md_says_what_can_still_pass() -> None:
    # the vision suite has the minimum by default, and a floor gives a verdict from 30 items on
    name, default = "vlm_synthetic", nb_accuracy.SETS["vlm_synthetic"]
    assert default >= nb_accuracy.NATIVE_MIN_PASS_ITEMS and "pass" in verdicts(name, default)
    assert nb_compare.floor_verdict(91.2, 100.0, 90.0, 40) == "pass"
    assert nb_compare.floor_verdict(91.2, 100.0, 90.0, 29) == "inconclusive"
    section = statistics_section()
    sentence = f"`{name}` has {default} items by default (up to {nb_accuracy.MAX_ITEMS[name]}), so it can return `pass`."
    assert sentence in section
    assert sentence not in never_pass_sentence()
    assert re.search(r"`--floor N` on a run with no baseline is the other way to a `pass`", section)


def test_quality_md_carries_no_table_of_simulated_pass_rates() -> None:
    for stale in ("Simulated power", "0 to 23%", "almost never a pass", "400 runs per row"):
        assert stale not in QUALITY, stale
