# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Regression tests for two review findings of the kinds that serve no chat.

1. A generic word in a served id (generator, predict, image, ...) named the kind `other` (or
   `embedding` for bge) before any probe was read, so a real chat NIM got health and models
   only. A probe that lists a POST of /v1/chat/completions now overrules such a name of the
   served id; the name of the image's repository, --kind and a record stay final.
2. embed_batch said "in order" but only read the optional `index`, and judge_embedding accepted
   all-zero vectors. A zero vector is now empty_embedding, and the batch vectors are compared
   with the vector of each text sent alone.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import nimsmoke
import nsc_checks as nc
import nsc_common as nsc
import nsc_families as nfam
import nsc_family_checks as fc
import nsc_features as nf
import nsc_testkit as kit
import pytest

EMBED = "nvidia/Nemotron-3.5-Embed-1B-BF16"
EMBED_IMAGE = "nvcr.io/nim/nvidia/nemotron-embed:2.5"
FTABLE = nf.load_family_table()
MODEL_TABLE = nf.default_table()
CHAT = "/v1/chat/completions"
TEXTS = list(nfam.EMBED_BATCH_TEXTS)


@pytest.fixture
def ev(tmp_path: Path) -> nc.Evidence:
    return nc.Evidence(tmp_path / "run")


def expect(result: nc.Result, status: str, reason: str) -> nc.Result:
    assert (result.status, result.reason) == (status, reason), result.as_dict()
    assert len(result.message) <= nc.MESSAGE_LIMIT
    json.dumps(result.as_dict())  # JSON-ready
    return result


def run(check: str, nim: kit.FakeNim, ev: nc.Evidence, *, image: str | None = None) -> nc.Result:
    """One embedding check against the fake, with the plan entry nsc_features.decide writes."""
    record, _ = nf.match_family(FTABLE, kind="embedding", image=image, served_id=nim.model)
    plan = nf.decide(None, checks=nf.plan_checks("embedding"), kind="embedding",
                     family_record=record, table=MODEL_TABLE)
    entry = nf.plan_entry(plan, check)
    assert entry is not None
    endpoint = nc.Endpoint(base=nim.url, run_id="t", loopback=True)
    return nc.run_check(check, endpoint, ev, nim.model, entry)


def sent(nim: kit.FakeNim) -> list[list[str]]:
    """The `input` of every POST the fake received, in order."""
    return [seen.body["input"] for seen in nim.posts()]


def vectors(*rows: list) -> tuple[int, dict]:
    return 200, {"object": "list", "data": [{"object": "embedding", "index": i, "embedding": r}
                                            for i, r in enumerate(rows)]}


# --- fake NIMs that fail in one way ---------------------------------------------------------------


class ZeroNim(kit.FakeNim):
    """Answers 200 with the right count and length, and every number 0."""

    def vector(self, text: str, input_type: str | None) -> list[float]:
        return [0.0] * self.embed_dim


class ConstantNim(kit.FakeNim):
    """Gives every text, alone or in a batch, one and the same vector."""

    def vector(self, text: str, input_type: str | None) -> list[float]:
        return super().vector("the same text", "passage")


class ShuffledNim(kit.FakeNim):
    """Answers a batch of three in another order than it was sent: `order` says which sent item
    comes back at each position. With keep_index the items are numbered 0, 1, 2 as they come
    back (so `index` agrees with the position); without it they carry no `index`."""

    order: tuple[int, ...] = (2, 1, 0)
    keep_index = False

    def embeddings(self, body: dict[str, Any]) -> tuple[int, Any]:
        status, answer = super().embeddings(body)
        if status == 200 and len(answer["data"]) == len(self.order):
            items = [answer["data"][sent_at] for sent_at in self.order]
            for number, item in enumerate(items):
                if self.keep_index:
                    item["index"] = number
                else:
                    item.pop("index")
            answer["data"] = items
        return status, answer


class RepeatFirstNim(kit.FakeNim):
    """A batching bug: every item of a batch is the vector of the first text."""

    def embeddings(self, body: dict[str, Any]) -> tuple[int, Any]:
        status, answer = super().embeddings(body)
        if status == 200 and len(answer["data"]) > 1:
            first = list(answer["data"][0]["embedding"])
            for item in answer["data"]:
                item["embedding"] = list(first)
        return status, answer


class DriftNim(kit.FakeNim):
    """The vectors of a batch differ from those of the same texts sent alone: `drift` of the
    first axis is added and the vector is made unit length again. The cosine with the single
    vector is about 1 / sqrt(1 + drift ** 2), so 0.03 is 0.9996 and 0.5 is 0.89."""

    drift = 0.0

    def embeddings(self, body: dict[str, Any]) -> tuple[int, Any]:
        status, answer = super().embeddings(body)
        if status == 200 and len(answer["data"]) > 1 and self.drift:
            for item in answer["data"]:
                vector = list(item["embedding"])
                vector[0] += self.drift
                length = sum(number * number for number in vector) ** 0.5
                item["embedding"] = [number / length for number in vector]
        return status, answer


class ShortAloneNim(kit.FakeNim):
    """A text sent alone comes back with half the numbers of the same text in a batch."""

    def embeddings(self, body: dict[str, Any]) -> tuple[int, Any]:
        status, answer = super().embeddings(body)
        if status == 200 and len(answer["data"]) == 1:
            vector = answer["data"][0]["embedding"]
            answer["data"][0]["embedding"] = vector[: len(vector) // 2]
        return status, answer


# --- a zero vector is not an embedding ------------------------------------------------------------


@pytest.mark.parametrize(("rows", "bad"), [
    (([0, 0], [0, 0], [0, 0]), 0),                # the review's example
    (([1, 0], [0, 0], [0, 1]), 1),                # one of three
    (([0.0, -0.0], [1.0, 1.0]), 0),               # floats, negative zero
    (([1e-200, 1e-200], [1, 1]), 0),              # not 0, but its square is 0.0: no length
])
def test_judge_embedding_rejects_a_vector_with_no_length(rows, bad) -> None:
    reason, message, found = nfam.judge_embedding(vectors(*rows)[1], len(rows))
    assert reason == "empty_embedding" and found == []
    assert f"data[{bad}]" in message and "all zeros" in message


def test_judge_embedding_still_accepts_a_small_or_one_hot_vector() -> None:
    for rows in (([1e-8, 0],), ([0, 1], [1, 0]), ([-0.5, 0.0, 0.25],), ([3, 4],)):
        reason, message, found = nfam.judge_embedding(vectors(*rows)[1], len(rows))
        assert (reason, message) == (None, "") and found == [list(row) for row in rows]


def test_is_zero_vector() -> None:
    assert nfam.is_zero_vector([0]) and nfam.is_zero_vector([0, 0.0, -0.0])
    assert nfam.is_zero_vector([1e-200, -1e-200])
    assert not nfam.is_zero_vector([1e-8]) and not nfam.is_zero_vector([0, 1])
    assert not nfam.is_zero_vector([-3.5, 0, 0])


def test_zero_vectors_fail_every_embedding_check_not_only_embed_passage(ev) -> None:
    with ZeroNim(EMBED, kind="embedding", embed_dim=2048) as nim:
        for check in ("embed_query", "embed_dimension", "embed_batch", "embed_passage",
                      "concurrency"):
            result = expect(run(check, nim, ev, image=EMBED_IMAGE), "fail", "empty_embedding")
            assert "all zeros" in result.message, check


def test_a_zero_vector_in_the_batch_fails_before_any_text_is_sent_alone(ev) -> None:
    answer = vectors([1.0, 0.0], [0.0, 0.0], [0.0, 1.0])
    with kit.FakeNim(EMBED, kind="embedding", routes={"/v1/embeddings": answer}) as nim:
        result = expect(run("embed_batch", nim, ev), "fail", "empty_embedding")
        assert "data[1]" in result.message and len(nim.posts()) == 1


# --- embed_batch proves the order -----------------------------------------------------------------


def test_embed_batch_sends_the_batch_then_each_text_alone(ev) -> None:
    with kit.FakeNim(EMBED, kind="embedding", embed_dim=2048) as nim:
        result = expect(run("embed_batch", nim, ev), "pass", "ok")
        assert sent(nim) == [TEXTS, [TEXTS[0]], [TEXTS[1]], [TEXTS[2]]]
        assert {seen.body["input_type"] for seen in nim.posts()} == {"passage"}
    assert result.attempts == 4 and len(result.evidence) == 4
    assert result.details == {"inputs": 3, "dimension": 2048}
    assert "in order" in result.message and "lowest cosine 1.0000" in result.message


@pytest.mark.parametrize(("order", "keep_index", "position", "nearest"), [
    ((2, 1, 0), False, 1, 3),     # reversed, no index: the review's case
    ((1, 2, 0), False, 1, 2),     # rotated, no index
    ((1, 0, 2), True, 1, 2),      # two swapped, and `index` numbers the items as they come back
])
def test_embed_batch_fails_on_a_batch_that_comes_back_in_another_order(
    order, keep_index, position, nearest, ev
) -> None:
    nim = ShuffledNim(EMBED, kind="embedding", embed_dim=2048)
    nim.order, nim.keep_index = order, keep_index
    with nim:
        result = expect(run("embed_batch", nim, ev), "fail", "batch_mismatch")
        assert len(nim.posts()) == 4, "the batch, then each text alone"
    assert f"item {position} of the batch is not the vector of text {position}" in result.message
    assert "out of order" in result.message and "in order:" not in result.message
    assert result.details["position"] == position and result.details["nearest"] == nearest
    assert result.details["cosine"] < fc.BATCH_SAME_TEXT <= result.details["nearest_cosine"]


def test_embed_batch_fails_when_a_batch_repeats_one_vector(ev) -> None:
    with RepeatFirstNim(EMBED, kind="embedding", embed_dim=2048) as nim:
        result = expect(run("embed_batch", nim, ev), "fail", "batch_mismatch")
    assert result.details["position"] == 2 and result.details["nearest"] == 1


def test_embed_batch_fails_when_every_text_gets_one_vector(ev) -> None:
    """The vectors of the batch equal those of the texts alone, but no order can be seen."""
    with ConstantNim(EMBED, kind="embedding", embed_dim=2048) as nim:
        result = expect(run("embed_batch", nim, ev), "fail", "batch_mismatch")
    assert result.details["cosine"] == result.details["nearest_cosine"] == 1.0
    assert "one vector" in result.message


def test_embed_batch_accepts_a_small_difference_and_refuses_a_large_one(ev) -> None:
    nim = DriftNim(EMBED, kind="embedding", embed_dim=2048)
    nim.drift = 0.03  # a cosine of about 0.9996, as a batch of padded inputs can give
    with nim:
        result = expect(run("embed_batch", nim, ev), "pass", "ok")
    assert "lowest cosine 0.99" in result.message
    nim.drift = 0.5  # about 0.89: the batch does not give the vectors of the single texts
    with nim:
        result = expect(run("embed_batch", nim, ev), "fail", "batch_mismatch")
    assert result.details["position"] == 1 and result.details["cosine"] < fc.BATCH_SAME_TEXT
    # still nearest to its own text: the message names the drift, not a wrong order
    assert "in order but changes the vector" in result.message and "out of order" not in result.message


def test_embed_batch_fails_when_a_text_alone_has_another_length(ev) -> None:
    with ShortAloneNim(EMBED, kind="embedding", embed_dim=64) as nim:
        result = expect(run("embed_batch", nim, ev), "fail", "batch_mismatch")
        assert len(nim.posts()) == 2, "stopped at the first text sent alone"
    assert "text 1 has 32 numbers sent alone and 64 in the batch" in result.message


def test_embed_batch_stops_at_a_failed_request_and_never_retries(ev) -> None:
    answers = [vectors([1.0, 0.0], [0.0, 1.0], [1.0, 1.0]), (503, {"detail": "busy"})]
    with kit.FakeNim(EMBED, kind="embedding", routes={"/v1/embeddings": answers}) as nim:
        expect(run("embed_batch", nim, ev), "fail", "http_error")
        assert len(nim.posts()) == 2


@pytest.mark.parametrize("flaw", ["empty", "nan", "batch_short"])
def test_embed_batch_stops_at_a_broken_batch_answer_as_before(flaw, ev) -> None:
    reasons = {"empty": "empty_embedding", "nan": "empty_embedding",
               "batch_short": "batch_mismatch"}
    with kit.FakeNim(EMBED, kind="embedding", embed_dim=64, embed=flaw) as nim:
        expect(run("embed_batch", nim, ev), "fail", reasons[flaw])
        assert len(nim.posts()) == 1, "no text is sent alone after a broken batch"


def test_a_stale_index_still_fails_as_before(ev) -> None:
    """The index guard stays: an item numbered out of place is batch_mismatch at once."""
    answer = (200, {"data": [{"index": 1, "embedding": [1.0]}, {"index": 0, "embedding": [1.0]},
                             {"index": 2, "embedding": [1.0]}]})
    with kit.FakeNim(EMBED, kind="embedding", routes={"/v1/embeddings": answer}) as nim:
        expect(run("embed_batch", nim, ev), "fail", "batch_mismatch")
        assert len(nim.posts()) == 1


# --- the same two findings, through nimsmoke.py run -----------------------------------------------


def smoke(nim: kit.FakeNim, out: Path, *extra: str) -> tuple[int, dict[str, Any]]:
    code, payload, _ = kit.run_cli("nimsmoke.py", "run", "--url", nim.url, "--out", str(out),
                                   *extra)
    return code, payload


def statuses(payload: dict[str, Any]) -> dict[str, tuple[str, str]]:
    return {r["id"]: (r["status"], r["reason"]) for r in payload["facts"]["results"]}


def test_a_run_fails_a_shuffled_batch_and_zero_vectors(tmp_path: Path) -> None:
    with ShuffledNim(EMBED, kind="embedding", embed_dim=2048) as nim:
        code, payload = smoke(nim, tmp_path / "shuffled", "--image", EMBED_IMAGE,
                              "--checks", "embed_batch")
    assert code == 4 and statuses(payload)["embed_batch"] == ("fail", "batch_mismatch")
    with ZeroNim(EMBED, kind="embedding", embed_dim=2048) as nim:
        code, payload = smoke(nim, tmp_path / "zero", "--image", EMBED_IMAGE,
                              "--checks", "embed_query,embed_dimension,embed_batch")
    assert code == 4
    found = statuses(payload)
    assert [found[c] for c in ("embed_query", "embed_dimension", "embed_batch")] == [
        ("fail", "empty_embedding")] * 3


def test_the_hosted_refusal_of_a_kind_that_serves_no_chat_says_to_pass_kind_llm() -> None:
    """A hosted chat model whose id holds a generic word gets its kind from that name and is
    refused; `leave --kind out` would not help it, so the fix names `--kind llm`."""
    with pytest.raises(nsc.ScriptError) as raised:
        nimsmoke.hosted_kind_refused("other")
    assert raised.value.code == "bad_input" and "--kind llm" in raised.value.fix
    nimsmoke.hosted_kind_refused("llm")  # a chat kind, and no kind, are not refused
    nimsmoke.hosted_kind_refused(None)


# --- a served id that names a kind by chance ------------------------------------------------------

# the generic words the review lists (generator, predict, detect, image, transfer, wan, mace, rdt,
# domino), and bge, which names an embedding model
SERVED_IDS = ("acme/code-generator-7b", "acme/llama-predict-8b", "acme/detect-assistant",
              "acme/image-caption-llm", "acme/llama-transfer-8b", "acme/wan-chat-7b",
              "acme/mace-chat-7b", "acme/rdt-chat-7b", "acme/domino-chat-7b", "acme/bge-llm-chat")
CHAT_POST = {"openapi_paths": [CHAT, "/v1/models"], "openapi_ops": {CHAT: ["post"]}}


@pytest.mark.parametrize("served", SERVED_IDS)
def test_a_chat_post_in_the_probes_overrules_a_generic_word_in_the_served_id(served) -> None:
    named = nf.name_kind(served)
    assert named in ("other", "embedding")  # the name alone says a kind with no chat
    assert nf.kind_of(None, served, None, None, CHAT_POST) == ("llm", "default")
    # no probe (the offline `features` command): the name stays what it was
    assert nf.kind_of(None, served) == (named, "name")
    assert nf.kind_of(None, served, probes={"openapi_paths": None}) == (named, "name")


def test_a_served_id_name_stands_when_the_probes_show_no_chat_post() -> None:
    served = "acme/code-generator-7b"
    embeddings = {"openapi_paths": ["/v1/embeddings"], "openapi_ops": {"/v1/embeddings": ["post"]}}
    for probes in (None, {}, {"openapi_paths": []}, {"models_shape": "data"}, embeddings,
                   {"openapi_paths": [CHAT], "openapi_ops": {CHAT: ["get"]}},
                   {"openapi_paths": [CHAT], "openapi_ops": {CHAT: []}},
                   {"openapi_paths": ["/v1/models"], "openapi_ops": {CHAT: ["post"]}}):
        assert nf.kind_of(None, served, None, None, probes) == ("other", "name"), probes
    # a document that lists the chat route and gives no operations at all: the route name shows
    # chat, as it does for kind_from_probes
    assert nf.kind_of(None, served, None, None, {"openapi_paths": [CHAT]}) == ("llm", "default")


def test_chat_route_shown() -> None:
    assert nf.chat_route_shown(CHAT_POST)
    assert nf.chat_route_shown({"openapi_paths": [CHAT, "/v1/embeddings"],
                                "openapi_ops": {CHAT: ["get", "post"]}})
    assert nf.chat_route_shown({"openapi_paths": [CHAT]})
    assert nf.chat_route_shown({"openapi_paths": [CHAT], "openapi_ops": None})
    for probes in (None, "x", {}, {"openapi_paths": None}, {"openapi_paths": ["/v1/models"]},
                   {"openapi_paths": [CHAT], "openapi_ops": {CHAT: []}},
                   {"openapi_paths": [CHAT], "openapi_ops": {CHAT: ["get"]}},
                   {"openapi_paths": [7, None], "openapi_ops": {CHAT: ["post"]}},
                   {"openapi_paths": ["/v1/embeddings"],
                    "openapi_ops": {"/v1/embeddings": ["post"]}}):
        assert not nf.chat_route_shown(probes), probes


def test_only_a_name_of_the_served_id_can_be_overruled() -> None:
    named = "nvcr.io/nim/nvidia/nemotron-embed:2.5"
    assert nf.kind_of(named, "acme/chat-7b", None, None, CHAT_POST) == ("embedding", "name")
    mirror = "registry.example.com/acme/text-generator:1"  # the leaf of the image names `other`
    assert nf.kind_of(mirror, "acme/chat-7b", None, None, CHAT_POST) == ("other", "name")
    assert nf.kind_of(None, "acme/code-generator-7b", None, "other", CHAT_POST) == (
        "other", "user")
    assert nf.kind_of(None, "acme/code-generator-7b", "embedding", None, CHAT_POST) == (
        "embedding", "record")
    # a name that says a kind which chats is not in question
    assert nf.kind_of(None, "acme/llama-vl-chat", None, None, CHAT_POST) == ("vlm", "name")


def test_probe_can_overrule_says_when_the_openapi_routes_are_worth_reading() -> None:
    mirror = "registry.example.com/acme/text-generator:1"
    assert nf.probe_can_overrule("llm", "default")
    assert nf.probe_can_overrule("other", "name") and nf.probe_can_overrule("embedding", "name",
                                                                           None)
    assert nf.probe_can_overrule("bionemo", "name", "registry.example.com/acme/unnamed:1")
    assert not nf.probe_can_overrule("other", "name", mirror)        # the image names it
    assert not nf.probe_can_overrule("embedding", "name", "nvcr.io/nim/nvidia/nemotron-embed:2")
    assert not nf.probe_can_overrule("vlm", "name") and not nf.probe_can_overrule("llm", "name")
    for how in ("user", "record", "probe"):
        assert not nf.probe_can_overrule("other", how) and not nf.probe_can_overrule("llm", how)


def chat_document(*, post: bool = True) -> dict[str, Any]:
    """GET /openapi.json of a NIM that lists the chat route (with a POST, or a GET only)."""
    item = {"post": {}} if post else {"get": {}}
    return {"/openapi.json": (200, {"openapi": "3.1.0", "paths": {
        CHAT: item, "/v1/models": {"get": {}}}})}


@pytest.mark.parametrize("served", ["acme/code-generator-7b", "acme/image-caption-llm",
                                    "acme/bge-llm-chat"])
def test_a_run_of_a_chat_nim_with_a_generic_word_in_its_served_id_runs_the_chat_checks(
    served, tmp_path: Path
) -> None:
    with kit.FakeNim(served, routes=chat_document()) as nim:
        code, payload = smoke(nim, tmp_path / "out", "--checks", "health,models,chat,stream")
        assert nim.gets("/openapi.json"), "a name of the served id alone: the routes were read"
        assert len(nim.posts(CHAT)) == 2
    assert code == 0, payload
    target = payload["facts"]["target"]
    assert (target["kind"], target["kind_how"]) == ("llm", "default")
    found = statuses(payload)
    assert found["chat"] == ("pass", "ok") and found["stream"] == ("pass", "ok")
    assert not any("kind other" in w or "no chat request is sent" in w
                   for w in payload["facts"]["warnings"])


def test_a_run_keeps_the_name_of_the_served_id_when_the_routes_show_no_chat(
    tmp_path: Path,
) -> None:
    served = "acme/code-generator-7b"
    with kit.FakeNim(served) as nim:  # no /openapi.json at all
        code, payload = smoke(nim, tmp_path / "none", "--checks", "health,models,chat")
        assert nim.gets("/openapi.json") and nim.posts() == []
    assert code == 0, payload
    assert (payload["facts"]["target"]["kind"], payload["facts"]["target"]["kind_how"]) == (
        "other", "name")
    assert statuses(payload)["chat"] == ("not_applicable", "not_this_kind")
    with kit.FakeNim(served, routes=chat_document(post=False)) as nim:  # a chat path, no POST
        code, payload = smoke(nim, tmp_path / "get", "--checks", "health,models,chat")
        assert nim.posts() == []
    assert payload["facts"]["target"]["kind"] == "other"
    # an embedding NIM: its document lists /v1/embeddings only
    with kit.FakeNim("acme/my-embed-model", kind="embedding", openapi="kind",
                     embed_dim=64) as nim:
        code, payload = smoke(nim, tmp_path / "embed", "--checks", "health,models")
        assert nim.gets("/openapi.json") and nim.posts() == []
    target = payload["facts"]["target"]
    assert code == 0 and (target["kind"], target["kind_how"]) == ("embedding", "name")


def test_features_has_no_probe_so_the_name_of_the_served_id_decides_as_before() -> None:
    code, payload, _ = kit.run_cli("nimsmoke.py", "features", "--model", "acme/code-generator-7b")
    facts = payload["facts"]
    assert code == 0 and (facts["kind"], facts["kind_how"]) == ("other", "name")
    code, payload, _ = kit.run_cli("nimsmoke.py", "features", "--model", "acme/bge-llm-chat")
    assert (payload["facts"]["kind"], payload["facts"]["kind_how"]) == ("embedding", "name")


def test_a_run_never_reads_the_routes_to_overrule_a_name_of_the_image(tmp_path: Path) -> None:
    with kit.FakeNim("acme/chat-7b", routes=chat_document()) as nim:
        code, payload = smoke(nim, tmp_path / "out", "--image",
                              "registry.example.com/acme/textvec-embed:1",
                              "--checks", "health,models")
        assert nim.gets("/openapi.json") == []
    target = payload["facts"]["target"]
    assert code == 0 and (target["kind"], target["kind_how"]) == ("embedding", "name")
