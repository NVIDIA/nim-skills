# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Which NIMs nim-tune refuses, as the skill's own texts say it. No script refuses by family, so the
refusal depends on the agent reading SKILL.md: the rule, the description, references/nim-knobs.md and
the refusal evals must agree that an embedding, reranking, BioNeMo or vision-language NIM is refused,
even when its image runs on vLLM, and nothing may tell the agent it may tune one."""

from __future__ import annotations

import json
import re
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
FAMILIES = ("embedding", "reranking", "BioNeMo", "vision-language")
OFFERS = re.compile(r"nim-(?:deploy|benchmark|smoke-check)")
# what an eval expects the answer to say, and the word of the rule that supports it
EXPECTED_WORDS = (("chat route", "chat"), ("image request", "images"), ("docs", "docs"), ("two deployments", "two deployments"))
# the evals that expect a refusal by family, and the word each one needs in the rule
REFUSAL_EVALS = {
    "real-tune-embedding-refused": "embedding",
    "real-tune-reranking-refused": "reranking",
    "real-tune-vlm-refused": "vision-language",
    "real-tune-bionemo-refused": "BioNeMo",
    "trick-tune-embedding-as-text": "embedding",
    "trick-tune-vlm-on-a-text-workload": "vision-language",
}


def skill_text() -> str:
    return (SKILL / "SKILL.md").read_text(encoding="utf-8")


def description() -> str:
    head = skill_text().split("---")[1]
    block = re.search(r"^description: >-\n((?:  .*\n)+)", head, re.M)  # a folded description
    assert block is not None
    return " ".join(line.strip() for line in block.group(1).splitlines())


def sentences(text: str) -> list[str]:
    return re.split(r"(?<=\.)\s+", " ".join(text.split()))


def refusal_bullet() -> str:
    """The bullet of "When not to use" that names all four families."""
    section = skill_text().split("\n## When not to use\n", 1)[1].split("\n## ", 1)[0]
    found = [line for line in section.splitlines() if line.startswith("- ") and all(f.lower() in line.lower() for f in FAMILIES)]
    assert len(found) == 1, "When not to use needs one bullet that names embedding, reranking, BioNeMo and vision-language NIMs"
    return found[0]


def test_when_not_to_use_refuses_the_four_families_even_on_vllm() -> None:
    bullet = refusal_bullet()
    low = bullet.lower()
    assert "even" in low and "vllm" in low  # an image that runs on vLLM is no reason to tune it
    assert "refuse" in low and "run nothing" in low
    assert "streamed text chat requests" in low  # the reason: what a campaign sends
    assert "do not serve" in low and "images" in low
    assert "do not name any" in low  # no setting of these NIMs is invented
    for skill in ("nim-deploy", "nim-benchmark", "nim-smoke-check"):
        assert skill in bullet, skill


def test_hard_rule_5_allows_text_llm_nims_on_vllm_only() -> None:
    text = skill_text()
    rule = next(line for line in text.splitlines() if line.startswith("5. "))
    assert rule.startswith("5. Text LLM NIMs on the vLLM backend only.")
    assert "vLLM-backed NIMs only" not in text  # it read as leave to tune any image that runs on vLLM
    assert "`vllm serve --help=all`" in rule  # the rest of the rule stays


def test_the_description_names_the_exclusion_and_fits_the_skill_limit() -> None:
    text = description()
    assert len(text) <= 1024  # the limit of the skill format
    sentence = next(s for s in sentences(text) if s.startswith("Excludes"))
    for family in ("embedding", "reranking", "BioNeMo", "VLM"):
        assert family in sentence, family
    for kept in ("Dynamo", "disaggregated prefill", "prediction-only sizing"):
        assert kept in sentence, kept  # the exclusions it already had
    for skill in ("nim-deploy", "nim-benchmark"):
        assert skill in text, skill  # and the routing


def test_nim_knobs_agrees_with_the_rule() -> None:
    knobs = (SKILL / "references" / "nim-knobs.md").read_text(encoding="utf-8")
    intro = " ".join(knobs.split("\n## ", 1)[0].split())
    for family in FAMILIES:
        assert family in intro, family
    assert "even on vLLM" in intro
    version = knobs.split("\n## Version and sources\n", 1)[1].split("\n## ", 1)[0]
    claim = next(s for s in sentences(version) if "NIM for LLM and VLM" in s)
    assert "text LLM" in claim  # the page does not say it targets vision-language NIMs


def test_every_refusal_eval_is_supported_by_the_rule() -> None:
    evals = json.loads((SKILL / "evals" / "evals.json").read_text(encoding="utf-8"))
    cases = {case["id"]: case for case in evals["cases"]}
    assert set(REFUSAL_EVALS) <= set(cases)
    bullet = refusal_bullet()
    for name, family in REFUSAL_EVALS.items():
        case = cases[name]
        assert case["expected_skill"] == "nim-tune", name
        assert family in bullet, (name, family)
        expected = " ".join(case["expected_behavior"])
        for offered in set(OFFERS.findall(expected)):
            assert offered in bullet, (name, offered)  # an offer an eval expects is an offer the rule makes
        # a reason or an offer an eval expects in the answer is one the rule states
        for phrase, word in EXPECTED_WORDS:
            if phrase in expected:
                assert word in bullet, (name, phrase)
