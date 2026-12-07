# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Tests for scripts/nb_loadgen.py: the closed-loop client for BioNeMo NIMs, against a real local server."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import nb_common  # noqa: E402
import nb_loadgen  # noqa: E402
import nb_perf  # noqa: E402
import nb_suites  # noqa: E402
from _family_fakes import Dripper, FakeNim, request_golden  # noqa: E402


def bio_plan(url: str, *, load: int = 2, requests: int = 6, model: str = "openfold2", **changes: Any) -> dict[str, Any]:
    """A BioNeMo perf plan with its plan id, as nimbench makes it (without the baseline fields)."""
    pool = nb_loadgen.pool_for(model)
    assert pool is not None
    plan = nb_perf.build_plan(
        endpoint=url,
        model=model,
        tokenizer=None,
        loads=[load],
        repeats=3,
        isl=None,
        osl=None,
        key_env=None,
        target="local",
        image=None,
        namespace=None,
        pod=None,
        family="bionemo",
        gpus=1,
        nim=pool.nim,
        request_set_sha256=pool.sha256,
        request_timeout_s=30,
        requests=requests,
    )
    plan["baseline"] = None
    plan.update(changes)
    return {**plan, "plan_id": nb_common.plan_id(plan)}


def run(plan: dict[str, Any], load: int = 2, **kwargs: Any) -> dict[str, Any]:
    return nb_loadgen.run_load(plan, plan["plan_id"], load, 1, 100 * load + 1, ready_timeout=5, **kwargs)


def test_closed_loop_count_and_concurrency() -> None:
    with FakeNim("bionemo", infer_delay=0.05) as fake:
        export = run(bio_plan(fake.url, load=3, requests=12), load=3)
        assert fake.max_inflight == 3
    assert export["schema"] == nb_loadgen.SCHEMA and export["request_count"]["avg"] == 12
    assert export["status_counts"] == {"200": 12} and export["request_error_rate"]["avg"] == 0
    assert export["request_latency"]["min"] <= export["request_latency"]["p50"] <= export["request_latency"]["max"]
    assert export["request_latency"]["min"] >= 50.0  # the fake waits 0.05 s: the unit is ms


def test_503_with_retry_after_is_shed_and_not_retried() -> None:
    with FakeNim("bionemo", shed_every=2) as fake:
        export = run(bio_plan(fake.url, load=1, requests=12), load=1)
        sent = fake.posts
    assert sent == 13  # twelve counted requests and one warm-up: a shed request is never sent again
    assert export["shed_count"]["avg"] == 6 and export["request_count"]["avg"] == 12
    assert export["request_error_rate"]["avg"] == 0 and export["status_counts"]["503"] == 6
    assert nb_loadgen.check_export(export, 12)[0] == "ok"


def test_429_is_shed_like_503_and_not_retried() -> None:
    with FakeNim("bionemo", infer_status=429) as fake:
        export = run(bio_plan(fake.url, load=1, requests=4), load=1)
        sent = fake.posts
    assert sent == 5  # four counted requests and the warm-up: nothing is sent again
    assert export["shed_count"]["avg"] == 4 and export["request_error_rate"]["avg"] == 0
    assert export["status_counts"] == {"429": 4} and "request_latency" not in export


def test_timeout() -> None:
    with FakeNim("bionemo", infer_delay=0.6) as fake:
        plan = bio_plan(fake.url, load=2, requests=2, request_timeout_s=0.2)
        export = run(plan)
    assert export["status_counts"] == {"timeout": 2} and export["request_error_rate"]["avg"] == 1.0
    assert "request_latency" not in export
    assert nb_loadgen.check_export(export, 2)[0] == "request_errors"


def test_a_reply_that_trickles_is_a_timeout_and_join_does_not_wait_for_it(monkeypatch: pytest.MonkeyPatch) -> None:
    """No single read is slow, yet the request ends at request_timeout_s and its worker is done."""
    monkeypatch.setattr(nb_loadgen, "wait_ready", lambda *_a, **_k: True)  # the health route is not the subject
    with Dripper("body") as slow:
        base = slow.url.rsplit("/v1/x", 1)[0]
        plan = bio_plan(base, load=2, requests=2, request_timeout_s=0.5)
        started = time.monotonic()
        export = run(plan)
        took = time.monotonic() - started
    assert export["status_counts"] == {"timeout": 2} and export["request_error_rate"]["avg"] == 1.0
    assert took < 5  # the warm-up and one round of two workers: about 1 s; never the 5,000 s of the body


def test_send_one_gives_up_on_a_trickling_reply_at_its_deadline() -> None:
    pool = nb_loadgen.pool_for("openfold2")
    assert pool is not None
    for where in ("body", "headers"):
        with Dripper(where) as slow:
            sample = nb_loadgen.send_one(slow.url, pool.bodies[0], None, 0.5, pool.nim)
        assert sample.outcome == "timeout" and 0.4 <= sample.seconds < 1.5, (where, sample)


def test_bad_json_is_loadgen_bad_response() -> None:
    with FakeNim("bionemo", infer_body="invalid_json") as fake:
        export = run(bio_plan(fake.url, load=1, requests=3), load=1)
    assert export["error_kinds"] == {"bad_response": 3}
    verdict, _why = nb_loadgen.check_export(export, 3)
    assert verdict == "loadgen_bad_response"


def test_a_200_body_that_breaks_the_documented_shape_is_a_bad_response() -> None:
    with FakeNim("bionemo", bio_flaw="handled_error") as fake:
        export = run(bio_plan(fake.url, load=1, requests=2), load=1)
    assert export["error_kinds"] == {"bad_response": 2}


def test_all_422_is_payload_rejected() -> None:
    with FakeNim("bionemo", infer_status=422) as fake:
        with pytest.raises(nb_loadgen.LoadgenError) as stop:
            run(bio_plan(fake.url, load=2, requests=4))
    err = stop.value
    assert err.code == "loadgen_payload_rejected" and "HTTP 422" in err.message
    assert "bogus_field" in err.message  # the field name the NIM gave
    assert "secret-text" not in err.message + err.fix  # its message text is never kept


def test_a_mix_of_rejections_and_answers_is_not_payload_rejected() -> None:
    with FakeNim("bionemo", fail_every=2) as fake:
        export = run(bio_plan(fake.url, load=1, requests=6), load=1)
    assert export["request_error_rate"]["avg"] == 0.5
    assert nb_loadgen.check_export(export, 6)[0] == "request_errors"


def test_key_never_in_the_log(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    key = "kv-9f3a7c1d5e2b4a60"
    monkeypatch.setenv("BENCH_TEST_KEY", key)
    with FakeNim("bionemo", require_key=key) as fake:
        plan = bio_plan(fake.url, load=1, requests=3, key_env="BENCH_TEST_KEY")
        result = nb_perf.run_plan(plan, tmp_path)
        auth = {s.headers.get("Authorization") for s in fake.seen if s.method == "POST"}
    assert auth == {f"Bearer {key}"}  # the NIM got the key in a header
    assert result["loads"]["1"]["repeats"] == 3 and not result["problems"]
    assert key not in "".join(p.read_text() for p in tmp_path.rglob("*") if p.is_file())
    out = capsys.readouterr()
    assert key not in out.out + out.err


def test_warm_up_is_not_counted() -> None:
    with FakeNim("bionemo") as fake:
        plan = bio_plan(fake.url, load=1, requests=4)
        assert plan["warmup_requests"] == 1
        export = run(plan, load=1)
        assert fake.posts == 5
    assert export["request_count"]["avg"] == 4


def test_export_passes_check_export() -> None:
    with FakeNim("bionemo") as fake:
        export = run(bio_plan(fake.url, load=2, requests=8))
    assert nb_perf.check_export(export, 8, "bionemo") == ("ok", "")
    assert nb_perf.check_export(export, 9, "bionemo")[0] == "tool_failed"
    assert nb_perf.check_export({**export, "schema": "other"}, 8, "bionemo")[0] == "tool_failed"
    assert nb_perf.check_export({**export, "was_cancelled": True}, 8, "bionemo")[0] == "tool_failed"
    assert nb_perf.check_export([], 8, "bionemo")[0] == "tool_failed"


def test_shed_does_not_fail_check_export() -> None:
    samples = [nb_loadgen.Sample("ok", 0.5, 200)] * 3 + [nb_loadgen.Sample("shed", 0.01, 503)] * 2
    export = nb_loadgen.export_of(samples, 2.0)
    assert export["shed_count"]["avg"] == 2 and export["request_error_rate"]["avg"] == 0
    verdict, why = nb_perf.check_export(export, 5, "bionemo")
    assert verdict == "ok" and "2 requests were shed" in why
    # when every request was shed nothing was measured
    only_shed = nb_loadgen.export_of([nb_loadgen.Sample("shed", 0.01, 429)] * 4, 1.0)
    assert nb_perf.check_export(only_shed, 4, "bionemo")[0] == "tool_failed"


def test_counting_rules_of_export_of() -> None:
    samples = [
        nb_loadgen.Sample("ok", 1.0, 200),
        nb_loadgen.Sample("ok", 3.0, 200),
        nb_loadgen.Sample("shed", 0.1, 503),
        nb_loadgen.Sample("timeout", 9.0, 0),
        nb_loadgen.Sample("error", 0.2, 500),
    ]
    doc = nb_loadgen.export_of(samples, 4.0)
    assert doc["request_count"]["avg"] == 5 and doc["shed_count"]["avg"] == 1
    assert doc["request_error_rate"]["avg"] == 2 / 5  # a timeout and a 500, never the shed one
    assert doc["request_throughput"]["avg"] == 0.5
    # milliseconds, as in an AIPerf export: 1 s and 3 s are 1000 and 3000 ms
    assert doc["request_latency"]["unit"] == "ms"
    assert doc["request_latency"]["avg"] == 2000.0 and doc["request_latency"]["max"] == 3000.0
    assert doc["request_latency"]["min"] == 1000.0


def test_pool_sha256_only_in_the_manifest() -> None:
    plan = bio_plan("http://10.0.0.5:8000")
    text = json.dumps(plan)
    pool = nb_loadgen.pool_for("openfold2")
    assert pool is not None and plan["request_set_sha256"] == pool.sha256
    for body in pool.bodies:
        assert body["sequence"] not in text  # the plan holds the hash, not the sequence
    assert len(pool.sha256) == 64
    # a changed body is another request set
    other = nb_loadgen.request_set_sha256(pool.path, [{"sequence": "MKV"}])
    assert other != pool.sha256


def test_pool_first_body_equals_the_requests_golden() -> None:
    golden = request_golden()["bionemo"]
    assert set(golden) == set(nb_loadgen.POOL_TABLE)
    for nim, entry in golden.items():
        pool = nb_loadgen.pool_for(nim)
        assert pool is not None
        assert pool.path == entry["path"] and pool.bodies[0] == entry["body"], nim
        assert len(pool.bodies) == 3 and len({json.dumps(b, sort_keys=True) for b in pool.bodies}) == 3


def test_pool_variants_are_authored_lengths() -> None:
    sequences = [b["sequence"] for b in nb_loadgen.pool_for("openfold2").bodies]  # type: ignore[union-attr]
    assert [len(s) for s in sequences] == [60, 100, 150]
    counts = [b["num_molecules"] for b in nb_loadgen.pool_for("genmol").bodies]  # type: ignore[union-attr]
    assert counts == [10, 5, 20]
    assert all(set(s) <= nb_suites.AA20 for s in sequences)  # real amino-acid letters only


@pytest.mark.parametrize(
    ("model", "nim"),
    [("openfold2", "openfold2"), ("mit/boltz2", "boltz2"), ("GenMol-2.0.0", "genmol"), ("openfold3", None), ("", None)],
)
def test_nim_name(model: str, nim: str | None) -> None:
    assert nb_loadgen.nim_name(model) == nim


def write_request_file(path: Path, doc: Any) -> str:
    path.write_text(doc if isinstance(doc, str) else json.dumps(doc))
    return str(path)


GOOD = {"path": "/generate", "requests": [{"smiles": "CCO", "max_tokens": 64, "num_molecules": 3}]}


def test_request_file_limits(tmp_path: Path) -> None:
    pool = nb_loadgen.load_request_file(write_request_file(tmp_path / "ok.json", GOOD))
    assert pool.nim == "custom" and pool.path == "/generate" and len(pool.sha256) == 64
    cases = {
        "not an object": [GOOD],
        "unknown key": {**GOOD, "note": "x"},
        "no requests": {"path": "/generate", "requests": []},
        "a body that is not an object": {"path": "/generate", "requests": ["x"]},
        "too many bodies": {"path": "/generate", "requests": [{"a": 1}] * 21},
        "not json": "{nope",
    }
    for name, doc in cases.items():
        with pytest.raises(nb_loadgen.RequestFileError):
            nb_loadgen.load_request_file(write_request_file(tmp_path / "bad.json", doc))
        assert name
    twenty = {"path": "/generate", "requests": [{"a": i} for i in range(20)]}
    assert len(nb_loadgen.load_request_file(write_request_file(tmp_path / "t.json", twenty)).bodies) == 20
    big = {"path": "/generate", "requests": [{"text": "x" * (1024 * 1024)}]}
    with pytest.raises(nb_loadgen.RequestFileError, match="1 MiB"):
        nb_loadgen.load_request_file(write_request_file(tmp_path / "big.json", big))
    with pytest.raises(nb_loadgen.RequestFileError, match="cannot be read"):
        nb_loadgen.load_request_file(str(tmp_path / "missing.json"))
    with pytest.raises(nb_loadgen.RequestFileError, match="regular file"):
        nb_loadgen.load_request_file(str(tmp_path))
    link = tmp_path / "link.json"
    link.symlink_to(tmp_path / "ok.json")
    with pytest.raises(nb_loadgen.RequestFileError, match="regular file"):
        nb_loadgen.load_request_file(str(link))


def test_a_deeply_nested_request_file_is_refused_not_a_traceback(tmp_path: Path) -> None:
    for text in ('{"path": "/generate", "requests": [' + '{"a":' * 5000 + "1" + "}" * 5000 + "]}", "[" * 100000):
        with pytest.raises(nb_loadgen.RequestFileError, match="not valid JSON|nested too deep"):
            nb_loadgen.load_request_file(write_request_file(tmp_path / "deep.json", text))
    # nested to a depth the parser accepts but the string walk does not: still a named refusal
    depth = 400
    body: Any = "x"
    for _ in range(depth):
        body = {"a": body}
    doc = {"path": "/generate", "requests": [body]}
    try:
        pool = nb_loadgen.load_request_file(write_request_file(tmp_path / "mid.json", doc))
        assert pool.nim == "custom"
    except nb_loadgen.RequestFileError as exc:
        assert "nested too deep" in str(exc) or "not valid JSON" in str(exc)


def test_request_file_accepts_max_tokens_and_refuses_a_credential_shaped_string(tmp_path: Path) -> None:
    # key NAMES are never tested: `max_tokens` is an ordinary key
    ok = {"path": "/generate", "requests": [{"max_tokens": 64, "num_tokens": 9, "token_count": 1}]}
    assert nb_loadgen.load_request_file(write_request_file(tmp_path / "a.json", ok))
    for value in ("nvapi-" + "a" * 24, "hf_" + "b" * 24, "ghp_" + "c" * 24, "Bearer " + "d" * 20):
        doc = {"path": "/generate", "requests": [{"note": {"deep": [value]}}]}
        with pytest.raises(nb_loadgen.RequestFileError, match="credential") as stop:
            nb_loadgen.load_request_file(write_request_file(tmp_path / "b.json", doc))
        assert value not in str(stop.value)


@pytest.mark.parametrize(
    "route",
    ["generate", "//evil.example/x", "/a/../b", "/./a", "/a b", "/a?x=1", "http://x/y", "/", "", "/a//b", "/../etc"],
)
def test_request_file_path_regex(route: str, tmp_path: Path) -> None:
    doc = {"path": route, "requests": [{"a": 1}]}
    with pytest.raises(nb_loadgen.RequestFileError, match="route"):
        nb_loadgen.load_request_file(write_request_file(tmp_path / "r.json", doc))


@pytest.mark.parametrize("route", ["/generate", "/biology/mit/boltz2/predict", "/v1/a.b-c_d"])
def test_request_file_good_paths(route: str, tmp_path: Path) -> None:
    doc = {"path": route, "requests": [{"a": 1}]}
    assert nb_loadgen.load_request_file(write_request_file(tmp_path / "r.json", doc)).path == route


def test_request_file_error_never_carries_the_nim_message() -> None:
    """A 4xx body is reduced to field names; the message text, which can echo the request, is dropped."""
    body = json.dumps({"detail": [{"loc": ["body", "sequence"], "msg": "bad value: MKEELL secret"}], "message": "x"}).encode()
    assert nb_common._field_names(body) == ("sequence",)
    assert nb_common._field_names(b"not json") == ()
    assert nb_common._field_names(json.dumps({"error": "boom", "a b": 1}).encode()) == ("error",)


def test_a_custom_pool_runs_through_the_same_client(tmp_path: Path) -> None:
    pool = nb_loadgen.load_request_file(write_request_file(tmp_path / "ok.json", GOOD))
    with FakeNim("bionemo", bio="genmol") as fake:
        plan = bio_plan(fake.url, load=1, requests=3, nim="custom", request_set_sha256=pool.sha256)
        export = run(plan, load=1, pool=pool)
        assert [s.path for s in fake.seen if s.method == "POST"] == ["/generate"] * 4
    assert export["request_count"]["avg"] == 3


def test_a_pool_that_is_not_the_approved_one_is_refused() -> None:
    other = nb_loadgen.pool_for("genmol")
    with FakeNim("bionemo") as fake:
        with pytest.raises(nb_loadgen.LoadgenError) as stop:
            run(bio_plan(fake.url, load=1, requests=2), load=1, pool=other)
        assert fake.posts == 0
    assert stop.value.code == "bad_input"


def test_run_load_refuses_a_wrong_plan_id() -> None:
    with FakeNim("bionemo") as fake:
        plan = bio_plan(fake.url, load=1, requests=2)
        for approved in (None, "", "000000000000", "abc"):
            with pytest.raises(nb_loadgen.LoadgenError) as stop:
                nb_loadgen.run_load(plan, approved, 1, 1, 101, ready_timeout=1)
            assert stop.value.code == "not_approved"
        changed = {**plan, "requests_per_load": {"1": 9999}}  # changed after approval
        with pytest.raises(nb_loadgen.LoadgenError):
            nb_loadgen.run_load(changed, plan["plan_id"], 1, 1, 101, ready_timeout=1)
        assert fake.seen == []  # nothing was sent, not even a health probe


def test_the_baseline_side_of_an_approved_plan_is_accepted() -> None:
    with FakeNim("bionemo") as cand, FakeNim("bionemo") as base:
        plan = bio_plan(cand.url, load=1, requests=2, baseline={"kind": "endpoint", "endpoint": base.url, "model": "openfold2", "key_env": None})
        side = {
            **plan,
            "endpoint": base.url,
            "candidate": {"endpoint": cand.url, "model": "openfold2", "key_env": None},
        }
        export = nb_loadgen.run_load(side, plan["plan_id"], 1, 1, 101, ready_timeout=5)
        assert export["request_count"]["avg"] == 2 and base.posts == 3 and cand.posts == 0
        # a baseline side that points somewhere the plan does not name is refused
        wrong = {**side, "endpoint": cand.url}
        with pytest.raises(nb_loadgen.LoadgenError):
            nb_loadgen.run_load(wrong, plan["plan_id"], 1, 1, 101, ready_timeout=5)


def test_not_ready_ends_the_run_without_load() -> None:
    short_wait = 0.1
    with FakeNim("bionemo", health=503) as fake:
        plan = bio_plan(fake.url)
        with pytest.raises(nb_loadgen.LoadgenError) as stop:
            nb_loadgen.run_load(plan, plan["plan_id"], 2, 1, 201, ready_timeout=short_wait)
        assert fake.posts == 0
    assert stop.value.code == "endpoint_unreachable"


def test_the_module_prints_help_and_sends_nothing(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as stop:
        nb_loadgen.main([])
    out = json.loads(capsys.readouterr().out)
    assert stop.value.code == 0 and out["facts"]["sends"] == "nothing"
