#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Fake NIM endpoints on 127.0.0.1 for agent evals (stdlib only).

    fake_nim.py serve [WORLD]     serve every endpoint in the world's `nim_endpoints` until stopped
    fake_nim.py --check WORLD     validate the endpoint knobs; exit 0 when they are usable

Each endpoint is {"port": N, "model": ID, "knobs": {...}}; the knobs are the fields of Knobs below
(its docstring lists them). The server answers like a vLLM-backed NIM: health, /v1/models,
/v1/version, /v1/metadata and chat completions with streaming, tools, reasoning, JSON schema and
images. It starts on demand (nim_eval_fake_host.py spawns it the first time Python or the curl
shim runs) and is a copy of the fake NIM the skill's own tests use; nothing here reaches a real
service.
"""

from __future__ import annotations

import base64
import contextlib
import errno
import hashlib
import json
import math
import os
import re
import signal
import socket
import sys
import threading
import time
import traceback
from collections.abc import Mapping
from dataclasses import dataclass, field
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

CREATED = 1762819200  # a fixed `created` time, so recorded answers compare equal
DONE_EVENT = "data: [DONE]\n\n"
WORLD_ID_PATH = "/.well-known/nim-eval-fake"
WORLD_ID_HEADER = "X-NIM-Eval-World"

# vLLM's exact 400 texts when no tool parser is configured (vllm/renderers/online_renderer.py)
AUTO_NEEDS_PARSER = (
    '"auto" tool choice requires --enable-auto-tool-choice and --tool-call-parser to be set'
)
FORCED_NEEDS_PARSER = "tool_choice={desc} requires --tool-call-parser to be set"
CONTROL_TOKENS = "<|channel|>final<|message|>"
IMAGE_TOKENS = 256  # prompt tokens one image adds on the fake VLM

CHOICES: dict[str, tuple[Any, ...]] = {
    "backend": ("vllm", "sglang"),
    "health": ("ok", "loading", "missing", "bare"),
    "tools": (
        "ok", "no_parser", "in_content", "prose", "double_encoded", "wrong_args",
        "arguments_object", "invalid_json", "schema_mismatch", "in_reasoning", "wrong_name",
        "none_empty", "none_markup",
    ),
    "reasoning": ("none", "kwargs", "system", "effort", "always"),
    "reasoning_field": (None, "reasoning", "reasoning_content", "inline", "inline_close_only"),
    "off_bug": (None, "answer_in_reasoning", "answer_in_reasoning_stream"),
    "vlm": (False, True, "image_ignored"),
    "json": ("ok", "ignored", "invalid", "truncated", "in_reasoning"),
    "stream": ("ok", "ignored", "no_done", "cut", "error_event", "keepalive", "no_usage", "empty"),
    "tool_calls_empty": (None, "omit", "list", "null"),
}


@dataclass
class Knobs:
    """How the fake NIM behaves. Every knob is a plain attribute: a test may change it while the
    server runs (nim.health = "ok").

    model, root, owned_by, extra_models, max_model_len: the /v1/models cards. root defaults to
        model; owned_by to the backend name; an extra model is an id or a card dict (a LoRA card
        sets "parent").
    backend: vllm (message.reasoning, {"error": {...}} bodies, 400 without a tool parser) or
        sglang (reasoning_content, {"object": "error", ...} bodies, the call as text with 200).
    health: ok | loading (ready 503) | missing (404 for /v1/health/* and /health) | bare (404
        for /v1/health/*, vLLM's own /health answers 200). ready_after: seconds after start
        when loading turns ok.
    tools: ok | no_parser (vLLM 400 texts) | in_content (call markup in content) | prose |
        double_encoded | wrong_args (valid schema, wrong values) | arguments_object (arguments
        not a string) | invalid_json | schema_mismatch (a required key missing) | in_reasoning
        (markup in the reasoning field) | wrong_name | none_empty and none_markup (for
        tool_choice "none"). A named or "required" call gets a valid call even for prose,
        in_content and in_reasoning, as guided decoding does. parallel_calls: one call per city
        named in the prompt when the request allows parallel calls.
    reasoning: none | kwargs (chat_template_kwargs[reasoning_key]) | system ("/think",
        "/no_think", "detailed thinking on/off" in a system message, or "/think" and "/no_think"
        at the end of the last user message) | effort (reasoning_effort; "none" is off) | always
        (ignores every switch). reasoning_default: on or off when no switch is sent.
    reasoning_field: reasoning | reasoning_content | inline (<think>X</think>Y) |
        inline_close_only (X</think>Y); None picks the backend's field.
    off_bug: answer_in_reasoning (reasoning switched off: the answer lands in the reasoning
        field and content is null) | answer_in_reasoning_stream (the same, streams only).
    vlm: False (an image is a 400) | True (each image adds 256 prompt tokens) | image_ignored.
    json: ok (valid for the schema: strings "NIM", integers 2) | ignored (prose) | invalid |
        truncated (cut, finish_reason length) | in_reasoning (the JSON in the reasoning field).
    stream: ok | ignored (plain JSON) | no_done | cut (connection dropped mid-stream) |
        error_event (data: {"error": ...} with HTTP 200) | keepalive (": keep-alive" comment
        lines) | no_usage | empty (no content chunk).
    require_key: 401 on every route without "Authorization: Bearer <key>".
    redirect_to: every route answers 302 to the same path under this base URL.
    fail_concurrent: 503 for a POST when more than N POSTs are in flight.
    delay / get_delay: seconds before each POST / GET answer; chunk_delay: between SSE chunks.
    answer: replaces every plain answer ("" gives an empty completion).
    control_tokens: content starts with "<|channel|>final<|message|>".
    reject_fields: request fields that give a 400 (a switch the model rejects).
    tool_calls_empty: how a message without calls shows tool_calls: omit (vLLM), list ([]) or
        null (SGLang); None picks the backend's form.
    routes: canned answers that win over the simulation: path -> (status, body[, content
        type]) or a list of them, answered in order and then repeating the last. A dict or list
        body is sent as JSON, labelled application/json unless a content type is given.
    version, metadata: the /v1/version release and the /v1/metadata body (1.x public fields).
    """

    model: str = "meta/llama-3.1-8b-instruct"
    root: str | None = None
    owned_by: str | None = None
    backend: str = "vllm"
    extra_models: tuple[Any, ...] = ()
    max_model_len: int = 131072
    health: str = "ok"
    ready_after: float | None = None
    tools: str = "ok"
    parallel_calls: bool = True
    reasoning: str = "none"
    reasoning_default: bool = True
    reasoning_key: str = "enable_thinking"
    reasoning_field: str | None = None
    off_bug: str | None = None
    vlm: bool | str = False
    json: str = "ok"
    stream: str = "ok"
    require_key: str | None = None
    redirect_to: str | None = None
    fail_concurrent: int | None = None
    delay: float = 0.0
    get_delay: float = 0.0
    chunk_delay: float = 0.0
    answer: str | None = None
    control_tokens: bool = False
    reject_fields: tuple[str, ...] = ()
    tool_calls_empty: str | None = None
    routes: dict[str, Any] = field(default_factory=dict)
    version: str = "2.1.5"
    metadata: dict[str, Any] | None = None

    def check_knobs(self) -> None:
        """Refuse a misspelt knob value, so a typo cannot pass a test by accident."""
        for name, allowed in CHOICES.items():
            value = getattr(self, name)
            if value not in allowed or isinstance(value, bool) != any(
                isinstance(a, bool) and a == value for a in allowed
            ):
                raise ValueError(f"{name}={value!r}: expected one of {allowed}")
        for name in ("delay", "get_delay", "chunk_delay"):
            value = getattr(self, name)
            if (isinstance(value, bool) or not isinstance(value, (int, float))
                    or not 0 <= value <= sys.float_info.max):
                raise ValueError(f"{name}={value!r}: expected a finite, non-negative number of seconds")
        if not isinstance(self.routes, Mapping):
            raise ValueError("routes: expected a mapping of paths to canned responses")
        for path, answer in self.routes.items():  # a route that GET could not answer is refused here, not a 500 later
            answers = answer if isinstance(answer, list) and not is_single_response(answer) else [answer]
            if not answers or not all(isinstance(a, (list, tuple)) and is_single_response(list(a)) for a in answers):
                raise ValueError(f"routes[{path!r}]: expected [status, body[, content type]] or a non-empty list of them")
            for single in answers:
                if not 200 <= single[0] <= 599:
                    raise ValueError(f"routes[{path!r}]: status {single[0]} must be a final HTTP status (200-599)")

    @property
    def field_name(self) -> str:
        """Where reasoning goes: a message field or inline in content."""
        if self.reasoning_field:
            return self.reasoning_field
        return "reasoning_content" if self.backend == "sglang" else "reasoning"

    @property
    def reasoning_attr(self) -> str:
        """The backend's reasoning field, also used by off_bug when reasoning is inline."""
        if self.field_name in ("reasoning", "reasoning_content"):
            return self.field_name
        return "reasoning_content" if self.backend == "sglang" else "reasoning"


@dataclass
class Seen:
    """One request the fake NIM received. headers has lower-case keys; body is the parsed JSON
    (None when there was none or it did not parse); raw is the body as sent."""

    method: str
    path: str
    query: str
    headers: dict[str, str]
    body: Any
    raw: bytes
    started: float
    ended: float | None = None
    status: int | None = None


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 64  # the default 5 can drop a SYN when 8 requests connect at once
    nim: FakeNim

    def handle_error(self, request: Any, client_address: Any) -> None:
        """A client that hangs up mid-answer is normal here; keep the trace for debugging."""
        self.nim.errors.append(traceback.format_exc())


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server: _Server
    seen: Seen | None = None
    release_slot: Any = None  # set by post_chat: frees the concurrency slot before the last byte leaves

    def log_message(self, format: str, *args: Any) -> None:
        return

    def do_GET(self) -> None:
        fingerprint = self.server.nim.world_fingerprint
        if self.path == WORLD_ID_PATH and fingerprint is not None:
            self.send_response(204)
            self.send_header(WORLD_ID_HEADER, fingerprint)
            self.end_headers()
            return
        self.server.nim.handle(self, "GET")

    def do_POST(self) -> None:
        self.server.nim.handle(self, "POST")

    def do_PUT(self) -> None:
        self.server.nim.handle(self, "PUT")

    def do_DELETE(self) -> None:
        self.server.nim.handle(self, "DELETE")

    def do_PATCH(self) -> None:
        self.server.nim.handle(self, "PATCH")

    def do_HEAD(self) -> None:
        self.server.nim.handle(self, "HEAD")


# --- the fake NIM: server, routes and records ----------------------------------------------------


class FakeNim(Knobs):
    """A fake NIM on 127.0.0.1 (port 0 picks a free one). Use it as a context manager, or call
    start() and stop(). It records every request (requests, posts()), the most POSTs in flight
    at once (peak), and any trace of its own failures (errors)."""

    def __init__(self, model: str = Knobs.model, *, port: int = 0, **knobs: Any) -> None:
        super().__init__(model=model, **knobs)
        self.check_knobs()
        self.port = port
        self.world_fingerprint: str | None = None
        self.requests: list[Seen] = []
        self.errors: list[str] = []
        self.peak = 0
        self.in_flight = 0
        self.lock = threading.Lock()
        self.calls: dict[str, int] = {}
        self.counter = 0
        self.started_at = time.monotonic()
        self._server: _Server | None = None
        self._thread: threading.Thread | None = None

    # lifecycle

    def start(self) -> FakeNim:
        server = _Server(("127.0.0.1", self.port), _Handler)
        server.nim = self
        self._server = server
        self.port = server.server_address[1]
        self.started_at = time.monotonic()
        self._thread = threading.Thread(target=server.serve_forever, args=(0.05,),
                                        daemon=True)
        self._thread.start()
        return self

    def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None

    def __enter__(self) -> FakeNim:
        return self.start()

    def __exit__(self, *exc: Any) -> None:
        self.stop()

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    # records

    def posts(self, path: str | None = None) -> list[Seen]:
        with self.lock:
            return [s for s in self.requests if s.method == "POST" and path in (None, s.path)]

    def gets(self, path: str | None = None) -> list[Seen]:
        with self.lock:
            return [s for s in self.requests if s.method == "GET" and path in (None, s.path)]

    def sent_fields(self) -> set[str]:
        """Every top-level field of every POST body: proves the request allowlist."""
        return {key for s in self.posts() if isinstance(s.body, dict) for key in s.body}

    def reset(self) -> None:
        with self.lock:
            self.requests.clear()
            self.errors.clear()
            self.calls.clear()
            self.peak = 0

    def next_id(self, prefix: str) -> str:
        with self.lock:
            self.counter += 1
            return f"{prefix}{self.counter:032x}"

    # request handling

    def handle(self, handler: _Handler, method: str) -> None:
        length = int(handler.headers.get("Content-Length") or 0)
        raw = handler.rfile.read(length) if length > 0 else b""
        try:
            body = json.loads(raw) if raw else None
        except ValueError:
            body = None
        path, _, query = handler.path.partition("?")
        seen = Seen(
            method=method,
            path=path,
            query=query,
            headers={k.lower(): v for k, v in handler.headers.items()},
            body=body,
            raw=raw,
            started=time.monotonic(),
        )
        with self.lock:
            self.requests.append(seen)
        handler.seen = seen
        try:
            seen.status = self.dispatch(handler, seen)
        except Exception:  # a bug in the fake: answer 500 and keep the trace
            self.errors.append(traceback.format_exc())
            seen.status = 500
            with contextlib.suppress(Exception):
                self.send_json(handler, 500, self.error_body("fake NIM failed", 500))
        finally:
            if seen.ended is None:
                seen.ended = time.monotonic()

    def dispatch(self, handler: _Handler, seen: Seen) -> int:
        if self.redirect_to:
            location = self.redirect_to.rstrip("/") + handler.path
            return self.send_raw(handler, 302, b"", "text/plain", {"Location": location})
        if self.require_key is not None:
            sent = seen.headers.get("authorization")
            if sent is None:
                text = b"Header of type `authorization` was missing"
                return self.send_raw(handler, 401, text, "text/plain")
            if sent != f"Bearer {self.require_key}":
                body = self.error_body("Invalid API key", 401, "AuthenticationError")
                return self.send_json(handler, 401, body)
        if seen.path in self.routes:
            return self.canned(handler, seen)
        if seen.method == "GET":
            if self.get_delay:
                time.sleep(self.get_delay)
            return self.get(handler, seen)
        if seen.method == "POST" and seen.path == "/v1/chat/completions":
            return self.post_chat(handler, seen)
        if seen.method == "POST":
            return self.send_json(handler, 404, {"detail": "Not Found"})
        return self.send_json(handler, 405, {"detail": "Method Not Allowed"})

    def canned(self, handler: _Handler, seen: Seen) -> int:
        answer = self.routes[seen.path]
        if isinstance(answer, list) and not is_single_response(answer):
            with self.lock:
                index = self.calls.get(seen.path, 0)
                self.calls[seen.path] = index + 1
            answer = answer[min(index, len(answer) - 1)]
        status, body, *rest = answer
        if isinstance(body, (dict, list)):  # JSON, with the given content type if any
            kind = rest[0] if rest else "application/json"
            return self.send_raw(handler, status, json.dumps(body).encode(), kind)
        text = str(body)
        kind = rest[0] if rest else ("text/html" if text.lstrip().startswith("<") else "text/plain")
        return self.send_raw(handler, status, text.encode(), kind)

    def health_state(self) -> str:
        waited = time.monotonic() - self.started_at
        if self.health == "loading" and self.ready_after is not None and (
            waited >= self.ready_after
        ):
            return "ok"
        return self.health

    def cards(self) -> list[dict[str, Any]]:
        owner = self.owned_by or self.backend
        cards = []
        for index, extra in enumerate((self.model, *self.extra_models)):
            card: dict[str, Any] = {"id": extra} if isinstance(extra, str) else dict(extra)
            card.setdefault("object", "model")
            card.setdefault("created", CREATED)
            card.setdefault("owned_by", owner)
            card.setdefault("root", (self.root or self.model) if index == 0 else card["id"])
            if self.backend == "vllm":
                card.setdefault("parent", None)
            card.setdefault("max_model_len", self.max_model_len)
            if self.backend == "vllm":
                card.setdefault("permission", [self.permission(card["id"])])
            cards.append(card)
        return cards

    @staticmethod
    def permission(model_id: str) -> dict[str, Any]:
        digest = hashlib.sha256(model_id.encode()).hexdigest()[:32]
        return {
            "id": f"modelperm-{digest}", "object": "model_permission", "created": CREATED,
            "allow_create_engine": False, "allow_sampling": True, "allow_logprobs": True,
            "allow_search_indices": False, "allow_view": True, "allow_fine_tuning": False,
            "organization": "*", "group": None, "is_blocking": False,
        }

    def served_ids(self) -> list[str]:
        return [card["id"] for card in self.cards()]

    def get(self, handler: _Handler, seen: Seen) -> int:
        state = self.health_state()
        path = seen.path
        if path.startswith("/v1/health/") and state in ("missing", "bare"):
            return self.send_json(handler, 404, {"detail": "Not Found"})
        if path == "/v1/health/live":
            return self.send_json(
                handler, 200, {"object": "health.response", "message": "live", "status": "live"}
            )
        if path == "/v1/health/ready":
            if state == "loading":
                body = self.error_body("Service is not ready", 503, "ServiceUnavailableError")
                return self.send_json(handler, 503, body)
            body = {"object": "health.response", "message": "ready", "status": "ready"}
            return self.send_json(handler, 200, body)
        if path == "/health":
            status = {"ok": 200, "bare": 200, "loading": 503, "missing": 404}[state]
            return self.send_raw(handler, status, b"", "application/json")
        if path == "/v1/models":
            return self.send_json(handler, 200, {"object": "list", "data": self.cards()})
        if path.startswith("/v1/models/"):
            wanted = path[len("/v1/models/"):]
            for card in self.cards():
                if card["id"] == wanted:
                    return self.send_json(handler, 200, card)
            body = self.error_body(f"The model `{wanted}` does not exist.", 404, "NotFoundError")
            return self.send_json(handler, 404, body)
        if path == "/v1/version":
            return self.send_json(handler, 200, {"release": self.version, "api": "1.0.0"})
        if path == "/v1/metadata":
            return self.send_json(handler, 200, self.metadata_body())
        if path == "/v1/metrics":
            return self.send_raw(handler, 200, self.metrics_text().encode(), "text/plain")
        return self.send_json(handler, 404, {"detail": "Not Found"})

    def metadata_body(self) -> dict[str, Any]:
        if self.metadata is not None:
            return self.metadata
        profile = hashlib.sha256(f"{self.model}:{self.version}".encode()).hexdigest()
        return {
            "version": self.version,
            "selectedModelProfileId": profile,
            "modelInfo": [{"modelUrl": f"ngc://nim/{self.model}:{self.version}",
                           "shortName": self.model}],
            "assetInfo": [],
            "licenseInfo": {},
            "repository_override": "",
        }

    def metrics_text(self) -> str:
        prefix = "sglang" if self.backend == "sglang" else "vllm"
        with self.lock:
            running = self.in_flight
        lines = []
        for name, value in (("num_requests_running", running), ("num_requests_waiting", 0)):
            lines += [
                f"# TYPE {prefix}:{name} gauge",
                f'{prefix}:{name}{{model_name="{self.model}"}} {float(value)}',
            ]
        return "\n".join(lines) + "\n"

    # answers on the wire

    def error_body(self, message: str, code: int, kind: str = "BadRequestError",
                   param: str | None = None) -> dict[str, Any]:
        if self.backend == "sglang":
            return {"object": "error", "message": message, "type": kind, "param": param,
                    "code": code}
        return {"error": {"message": message, "type": kind, "param": param, "code": code}}

    def send_json(self, handler: _Handler, status: int, body: Any) -> int:
        return self.send_raw(handler, status, json.dumps(body).encode(), "application/json")

    def send_raw(self, handler: _Handler, status: int, data: bytes, kind: str,
                 extra: Mapping[str, str] | None = None) -> int:
        handler.send_response(status)
        if kind:
            handler.send_header("Content-Type", kind)
        handler.send_header("Content-Length", str(len(data)))
        for name, value in (extra or {}).items():
            handler.send_header(name, value)
        self.echo_request_id(handler)
        if handler.command == "HEAD" or not data:
            self.mark_done(handler, status)
            handler.end_headers()
            return status
        handler.end_headers()
        if handler.release_slot is not None and len(data) > 1:
            # Keep the slot during the body write. A client can start again after the last byte.
            handler.wfile.write(data[:-1])
            data = data[-1:]
        self.mark_done(handler, status)
        handler.wfile.write(data)
        return status

    @staticmethod
    def mark_done(handler: _Handler, status: int) -> None:
        """Record the result and release the slot before the client can observe completion."""
        seen = getattr(handler, "seen", None)
        if seen is not None:
            seen.status, seen.ended = status, time.monotonic()
        if handler.release_slot is not None:  # a client that reads the whole answer may send the next request at once
            handler.release_slot()

    @staticmethod
    def echo_request_id(handler: _Handler) -> None:
        """NIM echoes X-Request-Id on inference answers."""
        rid = handler.headers.get("X-Request-Id")
        if rid and handler.command == "POST":
            handler.send_header("X-Request-Id", rid)

    # the chat simulation

    def post_chat(self, handler: _Handler, seen: Seen) -> int:
        with self.lock:
            self.in_flight += 1
            self.peak = max(self.peak, self.in_flight)
            over = self.fail_concurrent is not None and self.in_flight > self.fail_concurrent
        released = False

        def release() -> None:
            nonlocal released
            with self.lock:
                if not released:
                    released = True
                    self.in_flight -= 1

        handler.release_slot = release
        try:
            if over:
                body = self.error_body("The request queue is full.", 503, "ServiceUnavailableError")
                return self.send_json(handler, 503, body)
            if self.delay:
                time.sleep(self.delay)
            reply = self.complete(seen)
            if reply.status != 200:
                return self.send_json(handler, reply.status, reply.error)
            if seen.body.get("stream") is True and self.stream != "ignored":
                return self.send_stream(handler, seen.body, reply)
            return self.send_json(handler, 200, self.completion(reply))
        finally:
            release()
            handler.release_slot = None

    def fail(self, status: int, message: str, kind: str | None = None,
             param: str | None = None) -> Reply:
        kind = kind or ("NotFoundError" if status == 404 else "BadRequestError")
        return Reply(status=status, error=self.error_body(message, status, kind, param))

    def complete(self, seen: Seen) -> Reply:
        """The answer to one chat request, or the error vLLM (or SGLang) would give."""
        kind = seen.headers.get("content-type", "").split(";")[0].strip().lower()
        if kind != "application/json":
            return self.fail(400, "Unsupported Media Type: Only 'application/json' is allowed")
        body = seen.body
        if not isinstance(body, dict):
            return self.fail(400, "The request body is not a JSON object")
        messages = body.get("messages")
        if not isinstance(messages, list) or not messages:
            return self.fail(400, "messages: Field required")
        model = body.get("model")
        if model not in self.served_ids():
            return self.fail(404, f"The model `{model}` does not exist.", param="model")
        for name in self.reject_fields:
            if name in body:
                return self.fail(400, f"{name} is not supported for this model")
        images, bad = image_parts(messages)
        if bad:
            return self.fail(400, f"Invalid image: {bad}")
        if images and self.vlm is False:
            return self.fail(400, f"{self.root or self.model} is not a multimodal model")
        tools = body.get("tools")
        choice = body.get("tool_choice")
        if tools is not None and not tools:
            return self.fail(400, "`tools` must not be an empty array")
        if tools and not (isinstance(tools, list) and any(isinstance(t, dict) for t in tools)):
            return self.fail(400, "`tools` must be an array with at least one tool object")
        if tools and any(isinstance(t, dict) and not isinstance(t.get("function", {}), dict) for t in tools):
            return self.fail(400, "Each tool's `function` must be an object")
        for tool in tools or []:
            if isinstance(tool, dict):
                problem = tool_schema_problem(tool.get("function", {}).get("parameters"))
                if problem:
                    return self.fail(400, f"Invalid tool schema: {problem}", param="tools")
        if choice is not None and not tools:
            return self.fail(400, "When using `tool_choice`, `tools` must be set.")
        if tools and choice is None:
            choice = "auto"
        named = None
        if isinstance(choice, dict):
            if not isinstance(choice.get("function", {}), dict):
                return self.fail(400, "`tool_choice.function` must be an object")
            named = choice.get("function", {}).get("name")
            if named not in tool_names(tools):
                return self.fail(400, "The tool specified in `tool_choice` does not match any "
                                      "of the specified `tools`")
        if tools and choice != "none" and self.tools == "no_parser" and self.backend == "vllm":
            if choice == "auto":
                return self.fail(400, AUTO_NEEDS_PARSER)
            desc = f'function "{named}"' if named else f'"{choice}"'
            return self.fail(400, FORCED_NEEDS_PARSER.format(desc=desc))
        for name in ("max_completion_tokens", "max_tokens"):
            if body.get(name) is not None and not usable_token_budget(body[name]):
                return self.fail(400, f"`{name}` must be a positive integer", param=name)
        return self.generate(body, messages, images, choice, named)

    def generate(self, body: dict[str, Any], messages: list[Any], images: int, choice: Any,
                 named: str | None) -> Reply:
        prompt = last_user_text(messages)
        on = self.reasoning_wanted(body, messages)
        reply = Reply(model=body["model"], where=self.field_name, attr=self.reasoning_attr,
                      completion_id=self.next_id("chatcmpl-"))
        reasoning = reasoning_text(prompt) if on else None
        content: str | None = None
        calls: list[dict[str, Any]] | None = None
        finish = "stop"
        fmt = body.get("response_format")
        if isinstance(fmt, dict) and fmt.get("type") in ("json_schema", "json_object"):
            try:
                content, finish, into_reasoning = self.json_answer(fmt)
            except (ValueError, RecursionError) as exc:
                return self.fail(400, f"Invalid response_format schema: {exc}", param="response_format")
            if into_reasoning:
                reasoning, content = content, None
        elif body.get("tools") and choice != "none":
            reasoning, content, calls, finish = self.tool_answer(body, prompt, choice, named,
                                                                 reasoning)
        else:
            content = self.plain_answer(prompt, images)
            if body.get("tools") and self.tools == "none_empty":
                content = ""
            elif body.get("tools") and self.tools == "none_markup":
                first = next(t for t in body["tools"] if isinstance(t, dict))
                content = f"{self.markup(first, prompt)} {content}"
        switchable = self.reasoning in ("kwargs", "system", "effort")
        if switchable and not on and self.off_bug and content:
            if self.off_bug == "answer_in_reasoning":
                reasoning, content, reply.where = content, None, self.reasoning_attr
            else:
                reply.stream_misroute = True
        if self.control_tokens and content:
            content = CONTROL_TOKENS + content
        budget = body.get("max_completion_tokens") or body.get("max_tokens") or 4096
        reply.reasoning, reply.content, reply.calls, reply.finish = clip(
            reasoning, content, calls, finish, int(budget)
        )
        if reply.calls:
            prefix = "call_" if self.backend == "sglang" else "chatcmpl-tool-"
            for call in reply.calls:
                call["id"] = self.next_id(prefix)
        reply.prompt_tokens = self.prompt_tokens(body, images)
        reply.completion_tokens = (
            words(reply.reasoning) + words(reply.content) + call_cost(reply.calls)
        )
        return reply

    def reasoning_wanted(self, body: dict[str, Any], messages: list[Any]) -> bool:
        if self.reasoning in ("none", "always"):
            return self.reasoning == "always"
        if self.reasoning == "kwargs":
            kwargs = body.get("chat_template_kwargs")
            if isinstance(kwargs, dict) and self.reasoning_key in kwargs:
                return bool(kwargs[self.reasoning_key])
            return self.reasoning_default
        if self.reasoning == "effort":
            effort = body.get("reasoning_effort")
            return self.reasoning_default if effort is None else effort != "none"
        for message in messages:
            if isinstance(message, dict) and message.get("role") == "system":
                text = message_text(message).lower()
                if "/no_think" in text or "detailed thinking off" in text:
                    return False
                if "/think" in text or "detailed thinking on" in text:
                    return True
        tail = last_user_text(messages).rstrip().lower()
        if tail.endswith("/no_think"):
            return False
        if tail.endswith("/think"):
            return True
        return self.reasoning_default

    def plain_answer(self, prompt: str, images: int) -> str:
        if self.answer is not None:
            return self.answer
        low = prompt.lower()
        if images:
            return "Red" if self.vlm is True else "I do not see an image."
        if "image" in low:
            return "I do not see an image."
        for key, text in ANSWERS:
            if key in low:
                return text
        return "OK"

    def json_answer(self, fmt: dict[str, Any]) -> tuple[str, str, bool]:
        """(content, finish_reason, into the reasoning field)."""
        if self.json == "ignored":
            return "Sure. The name is NIM and the version is 2.", "stop", False
        if fmt.get("type") == "json_schema":
            spec = fmt.get("json_schema")
            schema = spec.get("schema") if isinstance(spec, dict) else None
            good = json.dumps(sample_schema(schema))
        else:
            good = json.dumps({"name": "NIM", "version": 2})
        if self.json == "invalid":
            broken = good[:-1] + "," + good[-1] if good[-1] in "}]" else "{" + good
            return broken, "stop", False
        if self.json == "truncated":
            return good[: max(1, len(good) // 2)], "length", False
        return good, "stop", self.json == "in_reasoning"

    def markup(self, tool: dict[str, Any], prompt: str) -> str:
        function = tool.get("function") or {}
        args = tool_args(function.get("parameters"), prompt, cities_in(prompt)[0])
        call = {"name": function.get("name", ""), "arguments": args}
        return f"<tool_call>\n{json.dumps(call)}\n</tool_call>"

    def tool_answer(self, body: dict[str, Any], prompt: str, choice: Any, named: str | None,
                    reasoning: str | None) -> tuple[str | None, str | None, Any, str]:
        """(reasoning, content, calls, finish_reason) for a request with tools."""
        tools = [t for t in body["tools"] if isinstance(t, dict)]
        tool = next((t for t in tools if (t.get("function") or {}).get("name") == named),
                    tools[0])
        function = tool.get("function") or {}
        mode = self.tools
        if mode == "no_parser":  # SGLang without a parser: the call comes back as text
            mode = "in_content"
        if (choice == "required" or named) and mode in ("prose", "in_content", "in_reasoning"):
            mode = "ok"  # guided decoding forces a valid call
        if mode == "in_content":
            return reasoning, self.markup(tool, prompt), None, "stop"
        if mode == "prose":
            return reasoning, "I cannot look that up right now.", None, "stop"
        if mode == "in_reasoning":
            text = f"{reasoning} {self.markup(tool, prompt)}" if reasoning else self.markup(
                tool, prompt)
            return text, None, None, "stop"
        cities = cities_in(prompt)
        parallel = (self.parallel_calls and named is None
                    and body.get("parallel_tool_calls", True) is not False)
        params = function.get("parameters") or {}
        calls = []
        for city in cities if parallel else cities[:1]:
            args = tool_args(params, prompt, city, wrong=mode == "wrong_args")
            if mode == "schema_mismatch":
                required = [key for key in (params.get("required") or []) if key in args]
                if required:
                    args.pop(required[-1])
                else:  # nothing required to drop: valid JSON of the wrong type (an array for an object schema)
                    args = ["does not match the schema"]
            text = json.dumps(args)
            arguments: Any = {
                "double_encoded": json.dumps(text),
                "arguments_object": args,
                "invalid_json": text[: len(text) // 2],
            }.get(mode, text)
            name = "search_web" if mode == "wrong_name" else function.get("name", "")
            calls.append({"name": name, "arguments": arguments})
        return reasoning, None, calls, "stop" if named else "tool_calls"

    def prompt_tokens(self, body: dict[str, Any], images: int) -> int:
        count = 3
        for message in body["messages"]:
            count += 4 + words(message_text(message))
        if body.get("tools"):
            count += words(json.dumps(body["tools"]))
        return count + (IMAGE_TOKENS * images if self.vlm is True else 0)

    # answers: plain JSON and server-sent events

    def usage(self, reply: Reply) -> dict[str, Any]:
        out: dict[str, Any] = {
            "prompt_tokens": reply.prompt_tokens,
            "total_tokens": reply.prompt_tokens + reply.completion_tokens,
            "completion_tokens": reply.completion_tokens,
            "prompt_tokens_details": None,
        }
        if self.backend == "sglang":
            out["reasoning_tokens"] = 0
        return out

    def message(self, reply: Reply) -> dict[str, Any]:
        msg: dict[str, Any] = {"role": "assistant", "content": None}
        if self.backend == "vllm":
            msg.update(refusal=None, annotations=None, audio=None, function_call=None)
        content = reply.content
        inline = reply.where in ("inline", "inline_close_only")
        if reply.reasoning is not None and inline:
            opening = "<think>" if reply.where == "inline" else ""
            cut = reply.finish == "length" and content is None
            content = f"{opening}{reply.reasoning}{'' if cut else '</think>'}{content or ''}"
        msg["content"] = content
        if reply.calls:
            msg["tool_calls"] = [self.wire_call(call, i) for i, call in enumerate(reply.calls)]
        else:
            empty = self.tool_calls_empty or ("null" if self.backend == "sglang" else "omit")
            if empty != "omit":
                msg["tool_calls"] = [] if empty == "list" else None
        field_name = reply.attr if inline else reply.where
        msg[field_name] = None if inline else reply.reasoning
        return msg

    def wire_call(self, call: dict[str, Any], index: int) -> dict[str, Any]:
        out: dict[str, Any] = {"id": call["id"], "type": "function",
                               "function": {"name": call["name"], "arguments": call["arguments"]}}
        if self.backend == "sglang":
            out["index"] = index
        return out

    def completion(self, reply: Reply) -> dict[str, Any]:
        choice: dict[str, Any] = {"index": 0, "message": self.message(reply), "logprobs": None,
                                  "finish_reason": reply.finish}
        body: dict[str, Any] = {"id": reply.completion_id, "object": "chat.completion",
                                "created": CREATED, "model": reply.model, "choices": [choice]}
        if self.backend == "sglang":
            choice["matched_stop"] = None
        else:
            choice.update(stop_reason=None, token_ids=None)
            body.update(service_tier=None, system_fingerprint=None)
        body["usage"] = self.usage(reply)
        if self.backend == "vllm":
            body.update(prompt_logprobs=None, prompt_token_ids=None, kv_transfer_params=None)
        return body

    def events(self, body: dict[str, Any], reply: Reply) -> list[str]:
        """The SSE events of one streamed answer, keep-alive comments included."""
        base = {"id": reply.completion_id, "object": "chat.completion.chunk",
                "created": CREATED, "model": reply.model}

        def chunk(delta: dict[str, Any], finish: str | None = None) -> str:
            choice = {"index": 0, "delta": delta, "logprobs": None, "finish_reason": finish}
            return "data: " + json.dumps({**base, "choices": [choice]}) + "\n\n"

        out = [chunk({"role": "assistant", "content": ""})]
        if self.stream != "empty":
            if reply.reasoning and reply.where in ("inline", "inline_close_only"):
                cut = reply.finish == "length" and reply.content is None
                text = ("<think>" if reply.where == "inline" else "") + reply.reasoning
                text += "" if cut else "</think>"
                out += [chunk({"content": piece}) for piece in pieces(text)]
            elif reply.reasoning:
                out += [chunk({reply.where: piece}) for piece in pieces(reply.reasoning)]
            content = reply.content
            for index, call in enumerate(reply.calls or []):
                first = {"index": index, "id": call["id"], "type": "function",
                         "function": {"name": call["name"], "arguments": ""}}
                args = call["arguments"]
                if not isinstance(args, str):
                    first["function"]["arguments"] = args
                out.append(chunk({"tool_calls": [first]}))
                for part in thirds(args) if isinstance(args, str) else []:
                    out.append(chunk({"tool_calls": [{"index": index,
                                                      "function": {"arguments": part}}]}))
            target = reply.attr if reply.stream_misroute else "content"
            out += [chunk({target: piece}) for piece in pieces(content or "")]
        if self.stream == "error_event":
            error = {"error": {"message": "fake engine failure mid-stream",
                               "type": "InternalServerError", "param": None, "code": 500}}
            out = out[:2] + ["data: " + json.dumps(error) + "\n\n"]
        else:
            out.append(chunk({}, reply.finish))
            options = body.get("stream_options")
            asked = isinstance(options, dict) and options.get("include_usage") is True
            if asked and self.stream != "no_usage":
                usage = {**base, "choices": [], "usage": self.usage(reply)}
                out.append("data: " + json.dumps(usage) + "\n\n")
        if self.stream not in ("no_done", "cut"):
            out.append(DONE_EVENT)
        if self.stream == "keepalive":
            out = [line for event in out for line in (": keep-alive\n\n", event)]
        return out

    def send_stream(self, handler: _Handler, body: dict[str, Any], reply: Reply) -> int:
        handler.send_response(200)
        handler.send_header("Content-Type", "text/event-stream; charset=utf-8")
        handler.send_header("Cache-Control", "no-cache")
        handler.send_header("Transfer-Encoding", "chunked")
        self.echo_request_id(handler)
        handler.end_headers()
        events = self.events(body, reply)
        for index, event in enumerate(events):
            if self.stream == "cut" and index == max(1, len(events) // 2):
                self.mark_done(handler, 200)
                handler.wfile.flush()
                handler.close_connection = True
                with contextlib.suppress(OSError):
                    handler.connection.shutdown(socket.SHUT_RDWR)
                return 200
            data = event.encode()
            frame = f"{len(data):x}\r\n".encode() + data + b"\r\n"
            done = event == DONE_EVENT
            if done:
                # Some clients stop at [DONE] without waiting for the HTTP chunk terminator.
                self.mark_done(handler, 200)
                frame += b"0\r\n\r\n"
            handler.wfile.write(frame)
            handler.wfile.flush()
            if done:
                return 200
            if self.chunk_delay:
                time.sleep(self.chunk_delay)
        self.mark_done(handler, 200)
        handler.wfile.write(b"0\r\n\r\n")
        handler.wfile.flush()
        return 200


# --- the fake NIM: pure helpers ------------------------------------------------------------------


@dataclass
class Reply:
    """One simulated answer. where: the reasoning field, or inline / inline_close_only; attr:
    the backend's reasoning field (where the off bugs put the answer)."""

    status: int = 200
    error: Any = None
    model: str = ""
    completion_id: str = ""
    where: str = "reasoning"
    attr: str = "reasoning"
    reasoning: str | None = None
    content: str | None = None
    calls: list[dict[str, Any]] | None = None
    finish: str = "stop"
    prompt_tokens: int = 0
    completion_tokens: int = 0
    stream_misroute: bool = False


ANSWERS = (
    ("single word ok", "OK"),
    ("capital of france", "Paris"),
    ("pens", "8"),
    ("2 + 2", "4"),
)
CITIES = ("Paris", "Tokyo", "London", "Berlin", "Santa Clara")


def message_text(message: Any) -> str:
    """The text of a message: a string content, or its text parts joined."""
    content = message.get("content") if isinstance(message, dict) else None
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(
            str(part.get("text", "")) for part in content
            if isinstance(part, dict) and part.get("type") == "text"
        )
    return ""


def last_user_text(messages: list[Any]) -> str:
    for message in reversed(messages):
        if isinstance(message, dict) and message.get("role") == "user":
            return message_text(message)
    return ""


def usable_token_budget(value: Any) -> bool:
    if isinstance(value, bool) or (isinstance(value, float) and not value.is_integer()):
        return False
    try:
        return int(value) > 0
    except (TypeError, ValueError, OverflowError):
        return False


def is_single_response(answer: list[Any]) -> bool:
    """A route value [status, body[, content type]] is one response; a list of those is a sequence."""
    return len(answer) >= 2 and isinstance(answer[0], int) and not isinstance(answer[0], bool)


def tool_names(tools: Any) -> list[str]:
    return [
        str((tool.get("function") or {}).get("name"))
        for tool in tools or [] if isinstance(tool, dict)
    ]


def image_parts(messages: list[Any]) -> tuple[int, str | None]:
    """(how many image_url parts, the first problem with one of them or None)."""
    count = 0
    for message in messages:
        content = message.get("content") if isinstance(message, dict) else None
        for part in content if isinstance(content, list) else []:
            if not (isinstance(part, dict) and part.get("type") == "image_url"):
                continue
            count += 1
            image = part.get("image_url")
            url = image.get("url", "") if isinstance(image, dict) else ""
            if not isinstance(url, str):
                return count, "not an http(s) or data:image URL"
            if url.startswith(("http://", "https://")):
                continue
            match = re.fullmatch(r"data:(image/[\w.+-]+);base64,(.*)", url, re.DOTALL)
            if not match:
                return count, "not an http(s) or data:image URL"
            try:
                data = base64.b64decode(match.group(2), validate=True)
            except ValueError:
                return count, "the base64 data does not decode"
            if match.group(1) == "image/png" and not data.startswith(b"\x89PNG\r\n\x1a\n"):
                return count, "the data is not a PNG"
    return count, None


def reasoning_text(prompt: str) -> str:
    low = prompt.lower()
    if "pens" in low:
        return ("Four pens at 3 dollars each cost 12 dollars. She pays with 20 dollars, so the "
                "change is 20 minus 12, which is 8.")
    if "weather" in low:
        return "The user wants the current weather, so I should call the tool with the city."
    return "The user asks a short question. I will read it carefully and then answer."


def sample(schema: Any) -> Any:
    """A value valid for a simple JSON schema: strings "NIM", integers 2, the first enum."""
    if not isinstance(schema, dict):
        return "NIM"
    if schema.get("enum"):
        return schema["enum"][0]
    if "const" in schema:
        return schema["const"]
    kind = schema.get("type")
    if isinstance(kind, list):
        kind = next((k for k in kind if k != "null"), "null")
    if kind == "object" or "properties" in schema:
        props = schema.get("properties") or {}
        return {name: sample(sub) for name, sub in props.items()}
    if kind == "array":
        items = schema.get("items")
        return [sample(items)] if isinstance(items, dict) else []
    return {"integer": 2, "number": 2, "boolean": True, "null": None}.get(str(kind), "NIM")


def sample_schema(schema: Any) -> Any:
    """Generate bounded structured output for the simple schema subset used by the evals."""
    fields = {
        "object": {"properties", "required", "additionalProperties"},
        "array": {"items", "minItems", "maxItems"},
        "string": {"minLength", "maxLength"},
        "integer": {"minimum", "maximum"},
        "number": {"minimum", "maximum"},
        "boolean": set(),
        "null": set(),
    }
    types = {"object": (dict,), "array": (list,), "string": (str,), "integer": (int,),
             "number": (int, float), "boolean": (bool,), "null": (type(None),)}
    annotations = {"type", "title", "description", "default", "examples", "$schema"}
    remaining = 8192

    def spend(size: int) -> None:
        nonlocal remaining
        remaining -= size
        if remaining < 0:
            raise ValueError("sample is too large")

    def size_of(node: dict[str, Any], minimum: str, maximum: str, default: int) -> int:
        lower, upper = node.get(minimum, 0), node.get(maximum, sys.maxsize)
        if type(lower) is not int or type(upper) is not int or not 0 <= lower <= upper:
            raise ValueError(f"invalid {minimum}/{maximum} bounds")
        size = min(max(default, lower), upper)
        spend(size)
        return size

    def value(node: Any, depth: int = 0) -> Any:
        if depth > 64:
            raise ValueError("schema nesting exceeds 64 levels")
        spend(1)
        if node is True:
            return "NIM"
        if not isinstance(node, dict):
            raise ValueError("expected a schema object")
        declared = node.get("type", [])
        kinds = declared if isinstance(declared, list) else [declared]
        if "type" in node and (not kinds or not all(isinstance(k, str) and k in fields for k in kinds)):
            raise ValueError(f"unsupported schema type {declared!r}")
        keywords = node.keys() - annotations
        if "const" in keywords or "enum" in keywords:
            if keywords == {"const"}:
                literals = [node["const"]]
            elif keywords == {"enum"} and isinstance(node["enum"], list) and node["enum"]:
                literals = node["enum"]
            else:
                raise ValueError("const or enum must be used without other constraints")
            for literal in literals:
                integral_float = isinstance(literal, float) and literal.is_integer()
                if not kinds or any(type(literal) in types[k] or (k == "integer" and integral_float) for k in kinds):
                    spend(len(json.dumps(literal, allow_nan=False)))
                    return literal
            raise ValueError("literal does not match the schema type")
        kind = "object" if "properties" in node else "string"
        if kinds:
            kind = next((k for k in kinds if k != "null"), "null")
        unknown = keywords - fields[kind]
        if unknown:
            raise ValueError(f"unsupported schema keywords: {', '.join(sorted(unknown))}")
        if kind == "object":
            props, required = node.get("properties", {}), node.get("required", [])
            if not isinstance(props, dict) or not isinstance(required, list) or not all(
                isinstance(name, str) and name in props for name in required
            ):
                raise ValueError("required properties must be declared")
            out = {}
            for name, sub in props.items():
                spend(len(name))
                out[name] = value(sub, depth + 1)
            return out
        if kind == "array":
            items = node.get("items", True)
            size = size_of(node, "minItems", "maxItems", int(isinstance(items, dict)))
            return [value(items, depth + 1) for _ in range(size)]
        if kind == "string":
            size = size_of(node, "minLength", "maxLength", len("NIM"))
            return "NIM"[:size].ljust(size, "x")
        if kind in ("integer", "number"):
            limit = sys.float_info.max
            lower, upper = node.get("minimum", -limit), node.get("maximum", limit)
            if (type(lower) not in (int, float) or type(upper) not in (int, float)
                    or not -limit <= lower <= upper <= limit):
                raise ValueError("invalid minimum/maximum bounds")
            if kind == "integer":
                lower, upper = math.ceil(lower), math.floor(upper)
                if lower > upper:
                    raise ValueError("no integer fits minimum/maximum bounds")
            return min(max(2, lower), upper)
        return True if kind == "boolean" else None

    return value(schema)


def cities_in(prompt: str) -> list[str]:
    """The known cities a prompt names, in order; Paris when it names none."""
    low = prompt.lower()
    found = sorted((low.find(c.lower()), c) for c in CITIES if c.lower() in low)
    return [c for _, c in found] or ["Paris"]


def tool_schema_problem(params: Any) -> str | None:
    """Check the shapes the tool argument sampler reads."""
    if params is None:
        return None
    if not isinstance(params, dict):
        return "`parameters` must be an object"
    pending = [params]
    while pending:
        schema = pending.pop()
        properties = schema.get("properties", {})
        if not isinstance(properties, dict):
            return "`properties` must be an object"
        if "enum" in schema and not isinstance(schema["enum"], list):
            return "`enum` must be an array"
        pending.extend(sub for sub in properties.values() if isinstance(sub, dict))
        items = schema.get("items")
        if isinstance(items, dict):
            pending.append(items)
    return None


def tool_args(params: Any, prompt: str, city: str, wrong: bool = False) -> dict[str, Any]:
    """Arguments for a tool's parameters: the city, the enum value the prompt names (else the
    first), a sample for the rest. `wrong` keeps the schema but changes the values."""
    props = params.get("properties") if isinstance(params, dict) else None
    low = prompt.lower()
    out: dict[str, Any] = {}
    for key, sub in (props or {}).items():
        sub = sub if isinstance(sub, dict) else {}
        enum = sub.get("enum")
        kind = sub.get("type")
        if enum:
            said = [v for v in enum if isinstance(v, str) and v.lower() in low]
            value = said[0] if said else enum[0]
            if wrong:
                value = next((v for v in enum if v != value), value)
        elif key in ("city", "location") and (kind == "string" or isinstance(kind, list) and "string" in kind):
            value = ("Paris" if city.lower() == "london" else "London") if wrong else city
        else:
            value = sample(sub)
        out[key] = value
    return out


def words(text: str | None) -> int:
    """Tokens, as the fake counts them: whitespace-separated words."""
    return len(text.split()) if text else 0


def cut_words(text: str, count: int) -> str:
    return "".join(re.findall(r"\S+\s*", text)[:count]).rstrip()


def call_cost(calls: list[dict[str, Any]] | None) -> int:
    return sum(4 + words(json.dumps(c["arguments"])) for c in calls or [])


def clip(reasoning: str | None, content: str | None, calls: Any, finish: str,
         budget: int) -> tuple[str | None, str | None, Any, str]:
    """Spend max_tokens as an engine does: reasoning first, then the calls or the answer."""
    used = words(reasoning)
    if used > budget:
        return cut_words(reasoning or "", budget), None, None, "length"
    if calls and used + call_cost(calls) > budget:
        return reasoning, None, None, "length"
    if content and used + words(content) > budget:
        return reasoning, cut_words(content, budget - used) or None, calls, "length"
    return reasoning, content, calls, finish


def pieces(text: str) -> list[str]:
    """Stream deltas: one word each, whitespace kept, so the joined deltas equal the text."""
    return re.findall(r"\S+\s*|\s+", text)


def thirds(text: str) -> list[str]:
    """Tool-call arguments arrive in fragments."""
    size = max(1, -(-len(text) // 3))
    return [text[i:i + size] for i in range(0, len(text), size)]



# --- the endpoints of a world ------------------------------------------------------------------


def load_endpoints(path: str) -> list[dict[str, Any]]:
    with open(path, encoding="utf-8") as fh:
        world = json.load(fh)
    endpoints = world.get("nim_endpoints", [])
    if not isinstance(endpoints, list):
        raise ValueError(f"nim_endpoints must be a list, not {type(endpoints).__name__}")
    return endpoints


def knobs_of(endpoint: dict[str, Any]) -> dict[str, Any]:
    knobs = dict(endpoint.get("knobs") or {})
    for key in ("extra_models", "reject_fields"):
        if key in knobs:
            knobs[key] = tuple(knobs[key])
    return knobs


def parse_port(value: Any) -> int:
    """The port of an endpoint: an int or a decimal string in 1..65535, else ValueError."""
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise ValueError(f"invalid port {value!r}")
    port = int(value)
    if not 1 <= port <= 65535:
        raise ValueError(f"port {port} is out of range")
    return port


def build(endpoint: dict[str, Any]) -> FakeNim:
    return FakeNim(endpoint["model"], port=parse_port(endpoint["port"]), **knobs_of(endpoint))


def problems(path: str) -> list[str]:
    found: list[str] = []
    try:
        endpoints = load_endpoints(path)
    except (OSError, ValueError) as exc:
        return [f"{path}: {exc}"]
    ports: list[int] = []
    for number, endpoint in enumerate(endpoints):
        try:
            ports.append(parse_port(endpoint["port"]))
            build(endpoint)
        except (KeyError, TypeError, ValueError) as exc:
            found.append(f"nim_endpoints[{number}]: {exc}")
    if len(set(ports)) != len(ports):
        found.append("nim_endpoints: a port is listed twice")
    return found


def is_world_endpoint(port: int, fingerprint: str) -> bool:
    connection = HTTPConnection("127.0.0.1", port, timeout=0.2)
    try:
        connection.request("GET", WORLD_ID_PATH)
        response = connection.getresponse()
        return response.status == 204 and response.getheader(WORLD_ID_HEADER) == fingerprint
    except (OSError, HTTPException):
        return False
    finally:
        connection.close()


def serve(path: str) -> int:
    endpoints = load_endpoints(path)
    if not endpoints:
        sys.stderr.write("fake_nim: no endpoints started\n")
        return 1
    # The startup hook hashes the same endpoint configuration to identify its own responders.
    fingerprint = hashlib.sha256(json.dumps(endpoints, sort_keys=True).encode()).hexdigest()
    servers = []
    try:
        for endpoint in endpoints:
            nim = build(endpoint)
            nim.world_fingerprint = fingerprint
            try:
                servers.append(nim.start())
            except OSError as exc:
                if exc.errno == errno.EADDRINUSE:
                    if is_world_endpoint(nim.port, fingerprint):
                        continue
                    sys.stderr.write(f"fake_nim: 127.0.0.1:{nim.port} does not serve this fake NIM world\n")
                else:
                    sys.stderr.write(f"fake_nim: cannot listen on 127.0.0.1:{nim.port}: {exc}\n")
                return 1
        if not servers:
            return 0  # Every endpoint is already served by this world.
        signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        return 0
    finally:
        for nim in servers:
            nim.stop()


def main(argv: list[str]) -> int:
    default = os.environ.get("NIMGYM_WORLD") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "world.json")
    if argv[:1] == ["--check"]:
        found = problems(argv[1] if len(argv) > 1 else default)
        for line in found:
            sys.stderr.write(f"world problem: {line}\n")
        if not found:
            sys.stdout.write("endpoints ok\n")
        return 1 if found else 0
    if argv[:1] == ["serve"]:
        return serve(argv[1] if len(argv) > 1 else default)
    sys.stderr.write("usage: fake_nim.py serve [WORLD] | fake_nim.py --check [WORLD]\n")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
