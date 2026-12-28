# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""verify.py ready and smoke for NeMo Retriever, BioNeMo and vision-language NIMs, against a fake
endpoint per family (see `_testkit.fake_nim`): the health route decides, each family gets the
request it documents, an honest `health_only` result, the request file, the dry run, and the one
function that sends a POST."""

from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

import endpoint_extras
import families
import nd_common as nd
import nd_contract
import nextstep
import pytest
import verify
from _testkit import assert_contract, fake_nim, make_run
from _testkit import runs_home as runs_home

pytestmark = pytest.mark.usefixtures("runs_home")

GOLDEN = json.loads((Path(__file__).resolve().parent / "fixtures" / "family-requests.json").read_text())
EMBED = "nvcr.io/nim/nvidia/nemotron-embed:2.5"
RERANK = "nvcr.io/nim/nvidia/nemotron-rerank:2.5"
OPENFOLD = "nvcr.io/nim/openfold/openfold2:2.7.0"
DIFFDOCK = "nvcr.io/nim/mit/diffdock:2.3"
VLM = "nvcr.io/nim/nvidia/nemotron-nano-12b-v2-vl:1.6.0"
BASE = {"gpus": "device=0", "port": "8000", "container_port": "8000", "name": "nim-test"}


def run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, dict[str, Any], str]:
    code = 0
    try:
        verify.main(list(argv))
    except SystemExit as exit_info:
        code = int(exit_info.code or 0)
    out = capsys.readouterr().out
    payload = json.loads(out)
    assert_contract(payload)
    return code, payload, out


def state_for(image: str, state: str = "verify", **more: Any) -> dict[str, Any]:
    return make_run({**BASE, "image": image, **more}, target="docker", state=state)


def errors_of(payload: dict[str, Any]) -> list[str]:
    return [error["code"] for error in payload["errors"]]


# --- ready ------------------------------------------------------------------------------------


def test_served_ids_three_shapes() -> None:
    for shape, expected in (("data", ["org/Fake-Model"]), ("available_models", ["org/Fake-Model"]), ("models", ["org/Fake-Model"])):
        with fake_nim("embedding", models=shape) as nim:
            assert verify.served_ids(nim.url) == (200, expected, "")
    with fake_nim("bionemo") as nim:
        status, ids, _ = verify.served_ids(nim.url)
        assert (status, ids) == (404, [])
    ids = verify.ids_from({"models": ["a", {"id": "b"}, {"name": "c"}, {"nothing": 1}, 7, ""]})
    assert ids == ["a", "b", "c"]
    assert verify.ids_from({"available_models": ["x" * 500]})[0] == "x" * 128  # clipped
    assert len(verify.ids_from({"data": [{"id": f"m{i}"} for i in range(80)]})) == 50
    assert verify.ids_from(None) == [] and verify.ids_from({"data": "x"}) == []


def test_ready_bionemo_needs_no_models(capsys: pytest.CaptureFixture[str]) -> None:
    state_for(OPENFOLD, "wait_ready")
    with fake_nim("bionemo") as nim:  # /v1/models answers 404
        code, payload, _ = run(capsys, "ready", "--url", nim.url, "--run", "run1", "--timeout", "5")
    facts = payload["facts"]
    assert code == 0 and facts["ready"] is True and facts["models"] == [] and facts["models_probe"] == "absent"
    assert (facts["family"], facts["family_source"]) == ("bionemo", "name")
    assert nd.load_state("run1")["state"] == "verify"


def test_ready_bionemo_lists_the_ids_when_the_nim_answers(capsys: pytest.CaptureFixture[str]) -> None:
    with fake_nim("bionemo", models="available_models") as nim:
        _, payload, _ = run(capsys, "ready", "--url", nim.url, "--kind", "bionemo", "--timeout", "5")
    assert payload["facts"]["models"] == ["fake"] and payload["facts"]["models_probe"] == "ok"


def test_ready_other_family_needs_only_the_health_route(capsys: pytest.CaptureFixture[str]) -> None:
    with fake_nim("bionemo") as nim:
        code, payload, _ = run(capsys, "ready", "--url", nim.url, "--kind", "other", "--timeout", "5")
        assert code == 0 and payload["facts"]["models_probe"] == "skipped"
        assert all(item["path"] != "/v1/models" for item in nim.requests)  # never asked


def test_ready_embedding_still_needs_models(capsys: pytest.CaptureFixture[str]) -> None:
    with fake_nim("embedding", models="none") as nim:
        code, payload, _ = run(capsys, "ready", "--url", nim.url, "--kind", "embedding", "--timeout", "1", "--interval", "1")
    assert code == 4 and payload["facts"]["ready"] is False and "/v1/models" in payload["facts"]["last"]
    with fake_nim("embedding", health=503) as nim:  # HTTP 200 on the health route decides
        code, payload, _ = run(capsys, "ready", "--url", nim.url, "--kind", "embedding", "--timeout", "1", "--interval", "1")
    assert code == 4 and "503" in payload["facts"]["last"]


def test_ready_judges_the_status_and_never_reads_the_health_body(capsys: pytest.CaptureFixture[str]) -> None:
    """`{"ready": true}` (retrievers) and `{"status": "ready"}` (LLM) are both just HTTP 200."""
    with fake_nim("embedding") as nim:
        code, payload, _ = run(capsys, "ready", "--url", nim.url, "--kind", "embedding", "--timeout", "5")
    assert code == 0 and payload["facts"]["health_path"] == "/v1/health/ready"


def test_ready_facts_carry_family_and_startup_seconds(capsys: pytest.CaptureFixture[str]) -> None:
    state = state_for(EMBED, "wait_ready")
    now = datetime.now(timezone.utc)
    state["history"] = [{"to": "apply", "at": (now - timedelta(seconds=100)).isoformat()},
                        {"to": "wait_ready", "at": (now - timedelta(seconds=73)).isoformat()}]  # fmt: skip
    nd.save_state(state)
    with fake_nim("embedding") as nim:
        _, payload, _ = run(capsys, "ready", "--url", nim.url, "--run", "run1", "--timeout", "5")
    facts = payload["facts"]
    assert facts["family"] == "embedding" and 73 <= facts["startup_seconds"] <= 90
    assert nd.load_state("run1")["verify"]["ready"]["startup_seconds"] == facts["startup_seconds"]


def test_profile_check_not_applicable_for_automatic(capsys: pytest.CaptureFixture[str]) -> None:
    state = state_for(EMBED, "wait_ready")
    state["handoff"] = {"profile": {"id": None, "name": None, "mode": "automatic"}, "values": {}, "files": [], "warnings": [], "pending": []}
    nd.save_state(state)
    with fake_nim("embedding") as nim:
        _, payload, _ = run(capsys, "ready", "--url", nim.url, "--run", "run1", "--timeout", "5")
    check = payload["facts"]["profile_check"]
    assert check["status"] == "not_applicable" and check["expected"] is None
    assert payload["facts"].get("warnings") == []


def test_a_pinned_bionemo_with_no_profile_field_is_not_confirmed_never_mismatch(capsys: pytest.CaptureFixture[str]) -> None:
    state = state_for(OPENFOLD, "wait_ready", model_profile="d655bc3a" + "0" * 56)
    state["handoff"] = {"profile": {"id": "d655bc3a" + "0" * 56, "name": None, "mode": "pinned"}, "values": {}, "files": [], "warnings": [], "pending": []}
    nd.save_state(state)
    with fake_nim("bionemo") as nim:
        _, payload, _ = run(capsys, "ready", "--url", nim.url, "--run", "run1", "--timeout", "5")
    assert payload["facts"]["profile_check"]["status"] == "not_confirmed"


def test_a_family_run_is_waited_out_in_chunks_of_its_budget() -> None:
    state = state_for(OPENFOLD, "wait_ready")
    assert nd_contract.startup_minutes(nd.run_inputs(state)) == (45, "default")
    assert nd_contract.chunks_for(45) == 6  # the agent makes 6 calls, not 3
    assert "--timeout 480 --interval 5" in nextstep.ready_command(state)
    facts = nextstep.budget_facts(state)
    assert facts["startup_budget_left_min"] == 45 and facts["tool_timeout_ms"] == 540_000
    assert nd.visit_cap(state, "wait_ready") == 30
    embedding = state_for(EMBED, "wait_ready")
    assert nextstep.budget_facts(embedding)["startup_budget_left_min"] == 30
    boot = state_for(EMBED, "wait_ready", startup_timeout_min="90")
    assert nextstep.budget_facts(boot)["startup_budget_left_min"] == 90  # the user's value wins


# --- smoke: embedding, ranking, BioNeMo -------------------------------------------------------


def test_smoke_embedding_posts_the_golden_body(capsys: pytest.CaptureFixture[str]) -> None:
    with fake_nim("embedding") as nim:
        code, payload, _ = run(capsys, "smoke", "--url", nim.url, "--kind", "embedding")
        (post,) = nim.posts()
    assert code == 0 and payload["next"] == "record"
    assert post["path"] == "/v1/embeddings" and post["body"] == {**GOLDEN["embedding"]["body"], "model": "org/Fake-Model"}
    facts = payload["facts"]
    assert (facts["family"], facts["api"], facts["request_path"]) == ("embedding", "openai-embeddings", "/v1/embeddings")
    assert facts["smoke_level"] == "request" and facts["smoke_checks"] == {"embedding": "pass"}
    assert facts["dimension"] == 8 and facts["verified"] is True and facts["model"] == "org/Fake-Model"


@pytest.mark.parametrize(("flaws", "reason"), [
    ({"embed": "empty"}, "empty_embedding"), ({"embed": "ragged"}, "dimension_mismatch"), ({"embed": "short"}, "batch_mismatch"),
])  # fmt: skip
def test_smoke_embedding_failures(capsys: pytest.CaptureFixture[str], flaws: dict[str, Any], reason: str) -> None:
    state_for(EMBED)
    with fake_nim("embedding", **flaws) as nim:
        code, payload, _ = run(capsys, "smoke", "--url", nim.url, "--run", "run1")
    assert code == 4 and errors_of(payload) == ["smoke_failed"] and payload["facts"]["reason"] == reason
    assert payload["facts"]["smoke_checks"] == {"embedding": "fail"} and payload["state"] == "diagnose"
    assert nd.load_state("run1")["state"] == "diagnose"


def test_smoke_embedding_server_errors(capsys: pytest.CaptureFixture[str]) -> None:
    with fake_nim("embedding", infer_status=503) as nim:
        code, payload, _ = run(capsys, "smoke", "--url", nim.url, "--kind", "embedding")
    assert code == 4 and errors_of(payload) == ["smoke_failed"] and "503" in payload["errors"][0]["message"]


def test_smoke_reranking_checks_the_permutation(capsys: pytest.CaptureFixture[str]) -> None:
    with fake_nim("reranking") as nim:
        code, payload, _ = run(capsys, "smoke", "--url", nim.url, "--kind", "reranking", "--model", "org/Fake-Model")
        (post,) = nim.posts()
    assert code == 0 and post["path"] == "/v1/ranking" and post["body"] == {**GOLDEN["reranking"]["body"], "model": "org/Fake-Model"}
    assert payload["facts"]["smoke_checks"] == {"ranking": "pass"} and "dimension" not in payload["facts"]
    for flaw in ("repeat", "missing", "nan"):
        with fake_nim("reranking", rank=flaw) as nim:
            code, payload, _ = run(capsys, "smoke", "--url", nim.url, "--kind", "reranking")
        assert code == 4 and payload["facts"]["reason"] == "ranking_invalid", flaw


def test_smoke_bionemo_openfold2_ok(capsys: pytest.CaptureFixture[str]) -> None:
    state_for(OPENFOLD)
    with fake_nim("bionemo") as nim:
        code, payload, _ = run(capsys, "smoke", "--url", nim.url, "--run", "run1")
        assert [item["path"] for item in nim.requests] == [families.REQUESTS["bionemo"]["openfold2"]["path"]]  # no /v1/models
        assert nim.posts()[0]["body"] == GOLDEN["bionemo"]["openfold2"]["body"]
    facts = payload["facts"]
    assert code == 0 and facts["smoke_checks"] == {"predict": "pass"} and facts["smoke_level"] == "request"
    assert facts["model"] == "openfold2" and facts["family"] == "bionemo" and facts["api"] == "bionemo-rest"
    assert not any("public page" in line for line in facts["warnings"])  # the request was run live on 2.5.0


def test_smoke_model_is_the_short_name_for_bionemo(capsys: pytest.CaptureFixture[str]) -> None:
    state_for(OPENFOLD)
    with fake_nim("bionemo") as nim:
        run(capsys, "smoke", "--url", nim.url, "--run", "run1", "--model", "ignored-label")
    assert nd.load_state("run1")["verify"]["smoke"]["model"] == "openfold2"
    assert endpoint_extras.fields_for(nd.load_state("run1"))["nim_name"] == "openfold/openfold2"


@pytest.mark.parametrize("flaw", ["handled_error", "no_structure", "failed_status"])
def test_smoke_bionemo_handled_error_fails(capsys: pytest.CaptureFixture[str], flaw: str) -> None:
    state_for(OPENFOLD)
    with fake_nim("bionemo", bio=flaw) as nim:
        code, payload, _ = run(capsys, "smoke", "--url", nim.url, "--run", "run1")
    assert code == 4 and errors_of(payload) == ["smoke_failed"]
    assert payload["facts"]["reason"] in ("prediction_failed", "prediction_empty")


def test_smoke_bionemo_without_request_is_health_only_with_the_warning(capsys: pytest.CaptureFixture[str]) -> None:
    state_for(DIFFDOCK)
    with fake_nim("bionemo") as nim:
        code, payload, _ = run(capsys, "smoke", "--url", nim.url, "--run", "run1")
        assert nim.posts() == []  # nothing is invented
    facts = payload["facts"]
    assert code == 0 and payload["ok"] is True and payload["next"] == "ask_user"
    assert facts["smoke_level"] == "health_only" and facts["verified"] is False and facts["reason"] == "smoke_unavailable"
    assert facts["warnings"][0].startswith("SMOKE NOT RUN") and "ready but not tested" in facts["question"]
    assert facts["next_command"] == "" and "record run1 --result ok" in facts["then_command"]
    stored = nd.load_state("run1")
    assert stored["state"] == "verify"  # not advanced to record until the user says yes
    extras = endpoint_extras.fields_for(stored)
    assert extras["verified"] is False and extras["smoke_level"] == "health_only" and extras["request_path"] is None


def test_health_only_smoke_asks_the_user_and_is_not_verified(capsys: pytest.CaptureFixture[str]) -> None:
    state_for("nvcr.io/nim/nvidia/parakeet-ctc-1.1b-asr:1.0")
    with fake_nim("bionemo") as nim:
        code, payload, _ = run(capsys, "smoke", "--url", nim.url, "--run", "run1")
    assert code == 0 and payload["facts"]["smoke_level"] == "health_only" and payload["facts"]["family"] == "other"
    with fake_nim("bionemo", health=503) as nim:  # the health route must answer 200 even then
        code, payload, _ = run(capsys, "smoke", "--url", nim.url, "--run", "run1")
    assert code == 4 and errors_of(payload) == ["smoke_failed"]


def test_smoke_kind_comes_from_the_run(capsys: pytest.CaptureFixture[str]) -> None:
    state_for(EMBED)
    with fake_nim("embedding") as nim:
        _, payload, _ = run(capsys, "smoke", "--url", nim.url, "--run", "run1")
        assert nim.posts()[0]["path"] == "/v1/embeddings"
    assert payload["facts"]["family"] == "embedding"
    state_for(RERANK, run_id="run2") if False else None  # the run id is fixed by make_run: one run per test
    with fake_nim("reranking") as nim:
        _, payload, _ = run(capsys, "smoke", "--url", nim.url, "--run", "run1", "--kind", "reranking")  # --kind wins
        assert nim.posts()[0]["path"] == "/v1/ranking"


def test_smoke_wrong_route_is_404_or_405(capsys: pytest.CaptureFixture[str]) -> None:
    state_for(EMBED)
    with fake_nim("reranking") as nim:  # an embedding request to a reranking NIM: 404
        code, payload, _ = run(capsys, "smoke", "--url", nim.url, "--run", "run1", "--model", "org/Fake-Model")
    assert code == 4 and errors_of(payload) == ["wrong_route"] and "pass --kind or set family" in payload["errors"][0]["fix"]
    with fake_nim("embedding", infer_status=405) as nim:
        code, payload, _ = run(capsys, "smoke", "--url", nim.url, "--kind", "embedding")
    assert code == 4 and errors_of(payload) == ["wrong_route"]


# --- smoke: the request file ------------------------------------------------------------------


def write_request(tmp_path: Path, body: dict[str, Any], path: str = "/biology/mit/diffdock/generate", **more: Any) -> str:
    target = tmp_path / "request.json"
    target.write_text(json.dumps({"path": path, "body": body, **more}))
    return str(target)


def test_smoke_request_file_is_never_printed(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    sentence = "a private sentence the user wrote"
    state_for(DIFFDOCK)
    request = write_request(tmp_path, {"ligand": sentence, "max_tokens": 4}, path=families.REQUESTS["bionemo"]["openfold2"]["path"])
    with fake_nim("bionemo", infer_status=422, error_text="echo " + sentence) as nim:
        code, payload, out = run(capsys, "smoke", "--url", nim.url, "--run", "run1", "--request-file", request)
        assert [item["method"] for item in nim.posts()] == ["POST"]
    assert code == 4 and errors_of(payload) == ["smoke_failed"]
    assert sentence not in out and sentence not in json.dumps(nd.load_state("run1"))  # not printed, not stored
    facts = payload["facts"]
    assert facts["status"] == 422 and "body" in facts["error_fields"] and "sequence" in facts["error_fields"]
    assert facts["content_type"].startswith("application/json")
    assert facts["request_file"]["basename"] == "request.json" and len(facts["request_file"]["sha256"]) == 64


def test_smoke_request_file_passes_for_a_nim_with_no_documented_request(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    state_for(DIFFDOCK)
    request = write_request(tmp_path, {"x": 1}, path="/biology/openfold/openfold2/predict-structure-from-msa-and-template")
    with fake_nim("bionemo") as nim:
        code, payload, _ = run(capsys, "smoke", "--url", nim.url, "--run", "run1", "--request-file", request)
        assert nim.posts()[0]["body"] == {"x": 1}
    assert code == 0 and payload["facts"]["smoke_level"] == "request" and payload["facts"]["verified"] is True
    assert payload["facts"]["smoke_checks"] == {"predict": "pass"}


def test_smoke_request_file_invalid_stops_before_any_request(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    secret = "ghp_" + "q" * 24
    bad = write_request(tmp_path, {"note": secret})
    with fake_nim("bionemo") as nim:
        code, payload, out = run(capsys, "smoke", "--url", nim.url, "--kind", "bionemo", "--request-file", bad)
        assert nim.requests == []
    assert code == 2 and errors_of(payload) == ["request_file_invalid"] and secret not in out
    code, payload, _ = run(capsys, "smoke", "--url", "http://127.0.0.1:9", "--kind", "bionemo", "--request-file", str(tmp_path / "nope.json"))
    assert code == 2 and errors_of(payload) == ["request_file_invalid"]


# --- smoke: a vision-language NIM -------------------------------------------------------------


def test_smoke_vlm_text_image_twin_pass(capsys: pytest.CaptureFixture[str]) -> None:
    state_for(VLM, family="vlm")
    with fake_nim("vlm") as nim:
        code, payload, _ = run(capsys, "smoke", "--url", nim.url, "--run", "run1")
        bodies = [item["body"] for item in nim.posts()]
    assert code == 0 and len(bodies) == 3
    assert bodies[0]["max_tokens"] == 1 and isinstance(bodies[1]["messages"][0]["content"], list)
    assert isinstance(bodies[2]["messages"][0]["content"], str)
    facts = payload["facts"]
    assert facts["smoke_level"] == "image" and facts["smoke_checks"] == {"text": "pass", "image": "pass"}
    assert facts["verified"] is True and facts["warnings"] == [] and facts["model"] == "org/Fake-Model"
    extras = endpoint_extras.fields_for(nd.load_state("run1"))
    assert extras["modalities"] == ["text", "image"] and extras["smoke_level"] == "image"


def test_smoke_vlm_image_400_is_image_input_failed(capsys: pytest.CaptureFixture[str]) -> None:
    state_for(VLM, family="vlm")  # the user said it is a VLM: the image check is required
    with fake_nim("vlm", vlm="text_only_400") as nim:
        code, payload, _ = run(capsys, "smoke", "--url", nim.url, "--run", "run1")
    assert code == 4 and errors_of(payload) == ["image_input_failed"]
    assert "text only" in payload["errors"][0]["message"] and "--text-only" in payload["errors"][0]["fix"]
    assert payload["facts"]["smoke_checks"] == {"text": "pass", "image": "fail"}
    assert nd.load_state("run1")["state"] == "diagnose"


def test_smoke_vlm_prompt_tokens_must_grow(capsys: pytest.CaptureFixture[str]) -> None:
    with fake_nim("vlm", vlm="no_growth") as nim:
        code, payload, _ = run(capsys, "smoke", "--url", nim.url, "--kind", "vlm")
    assert code == 4 and errors_of(payload) == ["image_input_failed"] and "did not add prompt tokens" in payload["errors"][0]["message"]


def test_smoke_vlm_without_usage_is_not_verified_but_not_a_failure(capsys: pytest.CaptureFixture[str]) -> None:
    with fake_nim("vlm", vlm="no_usage") as nim:
        code, payload, _ = run(capsys, "smoke", "--url", nim.url, "--kind", "vlm")
    facts = payload["facts"]
    assert code == 0 and facts["smoke_level"] == "request" and facts["verified"] is False
    assert any("IMAGE INPUT NOT VERIFIED" in line and "token counts" in line for line in facts["warnings"])


def test_smoke_vlm_text_only_flag(capsys: pytest.CaptureFixture[str]) -> None:
    state_for(VLM, family="vlm")
    with fake_nim("vlm", vlm="text_only_400") as nim:
        code, payload, _ = run(capsys, "smoke", "--url", nim.url, "--run", "run1", "--text-only")
        assert len(nim.posts()) == 1
    facts = payload["facts"]
    assert code == 0 and facts["smoke_level"] == "request" and facts["smoke_checks"] == {"text": "pass", "image": "not_run"}
    assert "IMAGE INPUT NOT VERIFIED: only the text request was sent." in facts["warnings"] and facts["verified"] is False


def test_guessed_vlm_image_failure_is_a_warning_and_a_user_vlm_failure_is_an_error(capsys: pytest.CaptureFixture[str]) -> None:
    state_for(VLM)  # no family input: guessed from the image name
    with fake_nim("vlm", vlm="text_only_400") as nim:
        code, payload, _ = run(capsys, "smoke", "--url", nim.url, "--run", "run1")
    assert code == 0 and payload["facts"]["smoke_level"] == "request" and payload["facts"]["smoke_checks"]["image"] == "fail"
    assert any("guessed from the image name" in line for line in payload["facts"]["warnings"])
    with fake_nim("vlm", vlm="text_only_400") as nim:  # the same NIM, told by --kind: an error
        code, payload, _ = run(capsys, "smoke", "--url", nim.url, "--kind", "vlm")
    assert code == 4 and errors_of(payload) == ["image_input_failed"]


def test_a_plain_chat_smoke_is_unchanged_for_an_llm(capsys: pytest.CaptureFixture[str]) -> None:
    state_for("nvcr.io/nim/meta/llama-3.1-8b-instruct:1.8")
    with fake_nim("llm") as nim:
        code, payload, _ = run(capsys, "smoke", "--url", nim.url, "--run", "run1")
        assert len(nim.posts()) == 1 and nim.posts()[0]["body"]["max_tokens"] == 1
    assert code == 0 and "smoke_level" not in payload["facts"] and payload["facts"]["finish_reason"] == "length"


# --- smoke: --dry-run -------------------------------------------------------------------------


def test_smoke_dry_run_sends_nothing(capsys: pytest.CaptureFixture[str]) -> None:
    dead = "http://127.0.0.1:9"  # nothing listens: a dry run needs no endpoint
    code, payload, _ = run(capsys, "smoke", "--url", dead, "--kind", "reranking", "--model", "org/R", "--dry-run")
    facts = payload["facts"]
    assert code == 0 and payload["ok"] is True and facts["dry_run"] is True and facts["sent"] is False
    (planned,) = facts["requests"]
    assert (planned["method"], planned["path"]) == ("POST", "/v1/ranking")
    assert planned["body_shape"]["passages"] == "list of 3" and planned["body_shape"]["query"] == "object"
    assert facts["model"] == "org/R" and "nothing was sent" in facts["note"]
    code, payload, _ = run(capsys, "smoke", "--url", dead, "--kind", "vlm", "--dry-run")
    steps = payload["facts"]["requests"]
    assert [item["step"] for item in steps] == ["text", "image", "twin"] and steps[1]["image_bytes"] > 100
    assert "MODEL" in payload["facts"]["model"]
    code, payload, _ = run(capsys, "smoke", "--url", dead, "--kind", "embedding", "--dry-run")
    assert payload["facts"]["requests"][0]["path"] == "/v1/embeddings" and code == 0
    code, payload, _ = run(capsys, "smoke", "--url", dead, "--kind", "llm", "--dry-run")
    assert payload["facts"]["requests"][0]["path"] == "/v1/chat/completions"
    code, payload, _ = run(capsys, "smoke", "--url", dead, "--kind", "other", "--dry-run")
    assert payload["facts"]["requests"] == [] and payload["facts"]["health_only"] is True


def test_smoke_dry_run_from_a_run_stores_nothing(capsys: pytest.CaptureFixture[str]) -> None:
    state_for(OPENFOLD)
    code, payload, _ = run(capsys, "smoke", "--url", "http://127.0.0.1:9", "--run", "run1", "--dry-run")
    assert code == 0 and payload["facts"]["requests"][0]["body_shape"]["selected_models"] == "list of 1"
    assert "verify" not in nd.load_state("run1") and nd.load_state("run1")["state"] == "verify"


def test_a_verified_family_run_publishes_the_endpoint_file_and_a_dry_run_leaves_it(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The endpoint file names the url that ready and smoke both checked, so a family smoke saves
    that url like the chat smoke does; a later dry run sends nothing and leaves the run and the file."""
    import nimdeploy

    state_for(EMBED, "apply")
    with fake_nim("embedding") as nim:
        run(capsys, "ready", "--url", nim.url, "--run", "run1", "--timeout", "5")
        run(capsys, "smoke", "--url", nim.url, "--run", "run1")
        assert nd.load_state("run1")["verify"]["smoke"]["url"] == nim.url
        with pytest.raises(SystemExit):
            nimdeploy.main(["record", "run1", "--result", "ok"])
        facts = json.loads(capsys.readouterr().out)["facts"]
        data = json.loads(Path(facts["endpoint_file"]).read_text())
        assert data["endpoint"] == nim.url and data["model"] == "org/Fake-Model" and data["result"] == "ok"
        sent = len(nim.posts())
        code, _, _ = run(capsys, "smoke", "--url", nim.url, "--run", "run1", "--dry-run")
        assert code == 0 and len(nim.posts()) == sent
    assert Path(facts["endpoint_file"]).is_file() and nd.load_state("run1")["state"] == "done"


def test_smoke_dry_run_with_a_request_file_shows_key_names_only(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    sentence = "text that stays private"
    request = write_request(tmp_path, {"ligand": sentence})
    code, payload, out = run(capsys, "smoke", "--url", "http://127.0.0.1:9", "--kind", "bionemo", "--request-file", request, "--dry-run")
    assert code == 0 and payload["facts"]["requests"][0]["body_keys"] == ["ligand"] and sentence not in out


def test_smoke_result_never_stores_a_large_body(capsys: pytest.CaptureFixture[str]) -> None:
    state_for(OPENFOLD)
    with fake_nim("bionemo", pad=3_000_000) as nim:
        code, payload, out = run(capsys, "smoke", "--url", nim.url, "--run", "run1")
    assert code == 0 and len(out) < 4000
    stored = (nd.run_dir("run1") / "state.json").read_text()
    assert len(stored) < 8000 and "AAAAAAAA" not in stored


# --- post_json --------------------------------------------------------------------------------


class Recorder(BaseHTTPRequestHandler):
    seen: list[str] = []

    def do_POST(self) -> None:
        type(self).seen.append(self.path)
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        data = b"{}"
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args: Any) -> None:
        return


def test_post_json_ignores_proxy_env_for_loopback(monkeypatch: pytest.MonkeyPatch) -> None:
    """A proxy variable that points at a closed port must not swallow a loopback POST."""
    for name in ("http_proxy", "HTTP_PROXY", "https_proxy", "HTTPS_PROXY", "all_proxy", "ALL_PROXY"):
        monkeypatch.setenv(name, "http://127.0.0.1:9")
    monkeypatch.delenv("no_proxy", raising=False)
    monkeypatch.delenv("NO_PROXY", raising=False)
    with fake_nim("embedding") as nim:
        status, payload, detail, kind = verify.post_json(nim.url + "/v1/embeddings", {"input": ["a"], "model": "m"})
    assert status == 200 and payload["data"] and detail == "" and kind.startswith("application/json")


def test_post_json_uses_the_proxy_for_a_remote_url(monkeypatch: pytest.MonkeyPatch) -> None:
    Recorder.seen = []
    server = HTTPServer(("127.0.0.1", 0), Recorder)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        monkeypatch.setenv("http_proxy", f"http://127.0.0.1:{server.server_address[1]}")
        monkeypatch.delenv("no_proxy", raising=False)
        monkeypatch.delenv("NO_PROXY", raising=False)
        status, _, _, _ = verify.post_json("http://10.0.0.77:8000/v1/x", {"a": 1})
    finally:
        server.shutdown()
        server.server_close()
    assert status == 200 and Recorder.seen == ["http://10.0.0.77:8000/v1/x"]  # sent through the proxy


def test_post_json_refuses_redirects(capsys: pytest.CaptureFixture[str]) -> None:
    with fake_nim("embedding", redirect=True) as nim:
        status, payload, detail, _ = verify.post_json(nim.url + "/v1/embeddings", {"a": 1})
        assert (status, payload, detail) == (302, None, "redirect refused")
        assert [item["path"] for item in nim.requests] == ["/v1/embeddings"]  # /elsewhere was never requested
        code, result, _ = run(capsys, "smoke", "--url", nim.url, "--kind", "embedding", "--model", "org/Fake-Model")
    assert code == 4 and "redirect refused" in result["errors"][0]["message"]


def test_post_json_refuses_userinfo_and_other_schemes() -> None:
    for url in ("http://user:pw@127.0.0.1:9/x", "file:///etc/hostname", "ftp://127.0.0.1/x"):
        status, payload, detail, _ = verify.post_json(url, {})
        assert (status, payload) == (0, None) and "pw" not in detail and url not in detail, url
    assert verify.post_json("http://[::1", {})[2] == "endpoint URL could not be parsed"


def test_post_json_sends_the_key_only_from_the_named_variable(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []

    class Handler(Recorder):
        def do_POST(self) -> None:
            seen.append(self.headers.get("Authorization", ""))
            super().do_POST()

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("NIM_TEST_KEY", "k" * 12)
    try:
        url = f"http://127.0.0.1:{server.server_address[1]}/x"
        verify.post_json(url, {}, "NIM_TEST_KEY")
        verify.post_json(url, {}, None)
        verify.post_json(url, {}, "NOT_SET_ANYWHERE")
    finally:
        server.shutdown()
        server.server_close()
    assert seen == ["Bearer " + "k" * 12, "", ""]


def test_only_one_function_sends_a_post() -> None:
    source = (Path(verify.__file__)).read_text()
    assert source.count('method="POST"') == 1 and "data=json.dumps" not in source.replace('data=json.dumps(body).encode()', "")
    assert os.path.basename(verify.__file__) == "verify.py"
