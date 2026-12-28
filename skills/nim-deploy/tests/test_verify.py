# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Tests for scripts/verify.py against a local fake NIM endpoint, plus log triage."""

from __future__ import annotations

import json
import os
import secrets
import shutil
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from secrets import token_hex
from typing import Any

import nd_common as nd
import pytest
import verify
from _testkit import (
    DOCKER_VALUES,
    FAKE_HF,
    K8S_VALUES,
    assert_contract,
    fake_tool,
    make_run,
    run_cli,
)
from _testkit import runs_home as runs_home

pytestmark = pytest.mark.usefixtures("runs_home")

MAIL = "admin" + "@" + "example.org"  # built at run time: no address in the repository
MODELS = {"data": [{"id": "meta/llama-3.1-8b-instruct"}]}
CHAT = {"choices": [{"finish_reason": "length", "message": {"content": "OK"}}]}


@contextmanager
def endpoint(routes: dict[str, Any]) -> Iterator[str]:
    """A local server; each path answers (status, JSON body) in order, then repeats the last."""
    calls: dict[str, int] = {}

    class Handler(BaseHTTPRequestHandler):
        def respond(self) -> None:
            self.rfile.read(int(self.headers.get("Content-Length") or 0))
            answers = routes.get(self.path)
            if answers is None:
                status, body = 404, {"error": "not found"}
            else:
                index = calls.get(self.path, 0)
                calls[self.path] = index + 1
                status, body = answers[min(index, len(answers) - 1)]
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = respond

        def log_message(self, *args: Any) -> None:
            return

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()


def run(
    capsys: pytest.CaptureFixture[str], *argv: str, forbidden_output: str | None = None
) -> tuple[int, dict[str, Any]]:
    code = 0
    try:
        verify.main(list(argv))
    except SystemExit as exit_info:
        code = int(exit_info.code or 0)
    captured = capsys.readouterr()
    if forbidden_output is not None:
        assert forbidden_output not in captured.out
        assert forbidden_output not in captured.err
    payload = json.loads(captured.out)
    assert_contract(payload)
    return code, payload


@pytest.mark.parametrize("kind", ["file", "ftp-with-userinfo"])
def test_get_json_checks_only_http_and_https(monkeypatch: pytest.MonkeyPatch, kind: str) -> None:
    password = token_hex(8)  # generated, so the source holds no credential-like value
    url = {"file": "file:///etc/hostname", "ftp-with-userinfo": f"ftp://u:{password}@x/v1/models"}[
        kind
    ]

    def never(*_a: Any, **_k: Any) -> Any:
        raise AssertionError("urlopen must not be called for a non-http(s) URL")

    monkeypatch.setattr(verify.urllib.request, "urlopen", never)
    status, body, detail = verify.get_json(url)
    assert (status, body) == (0, None)
    assert "only http and https" in detail
    assert password not in detail and url not in detail


@pytest.mark.parametrize("host", ["[::1", "exa\uff0fmple.com"])  # unclosed bracket, U+FF0F
def test_get_json_reports_a_malformed_url_without_its_credentials(host: str) -> None:
    password = token_hex(8)  # generated, so the source holds no credential-like value
    status, body, detail = verify.get_json(f"http://user:{password}@{host}/v1/models")
    assert (status, body) == (0, None)
    assert detail == "endpoint URL could not be parsed"
    assert password not in detail


@pytest.mark.parametrize("suffix", ["?access_token=", "#"])
def test_verification_refuses_query_or_fragment_without_disclosing_it(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, suffix: str,
) -> None:
    secret = token_hex(12)

    def never_probe(*_args: Any) -> Any:
        pytest.fail("Verification must reject this URL before probing it")

    monkeypatch.setattr(verify, "get_json", never_probe)
    code, payload = run(
        capsys, "ready", "--url", "http://nim.example.test" + suffix + secret,
        forbidden_output=secret,
    )
    assert (code, payload["errors"][0]["code"]) == (nd.EXIT_INPUT, "bad_input")


def test_ready_waits_through_503_then_reads_models(capsys: pytest.CaptureFixture[str]) -> None:
    routes = {
        "/v1/health/ready": [(503, {}), (503, {}), (200, {"status": "ready"})],
        "/v1/models": [(200, MODELS)],
    }
    with endpoint(routes) as url:
        code, payload = run(capsys, "ready", "--url", url, "--interval", "0.01", "--timeout", "5")
    assert code == 0 and payload["next"] == "verify"
    assert payload["facts"]["polls"] == 3
    assert payload["facts"]["models"] == ["meta/llama-3.1-8b-instruct"]
    assert payload["facts"]["health_path"] == "/v1/health/ready"


def test_ready_prints_served_ids_and_error_bodies_clipped_and_scrubbed(capsys: pytest.CaptureFixture[str]) -> None:
    secret = "hf_" + "a" * 30  # a credential shape, built at run time
    hostile = "org/m\x1b[31m" + "x" * 300
    routes = {
        "/v1/health/ready": [(200, {})],
        "/v1/models": [(200, {"data": [{"id": hostile}, {"id": secret}]})],
    }
    with endpoint(routes) as url:
        code, payload = run(capsys, "ready", "--url", url, "--interval", "0.01", "--timeout", "5")
        _, smoke = run(capsys, "smoke", "--url", url)
    shown = payload["facts"]["models"]
    assert code == 0 and all(len(item) <= 128 and "\x1b" not in item for item in shown)
    assert secret not in json.dumps(payload) and secret not in json.dumps(smoke)
    assert smoke["errors"][0]["code"] == "model_ambiguous"
    assert all(len(item) <= 128 for item in smoke["facts"]["served_models"])
    with endpoint({"/v1/health/ready": [(500, {"detail": secret})]}) as url:
        _, failed = run(capsys, "ready", "--url", url, "--interval", "0.01", "--timeout", "0.05")
    assert secret not in json.dumps(failed) and len(failed["facts"]["last"]) <= 300


def test_ready_falls_back_to_health_on_404(capsys: pytest.CaptureFixture[str]) -> None:
    routes = {"/health": [(200, {"status": "healthy"})], "/v1/models": [(200, MODELS)]}
    with endpoint(routes) as url:
        code, payload = run(capsys, "ready", "--url", url, "--interval", "0.01", "--timeout", "5")
    assert (code, payload["facts"]["health_path"]) == (0, "/health")


def test_ready_with_an_explicit_health_path(capsys: pytest.CaptureFixture[str]) -> None:
    with endpoint({"/custom": [(200, {})], "/v1/models": [(200, MODELS)]}) as url:
        args = ("ready", "--url", url, "--health-path", "custom", "--interval", "0.01")
        code, payload = run(capsys, *args)
    assert (code, payload["facts"]["health_path"]) == (0, "/custom")


def test_ready_needs_models_not_just_health(capsys: pytest.CaptureFixture[str]) -> None:
    routes = {"/v1/health/ready": [(200, {})], "/v1/models": [(200, {"data": []})]}
    with endpoint(routes) as url:
        args = ("ready", "--url", url, "--interval", "0.01", "--timeout", "0.1")
        code, payload = run(capsys, *args)
    assert code == 4 and payload["facts"]["ready"] is False
    assert "/v1/models" in payload["facts"]["last"]


def test_ready_timeout_moves_the_run_to_diagnose(capsys: pytest.CaptureFixture[str]) -> None:
    make_run(K8S_VALUES, state="apply")
    with endpoint({"/v1/health/ready": [(503, {})]}) as url:
        args = ("ready", "--url", url, "--interval", "0.01", "--timeout", "0.1", "--run", "run1")
        code, payload = run(capsys, *args)
    assert (code, payload["state"], payload["next"]) == (4, "diagnose", "diagnose")
    assert payload["errors"][0]["code"] == "not_ready"
    assert "triage" in payload["facts"]["next_command"]
    assert nd.load_state("run1")["state"] == "diagnose"


def test_ready_success_advances_wait_ready_then_verify(capsys: pytest.CaptureFixture[str]) -> None:
    make_run(K8S_VALUES, state="apply")
    routes = {"/v1/health/ready": [(200, {})], "/v1/models": [(200, MODELS)]}
    with endpoint(routes) as url:
        code, payload = run(capsys, "ready", "--url", url, "--run", "run1")
    assert (code, payload["state"]) == (0, "verify")
    assert nd.load_state("run1")["verify"]["ready"]["ready"] is True


def test_ready_unreachable_endpoint_times_out(capsys: pytest.CaptureFixture[str]) -> None:
    args = ("ready", "--url", "http://127.0.0.1:9", "--interval", "0.01", "--timeout", "0.05")
    code, payload = run(capsys, *args)
    assert code == 4 and payload["errors"][0]["code"] == "not_ready"


def test_smoke_passes_and_points_at_record(capsys: pytest.CaptureFixture[str]) -> None:
    make_run({**K8S_VALUES, "model": "meta/llama-3.1-8b-instruct"}, state="verify")
    routes = {"/v1/models": [(200, MODELS)], "/v1/chat/completions": [(200, CHAT)]}
    with endpoint(routes) as url:
        code, payload = run(capsys, "smoke", "--url", url, "--run", "run1")
    assert (code, payload["next"]) == (0, "record")
    assert payload["facts"]["model"] == "meta/llama-3.1-8b-instruct"
    assert "record run1 --result ok" in payload["facts"]["next_command"]


def test_smoke_uses_the_single_served_id_when_the_name_is_not_served(
    capsys: pytest.CaptureFixture[str],
) -> None:
    routes = {"/v1/models": [(200, MODELS)], "/v1/chat/completions": [(200, CHAT)]}
    with endpoint(routes) as url:
        code, payload = run(capsys, "smoke", "--url", url, "--model", "Other/Name")
    assert (code, payload["facts"]["model"]) == (0, "meta/llama-3.1-8b-instruct")


def test_smoke_warns_when_it_switches_to_the_one_served_id(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The model the run asks for is not the one served: the test runs on the served id, and the
    result names both ids so the report cannot pass it off as the requested model."""
    routes = {"/v1/models": [(200, MODELS)], "/v1/chat/completions": [(200, CHAT)]}
    with endpoint(routes) as url:
        code, payload = run(capsys, "smoke", "--url", url, "--model", "Other/Name")
    assert code == 0
    warning = " ".join(payload["facts"]["warnings"])
    assert "Other/Name" in warning and "meta/llama-3.1-8b-instruct" in warning
    assert "SWITCHED" in warning
    for model in ("meta/llama-3.1-8b-instruct", None):  # the asked id served, or none asked
        extra = ("--model", model) if model else ()
        with endpoint(routes) as url:
            _, payload = run(capsys, "smoke", "--url", url, *extra)
        assert "warnings" not in payload["facts"], model


def test_smoke_with_several_served_ids_asks_the_user(capsys: pytest.CaptureFixture[str]) -> None:
    models = {"data": [{"id": "a"}, {"id": "b"}]}
    with endpoint({"/v1/models": [(200, models)]}) as url:
        code, payload = run(capsys, "smoke", "--url", url, "--model", "c")
    assert (code, payload["next"], payload["errors"][0]["code"]) == (
        3,
        "ask_user",
        "model_ambiguous",
    )
    assert payload["facts"]["served_models"] == ["a", "b"]


def test_a_new_smoke_attempt_clears_the_earlier_result(capsys: pytest.CaptureFixture[str]) -> None:
    make_run({**K8S_VALUES, "model": "m1"}, state="verify")
    state = nd.load_state("run1")
    state["verify"] = {"smoke": {"model": "m1", "url": "http://localhost:8000"}}
    nd.save_state(state)
    models = {"data": [{"id": "m2"}, {"id": "m3"}]}
    with endpoint({"/v1/models": [(200, models)]}) as url:
        code, payload = run(capsys, "smoke", "--url", url, "--run", "run1")
    assert (code, payload["errors"][0]["code"]) == (3, "model_ambiguous")
    assert "smoke" not in nd.load_state("run1")["verify"]


def test_smoke_failure_moves_to_diagnose(capsys: pytest.CaptureFixture[str]) -> None:
    make_run({**K8S_VALUES, "model": "meta/llama-3.1-8b-instruct"}, state="verify")
    routes = {"/v1/models": [(200, MODELS)], "/v1/chat/completions": [(500, {"error": "boom"})]}
    with endpoint(routes) as url:
        code, payload = run(capsys, "smoke", "--url", url, "--run", "run1")
    assert (code, payload["state"], payload["errors"][0]["code"]) == (4, "diagnose", "smoke_failed")
    assert payload["facts"]["url"] == url
    assert nd.load_state("run1")["verify"]["smoke"]["url"] == url


@pytest.mark.parametrize("command", ["ready", "smoke"])
def test_a_url_with_credentials_is_refused_without_echoing_them(
    capsys: pytest.CaptureFixture[str], command: str
) -> None:
    secret = secrets.token_hex(8)
    for url in (f"http://user:{secret}@localhost:8000", f"http://user:{secret}@[::1"):
        code, payload = run(capsys, command, "--url", url, forbidden_output=secret)
        assert (code, payload["errors"][0]["code"]) == (2, "bad_input")
        assert secret not in json.dumps(payload)


@pytest.mark.parametrize("command", ["ready", "smoke"])
def test_delayed_verification_cannot_replace_diagnosis(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, command: str
) -> None:
    make_run(DOCKER_VALUES, target="docker", state="verify" if command == "smoke" else "wait_ready")

    def probe(url: str, *_args: Any) -> tuple[int, Any, str]:
        if url.endswith("/v1/models"):
            return 200, MODELS, ""
        if url.endswith(("/v1/chat/completions", "/v1/health/ready")):
            nd.transition(nd.load_state("run1"), "diagnose")
        return 200, CHAT, ""

    monkeypatch.setattr(verify, "get_json", probe)
    code, result = run(capsys, command, "--url", "http://localhost:8000", "--run", "run1")
    assert (code, result["errors"][0]["code"]) == (3, "verification_superseded")
    assert nd.load_state("run1")["state"] == "diagnose"


# --- triage ---------------------------------------------------------------------------------

SAMPLES = {
    "cuda-oom": "torch.OutOfMemoryError: CUDA out of memory. Tried to allocate 2.00 GiB",
    "ngc-401": "requests.exceptions.HTTPError: 401 Unauthorized for url https://api.ngc.nvidia.com",
    "no-gpu": 'docker: could not select device driver "" with capabilities: [[gpu]]',
    "profile-not-found": "ERROR: No compatible profile found for this system",
    "port-in-use": "docker: Error: Bind for 0.0.0.0:8000 failed: port is already allocated",
    "hf-token": "huggingface_hub.errors.GatedRepoError: Cannot access gated repo",
    "image-pull-backoff": "Back-off pulling image: ImagePullBackOff",
    "insufficient-gpu": "0/3 nodes are available: 3 Insufficient nvidia.com/gpu.",
    "shm-too-small": "RuntimeError: unable to allocate shared memory (shm)  Bus error",
    # model-free rules: hand-cut single lines, never a recorded traceback
    "hf-model-access": "Error generating profile from repo_ids: ['hf://org/model:main'] error: "
    "Authentication error: The requested operation requires authentication",
    "unsupported-architecture": "ValueError: Model architectures ['FooForCausalLM'] are not supported",
    "kv-cache-too-small": "ValueError: The model's max seq len (40960) is larger than the maximum "
    "number of tokens that can be stored in KV cache (9216)",
    "cache-permission": "PermissionError: [Errno 13] Permission denied: '/opt/nim/.cache/x'",
    "disk-full": "OSError: [Errno 28] No space left on device",
    "tp-gpu-mismatch": "Value error, World size (4) is larger than the number of available GPUs "
    "(1) in this node",
    "model-path-missing": "Error downloading manifest: No such file or directory (os error 2)",
    "model-source-creds": "botocore.exceptions.NoCredentialsError: Unable to locate credentials",
    "gpu-memory-busy": "ValueError: Free memory on device cuda:0 (9.39/93.09 GiB) on startup is "
    "less than desired GPU memory utilization (0.92, 85.64 GiB)",
    "engine-arg-unrecognized": "error: unrecognized arguments: --max_model_len",
    "stale-cache-manifest": "Not falling back to the cached manifest: its key shows it was generated "
    "for another model or backend",
    # non-LLM rules: hand-cut single lines
    "retriever-weights-credential": "Error: resolve model path: MODEL_PATH=/model/embed is not "
    "populated and downloading org/Example-Embed requires HF_TOKEN or NGC_API_KEY",
    "bio-workspace-permission": "PermissionError: [Errno 13] Permission denied: '/opt/nim/workspace'",
    "ngc-weights-auth": "ManifestDownloadError: Error downloading manifest: Authentication Error",
    "first-start-still-building": "INFO registered 5 alphafold2 pTM models",
}
# Lines that look close to a model-free rule and must not match it.
NEGATIVE_SAMPLES = {
    "hf-model-access": "INFO Authentication succeeded for the registry",
    "unsupported-architecture": "INFO Model architecture Qwen3ForCausalLM is supported",
    "kv-cache-too-small": "INFO KV cache size: 120,000 tokens",
    "cache-permission": "INFO cache folder /opt/nim/.cache is writable",
    "disk-full": "INFO 120 GB free on the cache volume",
    "tp-gpu-mismatch": "INFO tensor parallel size 1 on 1 GPU",
    "model-path-missing": "INFO read config.json from /models/m",
    "model-source-creds": "INFO source is a local folder, no credentials needed",
    "gpu-memory-busy": "INFO Free memory on device cuda:0 (80.1/93.09 GiB) is enough",
    "shm-too-small": "INFO /dev/shm is 16g",
    "engine-arg-unrecognized": "INFO all arguments recognized",
    "stale-cache-manifest": "INFO reusing the cached manifest for this model",
    "retriever-weights-credential": "INFO model path /model/embed is populated",
    "bio-workspace-permission": "INFO workspace folder /opt/nim/workspace is writable",
    "ngc-weights-auth": "INFO downloading the manifest with the NGC key",
    "first-start-still-building": "INFO registered 5 request handlers",
}


def test_every_triage_rule_has_a_sample_that_matches_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rules = json.loads(verify.TRIAGE_RULES.read_text())
    assert {rule["id"] for rule in rules} == set(SAMPLES)
    for rule_id, line in SAMPLES.items():
        log = tmp_path / f"{rule_id}.log"
        log.write_text(f"INFO starting\n{line}\nINFO done\n")
        code, payload = run(capsys, "triage", "--log", str(log))
        assert code == 0 and payload["next"] == "ask_user"
        assert rule_id in [m["id"] for m in payload["facts"]["matches"]], rule_id
        match = next(m for m in payload["facts"]["matches"] if m["id"] == rule_id)
        assert match["fix"] and match["meaning"]


def test_a_triage_rule_does_not_match_its_negative_sample(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    for rule_id, line in NEGATIVE_SAMPLES.items():
        log = tmp_path / f"neg-{rule_id}.log"
        log.write_text(f"{line}\n")
        _, payload = run(capsys, "triage", "--log", str(log))
        assert rule_id not in [m["id"] for m in payload["facts"]["matches"]], rule_id


def test_no_triage_fix_asks_for_a_pasted_secret() -> None:
    for rule in json.loads(verify.TRIAGE_RULES.read_text()):
        assert "paste" not in rule["fix"].lower(), rule["id"]
        assert rule["meaning"] and rule["pattern"]


def test_triage_lines_are_scrubbed(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    log = tmp_path / "x.log"
    log.write_text(f"OSError: [Errno 28] No space left on device {FAKE_HF} {MAIL}\n")
    _, payload = run(capsys, "triage", "--log", str(log))
    line = payload["facts"]["matches"][0]["line"]
    assert FAKE_HF not in line and MAIL not in line


def test_triage_without_a_match_shows_the_log_tail(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    log = tmp_path / "x.log"
    log.write_text("\n".join(f"line {i}" for i in range(50)))
    _, payload = run(capsys, "triage", "--log", str(log))
    assert payload["facts"]["matches"] == [] and payload["facts"]["tail"][-1] == "line 49"


def test_triage_moves_a_run_to_diagnose(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    make_run(DOCKER_VALUES, target="docker", state="wait_ready")
    log = tmp_path / "x.log"
    log.write_text(SAMPLES["cuda-oom"])
    _, payload = run(capsys, "triage", "--log", str(log), "--run", "run1")
    assert payload["state"] == "diagnose"
    assert nd.load_state("run1")["verify"]["triage"] == {"matches": ["cuda-oom"]}


def put_on_path(monkeypatch: pytest.MonkeyPatch, folder: Path) -> None:
    monkeypatch.setenv("PATH", f"{folder}{os.pathsep}{os.environ['PATH']}")


def test_triage_docker_reads_container_logs(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    fake_tool(tmp_path / "bin", "docker", 'echo "$@" >&2; echo "CUDA out of memory"')
    put_on_path(monkeypatch, tmp_path / "bin")
    _, payload = run(capsys, "triage", "--docker", "nim-llama")
    assert [m["id"] for m in payload["facts"]["matches"]] == ["cuda-oom"]


def test_triage_k8s_carries_context_and_namespace(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    log = tmp_path / "calls"
    fake_tool(tmp_path / "bin", "kubectl", f'echo "$@" >> {log}; echo ImagePullBackOff')
    put_on_path(monkeypatch, tmp_path / "bin")
    _, payload = run(capsys, "triage", "--k8s", "ns1/pod-a", "--context", "ctx1")
    assert "image-pull-backoff" in [m["id"] for m in payload["facts"]["matches"]]
    calls = log.read_text().splitlines()
    assert len(calls) == 2 and all("--context ctx1 -n ns1" in call for call in calls)


def test_triage_reports_a_failed_docker_logs_instead_of_a_clean_triage(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    fake_tool(tmp_path / "bin", "docker", 'echo "Error: No such container: $3" >&2; exit 1')
    put_on_path(monkeypatch, tmp_path / "bin")
    code, payload = run(capsys, "triage", "--docker", "gone")
    assert (code, payload["ok"], payload["errors"][0]["code"]) == (4, False, "logs_unavailable")
    assert "No such container" in payload["errors"][0]["message"]


def test_triage_k8s_fails_only_when_no_command_collected_anything(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    fake_tool(tmp_path / "bin", "kubectl", 'echo "Error from server (NotFound)" >&2; exit 1')
    put_on_path(monkeypatch, tmp_path / "bin")
    code, payload = run(capsys, "triage", "--k8s", "ns1/pod-a", "--context", "ctx1")
    assert (code, payload["errors"][0]["code"]) == (4, "logs_unavailable")
    body = 'if [ "$1" = logs ]; then echo "logs refused" >&2; exit 1; fi; echo ImagePullBackOff'
    fake_tool(tmp_path / "bin", "kubectl", body)
    code, payload = run(capsys, "triage", "--k8s", "ns1/pod-a", "--context", "ctx1")
    assert code == 0
    assert [m["id"] for m in payload["facts"]["matches"]] == ["image-pull-backoff"]


def test_triage_k8s_requires_a_context(capsys: pytest.CaptureFixture[str]) -> None:
    code, payload = run(capsys, "triage", "--k8s", "ns1/pod-a")
    assert (code, payload["errors"][0]["code"]) == (2, "bad_input")


def test_triage_reports_missing_tools_and_files(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(shutil, "which", lambda name: None)
    code, payload = run(capsys, "triage", "--docker", "x")
    assert (code, payload["errors"][0]["code"]) == (4, "logs_unavailable")
    code, payload = run(capsys, "triage", "--log", "/nonexistent/file.log")
    assert (code, payload["errors"][0]["code"]) == (4, "logs_unavailable")


def test_cli_contract_for_usage_errors() -> None:
    code, payload = run_cli("verify.py", "smoke")
    assert (code, payload["errors"][0]["code"]) == (2, "bad_input")


# --- the pinned profile (GET /v1/metadata) -----------------------------------------------------

PINNED = "092ed4213624e774d24cdaf84e3b6222839bab2008a21d3c214ab46626366f90"


def pinned_run() -> None:
    state = make_run({**K8S_VALUES, "model_profile": PINNED}, state="apply")
    state["handoff"] = {"profile": {"id": PINNED, "name": "vllm-fp8-tp1-pp1"}}
    nd.save_state(state)


def ready_with_metadata(
    capsys: pytest.CaptureFixture[str], metadata: list[tuple[int, Any]] | None
) -> tuple[int, dict[str, Any]]:
    routes: dict[str, Any] = {"/v1/health/ready": [(200, {})], "/v1/models": [(200, MODELS)]}
    if metadata is not None:
        routes["/v1/metadata"] = metadata
    with endpoint(routes) as url:
        return run(capsys, "ready", "--url", url, "--run", "run1")


@pytest.mark.parametrize(
    "body",
    [
        {"modelInfo": [{"shortName": "llama"}], "activeProfile": {"id": PINNED}},
        {"selected_profile": PINNED, "profiles": [{"profile_id": "other"}]},
        {"assetInfo": {"profile_name": "vllm-fp8-tp1-pp1"}},
    ],
)
def test_ready_confirms_the_pinned_profile(
    capsys: pytest.CaptureFixture[str], body: dict[str, Any]
) -> None:
    pinned_run()
    code, payload = ready_with_metadata(capsys, [(200, body)])
    assert (code, payload["state"]) == (0, "verify")
    assert payload["facts"]["profile_check"]["status"] == "confirmed"
    assert payload["facts"]["warnings"] == []


def test_ready_fails_when_the_server_runs_another_profile(
    capsys: pytest.CaptureFixture[str],
) -> None:
    pinned_run()
    code, payload = ready_with_metadata(capsys, [(200, {"profile": {"id": "f" * 64}})])
    assert (code, payload["state"], payload["next"]) == (4, "diagnose", "diagnose")
    error = payload["errors"][0]
    assert error["code"] == "profile_mismatch"
    assert PINNED in error["message"] and "f" * 64 in error["message"]
    assert "Never drop model_profile" in error["fix"]
    assert nd.load_state("run1")["state"] == "diagnose"


@pytest.mark.parametrize("list_key", ["profiles", "available_profiles", "supportedProfiles"])
def test_ready_does_not_confirm_from_the_list_of_available_profiles(
    capsys: pytest.CaptureFixture[str], list_key: str
) -> None:
    pinned_run()
    other = "e" * 64
    body = {"activeProfile": other, list_key: [{"profile_id": PINNED}]}
    code, payload = ready_with_metadata(capsys, [(200, body)])
    check = payload["facts"]["profile_check"]
    assert (code, check["status"], check["found"]) == (4, "mismatch", [other])
    assert payload["errors"][0]["code"] == "profile_mismatch"


def test_ready_does_not_confirm_by_name_when_another_id_is_reported(
    capsys: pytest.CaptureFixture[str],
) -> None:
    pinned_run()
    body = {"profile": {"id": "f" * 64, "name": "vllm-fp8-tp1-pp1"}}  # same coarse name, other id
    code, payload = ready_with_metadata(capsys, [(200, body)])
    assert (code, payload["state"]) == (4, "diagnose")
    assert payload["errors"][0]["code"] == "profile_mismatch"


def test_ready_confirms_by_name_only_when_no_id_is_reported(
    capsys: pytest.CaptureFixture[str],
) -> None:
    pinned_run()
    code, payload = ready_with_metadata(capsys, [(200, {"profile_name": "vllm-fp8-tp1-pp1"})])
    check = payload["facts"]["profile_check"]
    assert (code, check["status"]) == (0, "confirmed")
    assert "by name only" in check["detail"]


@pytest.mark.parametrize("handoff_name", [None, "vllm-bf16-tp1-pp1"])
def test_a_name_only_report_without_a_matching_name_is_not_confirmed(
    capsys: pytest.CaptureFixture[str], handoff_name: str | None
) -> None:
    pinned_run()
    state = nd.load_state("run1")
    if handoff_name is None:
        del state["handoff"]  # model_profile typed in with `set`, no handoff
    else:
        state["handoff"]["profile"]["name"] = handoff_name
    nd.save_state(state)
    code, payload = ready_with_metadata(capsys, [(200, {"profile_name": "vllm-fp8-tp1-pp1"})])
    check = payload["facts"]["profile_check"]
    assert (code, payload["state"], check["status"]) == (0, "verify", "not_confirmed")
    assert "cannot match the pinned id" in check["detail"]


@pytest.mark.parametrize(
    ("metadata", "detail"),
    [
        (None, "GET /v1/metadata -> 404"),
        ([(200, {"modelInfo": [{"shortName": "llama"}], "profiles": [PINNED]})], "no profile"),
    ],
)
def test_an_unconfirmed_profile_is_a_visible_warning(
    capsys: pytest.CaptureFixture[str], metadata: Any, detail: str
) -> None:
    pinned_run()
    code, payload = ready_with_metadata(capsys, metadata)
    assert (code, payload["state"]) == (0, "verify")
    check = payload["facts"]["profile_check"]
    assert check["status"] == "not_confirmed" and detail in check["detail"]
    assert payload["facts"]["warnings"][0].startswith("PROFILE NOT CONFIRMED")
    routes = {"/v1/models": [(200, MODELS)], "/v1/chat/completions": [(200, CHAT)]}
    with endpoint(routes) as url:  # the smoke result repeats it for the final report
        code, payload = run(capsys, "smoke", "--url", url, "--run", "run1")
    assert code == 0 and payload["facts"]["warnings"][0].startswith("PROFILE NOT CONFIRMED")


def test_a_run_without_a_pinned_profile_skips_the_check(
    capsys: pytest.CaptureFixture[str],
) -> None:
    make_run(K8S_VALUES, state="apply")
    code, payload = ready_with_metadata(capsys, None)
    assert code == 0 and "profile_check" not in payload["facts"]


def record_ok(capsys: pytest.CaptureFixture[str]) -> dict[str, Any]:
    import nimdeploy

    with pytest.raises(SystemExit):
        nimdeploy.main(["record", "run1", "--result", "ok"])
    return dict(json.loads(capsys.readouterr().out)["facts"])


def test_ready_then_smoke_on_the_same_url_gives_the_endpoint_file(
    capsys: pytest.CaptureFixture[str],
) -> None:
    make_run(DOCKER_VALUES, "docker", state="apply")
    routes = {
        "/v1/health/ready": [(200, {})],
        "/v1/models": [(200, MODELS)],
        "/v1/chat/completions": [(200, CHAT)],
    }
    with endpoint(routes) as url:
        run(capsys, "ready", "--url", url, "--run", "run1")
        run(capsys, "smoke", "--url", url, "--run", "run1")
    facts = record_ok(capsys)
    data = json.loads(Path(facts["endpoint_file"]).read_text())
    assert (data["endpoint"], data["model"]) == (url, "meta/llama-3.1-8b-instruct")


def test_a_smoke_check_of_another_url_gives_no_endpoint_file(
    capsys: pytest.CaptureFixture[str],
) -> None:
    make_run(DOCKER_VALUES, "docker", state="apply")
    routes = {
        "/v1/health/ready": [(200, {})],
        "/v1/models": [(200, MODELS)],
        "/v1/chat/completions": [(200, CHAT)],
    }
    with endpoint(routes) as ready_url, endpoint(routes) as other_url:
        run(capsys, "ready", "--url", ready_url, "--run", "run1")
        run(capsys, "smoke", "--url", other_url, "--run", "run1")
    facts = record_ok(capsys)
    assert facts["endpoint_file"] is None
    assert "another URL" in facts["endpoint_file_skipped"]


def test_a_new_ready_check_clears_an_earlier_smoke_result(
    capsys: pytest.CaptureFixture[str],
) -> None:
    state = make_run(DOCKER_VALUES, "docker", state="apply")
    state["verify"] = {"smoke": {"model": "meta/llama-3.1-8b-instruct", "url": "http://x"}}
    nd.save_state(state)
    routes = {"/v1/health/ready": [(200, {})], "/v1/models": [(200, MODELS)]}
    with endpoint(routes) as url:
        run(capsys, "ready", "--url", url, "--run", "run1")
    assert "smoke" not in nd.load_state("run1")["verify"]


def test_ready_recheck_blocks_publication_using_prior_readiness(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch,
) -> None:
    make_run(K8S_VALUES, state="apply")
    url = "http://nim.example.test"
    rechecking = False

    def get_json(path: str, *_args: Any) -> tuple[int, dict[str, Any], str]:
        if path.endswith("/v1/models"):
            return 200, MODELS, ""
        if path.endswith("/v1/chat/completions"):
            return 200, CHAT, ""
        if path.endswith("/v1/health/ready"):
            if rechecking:
                code, _ = run(capsys, "smoke", "--url", url, "--run", "run1")
                assert code == 0
                assert record_ok(capsys)["endpoint_file"] is None
                return 503, {}, ""
            return 200, {}, ""
        return 404, {}, ""

    monkeypatch.setattr(verify, "get_json", get_json)
    args = ("ready", "--url", url, "--run", "run1", "--timeout", "0")
    code, _ = run(capsys, *args)
    assert code == 0
    rechecking = True
    code, _ = run(capsys, *args)
    assert code != 0
    assert not (nd.run_dir("run1") / nd.ENDPOINT_FILE).exists()


def test_ready_recheck_withdraws_and_republishes_handoff(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch,
) -> None:
    make_run(K8S_VALUES, state="apply")
    routes = {
        "/v1/health/ready": [(200, {})],
        "/v1/models": [(200, MODELS)],
        "/v1/chat/completions": [(200, CHAT)],
    }
    original_get_json = verify.get_json
    with endpoint(routes) as url:
        ready = ("ready", "--url", url, "--run", "run1")
        smoke = ("smoke", "--url", url, "--run", "run1")
        run(capsys, *ready)
        run(capsys, *smoke)
        path = Path(record_ok(capsys)["endpoint_file"])
        assert path.is_file()

        def get_json(*args: Any, **kwargs: Any) -> Any:
            assert not path.exists()
            return original_get_json(*args, **kwargs)

        monkeypatch.setattr(verify, "get_json", get_json)
        code, payload = run(capsys, *ready)
        assert code == 0 and payload["state"] == "verify"
        run(capsys, *smoke)
        assert Path(record_ok(capsys)["endpoint_file"]) == path
        assert path.is_file()


def test_failed_recheck_withdraws_handoff_at_diagnosis_limit(
    capsys: pytest.CaptureFixture[str],
) -> None:
    state = make_run(K8S_VALUES, state="apply")
    state["attempts"]["diagnose"] = nd.MAX_VISITS
    nd.save_state(state)
    routes = {
        "/v1/health/ready": [(200, {})],
        "/v1/models": [(200, MODELS)],
        "/v1/chat/completions": [(200, CHAT), (503, {})],
    }
    with endpoint(routes) as url:
        run(capsys, "ready", "--url", url, "--run", "run1")
        smoke = ("smoke", "--url", url, "--run", "run1")
        run(capsys, *smoke)
        path = Path(record_ok(capsys)["endpoint_file"])
        assert path.is_file()
        code, payload = run(capsys, *smoke)
    assert code == nd.EXIT_EXTERNAL and payload["errors"][0]["code"] == "smoke_failed"
    assert nd.load_state("run1")["attempts"]["diagnose"] == nd.MAX_VISITS
    assert not path.exists()


@pytest.mark.parametrize("redeployed", [False, True])
def test_triage_uses_latest_state_after_recording(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, redeployed: bool,
) -> None:
    make_run(K8S_VALUES, state="apply")
    routes = {
        "/v1/health/ready": [(200, {})],
        "/v1/models": [(200, MODELS)],
        "/v1/chat/completions": [(200, CHAT)],
    }
    def collect_logs(_args: Any) -> str:
        if redeployed:
            latest = nd.load_state("run1")
            for step in ("diagnose", "render", "validate", "approve", "apply"):
                nd.transition(latest, step)
            run(capsys, "ready", "--url", url, "--run", "run1")
            run(capsys, "smoke", "--url", url, "--run", "run1")
        path = Path(record_ok(capsys)["endpoint_file"])
        assert path.is_file()
        return SAMPLES["cuda-oom"]

    monkeypatch.setattr(verify, "collect_logs", collect_logs)
    with endpoint(routes) as url:
        run(capsys, "ready", "--url", url, "--run", "run1")
        run(capsys, "smoke", "--url", url, "--run", "run1")
        code, payload = run(capsys, "triage", "--log", "fake.log", "--run", "run1")
    latest = nd.load_state("run1")
    assert latest["record_outcome"]["result"] == "ok"
    path = nd.run_dir("run1") / nd.ENDPOINT_FILE
    if redeployed:
        assert code == nd.EXIT_PRECONDITION
        assert payload["errors"][0]["code"] == "verification_superseded"
        assert "matches" not in payload["facts"]
        assert payload["state"] == latest["state"] == "done"
        assert "triage" not in latest["verify"] and path.is_file()
    else:
        assert code == 0 and payload["state"] == latest["state"] == "diagnose"
        assert latest["history"][-1]["from"] == "done"
        assert not path.exists()


def test_exhausted_readiness_recheck_preserves_published_handoff(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = make_run(K8S_VALUES, state="done")
    state["attempts"]["wait_ready"] = nd.MAX_VISITS
    state["record_outcome"] = {"result": "ok"}
    nd.save_state(state)
    path = nd.run_dir("run1") / nd.ENDPOINT_FILE
    path.write_text("{}")

    def never_probe(*_args: Any) -> Any:
        pytest.fail("An exhausted recheck must stop before probing")

    monkeypatch.setattr(verify, "get_json", never_probe)
    code, payload = run(capsys, "ready", "--url", "http://nim.example.test", "--run", "run1")
    assert (code, payload["errors"][0]["code"]) == (nd.EXIT_PRECONDITION, "too_many_attempts")
    assert path.is_file() and nd.load_state("run1") == state


@pytest.mark.parametrize("command", ["ready", "smoke", "triage"])
def test_verification_reports_unavailable_run_lock(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, command: str,
) -> None:
    state = make_run(K8S_VALUES, state="verify")
    original_open = Path.open

    def open_file(path: Path, *args: Any, **kwargs: Any) -> Any:
        if path.name == ".endpoint.lock":
            raise PermissionError("Cannot open handoff lock")
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", open_file)
    monkeypatch.setattr(verify, "collect_logs", lambda _args: SAMPLES["cuda-oom"])
    probe_args = ("--url", "http://nim.example.test")
    args = ("--log", "fake.log") if command == "triage" else probe_args
    code, payload = run(capsys, command, *args, "--run", "run1")
    assert (code, payload["errors"][0]["code"]) == (nd.EXIT_PRECONDITION, "run_update_failed")
    assert nd.load_state("run1") == state


@pytest.mark.parametrize("pending", [False, True])
def test_ambiguous_smoke_recheck_withdraws_earlier_handoff(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, pending: bool,
) -> None:
    make_run(K8S_VALUES, state="apply")
    routes = {
        "/v1/health/ready": [(200, {})],
        "/v1/models": [(200, MODELS)],
        "/v1/chat/completions": [(200, CHAT)],
    }
    with endpoint(routes) as url:
        run(capsys, "ready", "--url", url, "--run", "run1")
        run(capsys, "smoke", "--url", url, "--run", "run1")
        path = Path(record_ok(capsys)["endpoint_file"])
        if pending:
            path = path.rename(path.with_name(nd.PENDING_ENDPOINT_FILE))
        monkeypatch.setattr(verify, "served_ids", lambda _url, **_kw: (200, ["a", "b"], ""))
        code, payload = run(capsys, "smoke", "--url", url, "--run", "run1")
    assert (code, payload["errors"][0]["code"]) == (nd.EXIT_PRECONDITION, "model_ambiguous")
    assert not path.exists()
    latest = nd.load_state("run1")
    assert latest["state"] == "verify" and "smoke" not in latest["verify"]
    assert record_ok(capsys)["endpoint_file"] is None


@pytest.mark.parametrize("record_kind", ["rollback", "legacy_rollback", "legacy_diagnose"])
def test_failed_runs_cannot_publish_through_a_recheck(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, record_kind: str,
) -> None:
    make_run(K8S_VALUES, state="apply")
    routes = {
        "/v1/health/ready": [(200, {})],
        "/v1/models": [(200, MODELS)],
        "/v1/chat/completions": [(200, CHAT)],
    }
    with endpoint(routes) as url:
        run(capsys, "ready", "--url", url, "--run", "run1")
        run(capsys, "smoke", "--url", url, "--run", "run1")
        state = nd.load_state("run1")
        nd.transition(state, "diagnose")
        if record_kind != "legacy_diagnose":
            nd.transition(state, "rollback")
        with pytest.raises(SystemExit):
            verify.nimdeploy.main(["record", "run1", "--result", "fail"])
        capsys.readouterr()
        state = nd.load_state("run1")
        if record_kind.startswith("legacy_"):
            state.pop("record_outcome", None)
            nd.save_state(state)

        def never_probe(*_args: Any) -> Any:
            pytest.fail("A run without a known successful deployment must not start verification")

        monkeypatch.setattr(verify, "get_json", never_probe)
        for command in ("ready", "smoke"):
            code, payload = run(capsys, command, "--url", url, "--run", "run1")
            assert (code, payload["errors"][0]["code"]) == (
                nd.EXIT_PRECONDITION, "recheck_unavailable",
            )
        assert nd.load_state("run1") == state
