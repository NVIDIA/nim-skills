# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Fixes found by the review of the non-LLM family support: a 200 answer that is not JSON, a
request file that hides a credential deep inside, inputs that a chat NIM run drops, the one served
id that replaces the asked one, and the smaller findings (loopback names, the HF token of a family
run, mount paths, the record of a smoke level, triage and refusal texts)."""

from __future__ import annotations

import json
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Iterator

import families
import nd_common as nd
import nextstep
import pytest
import runners.docker as docker
import validate
import verify
from _testkit import fake_nim, make_run
from _testkit import runs_home as runs_home
from test_family_verify import errors_of, run, state_for
from test_nimdeploy import call

pytestmark = pytest.mark.usefixtures("runs_home")

BASE: dict[str, Any] = {"run_id": "r1", "gpus": "device=3", "port": 18090, "container_port": 8000, "name": "nim-test"}
LLM = "nvcr.io/nim/meta/llama-3.1-8b-instruct:1.8"
EMBED = "nvcr.io/nim/nvidia/nemotron-embed:2.5"
OPENFOLD = "nvcr.io/nim/openfold/openfold2:2.7.0"


@contextmanager
def text_server(body: bytes = b"OK", content_type: str = "text/plain") -> Iterator[str]:
    """A server that answers 200 with a body that is not JSON on every GET and POST."""

    class Handler(BaseHTTPRequestHandler):
        def reply(self) -> None:
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            self.reply()

        def do_POST(self) -> None:
            self.rfile.read(int(self.headers.get("Content-Length") or 0))
            self.reply()

        def log_message(self, *_args: Any) -> None:
            return

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(5)


# --- M1: HTTP 200 decides, whatever the body is ---------------------------------------------------


@pytest.mark.parametrize("body", [b"OK", b"", b"{not json", b"<html>ready</html>"])
def test_a_200_health_answer_that_is_not_json_is_ready(capsys: pytest.CaptureFixture[str], body: bytes) -> None:
    with text_server(body) as url:
        assert verify.get_json(url + "/v1/health/ready")[0] == 200
        code, payload, _ = run(capsys, "ready", "--url", url, "--kind", "other", "--timeout", "3")
    assert code == 0 and payload["facts"]["ready"] is True


def test_the_reader_keeps_the_status_and_says_only_that_the_body_is_not_json() -> None:
    with text_server(b"plain text") as url:
        assert verify.get_json(url + "/x") == (200, None, verify.NOT_JSON)
        status, parsed, detail, kind = verify.post_json(url + "/x", {"a": 1})
    assert (status, parsed, detail) == (200, None, verify.NOT_JSON) and kind.startswith("text/plain")


def test_a_typed_family_whose_answer_is_not_json_fails_as_a_bad_answer_not_as_unreachable(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with text_server(b"not json") as url:
        code, payload, _ = run(capsys, "smoke", "--url", url, "--kind", "embedding", "--model", "m", "--timeout", "3")
    assert code == 4 and errors_of(payload) == ["smoke_failed"]
    assert "answered 200 but bad_response" in payload["errors"][0]["message"]
    assert payload["facts"]["status"] == 200


def test_health_only_smoke_of_an_other_nim_with_a_text_health_route(capsys: pytest.CaptureFixture[str]) -> None:
    with text_server(b"OK") as url:
        code, payload, _ = run(capsys, "smoke", "--url", url, "--kind", "other", "--timeout", "3")
    assert code == 0 and payload["facts"]["smoke_level"] == "health_only"


@pytest.mark.parametrize("body", [b"ATOM  1  N  MET A", b""])
def test_a_request_file_route_may_answer_text_and_the_warning_says_what_was_checked(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], body: bytes
) -> None:
    file = tmp_path / "req.json"
    file.write_text(json.dumps({"path": "/predict", "body": {"seq": "MKV"}}))
    with text_server(body, "chemical/x-pdb") as url:
        code, payload, _ = run(capsys, "smoke", "--url", url, "--kind", "other", "--request-file", str(file))
    facts = payload["facts"]
    assert code == 0 and facts["smoke_level"] == "request" and facts["answer"] == "not_json"
    assert any("only HTTP 200 was checked" in line for line in facts["warnings"])
    assert "ATOM" not in json.dumps(payload)  # the answer is never stored or shown


# --- M2: the request file credential check has no depth to hide at -----------------------------


def nested(depth: int, leaf: Any) -> Any:
    node = leaf
    for _ in range(depth):
        node = [node]
    return node


def write_request(tmp_path: Path, body: Any, name: str = "r.json") -> str:
    path = tmp_path / name
    path.write_text(json.dumps({"path": "/predict", "body": body}))
    return str(path)


@pytest.mark.parametrize("depth", [3, 31, 33, 200])
def test_a_token_at_any_depth_is_refused(tmp_path: Path, depth: int) -> None:
    path = write_request(tmp_path, {"x": nested(depth, "hf_" + "y" * 34)})
    with pytest.raises(nd.ModelInputError) as raised:
        families.check_request_file(path)
    assert raised.value.code == "request_file_invalid" and "hf_" not in str(raised.value)


def test_a_body_nested_deeper_than_the_limit_is_refused_without_any_token(tmp_path: Path) -> None:
    with pytest.raises(nd.ModelInputError, match="nested deeper than 32"):
        families.check_request_file(write_request(tmp_path, {"x": nested(40, "fine")}))
    assert families.check_request_file(write_request(tmp_path, {"x": nested(30, "fine")}, "ok.json"))["body"]


def test_a_file_of_100000_brackets_is_a_request_file_error_and_one_json_object(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "deep.json"
    path.write_text("[" * 100_000)
    with pytest.raises(nd.ModelInputError) as raised:
        families.check_request_file(str(path))
    assert raised.value.code == "request_file_invalid"
    code, payload, _ = run(capsys, "smoke", "--url", "http://127.0.0.1:9", "--kind", "other", "--request-file", str(path), "--dry-run")
    assert code == 2 and errors_of(payload) == ["request_file_invalid"]


def test_ordinary_words_are_not_credentials(tmp_path: Path) -> None:
    body = {"text": ["task-oriented-dialog", "the bearer of bad news", "ask-me-anything-please"], "n": 1}
    assert families.check_request_file(write_request(tmp_path, body))["body"] == body
    for bad in ("Authorization: Bearer abcdefgh1234", "Bearer abcdefgh1234", "sk-abcdefgh1234", "nvapi-abc"):
        with pytest.raises(nd.ModelInputError):
            families.check_request_file(write_request(tmp_path, {"h": bad}, "bad.json"))


# --- M3: an input the plan does not use is never silent -------------------------------------------


def test_bind_address_is_honored_for_a_chat_nim_and_the_default_is_unchanged() -> None:
    text = docker.render_text({**BASE, "image": LLM, "bind_address": "127.0.0.1"})
    assert "-p 127.0.0.1:18090:8000" in text
    assert "-p 0.0.0.0:18090:8000" in docker.render_text({**BASE, "image": LLM, "bind_address": "0.0.0.0"})
    assert "-p 18090:8000" in docker.render_text({**BASE, "image": LLM})
    with pytest.raises(nd.RenderError):
        docker.render_text({**BASE, "image": LLM, "bind_address": "10.0.0.9"})


def test_inputs_only_a_non_llm_family_uses_are_warned_for_a_chat_nim() -> None:
    inputs = {"image": LLM, "engine_model_name": "x/y", "weights_dir": "/data/w", "precision": "fp16", "bind_address": "127.0.0.1"}
    lines = families.ignored_inputs(inputs)
    assert [line.split(" ")[0] for line in lines] == ["engine_model_name", "precision", "weights_dir"]
    assert all("ignored for a llm NIM" in line and "set family=" in line for line in lines)
    assert families.ignored_inputs({"image": LLM}) == []
    assert families.ignored_inputs({"image": EMBED, "engine_model_name": "x/y"}) == []  # used by this family
    assert families.ignored_inputs({"image": EMBED, "output_dir": "/data/o"}) == [
        "output_dir is ignored for a embedding NIM: it has no output folder"
    ]
    free = {"image": "nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.7", "model_path": "hf://o/m", "precision": "fp16"}
    assert "ignored for a model-free NIM" in families.ignored_inputs(free)[0]


def test_validate_and_the_approval_summary_show_the_ignored_inputs() -> None:
    state = make_run({**BASE, "image": LLM, "engine_model_name": "x/y"}, target="docker", state="approve")
    errors, warnings = validate.family_checks(state, nd.run_inputs(state))
    assert errors == [] and any(line.startswith("engine_model_name is ignored") for line in warnings)
    summary = nextstep.approval_summary(state)
    assert any(line.startswith("engine_model_name is ignored") for line in summary["warnings"])
    assert "`warnings`" in summary["instruction"]
    plain = make_run({**BASE, "image": LLM}, target="docker", state="approve", run_id="r2")
    assert "warnings" not in nextstep.approval_summary(plain)  # a plain run keeps its summary


# --- M4: the one served id never replaces the asked one without saying so -------------------------


def test_a_chat_smoke_that_used_another_id_says_so(capsys: pytest.CaptureFixture[str]) -> None:
    with fake_nim("llm") as nim:
        code, payload, _ = run(capsys, "smoke", "--url", nim.url, "--kind", "llm", "--model", "org/Other")
    facts = payload["facts"]
    assert code == 0 and facts["model"] == "org/Fake-Model"
    assert len(facts["warnings"]) == 1 and facts["warnings"][0].startswith("MODEL ID SWITCHED")
    assert "'org/Other'" in facts["warnings"][0] and "'org/Fake-Model'" in facts["warnings"][0]
    with fake_nim("llm") as nim:
        _, payload, _ = run(capsys, "smoke", "--url", nim.url, "--kind", "llm", "--model", "org/Fake-Model")
    assert "warnings" not in payload["facts"]


def test_a_vlm_smoke_that_used_another_id_says_so(capsys: pytest.CaptureFixture[str]) -> None:
    with fake_nim("vlm") as nim:
        code, payload, _ = run(capsys, "smoke", "--url", nim.url, "--kind", "vlm", "--model", "org/Other")
    warnings = payload["facts"]["warnings"]
    assert code == 0 and warnings[0].startswith("MODEL ID SWITCHED") and payload["facts"]["model"] == "org/Fake-Model"


# --- m1 pass_hf_token on a family run ----------------------------------------------------------


def test_pass_hf_token_on_a_bionemo_run_passes_the_name_it_demands() -> None:
    text = docker.render_text({**BASE, "image": OPENFOLD, "pass_hf_token": "yes"})
    assert ': "${HF_TOKEN:?' in text and "-e HF_TOKEN" in text
    assert "HF_TOKEN" not in docker.render_text({**BASE, "image": OPENFOLD})


def test_pass_hf_token_on_a_native_retriever_names_it_once() -> None:
    text = docker.render_text({**BASE, "image": EMBED, "pass_hf_token": "yes"})
    assert "for key in HF_TOKEN NGC_API_KEY" in text or "for key in NGC_API_KEY HF_TOKEN" in text
    assert text.count(': "${HF_TOKEN:?') == 0 and "-e HF_TOKEN" not in text  # the any_of group picks it


# --- m2 loopback ------------------------------------------------------------------------------


@pytest.mark.parametrize("host,expected", [
    ("localhost", True), ("127.0.0.1", True), ("127.1.2.3", True), ("::1", True),
    ("127.evil.example.com", False), ("127.0.0.1.nip.io", False), ("10.0.0.9", False), ("::", False),
    ("", False), (None, False),
])
def test_is_loopback_is_an_address_test(host: str | None, expected: bool) -> None:
    assert verify.is_loopback(host) is expected


# --- m5 colon in a mount path -----------------------------------------------------------------


@pytest.mark.parametrize("field,image", [("weights_dir", EMBED), ("output_dir", "nvcr.io/nim/mit/boltz2:1.10.0")])
def test_a_mount_folder_with_a_colon_is_refused(field: str, image: str) -> None:
    with pytest.raises(nd.ModelInputError, match="colon"):
        docker.render_text({**BASE, "image": image, field: "/data/w:/etc"})


# --- m6 the record keeps the smoke level ------------------------------------------------------


def test_record_keeps_how_far_the_smoke_went(capsys: pytest.CaptureFixture[str]) -> None:
    state = state_for(OPENFOLD, "verify")
    state["verify"] = {"smoke": {"smoke_level": "health_only", "verified": False}}
    nd.save_state(state)
    assert call(capsys, "record", "run1", "--result", "ok")[0] == 0
    entries = [json.loads(line) for line in (nd.runs_root() / "runs.jsonl").read_text().splitlines()]
    assert entries[-1]["smoke_level"] == "health_only" and entries[-1]["verified"] is False


def test_record_of_a_plain_run_is_unchanged(capsys: pytest.CaptureFixture[str]) -> None:
    make_run({**BASE, "image": LLM}, target="docker", state="verify")
    assert call(capsys, "record", "run1", "--result", "ok")[0] == 0
    entry = json.loads((nd.runs_root() / "runs.jsonl").read_text().splitlines()[-1])
    assert "smoke_level" not in entry and "verified" not in entry


# --- m3 triage, m9 refusal texts ------------------------------------------------------------------


def triage(line: str) -> list[str]:
    rules = json.loads((Path(verify.__file__).parent / "log-triage.json").read_text())
    import re

    hits = [rule["id"] for rule in rules if re.search(rule["pattern"], line)]
    return hits


def test_a_permission_error_under_the_workspace_matches_the_bio_rule_not_nothing() -> None:
    line = "PermissionError: [Errno 13] Permission denied: '/opt/nim/workspace/model_store'"
    assert triage(line) == ["bio-workspace-permission"]
    assert triage("PermissionError: [Errno 13] Permission denied: '/opt/nim/workspace'") == ["bio-workspace-permission"]
    assert triage("PermissionError: [Errno 13] Permission denied: '/opt/nim/.cache/x'") == ["cache-permission"]


def test_the_refusals_read_well_and_say_how_to_override_a_wrong_guess() -> None:
    code, message, fix = families.refusal("embedding", "helm", "name")  # type: ignore[misc]
    assert "an embedding NIM" in message and "set family=llm" in fix
    _, message, fix = families.refusal("bionemo", "helm", "input")  # type: ignore[misc]
    assert "a bionemo NIM" in message and "set family=llm" not in fix  # the user said it themselves
    _, _, fix = families.refusal("reranking", "nim-operator", "label")  # type: ignore[misc]
    assert "set family=llm" in fix and "label" in fix


def test_an_embedding_smoke_that_used_another_id_says_so(capsys: pytest.CaptureFixture[str]) -> None:
    with fake_nim("embedding") as nim:
        code, payload, _ = run(capsys, "smoke", "--url", nim.url, "--kind", "embedding", "--model", "org/Other")
    warnings = payload["facts"]["warnings"]
    assert code == 0 and warnings[0].startswith("MODEL ID SWITCHED") and payload["facts"]["model"] == "org/Fake-Model"
