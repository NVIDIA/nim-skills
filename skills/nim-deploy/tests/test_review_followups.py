# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Review follow-ups: an NGC key alone selects the NGC download of a native NeMo Retriever, the
publish line of a catalog VLM, the chat-NIM case of the workspace triage rule, the plain chat smoke
timeout, a deeply nested HTTP error body, and the texts that must agree (hard rule 6, Kubernetes
and `other`, the eval cases)."""

from __future__ import annotations

import json
import os
import re
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

import nextstep
import pytest
import runners.docker as docker
import verify
from _testkit import TESTS, fake_tool, make_run
from _testkit import runs_home as runs_home
from test_verify import run

SKILL = TESTS.parent
BASE: dict[str, Any] = {"run_id": "golden", "gpus": "device=3", "port": 18090, "container_port": 8000, "name": "nim-test"}
NATIVE = {
    "embedding": {"image": "nvcr.io/nim/nvidia/nemotron-embed:2.5"},
    "reranking": {"image": "nvcr.io/nim/nvidia/nemotron-rerank:2.5"},
}
PROVIDER = "NIM_ENGINE_MODEL_DOWNLOAD_PROVIDER"


def script_args(tmp_path: Path, extra: dict[str, Any], **env: str) -> tuple[int, list[str]]:
    """Render the script, run it against a fake docker and return the arguments docker got."""
    script = tmp_path / "run.sh"
    script.write_text(docker.render_text({**BASE, "cache_dir": str(tmp_path / "cache"), **extra}))
    fake_tool(tmp_path / "bin", "docker", 'printf "%s\\n" "$@" > "$OUT"')
    out = tmp_path / "out.txt"
    out.write_text("")
    base = {"PATH": f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}", "HOME": str(tmp_path), "OUT": str(out)}
    proc = subprocess.run(["bash", str(script)], env={**base, **env}, capture_output=True, text=True)
    return proc.returncode, out.read_text().splitlines()


# --- an NGC key alone selects the NGC download ----------------------------------------------------


@pytest.mark.parametrize("family", NATIVE)
def test_an_ngc_key_alone_selects_the_ngc_download_provider(tmp_path: Path, family: str) -> None:
    code, argv = script_args(tmp_path, NATIVE[family], NGC_API_KEY="y" * 12)
    assert code == 0 and "NGC_API_KEY" in argv and f"{PROVIDER}=ngc" in argv and "HF_TOKEN" not in argv
    assert "y" * 12 not in " ".join(argv)  # by name only


@pytest.mark.parametrize("family", NATIVE)
def test_a_hugging_face_token_leaves_the_provider_to_the_nim(tmp_path: Path, family: str) -> None:
    for env in ({"HF_TOKEN": "x" * 12}, {"HF_TOKEN": "x" * 12, "NGC_API_KEY": "y" * 12}):  # the first one set wins
        code, argv = script_args(tmp_path, NATIVE[family], **env)
        assert code == 0 and "HF_TOKEN" in argv and "NGC_API_KEY" not in argv
        assert not any(item.startswith(PROVIDER) for item in argv)


@pytest.mark.parametrize("change", [{"download_provider": "hf"}, {"env": {PROVIDER: "hf"}}])
def test_the_provider_the_user_chose_is_kept(tmp_path: Path, change: dict[str, Any]) -> None:
    code, argv = script_args(tmp_path, {**NATIVE["embedding"], **change}, NGC_API_KEY="y" * 12)
    assert code == 0 and [item for item in argv if item.startswith(PROVIDER)] == [f"{PROVIDER}=hf"]
    text = docker.render_text({**BASE, **NATIVE["embedding"], **change})
    assert f"{PROVIDER}=ngc" not in text


def test_no_other_family_gets_the_provider_variable() -> None:
    for image in ("nvcr.io/nim/openfold/openfold2:2.7.0", "nvcr.io/nim/nvidia/llama-nemotron-embed-300m-v2:1.13.0"):
        assert PROVIDER not in docker.render_text({**BASE, "image": image})
    weights = docker.render_text({**BASE, **NATIVE["embedding"], "weights_dir": "/data/w"})
    assert PROVIDER not in weights  # mounted weights need no credential


def test_the_reference_no_longer_says_the_provider_is_unverified() -> None:
    for name in ("families.md", "docs-sources.md"):
        assert "not verified" not in "\n".join(
            line for line in (SKILL / "references" / name).read_text().splitlines() if "download" in line.lower()
        ), name


# --- the publish line of a catalog VLM -------------------------------------------------------------

VLM = {**BASE, "image": "nvcr.io/nim/nvidia/nemotron-nano-12b-v2-vl:1.6.0", "family": "vlm"}


def test_a_catalog_vlm_summary_says_it_is_published_on_every_interface() -> None:
    shown = nextstep.family_spec(make_run(VLM, target="docker", state="approve"))
    assert shown["publish"] == "every interface, port 18090"
    assert "published on every interface: this API has no authentication" in shown["warnings"]
    assert re.search(r"-p 18090:8000", docker.render_text(VLM))  # what the script does


def test_a_catalog_vlm_summary_follows_bind_address() -> None:
    loop = nextstep.family_spec(make_run({**VLM, "bind_address": "127.0.0.1"}, target="docker", state="approve"))
    assert loop["publish"] == "127.0.0.1:18090 (this machine only)"
    assert not any("every interface" in line for line in loop["warnings"])
    assert "-p 127.0.0.1:18090:8000" in docker.render_text({**VLM, "bind_address": "127.0.0.1"})
    wide = nextstep.family_spec(make_run({**VLM, "bind_address": "0.0.0.0"}, target="docker", state="approve"))  # nosec B104
    assert wide["publish"] == "every interface, port 18090"
    assert "published on every interface: this API has no authentication" in wide["warnings"]


def test_a_family_plan_keeps_its_one_warning() -> None:
    shown = nextstep.family_spec(make_run({**BASE, **NATIVE["embedding"], "bind_address": "0.0.0.0"}, target="docker", state="approve"))  # nosec B104
    assert shown["warnings"].count("published on every interface: this API has no authentication") == 1


# --- the workspace triage rule for a chat NIM ------------------------------------------------------


def triage(line: str) -> list[dict[str, str]]:
    rules = json.loads((Path(verify.__file__).parent / "log-triage.json").read_text())
    return [rule for rule in rules if re.search(rule["pattern"], line)]


def test_a_chat_nim_failing_in_the_workspace_gets_a_fix_for_a_chat_nim() -> None:
    hits = triage("PermissionError: [Errno 13] Permission denied: '/opt/nim/workspace/model_store'")
    assert [rule["id"] for rule in hits] == ["bio-workspace-permission"]
    fix = hits[0]["fix"]
    assert "chat NIM" in fix and "keep run_as_host_user=true" in fix and "recreate the cache folder" in fix
    assert "leave run_as_host_user unset" in fix  # the BioNeMo case is still there
    assert "see cache-permission" not in fix  # no pointer to a rule that cannot match these lines
    other = triage("PermissionError: [Errno 13] Permission denied: '/opt/nim/.cache/x'")
    assert [rule["id"] for rule in other] == ["cache-permission"]


# --- the plain chat smoke timeout and a deeply nested error body ----------------------------------


@pytest.mark.parametrize(("asked", "sent"), [(None, 120), (900, 420), (30, 30)])
def test_plain_chat_smoke_applies_the_timeout_maximum(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], asked: int | None, sent: float
) -> None:
    seen: list[float] = []

    def fake(url: str, body: Any = None, timeout: float = 10) -> tuple[int, Any, str]:
        if url.endswith("/v1/models"):
            return 200, {"data": [{"id": "meta/llama-3.1-8b-instruct"}]}, ""
        seen.append(timeout)
        return 200, {"choices": [{"finish_reason": "length"}]}, ""

    monkeypatch.setattr(verify, "get_json", fake)
    argv = ["smoke", "--url", "http://127.0.0.1:9", "--model", "meta/llama-3.1-8b-instruct"]
    code, _ = run(capsys, *argv, *(["--timeout", str(asked)] if asked else []))
    assert code == 0 and seen == [sent]


def test_a_deeply_nested_http_error_body_keeps_its_status(monkeypatch: pytest.MonkeyPatch) -> None:
    nested = "[" * 3000  # deep enough for a RecursionError from json.loads (Python 3.10, 3.11)
    real_loads = json.loads

    def loads(text: Any, *args: Any, **kwargs: Any) -> Any:
        if isinstance(text, str) and text.startswith("[[["):
            raise RecursionError("maximum recursion depth exceeded while decoding a JSON array")  # on every version
        return real_loads(text, *args, **kwargs)

    monkeypatch.setattr(json, "loads", loads)

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            self.rfile.read(int(self.headers.get("Content-Length") or 0))
            data = nested.encode()
            self.send_response(500)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args: Any) -> None:
            return

    with pytest.raises(RecursionError):
        json.loads(nested)  # the premise
    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        status, parsed, detail, _ = verify.post_json(f"http://127.0.0.1:{server.server_address[1]}/v1/x", {"a": 1})
    finally:
        server.shutdown()
        server.server_close()
    assert status == 500 and parsed is None and detail.startswith("[[[")


# --- texts that must agree ------------------------------------------------------------------------


def test_hard_rule_6_names_the_accepted_health_only_exception() -> None:
    text = (SKILL / "SKILL.md").read_text()
    rule = next(line for line in text.splitlines() if line.startswith("6. "))
    assert "health_only" in rule and "user accepted" in rule and "every other result needs a passed smoke" in rule
    assert len(text) // 4 < 5000


def test_kubernetes_reference_keeps_the_other_exception_of_the_family_reference() -> None:
    kube = (SKILL / "references" / "kubernetes.md").read_text()
    sentence = next(line for line in kube.splitlines() if "non-LLM NIM; `references/families.md`" in line)
    assert "`other`" in sentence and "guessed from the image name" in sentence and "warning" in sentence
    assert "stays refused" in sentence and "select file" in sentence and "label" in sentence


def test_the_evals_use_documentation_addresses_and_route_the_feature_check_to_smoke_check() -> None:
    cases = json.loads((SKILL / "evals" / "evals.json").read_text())["cases"]
    text = (SKILL / "evals" / "evals.json").read_text()
    assert not re.search(r"\b(10\.\d+\.\d+\.\d+|172\.(1[6-9]|2\d|3[01])\.\d+\.\d+|192\.168\.\d+\.\d+)\b", text)
    by_id = {case["id"]: case for case in cases}
    for name in ("real-reranking-smoke-request", "real-vlm-image-smoke", "neg-benchmark-embedding-endpoint", "neg-vlm-feature-check"):
        assert re.search(r"http://192\.0\.2\.[56]:8000", json.dumps(by_id[name])), name
    assert by_id["neg-vlm-feature-check"]["expected_skill"] == "nim-smoke-check"
    vlm = by_id["real-vlm-image-smoke"]  # a verification inside a deploy run, not a feature check of a running NIM
    assert vlm["expected_skill"] == "nim-deploy" and "just deployed" in vlm["question"]
    assert "inside a deploy run" in vlm["ground_truth"]
