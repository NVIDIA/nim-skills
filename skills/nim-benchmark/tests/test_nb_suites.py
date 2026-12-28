# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Tests for scripts/nb_suites.py: the authored data, the generators and the scoring (no network)."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import nb_stats  # noqa: E402
import nb_suites as su  # noqa: E402
from _family_fakes import count_color, fact_vector, hash_vector, random_vector, read_digits  # noqa: E402


def test_data_sizes_and_authoring() -> None:
    assert len(su.TRIPLETS) == 32 and len(su.COUNTRIES) == 40
    assert all(len(t) == 3 and len(set(t)) == 3 for t in su.TRIPLETS)
    items = su.rerank_items()
    assert len(items) == 40
    for item in items:
        assert len(item["passages"]) == 5 and len(set(item["passages"])) == 5
        assert 0 <= item["answer"] < 5
    # the relevant passage names the asked country; so does the hard negative that does not answer
    for item in su.retrieval_items():
        country = next(c for c, _, _ in su.COUNTRIES if c in item["query"])
        assert country in item["passage"] and country in item["hard_negative"]
        assert item["passage"] != item["hard_negative"]


def test_generators_are_deterministic_and_versioned() -> None:
    assert su.retrieval_items() == su.retrieval_items() and su.rerank_items() == su.rerank_items()
    first, second = su.vlm_items(6), su.vlm_items(6)
    assert [i["png"] for i in first] == [i["png"] for i in second]
    assert su.vlm_keys(first) == su.vlm_keys(second)
    assert su.vlm_keys(first)[0][0] == "qc-vlm-1"
    assert su.SUITE_VERSIONS == {
        "embed_pairs": "qc-data-1",
        "embed_retrieval": "qc-data-1",
        "rerank_top1": "qc-data-1",
        "vlm_synthetic": "qc-vlm-1",
        "bio_golden": "qc-bio-1",
    }
    # a smaller suite is a prefix of a larger one: the same items, so runs can be paired
    assert su.retrieval_items(5) == su.retrieval_items()[:5]
    # another version is another hash, and so is another set of items
    assert su.suite_items_hash("embed_pairs", [1]) != su.suite_items_hash("embed_pairs", [2])
    assert su.suite_items_hash("embed_pairs", [1]) != su.suite_items_hash("embed_retrieval", [1])


def test_vlm_items_are_half_counting_and_half_digits() -> None:
    items = su.vlm_items(100)
    assert [i["kind"] for i in items].count("count") == 50 and [i["kind"] for i in items].count("digits") == 50
    assert {1 <= i["answer"] <= 6 for i in items if i["kind"] == "count"} == {True}
    assert {1000 <= i["answer"] <= 9999 for i in items if i["kind"] == "digits"} == {True}
    with pytest.raises(ValueError):
        su.vlm_items(0)
    with pytest.raises(ValueError):
        su.vlm_items(su.MAX_GENERATED_ITEMS + 1)


def test_vlm_ground_truth_by_decoding_each_png() -> None:
    """Twelve items are decoded back from their pixels: the answer must be what the picture shows."""
    items = su.vlm_items(12)
    assert [i["kind"] for i in items] == ["count"] * 6 + ["digits"] * 6
    for item in items:
        width, height, rows = su.png_decode(item["png"])
        assert (width, height) == item["size"] and len(rows) == height
        if item["kind"] == "count":
            color = item["prompt"].split("How many ")[1].split(" ")[0]
            assert count_color(rows, color) == item["answer"], item["id"]
        else:
            assert read_digits(rows) == str(item["answer"]), item["id"]


def test_png_is_valid_and_blank_control_is_white_and_the_same_size() -> None:
    item = su.count_item(0)
    assert item["png"][:8] == su.PNG_MAGIC and item["png"].endswith(b"IEND\xaeB`\x82")
    blank = su.blank_png(item["size"])
    width, height, rows = su.png_decode(blank)
    assert (width, height) == item["size"] and all(set(r) == {255} for r in rows)
    with pytest.raises(ValueError):
        su.png_decode(b"not a png")


def test_scoring_functions() -> None:
    assert su.rank_of([0.1, 0.9, 0.5], 1) == 1
    assert su.rank_of([0.5, 0.5, 0.1], 0) == 2  # a tie counts against the target
    assert su.top1_reward([0.1, 0.9, 0.5], 1) == 1.0 and su.top1_reward([0.5, 0.9], 0) == 0.0
    assert su.pairwise_reward([0.9, 0.1, 0.2, 0.95], 0) == pytest.approx(2 / 3)
    assert su.cosine([1, 0], [1, 1]) == pytest.approx(1 / math.sqrt(2))
    with pytest.raises(ValueError):
        su.cosine([0, 0], [1, 1])
    assert su.retrieval_rewards([1, 3, 7]) == {
        "hit_at_1": [1.0, 0.0, 0.0],
        "recall_at_5": [1.0, 1.0, 0.0],
        "mrr": [1.0, 1 / 3, 1 / 7],
    }
    # the logit of a passage is read by its index, never by its position in the list
    assert su.scores_by_index([(2, 0.5), (0, -1.0), (1, 0.0)], 3) == [-1.0, 0.0, 0.5]
    with pytest.raises(ValueError, match="permutation"):
        su.scores_by_index([(0, 1.0), (0, 1.0), (1, 0.0)], 3)


@pytest.mark.parametrize(
    ("answer", "number"),
    [
        ("3", 3),
        ("The answer is 4.", 4),
        ("<think>maybe 7 or 8</think>5", 5),
        ("1,234", 1234),
        ("It is 2 or 3", 3),  # the last whole number
        ("3.5", None),  # a decimal is not a whole number
        ("no digits here", None),
        ("", None),
        (None, None),
    ],
)
def test_parse_integer(answer: str | None, number: int | None) -> None:
    assert su.parse_integer(answer) == number
    assert su.vlm_reward(answer, 3) == (1.0 if number == 3 else 0.0)


def test_pair_rewards_and_retrieval_rank_on_an_oracle_and_on_noise() -> None:
    triplets = su.TRIPLETS
    flat = [t for trip in triplets for t in trip]
    good = su.pair_rewards([hash_vector(t) for t in flat], len(triplets))
    assert sum(good) / len(good) > 0.9  # a word-overlap model reads paraphrases
    noise = su.pair_rewards([random_vector(t) for t in flat], len(triplets))
    assert 0.2 < sum(noise) / len(noise) < 0.8  # unrelated vectors: about a coin flip
    items = su.retrieval_items()
    corpus = [i["passage"] for i in items] + [i["hard_negative"] for i in items]
    ranks = su.retrieval_ranks([fact_vector(i["query"]) for i in items], [fact_vector(t) for t in corpus])
    assert su.retrieval_rewards(ranks)["hit_at_1"] == [1.0] * 40
    # the lexical model prefers the passage that repeats the question's words
    lex = su.retrieval_ranks([hash_vector(i["query"]) for i in items], [hash_vector(t) for t in corpus])
    assert sum(su.retrieval_rewards(lex)["hit_at_1"]) < 40


def test_bootstrap_is_seeded() -> None:
    values = [0.9, 1.0, 0.8, 1.0, 0.7, 1.0, 1.0, 0.6] * 5
    first = su.bootstrap_mean_ci(values)
    assert first == su.bootstrap_mean_ci(values)
    assert first != su.bootstrap_mean_ci(values, seed=9)
    mean, low, high = first
    assert low < mean < high and low > 0.5 and high < 1.0
    flat = su.bootstrap_mean_ci([0.97] * 40)  # no spread: the range is the mean, never a crash
    assert flat[1] == flat[2] == pytest.approx(0.97)
    with pytest.raises(ValueError):
        su.bootstrap_mean_ci([])
    summary = su.graded_summary(values)
    assert summary["items"] == 40 and summary["low"] < summary["score"] < summary["high"]


def test_lift_summary_pairs_items() -> None:
    lift = su.lift_summary([1.0] * 20 + [0.0] * 20, [0.0] * 40)
    assert lift["score"] == 50.0 and lift["low"] > 0
    same = su.lift_summary([1.0, 0.0] * 20, [1.0, 0.0] * 20)
    assert same["score"] == 0.0 and same["low"] == same["high"] == 0.0
    with pytest.raises(ValueError):
        su.lift_summary([1.0], [1.0, 0.0])


def test_chance_levels_come_from_the_design_of_the_items() -> None:
    assert su.chance_level("embed_pairs") == 50.0
    assert su.chance_level("embed_retrieval") == pytest.approx(1.25)  # one passage of 80
    assert su.chance_level("embed_retrieval", su.retrieval_items(10)) == pytest.approx(5.0)
    assert su.chance_level("rerank_top1") == 20.0
    mixed = su.chance_level("vlm_synthetic", su.vlm_items(100))
    assert mixed == pytest.approx((100 / 6 + 100 / 9000) / 2, abs=0.01)
    assert su.chance_level("bio_golden") is None


def test_chance_sentence_is_a_statement_not_a_verdict() -> None:
    assert su.chance_sentence(80.0, 50.0) == "The range is above chance."
    assert su.chance_sentence(30.0, 50.0, 70.0) == (
        "The range includes chance: this check could not tell the NIM from a random one."
    )
    assert "below chance" in su.chance_sentence(0.0, 20.0, 8.0)
    assert su.chance_sentence(10.0, None) == ""


def test_gross_break_sentence_names_the_size_of_a_drop_it_cannot_rule_out() -> None:
    text = su.gross_break_sentence(40)
    assert "40 items" in text and "about 8 points" in text and "ten points is usually not seen" in text
    assert "does not see a change of precision" in text
    assert "about 3 points" in su.gross_break_sentence(100)


def test_embeddings_valid_names_the_gate() -> None:
    assert su.embeddings_valid([[1.0, 2.0], [3.0, 4.0]], 2, None) == (None, "dimension 2", 2)
    assert su.embeddings_valid([[1.0, 2.0]], 2, None)[0] == "count"
    assert su.embeddings_valid([[1.0], [1.0, 2.0]], 2, None)[0] == "dimension"
    assert su.embeddings_valid([[1.0, 2.0]], 1, 3)[0] == "dimension"  # another request had 3
    assert su.embeddings_valid([[1.0, float("nan")]], 1, None)[0] == "finite"
    assert su.embeddings_valid([[1.0, float("inf")]], 1, None)[0] == "finite"
    assert su.embeddings_valid([[]], 1, None)[0] == "dimension"


def test_scores_use_the_stats_module_ranges() -> None:
    """A binary suite uses the Wilson range of nb_stats, so every reader of scores.json agrees."""
    summary = nb_stats.score_summary([1.0] * 40)
    assert summary["low"] == pytest.approx(91.2, abs=0.1) and summary["high"] == 100.0


# --- BioNeMo structure gates ------------------------------------------------------------------


def pdb(n: int) -> str:
    return "".join(f"ATOM  {i:5d}  CA  ALA A{i:4d}    0.000   0.000   0.000  1.00 80.00           C\n" for i in range(n))


def cif(n: int) -> str:
    columns = "group_PDB id label_atom_id label_comp_id label_asym_id label_seq_id".split()
    return "loop_\n" + "".join(f"_atom_site.{c}\n" for c in columns) + "".join(f"ATOM {i} CA ALA A {i}\n" for i in range(n)) + "#\n"


def test_ca_counters_read_pdb_and_mmcif() -> None:
    assert su.count_ca_pdb(pdb(7)) == 7 and su.ca_count(pdb(7), "pdb") == 7
    assert su.count_ca_mmcif(cif(9)) == 9 and su.ca_count(cif(9), "mmcif") == 9
    assert su.count_ca_mmcif("loop_\n_atom_site.id\n1\n") == 0
    assert su.ca_count(None, "pdb") == -1


def openfold_doc(n: int, **changes: object) -> dict[str, object]:
    top = {"structure": pdb(n), "format": "pdb", "confidence": 0.9, "plddt": [80.0] * n}
    doc: dict[str, object] = {"structures_in_ranked_order": [top], "of2_nim_handled_error_message": "no-handled-error"}
    doc.update(changes)
    return doc


def test_openfold2_gates_and_recorded_values() -> None:
    body = {"sequence": "M" * 12, "selected_models": [1]}
    gates, recorded = su.bio_gates("openfold2", body, openfold_doc(12))
    assert gates and all(gates.values()) and recorded == {"plddt_mean": 80.0, "confidence": 0.9}
    for name, doc in {
        "handled_error_clear": openfold_doc(12, of2_nim_handled_error_message="x"),
        "structures_present": openfold_doc(12, structures_in_ranked_order=[]),
        "residue_count": openfold_doc(11),
    }.items():
        assert su.bio_gates("openfold2", body, doc)[0][name] is False, name
    bad_range = openfold_doc(12)
    bad_range["structures_in_ranked_order"][0]["plddt"][0] = 120.0  # type: ignore[index]
    assert su.bio_gates("openfold2", body, bad_range)[0]["plddt_in_range"] is False
    unsorted = openfold_doc(12)
    unsorted["structures_in_ranked_order"].append({"confidence": 0.99})  # type: ignore[attr-defined]
    assert su.bio_gates("openfold2", body, unsorted)[0]["ranked_by_confidence"] is False
    assert su.bio_gates("openfold2", body, "nope")[0] == {"shape": False}


def test_boltz2_and_genmol_gates() -> None:
    body = {"polymers": [{"sequence": "M" * 10}], "output_format": "mmcif"}
    doc = {"structures": [{"format": "mmcif", "structure": cif(10)}], "confidence_scores": [0.7]}
    gates, recorded = su.bio_gates("boltz2", body, doc)
    assert all(gates.values()) and recorded == {"confidence_score": 0.7}
    short = {"structures": [{"format": "mmcif", "structure": cif(9)}], "confidence_scores": [0.7]}
    assert su.bio_gates("boltz2", body, short)[0]["residue_count"] is False
    nan = {**doc, "confidence_scores": [float("nan")]}
    assert su.bio_gates("boltz2", body, nan)[0]["confidence_finite"] is False
    request = {"num_molecules": 10}
    ok = {"status": "success", "molecules": [{"smiles": "CCO", "score": 0.5}] * 4}
    gates, recorded = su.bio_gates("genmol", request, ok)
    assert all(gates.values()) and recorded == {"returned_share": 0.4}
    assert su.bio_gates("genmol", request, {**ok, "status": "failed"})[0]["status_success"] is False
    assert su.bio_gates("genmol", {"num_molecules": 2}, ok)[0]["not_more_than_asked"] is False
    assert su.bio_gates("genmol", request, {**ok, "molecules": [{"score": 1}]})[0]["every_molecule_has_smiles"] is False


def test_recorded_values_are_min_mean_max_and_compare_by_tolerance() -> None:
    summary = su.recorded_summary([{"plddt_mean": 78.0}, {"plddt_mean": 82.0}, {}])
    assert summary == {"plddt_mean": {"min": 78.0, "mean": 80.0, "max": 82.0}}
    base = {"rewards": [1.0] * 6, "recorded": summary}
    near = {"rewards": [1.0] * 6, "recorded": {"plddt_mean": {"min": 79.0, "mean": 82.5, "max": 84.0}}}
    far = {"rewards": [1.0] * 6, "recorded": {"plddt_mean": {"min": 70.0, "mean": 70.0, "max": 70.0}}}
    assert su.bio_compare(near, base)[0] == "pass"
    verdict, why = su.bio_compare(far, base)
    assert verdict == "fail" and "plddt_mean" in why
    assert su.bio_compare({"rewards": [1.0, 0.0]}, base)[0] == "fail"
    assert su.bio_compare(base, {"rewards": [0.0]})[0] == "fail"


def test_the_suites_script_prints_versions(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as stop:
        su.main(["--suites"])
    facts = json.loads(capsys.readouterr().out)["facts"]
    assert stop.value.code == 0 and facts["items"]["embed_pairs"] == 32


def test_a_zero_vector_is_a_validity_failure_but_zero_components_are_not() -> None:
    assert su.embeddings_valid([[1.0, 0.0], [0.0, 0.0]], 2, None)[0] == "nonzero"
    assert su.embeddings_valid([[0, 0, 0]], 1, None)[0] == "nonzero"
    assert su.embeddings_valid([[0.0, 1.0, 0.0], [0.0, 0.0, -2.0]], 2, None) == (None, "dimension 3", 3)
    assert su.embeddings_valid([[-0.0, 0.0]], 1, None)[0] == "nonzero"
