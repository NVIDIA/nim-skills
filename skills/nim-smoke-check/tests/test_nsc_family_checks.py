# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Tests for scripts/nsc_family_checks.py: every check of the kinds that serve no chat, against
the fake NIM, with its pass and each reason it fails for."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import nsc_checks as nc
import nsc_common as nsc
import nsc_families as nfam
import nsc_family_checks as fc
import nsc_features as nf
import nsc_testkit as kit
import pytest

EMBED = "nvidia/Nemotron-3.5-Embed-1B-BF16"
RERANK = "nvidia/Nemotron-3.5-Rerank-1B-BF16"
FTABLE = nf.load_family_table()
MODEL_TABLE = nf.default_table()


@pytest.fixture
def ev(tmp_path: Path) -> nc.Evidence:
    return nc.Evidence(tmp_path / "run")


def expect(result: nc.Result, status: str, reason: str) -> nc.Result:
    assert (result.status, result.reason) == (status, reason), result.as_dict()
    assert len(result.message) <= nc.MESSAGE_LIMIT
    json.dumps(result.as_dict())  # JSON-ready
    return result


def endpoint(nim: kit.FakeNim, **fields: Any) -> nc.Endpoint:
    return nc.Endpoint(base=nim.url, run_id="t", loopback=True, **fields)


def plan_entry(check: str, kind: str, *, image: str | None = None,
               served: str | None = None) -> dict[str, Any]:
    """The plan entry nsc_features.decide writes for `check` of a NIM of `kind`."""
    record, _ = nf.match_family(FTABLE, kind=kind, image=image, served_id=served)
    plan = nf.decide(None, checks=nf.plan_checks(kind), kind=kind, family_record=record,
                     table=MODEL_TABLE)
    found = nf.plan_entry(plan, check)
    assert found is not None
    return found


def run(check: str, nim: kit.FakeNim, ev: nc.Evidence, kind: str | None = None, *,
        image: str | None = None, served: str | None = None, **ep: Any) -> nc.Result:
    kind = kind or nim.kind
    entry = plan_entry(check, kind, image=image, served=served or nim.model)
    return nc.run_check(check, endpoint(nim, **ep), ev, nim.model, entry)


def posts(nim: kit.FakeNim) -> list[dict[str, Any]]:
    return [seen.body for seen in nim.posts()]


def evidence_json(ev: nc.Evidence, path: str) -> dict[str, Any]:
    return json.loads((ev.out_dir / path).read_text(encoding="utf-8"))


def embedding_fake(**knobs: Any) -> kit.FakeNim:
    return kit.FakeNim(EMBED, kind="embedding", embed_dim=2048, **knobs)


def rerank_fake(**knobs: Any) -> kit.FakeNim:
    return kit.FakeNim(RERANK, kind="reranking", **knobs)


def vectors(*rows: list) -> tuple[int, dict]:
    return 200, {"object": "list", "data": [{"object": "embedding", "index": i, "embedding": r}
                                            for i, r in enumerate(rows)]}


# --- dispatch ---------------------------------------------------------------------------------


def test_the_family_checks_are_found_lazily_and_the_chat_table_is_unchanged() -> None:
    functions = nc.family_check_functions()
    assert set(functions) == set(nf.FAMILY_CHECKS) | {"concurrency"}
    assert functions is nc.FAMILY_CHECK_FUNCTIONS
    assert set(nc.CHECK_FUNCTIONS) == set(nf.CHECKS) - {"health", "models"}
    assert nc.CHECK_FUNCTIONS["concurrency"] is nc.check_concurrency


def test_run_check_sends_a_family_concurrency_entry_to_the_family_check(ev) -> None:
    with embedding_fake() as nim:
        entry = plan_entry("concurrency", "embedding")
        assert entry["request"]["family"] is True
        expect(nc.run_check("concurrency", endpoint(nim), ev, EMBED, entry), "pass", "ok")
        assert {seen.path for seen in nim.posts()} == {"/v1/embeddings"}
    with pytest.raises(ValueError, match="no POST check"):
        nc.run_check("embed_nothing", endpoint(nim), ev, EMBED, {})


def test_a_not_applicable_entry_sends_nothing(ev) -> None:
    with embedding_fake() as nim:
        for check, kind, reason in (("chat", "embedding", "not_chat_nim"),
                                    ("tools", "reranking", "not_chat_nim"),
                                    ("bio_predict", "bionemo", "no_family_record"),
                                    ("concurrency", "bionemo", "bio_long_running"),
                                    ("chat", "other", "not_this_kind")):
            record, _ = nf.match_family(FTABLE, kind=kind)
            plan = nf.decide(None, checks=nf.plan_checks(kind) if kind != "other" else nf.CHECKS,
                             kind=kind, family_record=record, table=MODEL_TABLE)
            item = nf.plan_entry(plan, check)
            result = nc.result_from_entry(item)
            expect(result, "not_applicable", item["reason"])
            # a BioNeMo NIM with no image says to pass --image (it has no generic record)
            wanted = (nf.BIONEMO_NO_IMAGE_MESSAGE if (kind, reason) == ("bionemo", "no_family_record")
                      else nc.NA_MESSAGES[reason])
            assert result.message == wanted and result.attempts == 0
        assert nim.requests == []


def test_na_reasons_have_messages_and_the_run_check_reads_them() -> None:
    entry = {"check": "chat", "decision": "not_applicable", "reason": "not_chat_nim",
             "sources": [], "request": {}}
    expect(nc.result_from_entry(entry), "not_applicable", "not_chat_nim")
    entry["reason"] = "not_this_kind"
    expect(nc.result_from_entry(entry), "not_applicable", "not_this_kind")
    entry["reason"] = "no_family_record"
    expect(nc.result_from_entry(entry), "not_applicable", "no_family_record")
    entry["reason"] = "bio_long_running"
    expect(nc.result_from_entry(entry), "not_applicable", "bio_long_running")
    entry.update(reason="not_this_kind", message="kept as evidence")
    assert nc.result_from_entry(entry).message == "kept as evidence"


# --- embedding --------------------------------------------------------------------------------


def test_embed_query_passes_and_sends_the_documented_request(ev) -> None:
    with embedding_fake() as nim:
        result = expect(run("embed_query", nim, ev, served="acme/generic"), "pass", "ok")
        assert result.details["dimension"] == 2048 and result.details["inputs"] == 2
        assert posts(nim) == [{**FTABLE["records"][0]["request"], "model": EMBED}]
        assert result.sources and result.evidence == ["evidence/embed_query-1.json"]
        assert result.warnings and "public page" in result.warnings[0]  # generic record: docs


def test_embed_query_with_a_record_run_against_a_real_nim_has_no_docs_warning(ev) -> None:
    with embedding_fake() as nim:
        result = run("embed_query", nim, ev, image="nvcr.io/nim/nvidia/nemotron-embed:2.5")
    assert result.status == "pass" and result.warnings == []


@pytest.mark.parametrize(("flaw", "reason"), [
    ("empty", "empty_embedding"), ("nan", "empty_embedding"), ("batch_short", "batch_mismatch"),
])
def test_embed_query_fails_on_a_broken_answer(flaw, reason, ev) -> None:
    with embedding_fake(embed=flaw) as nim:
        result = expect(run("embed_query", nim, ev), "fail", reason)
        assert len(posts(nim)) == 1  # never retried
        assert result.evidence


@pytest.mark.parametrize(("answer", "reason"), [
    (vectors([1, 2], [1, 2, 3]), "batch_mismatch"),
    (vectors([1, 2], [3, 4], [5, 6]), "batch_mismatch"),
    ((200, {"data": "x"}), "bad_response_shape"),
    ((200, {"object": "list"}), "bad_response_shape"),
    ((200, ["a"]), "bad_response_shape"),
    ((200, {"data": [{"embedding": [1, 2], "index": 5}, {"embedding": [3, 4], "index": 1}]}),
     "batch_mismatch"),
])
def test_embed_query_judges_a_canned_answer(answer, reason, ev) -> None:
    with embedding_fake(routes={"/v1/embeddings": answer}) as nim:
        expect(run("embed_query", nim, ev), "fail", reason)


@pytest.mark.parametrize(("status", "reason"), [
    (404, "wrong_route"), (405, "wrong_route"), (401, "unauthorized"), (403, "unauthorized"),
    (429, "rate_limited"), (500, "http_error"), (422, "http_error"), (503, "http_error"),
])
def test_embed_query_status_reasons(status, reason, ev) -> None:
    with embedding_fake(routes={"/v1/embeddings": (status, {"detail": "no"})}) as nim:
        result = expect(run("embed_query", nim, ev), "fail", reason)
        assert len(nim.posts()) == 1


def test_a_404_that_names_the_model_is_model_not_served_not_wrong_route(ev) -> None:
    with embedding_fake() as nim:
        entry = plan_entry("embed_query", "embedding")
        result = nc.run_check("embed_query", endpoint(nim), ev, "nvidia/other", entry)
        expect(result, "fail", "model_not_served")


def test_wrong_route_on_a_nim_that_serves_chat_only(ev) -> None:
    with kit.FakeNim("meta/llama-3.1-8b-instruct") as nim:  # a chat NIM: /v1/embeddings is 404
        result = expect(run("embed_query", nim, ev, "embedding"), "fail", "wrong_route")
        assert "pass --kind" in result.message
        assert [s.path for s in nim.posts()] == ["/v1/embeddings"]


def test_embed_query_unreachable_and_timeout(ev) -> None:
    with embedding_fake(delay=0.5) as nim:
        short = 0.2
        result = run("embed_query", nim, ev, timeout=short)
        expect(result, "fail", "timeout")
    nim_url = nim.url  # the server is stopped: nothing listens
    entry = plan_entry("embed_query", "embedding")
    result = nc.run_check("embed_query", nc.Endpoint(base=nim_url, run_id="t", loopback=True),
                          ev, EMBED, entry)
    expect(result, "fail", "endpoint_unreachable")


def test_embed_passage_passes_with_three_triples_and_keeps_the_margins(ev) -> None:
    with embedding_fake() as nim:
        result = expect(run("embed_passage", nim, ev, served="acme/generic"), "pass", "ok")
        assert result.details["won"] == 3 and len(result.details["margins"]) == 3
        assert all(margin > 0 for margin in result.details["margins"])
        bodies = posts(nim)
        assert len(bodies) == 6 and result.attempts == 6
        assert [b["input_type"] for b in bodies] == ["query", "passage"] * 3
        assert bodies[0]["input"] == [nfam.EMBED_TRIPLES[0][0]]
        assert bodies[1]["input"] == [nfam.EMBED_TRIPLES[0][1], nfam.EMBED_TRIPLES[0][2],
                                      nfam.EMBED_TRIPLES[0][0]]
        assert "behavior sanity check" in result.message and result.warnings[0].startswith(
            "The request of this record")


def test_embed_passage_fails_when_the_unrelated_passage_is_closer(ev) -> None:
    with embedding_fake(embed="inverted") as nim:
        result = expect(run("embed_passage", nim, ev), "fail", "retrieval_sanity_failed")
        assert result.details["won"] == 0 and "margins" in result.message


def test_embed_passage_needs_two_of_three(ev) -> None:
    """One lost triple still passes; the rule is 2 of 3, so one coin toss decides nothing."""
    class OneLost(kit.FakeNim):
        def vector(self, text: str, input_type: str | None) -> list[float]:
            vec = super().vector(text, input_type)
            if input_type == "passage" and text == nfam.EMBED_TRIPLES[1][1]:
                return [-v for v in vec]
            return vec
    with OneLost(EMBED, kind="embedding", embed_dim=2048) as nim:
        result = expect(run("embed_passage", nim, ev), "pass", "ok")
        assert result.details["won"] == 2


def test_input_type_ignored_is_a_warning_and_not_a_failure(ev) -> None:
    with embedding_fake(embed="ignore_input_type") as nim:
        result = expect(run("embed_passage", nim, ev), "pass", "ok")
        assert any("input_type" in w for w in result.warnings)
    with embedding_fake() as nim:
        assert not any("input_type" in w for w in run("embed_passage", nim, ev).warnings)


def test_embed_passage_fails_on_a_length_that_changes_between_requests(ev) -> None:
    answers = [vectors([0.1, 0.2, 0.3]), vectors([0.1, 0.2], [0.1, 0.2], [0.1, 0.2])]
    with embedding_fake(routes={"/v1/embeddings": answers}) as nim:
        expect(run("embed_passage", nim, ev), "fail", "dimension_mismatch")


@pytest.mark.parametrize(("flaw", "reason"), [
    ("empty", "empty_embedding"), ("nan", "empty_embedding"), ("batch_short", "batch_mismatch"),
])
def test_embed_passage_stops_at_a_broken_answer(flaw, reason, ev) -> None:
    with embedding_fake(embed=flaw) as nim:
        expect(run("embed_passage", nim, ev), "fail", reason)
        assert len(posts(nim)) == 1


def test_embed_dimension_compares_with_the_documented_dimension(ev) -> None:
    with embedding_fake() as nim:
        result = expect(run("embed_dimension", nim, ev, image="nvcr.io/nim/nvidia/nemotron-embed:2.5"),
                        "pass", "ok")
        assert result.details == {"dimension": 2048, "documented": 2048}
        assert len(posts(nim)) == 1
    with embedding_fake(embed="wrong_dim") as nim:
        result = expect(run("embed_dimension", nim, ev, image="nvcr.io/nim/nvidia/nemotron-embed:2.5"),
                        "fail", "dimension_mismatch")
        assert result.details == {"dimension": 1024, "documented": 2048}
        assert "1024" in result.message and "2048" in result.message


def test_embed_dimension_without_a_documented_dimension_sends_nothing(ev) -> None:
    with kit.FakeNim("acme/other-embed", kind="embedding") as nim:
        record, _ = nf.match_family(FTABLE, image="nvcr.io/nim/nvidia/nemotron-embed:2.5")
        plan = nf.decide(None, checks=nf.plan_checks("embedding"), kind="embedding",
                         family_record=record, table=MODEL_TABLE)
        entry = nf.plan_entry(plan, "embed_dimension")
        assert entry["decision"] == "test"  # the record has a map, but not for this served id
        result = nc.run_check("embed_dimension", endpoint(nim), ev, "acme/other-embed", entry)
        expect(result, "not_applicable", "not_documented")
        assert nim.requests == []


def test_embed_batch_checks_three_items_in_order(ev) -> None:
    with embedding_fake() as nim:
        result = expect(run("embed_batch", nim, ev), "pass", "ok")
        assert posts(nim)[0]["input"] == list(nfam.EMBED_BATCH_TEXTS)
        assert result.details == {"inputs": 3, "dimension": 2048}
    with embedding_fake(embed="batch_short") as nim:
        expect(run("embed_batch", nim, ev), "fail", "batch_mismatch")
    ragged = (200, {"data": [{"index": 1, "embedding": [1.0]}, {"index": 0, "embedding": [1.0]},
                             {"index": 2, "embedding": [1.0]}]})
    with embedding_fake(routes={"/v1/embeddings": ragged}) as nim:
        expect(run("embed_batch", nim, ev), "fail", "batch_mismatch")


def test_the_evidence_of_an_embedding_keeps_eight_numbers_and_the_length(ev) -> None:
    with embedding_fake() as nim:
        result = run("embed_query", nim, ev)
    record = evidence_json(ev, result.evidence[0])
    shown = record["response"]["data"][0]["embedding"]
    assert len(shown) == nc.LIST_HEAD
    assert record["cut"]["$.response.data[0].embedding"] == {"length": 2048}
    assert record["request"]["body"]["model"] == EMBED  # the documented example is kept
    assert (ev.out_dir / result.evidence[0]).stat().st_size < 20_000


# --- reranking --------------------------------------------------------------------------------


def test_rank_order_passes_on_three_sets_and_sends_the_documented_request_first(ev) -> None:
    with rerank_fake() as nim:
        result = expect(run("rank_order", nim, ev), "pass", "ok")
        assert result.details["won"] == 3 and result.details["sets"] == 3
        bodies = posts(nim)
        assert bodies[0] == {**FTABLE["records"][3]["request"], "model": RERANK}
        assert [b["query"]["text"] for b in bodies[1:]] == [q for q, _, _ in nfam.RANK_SETS]
        assert result.attempts == 3


@pytest.mark.parametrize(("flaw", "status", "reason"), [
    ("reversed", "fail", "ranking_order_wrong"),
    ("duplicate_index", "fail", "ranking_invalid"),
    ("missing_index", "fail", "ranking_invalid"),
    ("nan_logit", "fail", "ranking_invalid"),
    ("unsorted", "pass", "ok"),
])
def test_rank_order_flaws(flaw, status, reason, ev) -> None:
    with rerank_fake(rank=flaw) as nim:
        result = expect(run("rank_order", nim, ev), status, reason)
        if flaw == "unsorted":
            assert result.details["won"] == 3  # the client sorts by logit
        if status == "fail" and flaw != "reversed":
            assert len(nim.posts()) == 1  # an invalid answer stops the check


def test_order_checks_pass_on_two_of_three_sets_and_record_margins(ev) -> None:
    """One set may lose (the only live sample had a margin of 0.27 logits): 2 of 3 passes."""
    class OneLost(kit.FakeNim):
        def rankings(self, body):
            status, answer = super().rankings(body)
            if body["query"]["text"] == nfam.RANK_SETS[0][0]:
                answer["rankings"].reverse()
                top = answer["rankings"][0]["index"]
                answer["rankings"][0]["logit"], answer["rankings"][-1]["logit"] = (
                    answer["rankings"][-1]["logit"], answer["rankings"][0]["logit"])
                assert top is not None
            return status, answer
    with OneLost(RERANK, kind="reranking") as nim:
        result = run("rank_order", nim, ev)
    assert result.status == "pass" and result.details["won"] == 2
    assert len(result.details["top_margins"]) == 3


def test_a_tie_at_the_top_is_not_a_win_in_rank_order(ev) -> None:
    """A NIM that gives every passage the same logit ranked nothing: the tie is sorted by index,
    and index 0 must not count as the relevant passage of the set whose answer is index 0."""
    class Ties(kit.FakeNim):
        def rankings(self, body):
            status, answer = super().rankings(body)
            if body["query"]["text"] != nfam.RANK_SETS[1][0]:  # the last set stays correct
                for item in answer["rankings"]:
                    item["logit"] = 0.5
                answer["rankings"].sort(key=lambda item: item["index"])
            return status, answer
    with Ties(RERANK, kind="reranking") as nim:
        result = expect(run("rank_order", nim, ev), "fail", "ranking_order_wrong")
    assert result.details["won"] == 1 and result.details["top_margins"][:2] == [0.0, 0.0]


def test_rank_order_fails_when_two_sets_lose(ev) -> None:
    with rerank_fake(rank="reversed") as nim:
        result = expect(run("rank_order", nim, ev), "fail", "ranking_order_wrong")
        assert result.details["won"] == 0 and len(posts(nim)) == 3


def test_rank_batch_sends_eight_passages(ev) -> None:
    with rerank_fake() as nim:
        result = expect(run("rank_batch", nim, ev), "pass", "ok")
        assert len(posts(nim)[0]["passages"]) == 8 and result.details == {"passages": 8}
    with rerank_fake(rank="missing_index") as nim:
        expect(run("rank_batch", nim, ev), "fail", "batch_mismatch")
    with rerank_fake(rank="duplicate_index") as nim:
        expect(run("rank_batch", nim, ev), "fail", "ranking_invalid")
    with rerank_fake(routes={"/v1/ranking": (200, {"results": []})}) as nim:
        expect(run("rank_batch", nim, ev), "fail", "bad_response_shape")


def test_rank_status_reasons(ev) -> None:
    with rerank_fake(routes={"/v1/ranking": (404, {"detail": "Not Found"})}) as nim:
        expect(run("rank_order", nim, ev), "fail", "wrong_route")
    with rerank_fake(routes={"/v1/ranking": (429, {"detail": "slow down"})}) as nim:
        expect(run("rank_batch", nim, ev), "fail", "rate_limited")


# --- BioNeMo ----------------------------------------------------------------------------------


@pytest.mark.parametrize("nim_name", ["openfold2", "boltz2", "genmol"])
def test_bio_predict_passes_for_each_record(nim_name, ev) -> None:
    record = next(r for r in FTABLE["records"] if r["id"] == nim_name)
    with kit.FakeNim("bio", kind="bionemo", bio_nim=nim_name) as nim:
        entry = plan_entry("bio_predict", "bionemo", served=nim_name)
        result = expect(nc.run_check("bio_predict", endpoint(nim), ev, "bio", entry), "pass", "ok")
        assert posts(nim) == [record["request"]]
        assert [s.path for s in nim.posts()] == [record["path"]]
        if record["verified"] == "docs":
            assert result.warnings and "public page" in result.warnings[0]
        else:  # a record that was sent to a real NIM carries no not-run warning
            assert result.warnings == []
        assert "model" not in nim.posts()[0].body


def test_bio_predict_keeps_only_a_hash_of_the_request(ev) -> None:
    with kit.FakeNim("bio", kind="bionemo") as nim:
        result = run("bio_predict", nim, ev, served="openfold2")
        sequence = nim.posts()[0].body["sequence"]
    text = (ev.out_dir / result.evidence[0]).read_text(encoding="utf-8")
    assert sequence not in text and "selected_models" in text
    body = json.loads(text)["request"]["body"]
    assert set(body) == {"omitted", "sha256", "bytes", "keys"} and body["keys"] == [
        "selected_models", "sequence"]
    assert len(body["sha256"]) == 64 and body["bytes"] > len(sequence)


@pytest.mark.parametrize(("flaw", "nim_name", "reason"), [
    ("failed", "openfold2", "prediction_failed"), ("failed", "boltz2", "prediction_failed"),
    ("failed", "genmol", "prediction_failed"), ("empty", "openfold2", "prediction_empty"),
    ("empty", "boltz2", "prediction_empty"), ("empty", "genmol", "prediction_empty"),
])
def test_bio_predict_fails_on_a_200_with_a_failure_or_nothing(flaw, nim_name, reason, ev) -> None:
    with kit.FakeNim("bio", kind="bionemo", bio_nim=nim_name, bio=flaw) as nim:
        result = expect(run("bio_predict", nim, ev, served=nim_name), "fail", reason)
        record = next(r for r in FTABLE["records"] if r["id"] == nim_name)
        # only a request taken from a public page may itself be wrong; a run record's is not doubted
        assert ("the request itself may be wrong" in result.message) == (record["verified"] == "docs")
        assert len(nim.posts()) == 1


def test_a_failed_prediction_of_a_record_run_by_the_authors_says_nothing_about_the_request(ev) -> None:
    record = dict(next(r for r in FTABLE["records"] if r["id"] == "genmol"), verified="run")
    plan = nf.decide(None, checks=["bio_predict"], kind="bionemo", family_record=record,
                     table=MODEL_TABLE)
    with kit.FakeNim("bio", kind="bionemo", bio_nim="genmol", bio="failed") as nim:
        result = nc.run_check("bio_predict", endpoint(nim), ev, "bio",
                              nf.plan_entry(plan, "bio_predict"))
    expect(result, "fail", "prediction_failed")
    assert "request itself" not in result.message and result.warnings == []


def test_bio_predict_times_out_without_a_retry(ev) -> None:
    with kit.FakeNim("bio", kind="bionemo", bio="slow", delay=1.0) as nim:
        short = 0.3
        result = expect(run("bio_predict", nim, ev, served="openfold2", timeout=short), "fail",
                        "prediction_timeout")
        assert "--timeout" in result.message and "never retried" in result.message
        assert len(nim.requests) == 1


def test_bio_predict_uses_the_timeout_of_the_record_capped_at_420(ev) -> None:
    assert nc.family_timeout(nc.Endpoint(base="http://x"), 300) == 300
    assert nc.family_timeout(nc.Endpoint(base="http://x"), 9000) == nc.FAMILY_TIMEOUT_CAP == 420
    assert nc.family_timeout(nc.Endpoint(base="http://x", timeout=5), 300) == 5  # --timeout wins
    assert nc.family_timeout(nc.Endpoint(base="http://x", timeout=900), 30) == 900
    assert nc.family_timeout(nc.Endpoint(base="http://x"), 0) > 0


def test_bio_predict_status_reasons(ev) -> None:
    with kit.FakeNim("bio", kind="bionemo", routes={
            kit.BIO_ROUTES["openfold2"]: (404, {"detail": "Not Found"})}) as nim:
        expect(run("bio_predict", nim, ev, served="openfold2"), "fail", "wrong_route")
    with kit.FakeNim("bio", kind="bionemo", bio_nim="genmol", infer_status=422) as nim:
        result = expect(run("bio_predict", nim, ev, served="genmol"), "fail", "http_error")
        assert "request itself may be wrong" in result.message  # a request from a public page
    with kit.FakeNim("bio", kind="bionemo", infer_status=422) as nim:
        result = expect(run("bio_predict", nim, ev, served="openfold2"), "fail", "http_error")
        assert "request itself" not in result.message  # a record that was run is not doubted
    with kit.FakeNim("bio", kind="bionemo", routes={
            kit.BIO_ROUTES["openfold2"]: (200, "not json", "text/plain")}) as nim:
        expect(run("bio_predict", nim, ev, served="openfold2"), "fail", "not_json")


def test_bio_predict_with_no_record_is_not_applicable_and_sends_nothing(ev) -> None:
    with kit.FakeNim("bio", kind="bionemo") as nim:
        plan = nf.decide(None, checks=["bio_predict"], kind="bionemo", family_record=None,
                         table=MODEL_TABLE)
        result = nc.run_check("bio_predict", endpoint(nim), ev, "bio",
                              nf.plan_entry(plan, "bio_predict"))
        expect(result, "not_applicable", "no_family_record")
        assert nim.requests == []


# --- concurrency, allow-lists -----------------------------------------------------------------


def test_family_concurrency_is_four_requests(ev) -> None:
    with embedding_fake(delay=0.3) as nim:
        result = expect(run("concurrency", nim, ev), "pass", "ok")
        assert len(nim.posts()) == 4 and nim.peak == 4
        assert result.details["n"] == 4 and result.details["statuses"] == [200] * 4
        assert result.evidence == [f"evidence/concurrency-{n}.json" for n in range(1, 5)]
    with rerank_fake(delay=0.3) as nim:
        expect(run("concurrency", nim, ev), "pass", "ok")
        assert len(nim.posts()) == 4 and {s.path for s in nim.posts()} == {"/v1/ranking"}


def test_family_concurrency_honors_the_option_and_refuses_more_than_eight(ev) -> None:
    with embedding_fake() as nim:
        entry = plan_entry("concurrency", "embedding")
        result = nc.run_check("concurrency", endpoint(nim), ev, EMBED, entry, n=2)
        assert result.details["n"] == 2 and len(nim.posts()) == 2
        with pytest.raises(nsc.ScriptError) as caught:
            nc.run_check("concurrency", endpoint(nim), ev, EMBED, entry, n=9)
        assert caught.value.code == "concurrency_too_high"
        with pytest.raises(nsc.ScriptError) as caught:
            nc.run_check("concurrency", endpoint(nim), ev, EMBED, entry, n=0)
        assert caught.value.code == "bad_input"
        with pytest.raises(nsc.ScriptError):
            nc.run_check("concurrency", endpoint(nim, hosted=True), ev, EMBED, entry, n=5)
        assert len(nim.posts()) == 2


@pytest.mark.parametrize(("status", "reason"), [
    (503, "rejected_503"), (502, "gateway_error"), (504, "gateway_error"),
    (404, "wrong_route"), (401, "unauthorized"), (500, "http_error"),
])
def test_family_concurrency_failure_reasons(status, reason, ev) -> None:
    with embedding_fake(infer_status=status) as nim:
        result = expect(run("concurrency", nim, ev), "fail", reason)
        assert "4 of 4 failed" in result.message


def test_family_concurrency_judges_each_answer(ev) -> None:
    with embedding_fake(embed="empty") as nim:
        expect(run("concurrency", nim, ev), "fail", "empty_embedding")
    with rerank_fake(rank="duplicate_index") as nim:
        expect(run("concurrency", nim, ev), "fail", "ranking_invalid")


def test_request_bodies_stay_inside_their_route_allow_list(ev) -> None:
    runs = (("embedding", EMBED, ("embed_query", "embed_passage", "embed_dimension", "embed_batch",
                                  "concurrency")),
            ("reranking", RERANK, ("rank_order", "rank_batch", "concurrency")))
    for kind, model, checks in runs:
        with kit.FakeNim(model, kind=kind, embed_dim=2048) as nim:
            for check in checks:
                run(check, nim, ev, image=f"nvcr.io/nim/nvidia/nemotron-{kind[:5]}:2.5"
                    if kind == "embedding" else None)
            route = nfam.EMBED_PATH if kind == "embedding" else nfam.RANK_PATH
            assert nim.posts() and {s.path for s in nim.posts()} == {route}
            for seen in nim.posts():
                assert set(seen.body) <= nfam.FAMILY_FIELDS[route]
                assert not set(seen.body) & nfam.NEVER_SEND
    for nim_name in ("openfold2", "boltz2", "genmol"):
        with kit.FakeNim("bio", kind="bionemo", bio_nim=nim_name) as nim:
            run("bio_predict", nim, ev, served=nim_name)
            record = next(r for r in FTABLE["records"] if r["id"] == nim_name)
            assert set(nim.posts()[0].body) == set(record["request"])


def test_no_key_leaves_the_host_and_the_key_is_not_in_the_evidence(ev) -> None:
    key = kit.fake_token()
    with embedding_fake(require_key=key) as nim:
        result = run("embed_query", nim, ev)
        expect(result, "fail", "unauthorized")
        result = run("embed_query", nim, ev, headers={"Authorization": f"Bearer {key}"})
        expect(result, "pass", "ok")
        seen = nim.posts()[-1]
    assert seen.headers["authorization"] == f"Bearer {key}"
    assert not kit.files_containing(ev.out_dir, key)


def test_family_checks_read_no_file_and_import_no_extra_module() -> None:
    source = Path(fc.__file__).read_text(encoding="utf-8")
    for word in ("open(", "urlopen", "subprocess", "socket", "eval(", "exec(", "os.environ"):
        assert word not in source, word
