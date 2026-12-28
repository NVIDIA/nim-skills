# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Helpers shared by the test_*.py files in this folder (not a script)."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import nd_common as nd

TESTS = Path(__file__).resolve().parent
SCRIPTS = TESTS.parent / "scripts"
GOLDEN = TESTS / "golden"
CONTRACT_KEYS = {"ok", "state", "next", "facts", "errors"}
# Fake credentials for the "refuse secret values" tests, built at run time so that no
# secret-looking literal sits in the repository (secret scanners flag those).
FAKE_NVAPI = "nvapi" + "-" + "q" * 30
FAKE_HF = "hf" + "_" + "y" * 34


OFFLINE_TOOL = "#!/usr/bin/env bash\necho 'offline test double' >&2\nexit 1\n"


@pytest.fixture
def runs_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point the run store and HOME at temporary folders; hide the real docker and skopeo.

    HOME is an empty folder of the test, so that no test reads the home folder of whoever runs it.
    A render checks the default cache folder (`~/.cache/nim`) against the host mount rules, and a
    model-free run refuses it when HOME is a container folder such as `/root`.
    Image metadata lookups then fail (no network in tests); tests that need metadata put their
    own fake docker or skopeo first on PATH."""
    home = tmp_path / "nd"
    monkeypatch.setenv("NIM_DEPLOY_HOME", str(home))
    user_home = tmp_path / "test-home"
    user_home.mkdir()
    monkeypatch.setenv("HOME", str(user_home))
    offline = tmp_path / "offline-bin"
    offline.mkdir()
    for name in ("docker", "skopeo"):
        (offline / name).write_text(OFFLINE_TOOL)
        (offline / name).chmod(0o755)
    monkeypatch.setenv("PATH", f"{offline}{os.pathsep}{os.environ['PATH']}")
    from runners import docker as docker_runner

    docker_runner.inspect_image.cache_clear()
    return home


def docs_entry(**change: Any) -> dict[str, Any]:
    """A fresh online docs check, as `nimdeploy.py docs-check` records it."""
    entry: dict[str, Any] = {
        "mode": "online",
        "urls": [
            "https://docs.nvidia.com/nim/large-language-models/latest/get-started/quickstart.html"
        ],
        "doc_version": "2.1.4",
        "note": "port=8000",
        "reason": "",
        "fetched_at": nd.utc_now().isoformat(),
    }
    return {**entry, **change}


def with_docs(state: dict[str, Any], **change: Any) -> dict[str, Any]:
    """Record a docs check in a run state and save it."""
    state["docs_check"] = docs_entry(**change)
    nd.save_state(state)
    return state


def docs_cli(run: str, env: dict[str, str]) -> None:
    code, _ = run_cli(
        "nimdeploy.py", "docs-check", run, "--url", "https://docs.nvidia.com/nim/x.html",
        "--doc-version", "2.1.4", "--note", "port=8000", env=env,
    )  # fmt: skip
    assert code == 0


def assert_contract(payload: dict[str, Any]) -> None:
    """The object matches write-skill's script-output.schema.json."""
    assert set(payload) == CONTRACT_KEYS
    assert isinstance(payload["ok"], bool)
    assert isinstance(payload["state"], str) and payload["state"]
    assert isinstance(payload["next"], str) and payload["next"]
    assert isinstance(payload["facts"], dict)
    for item in payload["errors"]:
        assert set(item) == {"code", "message", "fix"}
        assert re.fullmatch(r"[a-z][a-z0-9_]*", item["code"]), item["code"]
        assert item["message"] and item["fix"]


def run_cli(
    script: str, *args: str, env: dict[str, str] | None = None, stdin: str | None = None
) -> tuple[int, dict[str, Any]]:
    """Run a script as a subprocess; return (exit code, the one JSON object on stdout)."""
    proc = subprocess.run(
        [sys.executable, str(SCRIPTS / script), *args],
        capture_output=True,
        text=True,
        input=stdin,
        stdin=None if stdin is not None else subprocess.DEVNULL,
        env=env,
        timeout=60,
        check=False,
    )
    lines = proc.stdout.strip().splitlines()
    assert len(lines) == 1, proc.stdout + proc.stderr
    payload = json.loads(lines[0])
    assert_contract(payload)
    return proc.returncode, payload


def make_run(
    values: dict[str, Any],
    target: str = "nim-operator",
    state: str = "render",
    run_id: str = "run1",
) -> dict[str, Any]:
    record: dict[str, Any] = {
        "run_id": run_id,
        "state": state,
        "target": target,
        "inputs": {key: {"value": value, "source": "user"} for key, value in values.items()},
        "artifacts": {},
        "attempts": {},
        "history": [],
        "approvals": [],
    }
    nd.save_state(record)
    return record


def fake_tool(folder: Path, name: str, body: str) -> None:
    """Write an executable shell script `name` into FOLDER (to put on PATH)."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_text("#!/usr/bin/env bash\n" + body + "\n")
    path.chmod(0o755)


DOCKER_VALUES: dict[str, Any] = {
    "image": "nvcr.io/nim/meta/llama-3.1-8b-instruct:1.8",
    "gpus": "all",
    "port": "8000",
    "container_port": "8000",
    "name": "nim-llama",
    "model": "meta/llama-3.1-8b-instruct",
}
K8S_VALUES: dict[str, Any] = {
    "image": "nvcr.io/nim/meta/llama-3.1-8b-instruct:1.8",
    "namespace": "nim-prod",
    "context": "prod-a",
    "name": "llama",
    "ngc_secret": "ngc-api-secret",
    "gpus": "1",
    "model": "meta/llama-3.1-8b-instruct",
}


# --- a fake NIM endpoint per family ---------------------------------------------------------------
# The knob names (`kind`, `embed`, `rank`, `bio`, `infer_status`) are the ones the other skills'
# fakes use. Nothing here is a recorded answer: the bodies are hand-written to the documented shape.


class FakeNim:
    """The running fake: `url`, and `requests` (every request as {method, path, body})."""

    def __init__(self) -> None:
        self.url = ""
        self.requests: list[dict[str, Any]] = []

    def posts(self) -> list[dict[str, Any]]:
        return [item for item in self.requests if item["method"] == "POST"]


def _embedding(body: dict[str, Any], flaw: str) -> dict[str, Any]:
    count = len(body.get("input") or [])
    sizes = {"ok": [8] * count, "empty": [8] + [0] * (count - 1), "ragged": [8] + [7] * (count - 1),
             "short": [8] * max(0, count - 1)}[flaw]  # fmt: skip
    return {"object": "list", "data": [{"object": "embedding", "embedding": [0.25] * n} for n in sizes]}


def _ranking(body: dict[str, Any], flaw: str) -> dict[str, Any]:
    count = len(body.get("passages") or [])
    order = list(range(count))
    order = order[1:] + order[:1]
    if flaw == "repeat":
        order[-1] = order[0]
    if flaw == "missing":
        order = order[:-1]
    logits = [float("nan") if flaw == "nan" and i == 0 else -3.0 - i for i in range(len(order))]
    return {"rankings": [{"index": index, "logit": logits[i]} for i, index in enumerate(order)]}


def _bionemo(flaw: str, pad: int) -> dict[str, Any]:
    ok = {"of2_nim_handled_error_message": "no-handled-error", "input_id": "x",
          "structures_in_ranked_order": [{"structure": "ATOM" + "A" * pad, "format": "pdb", "plddt": [90.0] * 4}]}  # fmt: skip
    if flaw == "handled_error":
        ok["of2_nim_handled_error_message"] = "the sequence is too long"
    if flaw == "no_structure":
        ok["structures_in_ranked_order"] = []
    if flaw == "failed_status":
        ok["status"] = "failed"
    return ok


def _chat(body: dict[str, Any], flaw: str) -> tuple[int, dict[str, Any]]:
    content = (body.get("messages") or [{}])[0].get("content")
    has_image = isinstance(content, list) and any(part.get("type") == "image_url" for part in content)
    if has_image and flaw == "text_only_400":
        return 400, {"error": {"message": "At most 0 image(s) may be provided in one prompt."}}
    reply: dict[str, Any] = {"choices": [{"index": 0, "finish_reason": "length", "message": {"content": "OK"}}]}
    if flaw != "no_usage":
        tokens = 12 if (not has_image or flaw == "no_growth") else 90
        reply["usage"] = {"prompt_tokens": tokens, "completion_tokens": 1}
    return 200, reply


@contextmanager
def fake_nim(kind: str = "embedding", **flaws: Any) -> Iterator[FakeNim]:
    """A local server that answers like a NIM of `kind` (embedding, reranking, bionemo, vlm, llm).

    Knobs: `embed` (ok, empty, ragged, short), `rank` (ok, repeat, missing, nan), `bio` (ok,
    handled_error, no_structure, failed_status), `vlm` (ok, text_only_400, no_growth, no_usage),
    `infer_status` (an HTTP status for the inference route), `models` (data, available_models,
    models, none), `health` (the health status), `pad` (characters added to a BioNeMo answer),
    `redirect` (the inference route answers 302), `error_text` (text a refused request echoes)."""
    fake = FakeNim()
    served = "org/Fake-Model" if kind != "bionemo" else None
    shapes = {
        "data": {"object": "list", "data": [{"id": served, "object": "model"}]},
        "available_models": {"available_models": [served or "fake"]},
        "models": {"models": [{"name": served or "fake"}]},
    }
    routes_infer = {"embedding": "/v1/embeddings", "reranking": "/v1/ranking", "vlm": "/v1/chat/completions",
                    "llm": "/v1/chat/completions",
                    "bionemo": "/biology/openfold/openfold2/predict-structure-from-msa-and-template"}  # fmt: skip

    class Handler(BaseHTTPRequestHandler):
        def answer(self, status: int, body: Any, headers: dict[str, str] | None = None) -> None:
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            for key, value in (headers or {}).items():
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:
            fake.requests.append({"method": "GET", "path": self.path, "body": None})
            if self.path in ("/v1/health/ready", "/v1/health/live"):
                self.answer(flaws.get("health", 200), {"object": "health.response", "message": "ready", "ready": True})
            elif self.path == "/health":
                self.answer(200, {})
            elif self.path == "/v1/models":
                shape = flaws.get("models", "data" if served else "none")
                self.answer(404 if shape == "none" else 200, {"error": "no such route"} if shape == "none" else shapes[shape])
            elif self.path == "/v1/metadata":
                self.answer(200, {"version": "2.5.0", "modelInfo": [{"modelUrl": "org/Fake-Model", "shortName": "Fake"}]})
            else:
                self.answer(404, {"error": "not found"})

        def do_POST(self) -> None:
            size = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(size) or b"{}")
            fake.requests.append({"method": "POST", "path": self.path, "body": body})
            if self.path != routes_infer[kind]:
                self.answer(404, {"error": "not found"})
            elif flaws.get("redirect"):
                self.answer(302, {}, {"Location": "/elsewhere"})
            elif flaws.get("infer_status", 200) != 200:
                text = flaws.get("error_text", "refused")
                self.answer(flaws["infer_status"], {"detail": [{"loc": ["body", "sequence"], "msg": text, "type": "value_error"}], "message": text})
            elif kind == "embedding":
                self.answer(200, _embedding(body, flaws.get("embed", "ok")))
            elif kind == "reranking":
                self.answer(200, _ranking(body, flaws.get("rank", "ok")))
            elif kind == "bionemo":
                self.answer(200, _bionemo(flaws.get("bio", "ok"), int(flaws.get("pad", 0))))
            else:
                status, reply = _chat(body, flaws.get("vlm", "ok"))
                self.answer(status, reply)

        def log_message(self, *args: Any) -> None:
            return

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    fake.url = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        yield fake
    finally:
        server.shutdown()
        server.server_close()
