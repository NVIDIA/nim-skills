#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""nb_native: runs the native quality suites against one endpoint, from this machine.

It builds the request bodies of an embedding, reranking, vision-language or BioNeMo suite from the
authored data of nb_suites.py, sends them through nb_common.post_json (the only sender of a POST in
this skill) and scores the answers. No Docker, no Gym image, no AIPerf and no judge model.
A suite sends requests, so `run_native_set` takes the approved plan id and sends nothing when the
plan does not hash to it. Only counts, ranges, secondary values, gate results and hashes are saved:
never an answer, a vector, a structure or a generated image.
A validity gate that fails (a wrong count, a NaN, a ranking that is not a permutation, a bad body)
fails the set as `quality_gate_failed`; it is not a low score.
It is a library: the guard refuses to start it by hand, and it sends nothing when imported.
Exit codes: 0 ok, 2 bad input. Never prompts. Standard library only.
"""

from __future__ import annotations

import base64
import http.client
import sys
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import nb_common
import nb_loadgen
import nb_stats
import nb_suites
from nb_common import ContractParser, PostResult, emit, error

MAX_THREADS = 8
REQUEST_TIMEOUT_S = 60.0
EMBED_BATCH = 32
TRUNCATION_LIMIT = 0.05  # more cut-off answers than this share make a score invalid
VLM_MAX_TOKENS = 64
NO_ANSWER = PostResult(0, None, False, ())


class NativeError(Exception):
    """A set that cannot be scored, with the error code the skill reports."""

    def __init__(self, code: str, message: str, fix: str) -> None:
        super().__init__(message)
        self.code, self.message, self.fix = code, message, fix


class Run:
    """One suite run: where to send, with which key, and the validity gates collected on the way."""

    def __init__(self, plan: dict[str, Any], timeout: float = REQUEST_TIMEOUT_S) -> None:
        self.plan = plan
        self.v1 = nb_common.split_endpoint(plan["endpoint"])[1]
        self.base = nb_common.split_endpoint(plan["endpoint"])[0]
        self.key_env = plan.get("key_env")
        self.timeout = timeout
        self.model = plan["model"]
        self.gates: dict[str, dict[str, Any]] = {}

    def gate(self, name: str, ok: bool, detail: str = "") -> None:
        """Record a validity check. A gate that failed once stays failed, with its first detail."""
        kept = self.gates.get(name)
        if kept is None:
            self.gates[name] = {"name": name, "ok": bool(ok), "detail": "" if ok else detail}
        elif kept["ok"] and not ok:
            kept.update(ok=False, detail=detail)

    def post(self, url: str, body: dict[str, Any], timeout: float | None = None) -> PostResult:
        """One request through post_json. No answer at all reads as status 0."""
        try:
            return nb_common.post_json(url, body, self.key_env, timeout or self.timeout)
        except (OSError, ValueError, TimeoutError, http.client.HTTPException):
            return NO_ANSWER

    def many(
        self, url: str, bodies: Sequence[dict[str, Any]], reduce: Callable[[Any], Any] | None = None
    ) -> list[PostResult]:
        """Send several requests with at most MAX_THREADS in flight; the results keep their order.

        `reduce` turns the decoded JSON of each 200 answer into the few fields that are scored,
        in the worker that got it, so a large reply is dropped at once and never waits for the
        last request. It must not raise: it returns a value that is not None, whatever the shape.
        """

        def one(body: dict[str, Any]) -> PostResult:
            result = self.post(url, body)
            if reduce is not None and result.status == 200 and not result.bad_json and result.data is not None:
                result = result._replace(data=reduce(result.data))
            return result

        if not bodies:
            return []
        with ThreadPoolExecutor(max_workers=min(MAX_THREADS, len(bodies))) as pool:
            return list(pool.map(one, bodies))

    def answered(self, results: Sequence[PostResult], what: str) -> list[Any]:
        """The JSON bodies of a set of requests, or a failure the skill names.

        Every request refused as malformed is `loadgen_payload_rejected`; any other request that
        did not answer 200 with JSON fails the gate `http_ok`. The NIM's message is never shown.
        """
        self.rejected(results, what)
        good = all(r.status == 200 and not r.bad_json and r.data is not None for r in results)
        self.gate(
            "http_ok",
            good,
            f"{sum(1 for r in results if r.status != 200 or r.bad_json or r.data is None)} "
            f"of {len(results)} {what} requests "
            "did not answer 200 with JSON",
        )
        if not good:
            raise NativeError(
                "quality_gate_failed",
                f"the NIM did not answer every {what} request with HTTP 200 and JSON",
                "Read accuracy/SET/gates.json; run nim-smoke-check against the NIM",
            )
        return [r.data for r in results]

    def rejected(self, results: Sequence[PostResult], what: str) -> None:
        """Raise `loadgen_payload_rejected` when the NIM refused every request as malformed."""
        statuses = {r.status for r in results}
        if results and statuses <= set(nb_loadgen.REJECT_STATUSES):
            names = sorted({f for r in results for f in r.fields})
            raise NativeError(
                "loadgen_payload_rejected",
                f"HTTP {min(statuses)} on every {what} request"
                + (f"; the NIM named the fields: {', '.join(names)}" if names else ""),
                "The NIM refused the request: check the NIM's API page and the served model name "
                "(the NIM's message is never shown)",
            )


def embedding_reply(doc: Any) -> tuple[list[list[float]] | None, str]:
    """The vectors of one answer and why its indexes are refused ("" when they are not)."""
    try:
        return embeddings_of(doc), ""
    except ValueError as exc:
        return None, str(exc)


def embeddings_of(doc: Any) -> list[list[float]] | None:
    """The vectors of an /v1/embeddings answer in input order, or None when the body is not one.

    A row that carries an `index` puts its vector at that place, so every row must carry one and
    the set must be 0..n-1 once each; a repeat, a gap or a mixed answer raises ValueError, because
    its vectors could be paired with the wrong inputs. An answer with no index at all is in order.
    """
    items = doc.get("data") if isinstance(doc, dict) else None
    if not isinstance(items, list) or not all(isinstance(i, dict) for i in items):
        return None
    if any("index" in i for i in items):
        indexes = [i.get("index") for i in items]
        if not all(isinstance(n, int) and not isinstance(n, bool) for n in indexes) or sorted(indexes) != list(
            range(len(items))
        ):
            raise ValueError("the embedding indexes are not each of 0..n-1 once")
        items = sorted(items, key=lambda i: i["index"])
    vectors = [i.get("embedding") for i in items]
    return vectors if all(isinstance(v, list) for v in vectors) else None  # type: ignore[return-value]


def embed(run: Run, texts: Sequence[str], input_type: str, state: dict[str, Any]) -> list[list[float]]:
    """Embed texts in requests of at most EMBED_BATCH. Raises when an answer breaks its shape."""
    chunks = [list(texts[i : i + EMBED_BATCH]) for i in range(0, len(texts), EMBED_BATCH)]
    bodies = [
        {"model": run.model, "input": c, "input_type": input_type, "truncate": "END"} for c in chunks
    ]
    replies = run.answered(run.many(run.v1 + "/embeddings", bodies, embedding_reply), "embedding")
    out: list[list[float]] = []
    for chunk, (vectors, refused) in zip(chunks, replies, strict=True):
        if refused:
            run.gate("permutation", False, refused)
            raise NativeError("quality_gate_failed", f"embedding answer: {refused}", GATES_FIX)
        run.gate("permutation", True)
        if vectors is None:
            run.gate("count", False, "an answer has no data list of embeddings")
            raise NativeError("quality_gate_failed", "an embedding answer is not in the documented shape", GATES_FIX)
        failed, detail, state["dimension"] = nb_suites.embeddings_valid(
            vectors, len(chunk), state.get("dimension")
        )
        for gate in ("count", "dimension", "finite", "nonzero"):
            run.gate(gate, failed != gate, detail)
        if failed:
            raise NativeError("quality_gate_failed", f"embedding answer: {detail}", GATES_FIX)
        out += vectors
    return out


GATES_FIX = "Read accuracy/SET/gates.json: the NIM answered outside its documented shape; run nim-smoke-check"


def record(
    plan: dict[str, Any],
    name: str,
    rewards: list[float],
    keys: Any,
    run: Run,
    extra: dict[str, Any] | None = None,
    items: Sequence[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """The scores.json record of one suite: the Gym keys plus suite_version, chance and gates."""
    chance = nb_suites.chance_level(name, items)
    summary = {
        "plan_id": plan.get("plan_id"),
        **nb_stats.score_summary(rewards),
        "truncated_share": 0.0,
        "items_hash": nb_suites.suite_items_hash(name, keys),
        "rewards": rewards,
        "suite_version": nb_suites.SUITE_VERSIONS[name],
        "family": plan.get("family"),
        "chance": chance,
        "gates": list(run.gates.values()),
    }
    summary["chance_statement"] = nb_suites.chance_sentence(summary["low"], chance, summary["high"])
    if plan.get("deployment"):  # scores measured on a nim-deploy deployment (--from) say which
        summary["deployment"] = plan["deployment"]
    summary.update(extra or {})
    return summary


def run_embed_pairs(plan: dict[str, Any], run: Run) -> dict[str, Any]:
    count = int(plan["limits"]["embed_pairs"])
    triplets = nb_suites.TRIPLETS[:count]
    vectors = embed(run, [t for trip in triplets for t in trip], "passage", {})
    rewards = nb_suites.pair_rewards(vectors, len(triplets))
    return record(plan, "embed_pairs", rewards, [list(t) for t in triplets], run)


def run_embed_retrieval(plan: dict[str, Any], run: Run) -> dict[str, Any]:
    count = int(plan["limits"]["embed_retrieval"])
    items = nb_suites.retrieval_items(count)
    state: dict[str, Any] = {}
    corpus = [it["passage"] for it in items] + [it["hard_negative"] for it in items]
    docs = embed(run, corpus, "passage", state)
    queries = embed(run, [it["query"] for it in items], "query", state)
    ranks = nb_suites.retrieval_ranks(queries, docs)
    rewards = nb_suites.retrieval_rewards(ranks)
    secondary = {
        "recall_at_5": nb_suites.graded_summary(rewards["recall_at_5"]),
        "mrr": nb_suites.graded_summary(rewards["mrr"]),
    }
    keys = [[it["query"], it["passage"], it["hard_negative"]] for it in items]
    return record(
        plan, "embed_retrieval", rewards["hit_at_1"], keys, run, {"secondary": secondary}
    )


def ranking_pairs(doc: Any) -> list[tuple[Any, Any]]:
    """The (index, logit) of each ranking of an answer; empty when the body has none."""
    rankings = doc.get("rankings") if isinstance(doc, dict) else None
    return [
        (r.get("index"), r.get("logit")) for r in (rankings if isinstance(rankings, list) else []) if isinstance(r, dict)
    ]


def run_rerank_top1(plan: dict[str, Any], run: Run) -> dict[str, Any]:
    items = nb_suites.rerank_items(int(plan["limits"]["rerank_top1"]))
    bodies = [
        {
            "model": run.model,
            "query": {"text": it["query"]},
            "passages": [{"text": p} for p in it["passages"]],
            "truncate": "END",
        }
        for it in items
    ]
    replies = run.answered(run.many(run.v1 + "/ranking", bodies, ranking_pairs), "ranking")
    top1: list[float] = []
    pairwise: list[float] = []
    for it, pairs in zip(items, replies, strict=True):
        if not pairs or not all(isinstance(i, int) and isinstance(s, (int, float)) for i, s in pairs):
            run.gate("permutation", False, "a ranking has no index and logit")
            raise NativeError("quality_gate_failed", "a ranking answer is not in the documented shape", GATES_FIX)
        run.gate("finite", nb_suites.finite([s for _, s in pairs]), "a logit is not finite")
        try:
            scores = nb_suites.scores_by_index(pairs, len(it["passages"]))
        except ValueError as exc:
            run.gate("permutation", False, str(exc))
            raise NativeError("quality_gate_failed", str(exc), GATES_FIX) from None
        run.gate("permutation", True, "")
        if not run.gates["finite"]["ok"]:
            raise NativeError("quality_gate_failed", "a logit is not a finite number", GATES_FIX)
        top1.append(nb_suites.top1_reward(scores, it["answer"]))
        pairwise.append(nb_suites.pairwise_reward(scores, it["answer"]))
    keys = [[it["query"], it["passages"], it["answer"]] for it in items]
    extra = {"secondary": {"pairwise_accuracy": nb_suites.graded_summary(pairwise)}}
    return record(plan, "rerank_top1", top1, keys, run, extra)


def chat_body(run: Run, item: dict[str, Any], png: bytes, max_tokens: int) -> dict[str, Any]:
    url = "data:image/png;base64," + base64.b64encode(png).decode("ascii")
    return {
        "model": run.model,
        "temperature": 0,
        "max_tokens": max_tokens,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": item["prompt"]},
                    {"type": "image_url", "image_url": {"url": url}},
                ],
            }
        ],
    }


def answer_of(doc: Any) -> tuple[str, bool] | None:
    """The text of the first choice and whether it was cut off, or None for another shape.

    A choice whose `message.content` is absent or not a string is another shape: it is no answer
    that could be right or wrong. An empty string is an answer (a wrong one).
    """
    choices = doc.get("choices") if isinstance(doc, dict) else None
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        return None
    message = choices[0].get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if not isinstance(content, str):  # no text answer at all: the shape is wrong, the answer is not
        return None
    return content, choices[0].get("finish_reason") == "length"


def answer_reply(doc: Any) -> tuple[str, bool] | tuple[()]:
    """answer_of for a reduced reply: an empty tuple, not None, when the body has another shape."""
    return answer_of(doc) or ()


def ask(run: Run, items: Sequence[dict[str, Any]], blank: bool, max_tokens: int, arm: str) -> tuple[list[float], float]:
    """One arm of the vision suite: the rewards and the share of answers cut off by the limit."""
    bodies = [
        chat_body(run, it, nb_suites.blank_png(it["size"]) if blank else it["png"], max_tokens)
        for it in items
    ]
    replies = run.answered(run.many(run.v1 + "/chat/completions", bodies, answer_reply), f"{arm} chat")
    answers = [a or None for a in replies]
    run.gate("answered", all(a is not None for a in answers), "an answer has no choice with a text message")
    if any(a is None for a in answers):
        raise NativeError("quality_gate_failed", "a chat answer is not in the documented shape", GATES_FIX)
    rewards = [nb_suites.vlm_reward(a[0], it["answer"]) for a, it in zip(answers, items, strict=True)]  # type: ignore[index]
    cut = sum(1 for a in answers if a[1]) / len(answers)  # type: ignore[index]
    return rewards, cut


def truncated(cut: float, arm: str) -> NativeError | None:
    """The failure for an arm whose answers were cut off by the token limit too often, else None."""
    if cut <= TRUNCATION_LIMIT:
        return None
    return NativeError(
        "answers_truncated",
        f"{100 * cut:.1f}% of {arm} answers hit the output token limit",
        "Raise --max-tokens (a reasoning model needs more), then run again",
    )


def run_vlm_synthetic(plan: dict[str, Any], run: Run) -> dict[str, Any]:
    items = nb_suites.vlm_items(int(plan["limits"]["vlm_synthetic"]))
    max_tokens = int(plan.get("max_output_tokens") or VLM_MAX_TOKENS)
    rewards, cut = ask(run, items, False, max_tokens, "image")
    if (failure := truncated(cut, "image")) is not None:
        raise failure
    control, control_cut = ask(run, items, True, max_tokens, "blank-image control")
    if (failure := truncated(control_cut, "blank-image control")) is not None:
        raise failure  # a control cut off on its answers says nothing about what the image added
    by_kind = {}
    for kind in ("count", "digits"):
        kind_rewards = [r for r, it in zip(rewards, items, strict=True) if it["kind"] == kind]
        if kind_rewards:
            by_kind[kind] = nb_stats.score_summary(kind_rewards)
    secondary: dict[str, Any] = {
        "by_kind": by_kind,
        "control": nb_stats.score_summary(control),
        "lift": nb_suites.lift_summary(rewards, control),
    }
    extra = {"secondary": secondary, "truncated_share": round(cut, 4)}
    return record(plan, "vlm_synthetic", rewards, nb_suites.vlm_keys(items), run, extra, items)


def run_bio_golden(plan: dict[str, Any], run: Run) -> dict[str, Any]:
    pool = nb_loadgen.pool_for(str(plan.get("nim") or plan["model"]))
    if pool is None or pool.sha256 != plan.get("request_set_sha256"):
        raise NativeError(
            "bad_input", "the request set is not the one the plan was approved with", "Plan again with --dry-run"
        )
    count = int(plan["limits"]["bio_golden"])
    timeout = float(plan.get("request_timeout_s") or pool.timeout_s)
    bodies = [pool.bodies[i % len(pool.bodies)] for i in range(count)]
    url = run.base + pool.path
    results = [run.post(url, body, timeout) for body in bodies]  # one at a time: this is no load test
    if any(r.status != 200 or r.bad_json or r.data is None for r in results):
        # A reply that is not 200 with JSON is a validity failure, not a low score: this records
        # http_ok and raises loadgen_payload_rejected or quality_gate_failed.
        run.answered(results, "prediction")
    rewards: list[float] = []
    values: list[dict[str, float]] = []
    passed: dict[str, int] = {}
    for body, reply in zip(bodies, results, strict=True):
        if reply.status == 200 and not reply.bad_json:
            gates, recorded = nb_suites.bio_gates(pool.nim, body, reply.data)
        else:
            gates, recorded = {"http_ok": False}, {}
        for gate_name, ok in gates.items():
            passed[gate_name] = passed.get(gate_name, 0) + (1 if ok else 0)
        rewards.append(1.0 if gates and all(gates.values()) else 0.0)
        values.append(recorded)
    for gate_name in sorted(passed):
        run.gates[gate_name] = {
            "name": gate_name,
            "ok": passed[gate_name] == count,
            "detail": f"{passed[gate_name]} of {count} requests",
        }
    extra = {"recorded": nb_suites.recorded_summary(values), "nim": pool.nim}
    return record(plan, "bio_golden", rewards, [pool.sha256, count], run, extra)


SUITES: dict[str, Callable[[dict[str, Any], Run], dict[str, Any]]] = {
    "embed_pairs": run_embed_pairs,
    "embed_retrieval": run_embed_retrieval,
    "rerank_top1": run_rerank_top1,
    "vlm_synthetic": run_vlm_synthetic,
    "bio_golden": run_bio_golden,
}


def run_native_set(
    plan: dict[str, Any], approved_plan_id: str | None, set_dir: Path, name: str
) -> tuple[dict[str, Any] | None, list[dict[str, str]]]:
    """Run one native suite. The plan must hash to the approved id, or nothing is sent.

    Returns the scores record (also saved as scores.json by the caller) and the problems. The gate
    results are saved to gates.json in `set_dir`, whether the set passed its gates or not.
    """
    if not nb_common.approved_plan_ok(plan, approved_plan_id):
        return None, [
            error(
                "not_approved",
                f"{name}: the plan does not match the approved plan id, so nothing was sent",
                "Run with --dry-run, show the plan, and use the plan id the user approves",
            )
        ]
    nb_common.SCRUBBER.add_env(plan.get("key_env"))
    run = Run(plan)
    summary: dict[str, Any] | None = None
    problems: list[dict[str, str]] = []
    try:
        summary = SUITES[name](plan, run)
    except NativeError as exc:
        problems.append(error(exc.code, f"{name}: {exc.message}", exc.fix))
    try:
        nb_common.write_json(set_dir / "gates.json", {"set": name, "gates": list(run.gates.values())})
    except OSError:
        problems.append(
            error("tool_failed", f"{name}: cannot write gates.json", f"Restore write access to {set_dir}")
        )
    return (summary if not problems else None), problems


def main(argv: list[str] | None = None) -> None:
    parser = ContractParser(
        description="Runs the native quality suites. It is a library: it sends nothing here. "
        "Requests go through scripts/nimbench.py with an approved plan id.",
        epilog="Example: python3 scripts/nimbench.py accuracy --family embedding --dry-run",
    )
    parser.parse_args(argv)
    emit(True, "library", "use_nimbench", {"suites": sorted(SUITES), "sends": "nothing"})


if __name__ == "__main__":
    main()
