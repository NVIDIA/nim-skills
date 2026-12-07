# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Tests for scripts/nb_native.py: the native quality suites against fake NIMs on 127.0.0.1."""

from __future__ import annotations

import gc
import json
import sys
import threading
from pathlib import Path
from typing import Any

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import nb_accuracy  # noqa: E402
import nb_common  # noqa: E402
import nb_loadgen  # noqa: E402
import nb_native  # noqa: E402
import nb_suites  # noqa: E402
from _family_fakes import FakeNim  # noqa: E402

FAMILY_OF = {
    "embed_pairs": "embedding",
    "embed_retrieval": "embedding",
    "rerank_top1": "reranking",
    "vlm_synthetic": "vlm",
    "bio_golden": "bionemo",
}


def native_plan(url: str, name: str, *, key_env: str | None = None, **changes: Any) -> dict[str, Any]:
    """An accuracy plan for one native suite, with its plan id, as nimbench makes it."""
    extra: dict[str, Any] = {}
    if name == "bio_golden":
        pool = nb_loadgen.pool_for("openfold2")
        assert pool is not None
        extra = {"nim": pool.nim, "request_set_sha256": pool.sha256, "request_timeout_s": 30}
    plan = nb_accuracy.build_plan(
        endpoint_v1=url + "/v1",
        model="fake/model",
        sets=[name],
        limit=None,
        full=False,
        repeats=1,
        temperature=0.0,
        max_tokens=64,
        key_env=key_env,
        image=None,
        family=FAMILY_OF[name],
        **extra,
    )
    plan["baseline"] = None
    plan["margin"] = 5.0
    plan.update(changes)
    return {**plan, "plan_id": nb_common.plan_id(plan)}


def run(tmp_path: Path, url: str, name: str, **kwargs: Any) -> tuple[dict[str, Any] | None, list[dict[str, str]]]:
    plan = native_plan(url, name, **kwargs)
    return nb_native.run_native_set(plan, plan["plan_id"], tmp_path / name, name)


def gates(tmp_path: Path, name: str) -> dict[str, bool]:
    doc = json.loads((tmp_path / name / "gates.json").read_text())
    return {g["name"]: g["ok"] for g in doc["gates"]}


def test_embedding_suites_pass_on_an_oracle_and_fail_on_a_random_model(tmp_path: Path) -> None:
    with FakeNim("embedding", embed="fact") as good:
        pairs, problems = run(tmp_path / "good", good.url, "embed_pairs")
        assert not problems and pairs is not None
        retrieval, problems = run(tmp_path / "good", good.url, "embed_retrieval")
        assert not problems and retrieval is not None
    assert pairs["score"] > 90 and pairs["items"] == 32 and pairs["chance"] == 50.0
    assert pairs["chance_statement"] == "The range is above chance."
    assert retrieval["score"] == 100.0 and retrieval["items"] == 40 and retrieval["chance"] == pytest.approx(1.25)
    assert retrieval["suite_version"] == "qc-data-1" and retrieval["family"] == "embedding"
    assert set(retrieval["secondary"]) == {"recall_at_5", "mrr"}
    with FakeNim("embedding", embed="random") as bad:
        low_pairs, _ = run(tmp_path / "bad", bad.url, "embed_pairs")
        low_retrieval, _ = run(tmp_path / "bad", bad.url, "embed_retrieval")
    assert low_pairs is not None and low_retrieval is not None
    assert low_pairs["low"] < 50 < low_pairs["high"] and "includes chance" in low_pairs["chance_statement"]
    assert low_retrieval["score"] < 15 and low_retrieval["high"] < 40
    # a word-overlap model reads paraphrases but is fooled by the hard negative
    with FakeNim("embedding", embed="hash") as lexical:
        hashed, _ = run(tmp_path / "hash", lexical.url, "embed_retrieval")
    assert hashed is not None and hashed["score"] < 100


def test_embedding_requests_follow_the_documented_body(tmp_path: Path) -> None:
    with FakeNim("embedding") as fake:
        run(tmp_path, fake.url, "embed_retrieval")
        bodies = [s.body for s in fake.posts_to("/v1/embeddings")]
    assert {b["input_type"] for b in bodies} == {"query", "passage"} and {b["truncate"] for b in bodies} == {"END"}
    assert all(len(b["input"]) <= 32 and set(b) == {"model", "input", "input_type", "truncate"} for b in bodies)
    assert sum(len(b["input"]) for b in bodies if b["input_type"] == "passage") == 80  # the corpus
    assert sum(len(b["input"]) for b in bodies if b["input_type"] == "query") == 40


def test_rerank_suite_flags_a_model_that_prefers_the_worst_passage(tmp_path: Path) -> None:
    with FakeNim("reranking", rank="good") as good:
        top, problems = run(tmp_path / "g", good.url, "rerank_top1")
        assert not problems and top is not None
        body = good.posts_to("/v1/ranking")[0].body
    assert top["score"] == 100.0 and top["chance"] == 20.0 and top["secondary"]["pairwise_accuracy"]["score"] == 100.0
    assert set(body) == {"model", "query", "passages", "truncate"} and len(body["passages"]) == 5
    with FakeNim("reranking", rank="reversed") as bad:
        worst, _ = run(tmp_path / "b", bad.url, "rerank_top1")
    assert worst is not None and worst["score"] == 0.0 and worst["high"] < 20
    assert worst["chance_statement"] == "The range is below chance: the NIM scores worse than a random one."


@pytest.mark.parametrize(
    ("embed", "gate"), [("nan", "finite"), ("wrong_dim", "dimension"), ("short_batch", "count")]
)
def test_validity_gates_fail_on_nan_wrong_dimension_count(embed: str, gate: str, tmp_path: Path) -> None:
    with FakeNim("embedding", embed=embed) as fake:
        summary, problems = run(tmp_path, fake.url, "embed_pairs")
    assert summary is None and [p["code"] for p in problems] == ["quality_gate_failed"]
    assert "gates.json" in problems[0]["fix"]
    assert gates(tmp_path, "embed_pairs")[gate] is False
    assert not (tmp_path / "embed_pairs" / "scores.json").exists()  # a failed gate is not a low score


@pytest.mark.parametrize("embed", ["duplicate_index", "missing_index"])
def test_an_embedding_answer_must_carry_each_index_once(embed: str, tmp_path: Path) -> None:
    """A repeated or absent index, with the right count of finite vectors, is not scored."""
    with FakeNim("embedding", embed=embed) as fake:
        summary, problems = run(tmp_path, fake.url, "embed_pairs")
    assert summary is None and [p["code"] for p in problems] == ["quality_gate_failed"]
    assert "index" in problems[0]["message"] and "gates.json" in problems[0]["fix"]
    assert gates(tmp_path, "embed_pairs")["permutation"] is False
    assert not (tmp_path / "embed_pairs" / "scores.json").exists()


def test_a_shuffled_embedding_answer_with_every_index_is_paired_by_index(tmp_path: Path) -> None:
    with FakeNim("embedding", embed="fact") as plain, FakeNim("embedding", embed="shuffled") as shuffled:
        straight, _ = run(tmp_path / "a", plain.url, "embed_retrieval")
        mixed, problems = run(tmp_path / "b", shuffled.url, "embed_retrieval")
    assert not problems and mixed is not None and straight is not None
    assert mixed["score"] == straight["score"] == 100.0
    assert gates(tmp_path / "b", "embed_retrieval")["permutation"] is True


def test_embeddings_of_checks_the_indexes_before_it_sorts() -> None:
    def row(i: Any, v: float) -> dict[str, Any]:
        return {"index": i, "embedding": [v]}

    assert nb_native.embeddings_of({"data": [row(1, 1.0), row(0, 0.0)]}) == [[0.0], [1.0]]
    assert nb_native.embeddings_of({"data": [{"embedding": [5.0]}, {"embedding": [6.0]}]}) == [[5.0], [6.0]]
    assert nb_native.embeddings_of({"data": []}) == []
    assert nb_native.embeddings_of({"data": "no"}) is None
    for bad in (
        [row(0, 0.0), row(0, 1.0)],  # a repeat, and index 1 missing
        [row(0, 0.0), row(2, 1.0)],  # a gap
        [row(1, 0.0), row(2, 1.0)],  # not from 0
        [row(0, 0.0), {"embedding": [1.0]}],  # some rows carry no index
        [row(0, 0.0), row("1", 1.0)],  # an index that is no integer
    ):
        with pytest.raises(ValueError, match="index"):
            nb_native.embeddings_of({"data": bad})


class BigReply(dict):  # type: ignore[type-arg]
    """A decoded reply that counts how many are alive at once, standing for a large body."""

    alive = peak = 0
    lock = threading.Lock()

    def __init__(self, doc: dict[str, Any]) -> None:
        super().__init__(doc)
        with BigReply.lock:
            BigReply.alive += 1
            BigReply.peak = max(BigReply.peak, BigReply.alive)

    def __del__(self) -> None:
        with BigReply.lock:
            BigReply.alive -= 1


def big_replies(monkeypatch: pytest.MonkeyPatch, make: Any) -> None:
    BigReply.alive = BigReply.peak = 0

    def post_json(url: str, body: Any, key_env: Any = None, timeout: float = 60.0) -> nb_common.PostResult:
        return nb_common.PostResult(200, BigReply(make(body)), False, ())

    monkeypatch.setattr(nb_common, "post_json", post_json)


def test_many_keeps_only_the_scoring_fields_of_each_reply(monkeypatch: pytest.MonkeyPatch) -> None:
    """512 replies of a vision arm are not all held until the last request is answered."""
    big_replies(monkeypatch, lambda _b: {"choices": [{"message": {"content": "3"}, "finish_reason": "stop"}]})
    run = nb_native.Run(native_plan("http://127.0.0.1:9", "vlm_synthetic"), 5.0)
    results = run.many("http://127.0.0.1:9/v1/x", [{"n": i} for i in range(200)], nb_native.answer_reply)
    gc.collect()
    assert [r.data for r in results] == [("3", False)] * 200
    assert BigReply.peak <= nb_native.MAX_THREADS and BigReply.alive == 0
    kept = run.many("http://127.0.0.1:9/v1/x", [{"n": i} for i in range(20)])  # no reducer: the old behavior
    assert all(isinstance(r.data, BigReply) for r in kept) and BigReply.alive == 20


def test_the_ranking_and_embedding_suites_reduce_replies_and_keep_input_order(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def rankings(body: dict[str, Any]) -> dict[str, Any]:
        n = len(body["passages"])
        return {"rankings": [{"index": i, "logit": float(i)} for i in range(n)], "usage": {}}

    big_replies(monkeypatch, rankings)
    plan = native_plan("http://127.0.0.1:9", "rerank_top1")
    run = nb_native.Run(plan, 5.0)
    top1 = nb_native.run_rerank_top1(plan, run)
    items = nb_suites.rerank_items(int(plan["limits"]["rerank_top1"]))
    assert BigReply.peak <= nb_native.MAX_THREADS
    # logit = index, so the last passage wins: an item scores 1 exactly when its answer is the last one
    hits = sum(1 for it in items if it["answer"] == len(it["passages"]) - 1)
    assert top1["score"] == pytest.approx(100.0 * hits / len(items))

    def vectors(body: dict[str, Any]) -> dict[str, Any]:  # an item's text decides its vector
        return {"data": [{"index": i, "embedding": [float(len(t)), 1.0]} for i, t in enumerate(body["input"])]}

    big_replies(monkeypatch, vectors)
    texts = [f"text {'x' * i}" for i in range(80)]
    state: dict[str, Any] = {}
    out = nb_native.embed(run, texts, "passage", state)
    assert out == [[float(len(t)), 1.0] for t in texts] and BigReply.peak <= nb_native.MAX_THREADS


def test_ranking_gates(tmp_path: Path) -> None:
    for rank, gate in (("duplicate_index", "permutation"), ("nan", "finite")):
        with FakeNim("reranking", rank=rank) as fake:
            summary, problems = run(tmp_path / rank, fake.url, "rerank_top1")
        assert summary is None and problems[0]["code"] == "quality_gate_failed"
        assert gates(tmp_path / rank, "rerank_top1")[gate] is False, rank


def test_http_failure_is_a_gate_and_a_payload_rejection_is_named(tmp_path: Path) -> None:
    with FakeNim("embedding", fail_every=2) as fake:
        _s, problems = run(tmp_path / "a", fake.url, "embed_pairs")
    assert problems[0]["code"] == "quality_gate_failed" and gates(tmp_path / "a", "embed_pairs")["http_ok"] is False
    with FakeNim("embedding", infer_status=422) as fake:
        _s, problems = run(tmp_path / "b", fake.url, "embed_pairs")
    assert problems[0]["code"] == "loadgen_payload_rejected" and "bogus_field" in problems[0]["message"]
    assert "secret-text" not in json.dumps(problems)
    with FakeNim("embedding", infer_body="invalid_json") as fake:
        _s, problems = run(tmp_path / "c", fake.url, "embed_pairs")
    assert problems[0]["code"] == "quality_gate_failed"


def test_vlm_blank_image_control_reports_the_lift(tmp_path: Path) -> None:
    with FakeNim("vlm", vlm="oracle") as fake:
        seeing, problems = run(tmp_path / "see", fake.url, "vlm_synthetic", )
        sent = [s.body for s in fake.posts_to("/v1/chat/completions")]
    assert not problems and seeing is not None
    assert seeing["score"] == 100.0 and seeing["items"] == 100
    assert seeing["secondary"]["control"]["score"] == 0.0  # a blank image answers no counting question
    assert seeing["secondary"]["lift"]["low"] > 90 and set(seeing["secondary"]["by_kind"]) == {"count", "digits"}
    assert len(sent) == 200  # the same questions again with a blank image
    body = sent[0]
    assert body["temperature"] == 0 and body["max_tokens"] == 64
    assert [p["type"] for p in body["messages"][0]["content"]] == ["text", "image_url"]
    assert body["messages"][0]["content"][1]["image_url"]["url"].startswith("data:image/png;base64,")
    with FakeNim("vlm", vlm="blind") as blind:  # answers 3 whatever it is shown
        ignoring, _ = run(tmp_path / "blind", blind.url, "vlm_synthetic")
    assert ignoring is not None
    lift = ignoring["secondary"]["lift"]
    assert lift["low"] <= 0 <= lift["high"] and ignoring["score"] == ignoring["secondary"]["control"]["score"]


def test_vlm_answers_cut_off_by_the_limit_are_not_a_score(tmp_path: Path) -> None:
    with FakeNim("vlm", vlm="truncating") as fake:
        summary, problems = run(tmp_path, fake.url, "vlm_synthetic")
    assert summary is None and problems[0]["code"] == "answers_truncated"


def test_bio_golden_on_openfold2_records_values_and_gates(tmp_path: Path) -> None:
    with FakeNim("bionemo", bio="openfold2") as fake:
        summary, problems = run(tmp_path, fake.url, "bio_golden")
        sent = fake.posts_to("/biology/openfold/openfold2/predict-structure-from-msa-and-template")
    assert not problems and summary is not None
    assert summary["items"] == 6 and summary["rewards"] == [1.0] * 6 and summary["nim"] == "openfold2"
    assert summary["chance"] is None and summary["chance_statement"] == ""
    assert set(summary["recorded"]) == {"plddt_mean", "confidence"} and summary["recorded"]["confidence"]["mean"] == 0.9
    assert len(sent) == 6 and sent[0].body == sent[3].body  # the three bodies in a fixed order, repeated
    assert all(g["ok"] for g in summary["gates"])


@pytest.mark.parametrize(
    ("flaw", "gate"),
    [("handled_error", "handled_error_clear"), ("short_structure", "residue_count"), ("bad_plddt", "plddt_in_range")],
)
def test_bio_gates_fail_into_a_zero_reward_not_an_error(flaw: str, gate: str, tmp_path: Path) -> None:
    with FakeNim("bionemo", bio="openfold2", bio_flaw=flaw) as fake:
        summary, problems = run(tmp_path, fake.url, "bio_golden")
    assert not problems and summary is not None and summary["rewards"] == [0.0] * 6
    assert {g["name"]: g["ok"] for g in summary["gates"]}[gate] is False


def test_bio_payload_rejected_and_unknown_pool(tmp_path: Path) -> None:
    with FakeNim("bionemo", infer_status=422) as fake:
        summary, problems = run(tmp_path, fake.url, "bio_golden")
    assert summary is None and problems[0]["code"] == "loadgen_payload_rejected"
    with FakeNim("bionemo") as fake:
        plan = native_plan(fake.url, "bio_golden", request_set_sha256="0" * 64)
        summary, problems = nb_native.run_native_set(plan, plan["plan_id"], tmp_path / "x", "bio_golden")
        assert fake.posts == 0
    assert problems[0]["code"] == "bad_input"


@pytest.mark.parametrize(
    "nim_args",
    [
        {"infer_status": 500},
        {"infer_status": 404},
        {"infer_body": "invalid_json"},
        {"fail_every": 6},  # one bad reply among six good ones
        {"fail_every": 2},
    ],
)
def test_bio_golden_replies_that_are_not_200_json_fail_the_set_not_the_score(
    nim_args: dict[str, Any], tmp_path: Path
) -> None:
    with FakeNim("bionemo", bio="openfold2", **nim_args) as fake:
        summary, problems = run(tmp_path, fake.url, "bio_golden")
    assert summary is None and [p["code"] for p in problems] == ["quality_gate_failed"]
    doc = json.loads((tmp_path / "bio_golden" / "gates.json").read_text())
    http_ok = {g["name"]: g for g in doc["gates"]}["http_ok"]
    assert http_ok["ok"] is False and "did not answer 200 with JSON" in http_ok["detail"]


def test_the_key_comes_from_the_named_variable_and_never_reaches_a_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    key = "kv-77aa11bb22cc33dd"
    monkeypatch.setenv("BENCH_TEST_KEY", key)
    with FakeNim("embedding", require_key=key) as fake:
        summary, problems = run(tmp_path, fake.url, "embed_pairs", key_env="BENCH_TEST_KEY")
        auth = {s.headers.get("Authorization") for s in fake.seen if s.method == "POST"}
    assert not problems and summary is not None and auth == {f"Bearer {key}"}
    text = "".join(p.read_text() for p in tmp_path.rglob("*") if p.is_file())
    assert key not in text
    out = capsys.readouterr()
    assert key not in out.out + out.err


def test_responses_are_never_saved(tmp_path: Path) -> None:
    """Only scores.json and gates.json are written: no vector, answer, image, structure or passage text."""
    for family, name in (("vlm", "vlm_synthetic"), ("embedding", "embed_retrieval"), ("bionemo", "bio_golden")):
        with FakeNim(family) as fake:
            plan = native_plan(fake.url, name)
            summary, problems = nb_accuracy.run_set(plan, tmp_path, name)
            assert summary is not None and not problems
    files = sorted(p for p in tmp_path.rglob("*") if p.is_file())
    assert {p.name for p in files} == {"scores.json", "gates.json"} and len(files) == 6
    text = "".join(p.read_text() for p in files)
    for leaked in ("data:image", "iVBOR", "ATOM", "capital of", "MKEELL", "CC(=O)", "\"embedding\": ["):
        assert leaked not in text, leaked
    for name in ("vlm_synthetic", "embed_retrieval", "bio_golden"):
        scores = json.loads((tmp_path / "accuracy" / name / "scores.json").read_text())
        assert all(0 <= r <= 1 for r in scores["rewards"]) and scores["suite_version"]


def test_run_native_set_refuses_a_wrong_plan_id(tmp_path: Path) -> None:
    with FakeNim("embedding") as fake:
        plan = native_plan(fake.url, "embed_pairs")
        for approved in (None, "", "000000000000"):
            summary, problems = nb_native.run_native_set(plan, approved, tmp_path / "a", "embed_pairs")
            assert summary is None and problems[0]["code"] == "not_approved"
        changed = {**plan, "limits": {"embed_pairs": 3}}
        summary, problems = nb_native.run_native_set(changed, plan["plan_id"], tmp_path / "b", "embed_pairs")
        assert summary is None and problems[0]["code"] == "not_approved"
        assert fake.seen == []  # nothing was sent


def test_a_smaller_suite_is_a_prefix_with_its_own_hash(tmp_path: Path) -> None:
    with FakeNim("embedding") as fake:
        full, _ = run(tmp_path / "a", fake.url, "embed_pairs")
        small_plan = native_plan(fake.url, "embed_pairs")
        small_plan = nb_accuracy.build_plan(
            endpoint_v1=fake.url + "/v1", model="fake/model", sets=["embed_pairs"], limit=None, full=False,
            repeats=1, temperature=0.0, max_tokens=64, key_env=None, image=None, family="embedding", items=10,
        )
        small_plan["baseline"], small_plan["margin"] = None, 5.0
        small_plan["plan_id"] = nb_common.plan_id({k: v for k, v in small_plan.items() if k != "plan_id"})
        small, _ = nb_native.run_native_set(small_plan, small_plan["plan_id"], tmp_path / "b", "embed_pairs")
    assert full is not None and small is not None
    assert small["items"] == 10 and small["items_hash"] != full["items_hash"]
    assert small["rewards"] == full["rewards"][:10]


def test_the_module_sends_nothing_when_run(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as stop:
        nb_native.main([])
    assert stop.value.code == 0 and json.loads(capsys.readouterr().out)["facts"]["sends"] == "nothing"


def test_run_load_and_run_native_set_refuse_a_wrong_plan_id(tmp_path: Path) -> None:
    """Both entry points that send requests take the approved id and refuse a plan that does not hash to it."""
    from test_nb_loadgen import bio_plan

    with FakeNim("bionemo") as fake:
        bio = bio_plan(fake.url, load=1, requests=2)
        with pytest.raises(nb_loadgen.LoadgenError) as stop:
            nb_loadgen.run_load(bio, "000000000000", 1, 1, 101, ready_timeout=1)
        assert stop.value.code == "not_approved"
        native = native_plan(fake.url, "bio_golden")
        summary, problems = nb_native.run_native_set(native, "000000000000", tmp_path, "bio_golden")
        assert summary is None and problems[0]["code"] == "not_approved"
        assert fake.seen == []


class HostileNim:
    """A loopback server that answers every request with fixed bytes, then closes the connection."""

    def __init__(self, reply: bytes) -> None:
        import socket
        import threading

        self.reply = reply
        self.sock = socket.socket()
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(16)
        self.url = f"http://127.0.0.1:{self.sock.getsockname()[1]}"
        self.stop = False
        self.thread = threading.Thread(target=self.serve, daemon=True)

    def serve(self) -> None:
        while not self.stop:
            try:
                conn, _ = self.sock.accept()
            except OSError:
                return
            with conn:
                conn.settimeout(2)
                try:
                    conn.recv(65536)
                    conn.sendall(self.reply)
                except OSError:
                    pass

    def __enter__(self) -> "HostileNim":
        self.thread.start()
        return self

    def __exit__(self, *exc: Any) -> None:
        import socket

        self.stop = True
        try:
            socket.create_connection(("127.0.0.1", self.sock.getsockname()[1]), timeout=1).close()
        except OSError:
            pass
        self.sock.close()


def test_a_malformed_http_reply_is_a_failed_gate_not_a_traceback(tmp_path: Path) -> None:
    """A bad status line and a JSON body nested far too deep fail the http_ok gate, never raise."""
    deep = b"[" * 100000
    replies = {
        "status": b"NOTHTTP\r\n\r\n",
        "deep": b"HTTP/1.0 200 OK\r\nContent-Type: application/json\r\nContent-Length: %d\r\n\r\n%s"
        % (len(deep), deep),
    }
    for label, reply in replies.items():
        with HostileNim(reply) as fake:
            _s, problems = run(tmp_path / label, fake.url, "embed_pairs")
        assert problems and problems[0]["code"] == "quality_gate_failed", label
        assert gates(tmp_path / label, "embed_pairs")["http_ok"] is False


def test_the_health_probe_survives_a_server_that_does_not_speak_http() -> None:
    with HostileNim(b"NOTHTTP\r\n\r\n") as fake:
        assert nb_common.health_status(fake.url, None, timeout=2) is None
    with HostileNim(b"HTTP/1.0 200 OK\r\nContent-Length: 2\r\n\r\n[") as fake:  # a short body
        assert nb_common.health_status(fake.url, None, timeout=2) in (None, 200)


@pytest.mark.parametrize("name", sorted(nb_accuracy.NATIVE_SETS))
def test_the_smallest_allowed_suite_runs_without_raising(name: str, tmp_path: Path) -> None:
    """--items accepts MIN_ITEMS up to MAX_ITEMS; the smallest suite must be buildable (a rerank
    query draws three distractor passages from the other queries, so it needs four queries)."""
    low = nb_accuracy.MIN_ITEMS[name]
    fake_family = FAMILY_OF[name]
    kwargs: dict[str, Any] = {}
    if name == "bio_golden":
        pool = nb_loadgen.pool_for("openfold2")
        assert pool is not None
        kwargs = {"nim": pool.nim, "request_set_sha256": pool.sha256, "request_timeout_s": 30}
    with FakeNim(fake_family) as fake:
        plan = nb_accuracy.build_plan(
            endpoint_v1=fake.url + "/v1", model="fake/model", sets=[name], limit=None, full=False,
            repeats=1, temperature=0.0, max_tokens=64, key_env=None, image=None, family=fake_family,
            items=low, **kwargs,
        )
        plan["baseline"], plan["margin"] = None, 5.0
        plan["plan_id"] = nb_common.plan_id({k: v for k, v in plan.items() if k != "plan_id"})
        summary, problems = nb_native.run_native_set(plan, plan["plan_id"], tmp_path / name, name)
    assert summary is None or summary["items"] == low
    assert all(p["code"] != "tool_failed" for p in problems)


class ZeroVectorNim(FakeNim):
    """An embedding NIM whose answer has the right count and dimension, but one vector of zeros."""

    def embeddings(self, body: dict[str, Any]) -> dict[str, Any]:
        doc = super().embeddings(body)
        doc["data"][-1]["embedding"] = [0.0] * len(doc["data"][-1]["embedding"])
        return doc


@pytest.mark.parametrize("name", ["embed_pairs", "embed_retrieval"])
def test_an_all_zero_embedding_fails_the_gate_instead_of_raising(name: str, tmp_path: Path) -> None:
    with ZeroVectorNim("embedding") as fake:
        summary, problems = run(tmp_path, fake.url, name)
    assert summary is None and [p["code"] for p in problems] == ["quality_gate_failed"]
    assert "zeros" in problems[0]["message"] and "gates.json" in problems[0]["fix"]
    assert gates(tmp_path, name)["nonzero"] is False  # the gate report is current
    assert not (tmp_path / name / "scores.json").exists()


def test_nonzero_vectors_with_zero_components_are_valid(tmp_path: Path) -> None:
    with FakeNim("embedding", embed="fact") as fake:  # one axis per fact: most components are 0
        summary, problems = run(tmp_path, fake.url, "embed_pairs")
    assert not problems and summary is not None and gates(tmp_path, "embed_pairs")["nonzero"] is True


class BlankTruncatingNim(FakeNim):
    """A vision NIM that answers well on a real image and is cut off by the limit on a blank one."""

    blank: set[bytes] = set()

    def chat(self, body: dict[str, Any]) -> dict[str, Any]:
        import base64

        doc = super().chat(body)
        url = next(p["image_url"]["url"] for p in body["messages"][0]["content"] if p.get("type") == "image_url")
        if base64.b64decode(url.split(",", 1)[1]) in self.blank:
            doc["choices"][0]["finish_reason"] = "length"
        return doc


def test_a_blank_image_control_cut_off_by_the_limit_publishes_no_lift(tmp_path: Path) -> None:
    items = nb_suites.vlm_items(100)
    with BlankTruncatingNim("vlm", vlm="oracle") as fake:
        fake.blank = {nb_suites.blank_png(it["size"]) for it in items}
        summary, problems = run(tmp_path, fake.url, "vlm_synthetic")
        assert len(fake.posts_to("/v1/chat/completions")) == 200  # both arms were sent
    assert summary is None and [p["code"] for p in problems] == ["answers_truncated"]
    assert "blank-image control" in problems[0]["message"]
    assert not (tmp_path / "vlm_synthetic" / "scores.json").exists()


def test_the_image_arm_truncation_message_names_the_arm(tmp_path: Path) -> None:
    with FakeNim("vlm", vlm="truncating") as fake:
        _summary, problems = run(tmp_path, fake.url, "vlm_synthetic")
    assert "image answers" in problems[0]["message"]
    assert nb_native.truncated(nb_native.TRUNCATION_LIMIT, "image") is None


class NoMessageNim(FakeNim):
    """A vision NIM whose 200 answer has a choice with no text message."""

    shape = "empty_choice"

    def chat(self, body: dict[str, Any]) -> dict[str, Any]:
        doc = super().chat(body)
        if self.shape == "empty_choice":
            doc["choices"] = [{}]
        elif self.shape == "null_content":
            doc["choices"][0]["message"]["content"] = None
        elif self.shape == "list_content":
            doc["choices"][0]["message"]["content"] = [{"type": "text", "text": "3"}]
        return doc


def test_answer_of_returns_the_invalid_shape_for_a_choice_without_a_text_message() -> None:
    ok = {"choices": [{"message": {"content": "3"}, "finish_reason": "length"}]}
    assert nb_native.answer_of(ok) == ("3", True)
    assert nb_native.answer_of({"choices": [{"message": {"content": ""}}]}) == ("", False)  # an empty answer
    for bad in (
        {"choices": [{}]},
        {"choices": [{"message": {}}]},
        {"choices": [{"message": {"content": None}}]},
        {"choices": [{"message": {"content": ["3"]}}]},
        {"choices": [{"message": "3"}]},
    ):
        assert nb_native.answer_of(bad) is None, bad
        assert nb_native.answer_reply(bad) == ()


@pytest.mark.parametrize("shape", ["empty_choice", "null_content", "list_content"])
def test_a_200_answer_with_no_text_message_fails_the_response_gate(shape: str, tmp_path: Path) -> None:
    with NoMessageNim("vlm", vlm="oracle") as fake:
        fake.shape = shape
        summary, problems = run(tmp_path, fake.url, "vlm_synthetic")
    assert summary is None and [p["code"] for p in problems] == ["quality_gate_failed"]
    assert gates(tmp_path, "vlm_synthetic")["answered"] is False  # not scored as a wrong answer
    assert not (tmp_path / "vlm_synthetic" / "scores.json").exists()
