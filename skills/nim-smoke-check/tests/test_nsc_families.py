# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Tests for scripts/nsc_families.py: the documented requests, the judges, the allow-lists."""

from __future__ import annotations

import json
import math
from pathlib import Path

import nsc_checks as nc
import nsc_families as nfam
import nsc_features as nf
import pytest

FIXTURES = Path(__file__).resolve().parent / "fixtures"
SIBLING = Path(__file__).resolve().parents[2] / "nim-deploy" / "tests" / "fixtures"
GOLDEN = json.loads((FIXTURES / "family-requests.json").read_text(encoding="utf-8"))
TABLE = nf.load_family_table()
BY_ID = {record["id"]: record for record in TABLE["records"]}


def embed_record() -> dict:
    return BY_ID["embedding-generic"]


def rank_record() -> dict:
    return BY_ID["reranking-generic"]


def test_embed_body_and_request_golden():
    body = nfam.embed_body(embed_record(), "nvidia/x", ["a", "b"], "passage")
    assert body == {**GOLDEN["embedding"]["body"], "model": "nvidia/x", "input": ["a", "b"],
                    "input_type": "passage"}
    assert list(body) == sorted(body)  # the documented keys, nothing added
    first = nfam.golden_embed_body(embed_record(), "nvidia/x")
    assert first == {**GOLDEN["embedding"]["body"], "model": "nvidia/x"}
    assert GOLDEN["embedding"]["body"]["model"] == nfam.MODEL_PLACEHOLDER
    # the record is not changed by building a request
    assert embed_record()["request"]["model"] == nfam.MODEL_PLACEHOLDER
    with pytest.raises(ValueError):
        nfam.embed_body(embed_record(), "m", [], "query")
    with pytest.raises(ValueError):
        nfam.embed_body(embed_record(), "m", ["x"] * (nfam.MAX_INPUTS + 1), "query")
    with pytest.raises(ValueError, match="no documented request"):
        nfam.embed_body({"id": "x"}, "m", ["x"], "query")
    body = nfam.rank_body(rank_record(), "m", "q?", ["p1", "p2"])
    assert body["query"] == {"text": "q?"} and body["passages"] == [{"text": "p1"},
                                                                   {"text": "p2"}]
    assert body["truncate"] == "END" and body["model"] == "m"
    assert nfam.golden_rank_body(rank_record(), "m") == {**GOLDEN["reranking"]["body"],
                                                         "model": "m"}
    with pytest.raises(ValueError):
        nfam.rank_body(rank_record(), "m", "q", [])


def test_bio_body_is_the_documented_request_as_it_is():
    for nim, record in GOLDEN["bionemo"].items():
        assert nfam.bio_body(BY_ID[nim]) == record["body"]
        assert "model" not in record["body"]
    body = nfam.bio_body(BY_ID["genmol"])
    body["num_molecules"] = 1
    assert BY_ID["genmol"]["request"]["num_molecules"] == 10  # a copy


def test_family_requests_golden_equals_the_deploy_copy():
    """The golden is one file in every skill that sends these requests, byte for byte. The test
    skips when the sibling skill is not installed next to this one."""
    sibling = SIBLING / "family-requests.json"
    if not sibling.is_file():
        pytest.skip("nim-deploy is not installed next to this skill")
    assert sibling.read_bytes() == (FIXTURES / "family-requests.json").read_bytes()
    assert json.loads(sibling.read_text(encoding="utf-8")) == GOLDEN


def test_family_detection_golden_equals_the_sibling_copies():
    seen = 0
    for name in ("nim-deploy", "nim-select", "nim-benchmark"):
        sibling = SIBLING.parents[2] / name / "tests" / "fixtures" / "family-detection.json"
        if sibling.is_file():
            assert sibling.read_bytes() == (FIXTURES / "family-detection.json").read_bytes()
            seen += 1
    if not seen:
        pytest.skip("no sibling skill is installed next to this skill")


def test_authored_texts_are_public_and_have_the_shapes_the_checks_need():
    assert len(nfam.EMBED_TRIPLES) == 3 and all(len(t) == 3 for t in nfam.EMBED_TRIPLES)
    assert len(nfam.EMBED_BATCH_TEXTS) == 3
    assert len(nfam.RANK_SETS) == 2 and len(nfam.RANK_BATCH_PASSAGES) == 8
    for _, passages, relevant in nfam.RANK_SETS:
        assert 0 <= relevant < len(passages) >= 4
    texts = [*(t for triple in nfam.EMBED_TRIPLES for t in triple), *nfam.EMBED_BATCH_TEXTS,
             nfam.RANK_BATCH_QUERY, *nfam.RANK_BATCH_PASSAGES,
             *(t for query, passages, _ in nfam.RANK_SETS for t in (query, *passages))]
    assert all(text.isascii() and 0 < len(text) < 100 and "@" not in text for text in texts)
    assert nfam.MIN_TRIPLES_WON == 2


def vectors(*rows):
    return {"object": "list", "data": [{"object": "embedding", "index": i, "embedding": row}
                                       for i, row in enumerate(rows)]}


@pytest.mark.parametrize(("payload", "count", "reason"), [
    (vectors([1, 2], [3, 4]), 2, None),
    (vectors([0.5, -1.5, 2.0]), 1, None),
    (None, 1, "bad_response_shape"),
    ([], 1, "bad_response_shape"),
    ({"data": "x"}, 1, "bad_response_shape"),
    ({"data": [3]}, 1, "bad_response_shape"),
    (vectors([1, 2]), 2, "batch_mismatch"),
    (vectors([1, 2], [1, 2], [1, 2]), 2, "batch_mismatch"),
    (vectors([1, 2], [1, 2, 3]), 2, "batch_mismatch"),
    (vectors([]), 1, "empty_embedding"),
    (vectors([1, None]), 1, "empty_embedding"),
    (vectors(["a", "b"]), 1, "empty_embedding"),
    (vectors([True, False]), 1, "empty_embedding"),
    (vectors("0.1,0.2"), 1, "empty_embedding"),
    ({"data": [{"index": 0}]}, 1, "empty_embedding"),
    ({"data": [{"index": 1, "embedding": [1.0]}]}, 1, "batch_mismatch"),
    (vectors([10 ** 400, 1, 2]), 1, "empty_embedding"),  # too large for a float: no crash
    (vectors([1e101, 1]), 1, "empty_embedding"),
])
def test_judge_embedding_cases(payload, count, reason):
    got, message, found = nfam.judge_embedding(payload, count)
    assert got == reason
    assert bool(message) == (reason is not None) and bool(found) == (reason is None)


def test_judge_embedding_accepts_a_missing_index_and_returns_the_vectors():
    payload = {"data": [{"embedding": [1, 0]}, {"embedding": [0, 1]}]}
    assert nfam.judge_embedding(payload, 2) == (None, "", [[1, 0], [0, 1]])


def rankings(*pairs):
    return {"rankings": [{"index": i, "logit": v} for i, v in pairs]}


@pytest.mark.parametrize(("payload", "count", "reason"), [
    (rankings((1, -3.4), (2, -3.7), (0, -3.8)), 3, None),
    (rankings((0, 1), (1, 0)), 2, None),
    (None, 2, "bad_response_shape"),
    ({"rankings": "x"}, 2, "bad_response_shape"),
    (rankings((0, 1)), 2, "ranking_invalid"),
    (rankings((0, 1), (0, 0)), 2, "ranking_invalid"),
    (rankings((0, 1), (2, 0)), 2, "ranking_invalid"),
    (rankings((0, 1), (-1, 0)), 2, "ranking_invalid"),
    (rankings((0, 1), (True, 0)), 2, "ranking_invalid"),
    (rankings((0, 1), (1, None)), 2, "ranking_invalid"),
    (rankings((0, 1), (1, "0.5")), 2, "ranking_invalid"),
    ({"rankings": [{"index": 0, "logit": 1}, 5]}, 2, "ranking_invalid"),
    (rankings((0, 1), (1, 10 ** 400)), 2, "ranking_invalid"),  # too large for a float: no crash
])
def test_judge_ranking_cases(payload, count, reason):
    got, message, ranking = nfam.judge_ranking(payload, count)
    assert got == reason and bool(message) == (reason is not None)
    assert bool(ranking) == (reason is None)


def test_judge_ranking_sorts_by_logit_and_names_the_count_reason():
    _, _, ranking = nfam.judge_ranking(rankings((0, -2.0), (1, 3.0), (2, 0.5)), 3)
    assert ranking == [(1, 3.0), (2, 0.5), (0, -2.0)]  # the client sorts: no order is assumed
    assert nfam.judge_ranking(rankings((0, 1)), 8, "batch_mismatch")[0] == "batch_mismatch"
    assert nfam.judge_ranking(rankings((0, 1), (1, 1)), 2)[2] == [(0, 1.0), (1, 1.0)]  # tie: index


BIO_OF2 = BY_ID["openfold2"]
BIO_BOLTZ = BY_ID["boltz2"]
BIO_GENMOL = BY_ID["genmol"]
OF2_OK = {"structures_in_ranked_order": [{"structure": "ATOM", "format": "pdb"}],
          "of2_nim_handled_error_message": "no-handled-error"}


@pytest.mark.parametrize(("record", "payload", "reason"), [
    (BIO_OF2, OF2_OK, None),
    (BIO_OF2, {**OF2_OK, "of2_nim_handled_error_message": "bad sequence"}, "prediction_failed"),
    (BIO_OF2, {k: v for k, v in OF2_OK.items() if k != "of2_nim_handled_error_message"},
     "prediction_empty"),
    (BIO_OF2, {**OF2_OK, "structures_in_ranked_order": []}, "prediction_empty"),
    (BIO_OF2, {**OF2_OK, "structures_in_ranked_order": [{"structure": ""}]}, "prediction_empty"),
    (BIO_OF2, {**OF2_OK, "status": "failed"}, "prediction_failed"),
    (BIO_OF2, {**OF2_OK, "error": "boom"}, "prediction_failed"),
    (BIO_OF2, {**OF2_OK, "error": ""}, None),
    (BIO_OF2, {**OF2_OK, "error": None}, None),
    (BIO_OF2, [1, 2], "bad_response_shape"),
    (BIO_OF2, None, "bad_response_shape"),
    (BIO_BOLTZ, {"structures": [{"structure": "data_x"}], "confidence_scores": [0.8]}, None),
    (BIO_BOLTZ, {"structures": [{"structure": "data_x"}], "confidence_scores": []},
     "prediction_empty"),
    (BIO_BOLTZ, {"structures": [{"structure": "data_x"}], "confidence_scores": ["high"]},
     "prediction_empty"),
    (BIO_BOLTZ, {"structures": [], "confidence_scores": [0.8]}, "prediction_empty"),
    (BIO_GENMOL, {"status": "success", "molecules": [{"smiles": "CCO", "score": 0.5}]}, None),
    (BIO_GENMOL, {"status": "failed", "error": "bad template"}, "prediction_failed"),
    (BIO_GENMOL, {"status": "success", "molecules": []}, "prediction_empty"),
    (BIO_GENMOL, {"molecules": [{"smiles": "CCO"}]}, "prediction_empty"),
    (BIO_GENMOL, {"status": "other", "molecules": [{"smiles": "CCO"}]}, "prediction_failed"),
])
def test_judge_bio_cases(record, payload, reason):
    got, message = nfam.judge_bio(record, 200, payload)
    assert got == reason and bool(message) == (reason is not None)


def test_judge_bio_reads_the_status_only_as_http_error():
    assert nfam.judge_bio(BIO_OF2, 500, OF2_OK)[0] == "http_error"


def test_at_path_walks_keys_and_list_positions():
    payload = {"a": [{"b": "x"}, {"b": ""}], "c": {"d": 1}}
    assert nfam.at_path(payload, "a.0.b") == "x" and nfam.at_path(payload, "c.d") == 1
    assert nfam.at_path(payload, "a.5.b") is None and nfam.at_path(payload, "a.x") is None
    assert nfam.at_path(payload, "z") is None and nfam.at_path(None, "a") is None


def test_cosine_and_finite_numbers():
    assert nfam.cosine([1, 0], [1, 0]) == pytest.approx(1.0)
    assert nfam.cosine([1, 0], [0, 1]) == pytest.approx(0.0)
    assert nfam.cosine([1, 1], [-1, -1]) == pytest.approx(-1.0)
    assert nfam.cosine([], []) == 0.0 and nfam.cosine([0, 0], [1, 1]) == 0.0
    assert nfam.finite_numbers([1, 2.5, -3]) and not nfam.finite_numbers([])
    assert not nfam.finite_numbers([1, math.nan]) and not nfam.finite_numbers([1, math.inf])
    assert not nfam.finite_numbers([True]) and not nfam.finite_numbers("12")
    assert not nfam.finite_numbers([[1]]) and not nfam.finite_numbers(None)


def test_route_field_allow_lists():
    nc.check_request_fields({"model": "m", "input": ["x"], "input_type": "query",
                             "truncate": "END", "dimensions": 128}, nfam.EMBED_PATH)
    nc.check_request_fields({"model": "m", "query": {"text": "q"}, "passages": [],
                             "truncate": "END"}, nfam.RANK_PATH)
    # chat fields are not embedding fields, and the other way round
    for body, route in (({"model": "m", "messages": []}, nfam.EMBED_PATH),
                        ({"model": "m", "input": ["x"]}, nfam.RANK_PATH),
                        ({"model": "m", "query": {}, "passages": []}, nfam.EMBED_PATH),
                        ({"model": "m", "input": ["x"]}, nc.CHAT_PATH)):
        with pytest.raises(ValueError, match="allow-list"):
            nc.check_request_fields(body, route)
    for field in sorted(nfam.NEVER_SEND):
        with pytest.raises(ValueError, match=field):
            nc.check_request_fields({"model": "m", "input": ["x"], field: 1}, nfam.EMBED_PATH)
        with pytest.raises(ValueError, match=field):
            nc.check_request_fields({"sequence": "M", field: 1}, "/x/y",
                                    allowed={"sequence", field})
    # a BioNeMo route has only the keys of its record's body, and no route without a list
    nc.check_request_fields({"sequence": "M"}, "/x/predict",
                            allowed={"sequence", "selected_models"})
    with pytest.raises(ValueError, match="sequence2"):
        nc.check_request_fields({"sequence2": "M"}, "/x/predict", allowed={"sequence"})
    with pytest.raises(ValueError, match="no request allow-list"):
        nc.check_request_fields({"sequence": "M"}, "/x/predict")
    with pytest.raises(ValueError, match="no request allow-list"):
        nc.check_request_fields({"sequence": "M"}, "/x/predict", allowed=set())
    # the chat rules are unchanged
    nc.check_request_fields({"model": "m", "messages": [], "max_tokens": 1})
    with pytest.raises(ValueError):
        nc.check_request_fields({"model": "m", "input": ["x"]})


def test_every_record_body_stays_inside_its_route_allow_list():
    for record in TABLE["records"]:
        route = record.get("path") or nfam.EMBED_PATH
        if record["kind"] == "reranking":
            route = nfam.RANK_PATH
        body = record.get("request") or (BY_ID["embedding-generic"]["request"]
                                         if record["kind"] == "embedding" else
                                         BY_ID["reranking-generic"]["request"])
        nc.check_request_fields(body, route, allowed=set(body))
