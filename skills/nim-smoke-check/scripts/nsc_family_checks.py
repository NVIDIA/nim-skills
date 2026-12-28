#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The checks of the NIMs that do not serve chat: embedding, reranking and BioNeMo.

  check_embed_query, check_embed_passage, check_embed_dimension, check_embed_batch
                      POST /v1/embeddings with the record's documented request
  check_rank_order, check_rank_batch
                      POST /v1/ranking with the record's documented request
  check_bio_predict   POST to the one route of a BioNeMo record, with its documented request
  check_family_concurrency
                      four of the golden request at once (embedding and reranking)

Every check takes (ep, ev, model, plan_entry) like the chat checks and returns the same Result.
The request comes from the plan entry (nsc_features.decide, from family_features.json); the
authored texts and the judges are in nsc_families. Every request goes through
nsc_checks._Session.post, the one sender of a POST: no check sends anything by itself, never
retries, and a 404 or 405 on the route is wrong_route. The checks are found by
nsc_checks.run_check (family_check_functions); nothing registers itself on import.

Stdlib only. Run directly, it prints a notice: it has no command of its own.
Exit codes: 0 ok, 2 bad input.
"""

from __future__ import annotations

import contextlib
import re
import sys
import threading
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nsc_checks as nc
import nsc_common as nsc
import nsc_families as nfam
import nsc_features as nf

NOT_RUN_DOCS = (" The request is taken from the NIM's public page and was not run by the "
                "skill's authors, so the request itself may be wrong.")
INPUT_TYPE_IGNORED = ("The vector of a text sent with input_type query equals the vector of the "
                      "same text sent as passage: this NIM may ignore input_type (not documented "
                      "as a failure for models that embed both alike).")
SAME_VECTOR = 0.9999999  # a cosine at or above this: the same vector
# The cosine of a vector of a batch and the vector of the same text sent alone: at or above this
# it is the same text (a batch may differ a little in the last digits, not in direction).
BATCH_SAME_TEXT = 0.99


def _session(ep: nc.Endpoint, ev: nc.Evidence | None, check: str,
             entry: Mapping[str, Any] | None) -> nc._Session:
    return nc._Session(ep, ev, check, entry)


def _record(s: nc._Session) -> dict[str, Any]:
    """The documented request of the plan entry, as a record for nsc_families."""
    return {"id": s.request.get("record"), "request": s.request.get("body")}


def _timeout(s: nc._Session, default: float) -> float:
    value = s.request.get("timeout_s")
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) \
        else default


def _failure(s: nc._Session, ex: nc._Exchange) -> nc.Result | None:
    """The failed Result of a request that got no usable HTTP 200 JSON answer, or None. A 404 or
    405 without a model-not-found text is wrong_route; nothing is retried."""
    found = nc._answer_failure(ex, s.ep)
    if found is None:
        return None
    if ex.res.status in (404, 405) and found[0] == "http_error":
        found = ("wrong_route", f"HTTP {ex.res.status}: the NIM does not serve this route; the "
                 "kind may be wrong (pass --kind, or the right image)")
    return s.result(nc.FAIL, *found, ex=ex)


def _send(s: nc._Session, body: dict[str, Any], path: str, *, role: str,
          number: int | None = None, timeout: float = 30.0, allowed: Any = None,
          keep_body: bool = True) -> nc._Exchange:
    return s.post(body, role=role, number=number, path=path, allowed=allowed, timeout=timeout,
                  keep_body=keep_body)


def _fail(s: nc._Session, reason: str, message: str, ex: nc._Exchange | None = None,
          **details: Any) -> nc.Result:
    return s.result(nc.FAIL, reason, message, ex=ex, details=details)


# --- embedding -------------------------------------------------------------------------------


def _embed(s: nc._Session, model: str, texts: list[str], input_type: str, role: str,
           number: int | None = None) -> tuple[nc._Exchange, nc.Result | None, list]:
    """One embedding request for `texts` and its judgement: (exchange, failed Result or None,
    vectors)."""
    body = nfam.embed_body(_record(s), model, texts, input_type)
    ex = _send(s, body, nfam.EMBED_PATH, role=role, number=number, timeout=_timeout(s, 30.0))
    failed = _failure(s, ex)
    if failed is not None:
        return ex, failed, []
    reason, message, vectors = nfam.judge_embedding(ex.data, len(texts))
    if reason:
        return ex, _fail(s, reason, message, ex), []
    return ex, None, vectors


def check_embed_query(ep: nc.Endpoint, ev: nc.Evidence | None, model: str,
                      plan_entry: Mapping[str, Any] | None = None) -> nc.Result:
    """The record's documented embedding request, as it is (two short texts, input_type query).
    Pass: HTTP 200, one item per input, each a non-empty list of finite numbers, one length
    (empty_embedding, batch_mismatch, bad_response_shape otherwise)."""
    s = _session(ep, ev, "embed_query", plan_entry)
    if s.not_applicable:
        return s.not_applicable_result()
    body = nfam.golden_embed_body(_record(s), model)
    ex = _send(s, body, nfam.EMBED_PATH, role="documented request", timeout=_timeout(s, 30.0))
    failed = _failure(s, ex)
    if failed is not None:
        return failed
    reason, message, vectors = nfam.judge_embedding(ex.data, len(body["input"]))
    if reason:
        return _fail(s, reason, message, ex)
    details = {"inputs": len(vectors), "dimension": len(vectors[0]),
               "input_type": body.get("input_type")}
    return s.result(nc.PASS, nc.OK, f"{len(vectors)} embeddings of {len(vectors[0])} numbers",
                    ex=ex, details=details)


def check_embed_passage(ep: nc.Endpoint, ev: nc.Evidence | None, model: str,
                        plan_entry: Mapping[str, Any] | None = None) -> nc.Result:
    """For each of three authored (query, passage that answers it, unrelated passage) triples:
    the query with input_type query, then the two passages with input_type passage. Pass: every
    vector has one length, and the query is closer to the passage that answers it in at least 2
    of the 3 triples (retrieval_sanity_failed otherwise; the margins are kept in the details).
    A behavior sanity check with large contrast, never a quality score. The first triple's query
    is also sent as a passage: the same vector for both input types is a warning only
    (input_type_ignored)."""
    s = _session(ep, ev, "embed_passage", plan_entry)
    if s.not_applicable:
        return s.not_applicable_result()
    margins: list[float] = []
    won = 0
    lengths: set[int] = set()
    warnings: list[str] = []
    for number, (query, relevant, other) in enumerate(nfam.EMBED_TRIPLES):
        _, failed, asked = _embed(s, model, [query], "query", f"query {number + 1}")
        if failed is not None:
            return failed
        texts = [relevant, other] + ([query] if number == 0 else [])
        ex, failed, passages = _embed(s, model, texts, "passage", f"passages {number + 1}")
        if failed is not None:
            return failed
        lengths |= {len(asked[0]), *(len(vector) for vector in passages)}
        if len(lengths) > 1:
            return _fail(s, "dimension_mismatch", "the query and passage vectors have different "
                         f"lengths ({', '.join(str(n) for n in sorted(lengths))})", ex)
        near = nfam.cosine(asked[0], passages[0])
        far = nfam.cosine(asked[0], passages[1])
        margins.append(round(near - far, 4))
        won += near > far
        if number == 0 and nfam.cosine(asked[0], passages[2]) >= SAME_VECTOR:
            warnings.append(INPUT_TYPE_IGNORED)
    details = {"triples": len(margins), "won": won, "margins": margins,
               "dimension": next(iter(lengths))}
    if won < nfam.MIN_TRIPLES_WON:
        shown = ", ".join(f"{m:+.3f}" for m in margins)
        return s.result(nc.FAIL, "retrieval_sanity_failed",
                        f"the query was closer to the passage that answers it in {won} of "
                        f"{len(margins)} examples (needs {nfam.MIN_TRIPLES_WON}); margins {shown}",
                        details=details, warnings=warnings)
    return s.result(nc.PASS, nc.OK, f"the query was closer to the passage that answers it in "
                    f"{won} of {len(margins)} examples (a behavior sanity check, not a quality "
                    "score)", details=details, warnings=warnings)


def check_embed_dimension(ep: nc.Endpoint, ev: nc.Evidence | None, model: str,
                          plan_entry: Mapping[str, Any] | None = None) -> nc.Result:
    """One short query. Pass: the vector has the dimension the record documents for the served
    id (dimension_mismatch otherwise). A served id the record documents no dimension for is
    not_applicable (not_documented): nothing is sent."""
    s = _session(ep, ev, "embed_dimension", plan_entry)
    if s.not_applicable:
        return s.not_applicable_result()
    wanted = nf.documented_dimension({"dimensions": s.request.get("dimensions")}, model)
    if wanted is None:
        return s.result(nc.NOT_APPLICABLE, "not_documented",
                        "The record documents no embedding dimension for this served id, so "
                        "none is compared.")
    ex, failed, vectors = _embed(s, model, ["What is the capital of France?"], "query",
                                 "one query")
    if failed is not None:
        return failed
    got = len(vectors[0])
    if got != wanted:
        return _fail(s, "dimension_mismatch", f"the vector has {got} numbers; the docs give "
                     f"{wanted} for this model", ex, dimension=got, documented=wanted)
    return s.result(nc.PASS, nc.OK, f"the vector has the documented {wanted} numbers", ex=ex,
                    details={"dimension": got, "documented": wanted})


def _batch_order(batch: list[list[float]], alone: list[list[float]]
                 ) -> tuple[int, float, int, float] | None:
    """None when every vector of the batch is the vector of its own text sent alone: its cosine
    with it is at or above BATCH_SAME_TEXT, and higher than with the vector of any other text.
    Else (position, its cosine with its own text, the nearest other text, that cosine) for the
    first vector that is not; positions count from 0."""
    for number, vector in enumerate(batch):
        own = nfam.cosine(vector, alone[number])
        rival, near = max(((index, nfam.cosine(vector, other))
                           for index, other in enumerate(alone) if index != number),
                          key=lambda pair: pair[1])
        if own < BATCH_SAME_TEXT or own <= near:
            return number, own, rival, near
    return None


def check_embed_batch(ep: nc.Endpoint, ev: nc.Evidence | None, model: str,
                      plan_entry: Mapping[str, Any] | None = None) -> nc.Result:
    """Three texts in one request, then each of the three alone. Pass: three items, one length,
    index 0, 1, 2 when it is there, no zero vector, and every vector of the batch is the vector
    of its own text sent alone (cosine at or above BATCH_SAME_TEXT, and nearer to it than to the
    vector of either other text). `index` is optional, so only that comparison proves the
    order. It also fails when the three texts get one and the same vector, as no order can be
    seen then. batch_mismatch otherwise (empty_embedding for a zero vector). The size of a batch
    the NIM accepts is never probed."""
    s = _session(ep, ev, "embed_batch", plan_entry)
    if s.not_applicable:
        return s.not_applicable_result()
    texts = list(nfam.EMBED_BATCH_TEXTS)
    ex, failed, batch = _embed(s, model, texts, "passage", "three texts")
    if failed is not None:
        return failed
    alone: list[list[float]] = []
    for number, text in enumerate(texts):
        one, failed, found = _embed(s, model, [text], "passage", f"text {number + 1} alone")
        if failed is not None:
            return failed
        if len(found[0]) != len(batch[number]):
            return _fail(s, "batch_mismatch", f"text {number + 1} has {len(found[0])} numbers "
                         f"sent alone and {len(batch[number])} in the batch", one)
        alone.append(found[0])
    wrong = _batch_order(batch, alone)
    if wrong is not None:
        position, own, rival, near = wrong
        if own > near:  # still nearest to its own text: not the order, the batch changes the vector
            why = (f"the batch is in order but changes the vector by more than the check allows "
                   f"(cosine under {BATCH_SAME_TEXT})")
        else:
            why = "the batch came back out of order, or the NIM gives different texts one vector"
        return _fail(s, "batch_mismatch", f"item {position + 1} of the batch is not the vector "
                     f"of text {position + 1} sent alone (cosine {own:.3f}; text {rival + 1}: "
                     f"{near:.3f}): {why}", ex, position=position + 1, cosine=round(own, 4),
                     nearest=rival + 1, nearest_cosine=round(near, 4))
    lowest = min(nfam.cosine(vector, own) for vector, own in zip(batch, alone))
    return s.result(nc.PASS, nc.OK, f"{len(batch)} items of {len(batch[0])} numbers, in order: "
                    f"each is the vector of its text sent alone (lowest cosine {lowest:.4f})",
                    ex=ex, details={"inputs": len(texts), "dimension": len(batch[0])})


# --- reranking -------------------------------------------------------------------------------


def _rank(s: nc._Session, model: str, body: dict[str, Any], role: str,
          count_reason: str, number: int | None = None
          ) -> tuple[nc._Exchange, nc.Result | None, list[tuple[int, float]]]:
    ex = _send(s, body, nfam.RANK_PATH, role=role, number=number, timeout=_timeout(s, 30.0))
    failed = _failure(s, ex)
    if failed is not None:
        return ex, failed, []
    reason, message, ranking = nfam.judge_ranking(ex.data, len(body["passages"]), count_reason)
    if reason:
        return ex, _fail(s, reason, message, ex), []
    return ex, None, ranking


def check_rank_order(ep: nc.Endpoint, ev: nc.Evidence | None, model: str,
                     plan_entry: Mapping[str, Any] | None = None) -> nc.Result:
    """The record's documented ranking request, then two more authored sets with a larger
    contrast. Every answer must be a ranking of the passages (each index once, finite logits:
    ranking_invalid otherwise), and the passage that answers the query must have the highest
    logit in at least 2 of the 3 sets (ranking_order_wrong otherwise). The client sorts by
    logit: the docs show a sorted list, and no order is guaranteed. A behavior sanity check,
    not a ranking-quality measurement; the margins are kept in the details."""
    s = _session(ep, ev, "rank_order", plan_entry)
    if s.not_applicable:
        return s.not_applicable_result()
    record = _record(s)
    first = nfam.golden_rank_body(record, model)
    relevant_first = s.request.get("relevant_index")
    sets = [(first, int(relevant_first) if isinstance(relevant_first, int) else 0)]
    sets += [(nfam.rank_body(record, model, query, passages), relevant)
             for query, passages, relevant in nfam.RANK_SETS]
    won, margins = 0, []
    for number, (body, relevant) in enumerate(sets):
        ex, failed, ranking = _rank(s, model, body, f"set {number + 1}", "ranking_invalid")
        if failed is not None:
            return failed
        top, runner_up = ranking[0], ranking[1] if len(ranking) > 1 else ranking[0]
        margins.append(round(top[1] - runner_up[1], 4))
        # a tie at the top is not a win: a NIM that gives every passage one logit ranked nothing
        won += top[0] == relevant and (len(ranking) == 1 or top[1] > runner_up[1])
    details = {"sets": len(sets), "won": won, "top_margins": margins}
    if won < nfam.MIN_TRIPLES_WON:
        return s.result(nc.FAIL, "ranking_order_wrong", f"the passage that answers the query "
                        f"had the highest logit in {won} of {len(sets)} examples (needs "
                        f"{nfam.MIN_TRIPLES_WON})", details=details)
    return s.result(nc.PASS, nc.OK, f"the passage that answers the query had the highest logit "
                    f"in {won} of {len(sets)} examples (a behavior sanity check, not a ranking "
                    "quality score)", details=details)


def check_rank_batch(ep: nc.Endpoint, ev: nc.Evidence | None, model: str,
                     plan_entry: Mapping[str, Any] | None = None) -> nc.Result:
    """One query with eight passages. Pass: eight rankings, every index once, finite logits
    (batch_mismatch for the count, ranking_invalid for the rest)."""
    s = _session(ep, ev, "rank_batch", plan_entry)
    if s.not_applicable:
        return s.not_applicable_result()
    body = nfam.rank_body(_record(s), model, nfam.RANK_BATCH_QUERY, nfam.RANK_BATCH_PASSAGES)
    ex, failed, ranking = _rank(s, model, body, "eight passages", "batch_mismatch")
    if failed is not None:
        return failed
    return s.result(nc.PASS, nc.OK, f"{len(ranking)} rankings, every index once", ex=ex,
                    details={"passages": len(ranking)})


# --- BioNeMo ---------------------------------------------------------------------------------


def check_bio_predict(ep: nc.Endpoint, ev: nc.Evidence | None, model: str,
                      plan_entry: Mapping[str, Any] | None = None) -> nc.Result:
    """The one documented prediction request of the record (an authored example: the request
    body is kept in the evidence only as its SHA-256, size and field names). Pass: HTTP 200 and
    the answer the record's `expect` names. Fail: prediction_failed (200 with a failure marker),
    prediction_empty (a documented field missing or empty), prediction_timeout (no answer in the
    record's timeout_s: never retried), wrong_route (404 or 405). For a record taken from the
    NIM's page only, a failure says the request itself may be wrong."""
    s = _session(ep, ev, "bio_predict", plan_entry)
    if s.not_applicable:
        return s.not_applicable_result()
    record = {"id": s.request.get("record"), "request": s.request.get("body"),
              "expect": s.request.get("expect")}
    body = nfam.bio_body(record)
    seconds = _timeout(s, 120.0)
    ex = _send(s, body, str(s.request.get("path")), role="documented prediction", timeout=seconds,
               allowed=set(body), keep_body=False)
    docs = s.request.get("verified") == "docs"
    if ex.res.error_code == nsc.ERR_TIMEOUT:
        return _fail(s, "prediction_timeout", f"no answer within {nc.family_timeout(ep, seconds):g}"
                     " s; a prediction can take longer on a cold NIM (pass --timeout), and it is "
                     "never retried", ex)
    failed = _failure(s, ex)
    if failed is not None:
        if docs and failed.reason not in ("wrong_route", "endpoint_unreachable"):
            failed.message = nc._cap(failed.message + NOT_RUN_DOCS)
        return failed
    reason, message = nfam.judge_bio(record, ex.res.status, ex.data)
    if reason:
        message = nsc.clip(message, 160) + ("." if not message.endswith(".") else "")
        if docs:
            message += NOT_RUN_DOCS
        return _fail(s, reason, message, ex)
    return s.result(nc.PASS, nc.OK, "HTTP 200 with the documented answer", ex=ex,
                    details={"bytes": len(ex.res.body)})


# --- concurrency -----------------------------------------------------------------------------


def _concurrency_body(s: nc._Session, model: str) -> tuple[dict[str, Any], str, Callable]:
    """(body, path, judge of one answer -> reason or None) of the golden request of the kind."""
    record = _record(s)
    if s.request.get("kind") == "reranking":
        body = nfam.golden_rank_body(record, model)
        return body, nfam.RANK_PATH, lambda ex: nfam.judge_ranking(
            ex.data, len(body["passages"]), "ranking_invalid")[:2]
    body = nfam.golden_embed_body(record, model)
    return body, nfam.EMBED_PATH, lambda ex: nfam.judge_embedding(ex.data, len(body["input"]))[:2]


def check_family_concurrency(ep: nc.Endpoint, ev: nc.Evidence | None, model: str,
                             plan_entry: Mapping[str, Any] | None = None,
                             n: int | None = None) -> nc.Result:
    """The golden request of the kind sent N times at the same moment from N threads (N is `n`,
    else 4, at most 8, as for the chat concurrency check; load is nim-benchmark's job). Pass: all
    N answer 200 as the docs show (the judges of embed_query and rank_order, per answer). Fail:
    the reason of the first answer that did not."""
    s = _session(ep, ev, "concurrency", plan_entry)
    if s.not_applicable:
        return s.not_applicable_result()
    given = n if n is not None else s.request.get("concurrency")
    count = int(given) if given is not None else nc.DEFAULT_CONCURRENCY
    if count > nc.MAX_CONCURRENCY or (ep.hosted and count > nc.HOSTED_CONCURRENCY):
        raise nc.concurrency_too_high(count, ep.hosted)
    if count < 1:
        raise nsc.ScriptError("bad_input", f"--concurrency {count}: send at least 1 request",
                              f"Use --concurrency 1 to {nc.MAX_CONCURRENCY} (default "
                              f"{nc.DEFAULT_CONCURRENCY})", nsc.EXIT_INPUT)
    body, path, judge = _concurrency_body(s, model)
    seconds = _timeout(s, 30.0)
    exchanges: list[nc._Exchange | None] = [None] * count
    crashed: list[BaseException] = []
    barrier = threading.Barrier(count)

    def send(index: int) -> None:
        with contextlib.suppress(threading.BrokenBarrierError):
            barrier.wait(timeout=30)
        try:
            exchanges[index] = _send(s, dict(body), path, role=f"request {index + 1} of {count}",
                                     number=index + 1, timeout=seconds)
        except Exception as exc:  # raised again below, in the caller's thread
            crashed.append(exc)

    started = time.monotonic()
    threads = [threading.Thread(target=send, args=(index,), daemon=True) for index in range(count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    if crashed:
        raise crashed[0]
    wall = round((time.monotonic() - started) * 1000, 1)
    s.attempts = 1
    s.evidence.sort(key=lambda item: int(re.sub(r"\D", "", item.rsplit("-", 1)[-1]) or 0))
    problems: list[tuple[int, str, str]] = []
    for index, ex in enumerate(exchanges):
        assert ex is not None
        if ex.res.status == 503:
            found = ("rejected_503", f"HTTP 503: {nc.error_text(ex.res)} (a queue limit is "
                     "configured)")
        elif ex.res.status in (502, 504):
            found = ("gateway_error", f"HTTP {ex.res.status} from a proxy or gateway")
        else:
            found = nc._answer_failure(ex, ep)
        if found is None:
            reason, message = judge(ex)
            found = (reason, message) if reason else None
        elif ex.res.status in (404, 405) and found[0] == "http_error":
            found = ("wrong_route", f"HTTP {ex.res.status}: the NIM does not serve this route")
        if found:
            problems.append((index, found[0], found[1]))
    details = {"n": count, "statuses": [ex.res.status for ex in exchanges if ex is not None],
               "latencies_ms": [ex.res.elapsed_ms for ex in exchanges if ex is not None],
               "wall_ms": wall}
    warnings = []
    if ep.port_forward:
        warnings.append("Through kubectl port-forward every request reaches the same pod; the "
                        "Service's load balancing was not tested.")
    if problems:
        index, reason, message = problems[0]
        return s.result(nc.FAIL, reason, f"{len(problems)} of {count} failed; request "
                        f"{index + 1}: {message}", details=details, latency_ms=wall,
                        warnings=warnings)
    return s.result(nc.PASS, nc.OK, f"{count} of {count} answered 200 as documented in {wall} ms",
                    details=details, latency_ms=wall, warnings=warnings)


FUNCTIONS: dict[str, Callable[..., nc.Result]] = {
    "embed_query": check_embed_query,
    "embed_passage": check_embed_passage,
    "embed_dimension": check_embed_dimension,
    "embed_batch": check_embed_batch,
    "rank_order": check_rank_order,
    "rank_batch": check_rank_batch,
    "bio_predict": check_bio_predict,
    "concurrency": check_family_concurrency,
}


def main(argv: list[str] | None = None) -> None:
    parser = nsc.JsonArgumentParser(
        description="The checks of the non-chat kinds of nim-smoke-check; import it, do not run "
        "it.",
        epilog="Example: python3 scripts/nsc_family_checks.py --help",
    )
    parser.parse_args(argv)
    nsc.emit(True, "library", "done", {"note": "import this module; it has no command of its "
                                       "own", "checks": list(FUNCTIONS)})


if __name__ == "__main__":
    main()
