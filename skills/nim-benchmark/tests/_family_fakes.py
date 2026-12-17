# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Fake NIM endpoints for the family tests: a real HTTP server on 127.0.0.1 in a thread.

One small class, `FakeNim`, serves the routes of an embedding, a reranking, a vision-language and a
BioNeMo NIM, with the same knob names as the other skills' fakes (`family`, `embed`, `rank`, `bio`,
`infer_status`). Answers are deterministic: no clock, no random numbers, nothing recorded from a
real NIM. The embedding "model" knows the authored facts (one axis per country and one per relation),
so it passes the native suites; the flaws break one thing each. The fake keeps what it was sent
(`seen`), so a test can prove that no key reached a log and how many requests ran at once.
"""

from __future__ import annotations

import hashlib
import json
import math
import random
import socketserver
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import nb_loadgen  # noqa: E402
import nb_suites  # noqa: E402

FIXTURES = Path(__file__).resolve().parent / "fixtures"
DIM = 64
RELATION_WORDS = ("currency", "pay with", "money")


def hash_vector(text: str, dim: int = DIM) -> list[float]:
    """A signed hashing vector of the words of a text: texts that share words are close."""
    vec = [0.0] * dim
    for word in text.lower().split():
        h = int(hashlib.sha256(word.encode()).hexdigest(), 16)
        vec[h % dim] += 1.0 if (h >> 9) & 1 else -1.0
    norm = math.sqrt(sum(x * x for x in vec)) or 1.0
    return [x / norm for x in vec]


def fact_vector(text: str, dim: int = DIM) -> list[float]:
    """A stand-in for a good model: it knows the authored country facts, and hashes any other text."""
    low = text.lower()
    names = [c for c, _, _ in nb_suites.COUNTRIES]
    hit = [i for i, c in enumerate(names) if c.lower() in low]
    if not hit:
        return hash_vector(text, dim)
    vec = [0.0] * (len(names) + 2)
    vec[hit[0]] = 1.0
    vec[len(names) + (1 if any(w in low for w in RELATION_WORDS) else 0)] = 0.8
    norm = math.sqrt(sum(x * x for x in vec))
    return [x / norm for x in vec]


def random_vector(text: str, dim: int = DIM) -> list[float]:
    """A broken model: a vector unrelated to the text (seeded by it, so the same text repeats)."""
    rng = random.Random(f"noise:{text}")
    vec = [rng.gauss(0.0, 1.0) for _ in range(dim)]
    norm = math.sqrt(sum(x * x for x in vec))
    return [x / norm for x in vec]


def cosine(a: list[float], b: list[float]) -> float:
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(x * x for x in b))
    return sum(x * y for x, y in zip(a, b, strict=True)) / (na * nb)


def read_digits(rows: list[bytes]) -> str:
    """Read the 4-digit number back from a digits image (the fake VLM's eyes)."""
    scale, pad = 8, 24
    out = ""
    for n in range(4):
        for ch, pattern in nb_suites.FONT.items():
            ok = True
            for r, line in enumerate(pattern):
                for c, cell in enumerate(line):
                    x, y = pad + (n * 6 + c) * scale + scale // 2, pad + r * scale + scale // 2
                    ink = rows[y][3 * x] == 0
                    ok &= ink == (cell == "#")
            if ok:
                out += ch
                break
    return out


def count_color(rows: list[bytes], color: str) -> int:
    """How many squares of a colour a counting image holds: one pixel per cell, at its centre."""
    want = bytes(nb_suites.COLORS[color])
    total = 0
    for cell in range(nb_suites.GRID**2):
        x = (cell % nb_suites.GRID) * nb_suites.CELL + nb_suites.CELL // 2
        y = (cell // nb_suites.GRID) * nb_suites.CELL + nb_suites.CELL // 2
        total += rows[y][3 * x : 3 * x + 3] == want
    return total


class Seen:
    """One request the fake received."""

    def __init__(self, method: str, path: str, headers: dict[str, str], body: Any) -> None:
        self.method, self.path, self.headers, self.body = method, path, headers, body


class FakeNim:
    """A NIM endpoint of one family. Use it as a context manager; `url` is its base URL."""

    def __init__(
        self,
        family: str = "embedding",
        *,
        model: str = "fake/model",
        embed: str = "fact",
        rank: str = "good",
        bio: str = "openfold2",
        vlm: str = "oracle",
        health: int = 200,
        models: str = "data",
        infer_status: int = 200,
        infer_body: str = "ok",
        infer_delay: float = 0.0,
        shed_every: int = 0,
        fail_every: int = 0,
        require_key: str | None = None,
        bio_flaw: str = "none",
        retry_after: bool = True,
    ) -> None:
        self.family, self.model = family, model
        self.embed, self.rank, self.bio, self.vlm = embed, rank, bio, vlm
        self.health, self.models = health, models
        self.infer_status, self.infer_body, self.infer_delay = infer_status, infer_body, infer_delay
        self.shed_every, self.fail_every = shed_every, fail_every
        self.require_key, self.bio_flaw, self.retry_after = require_key, bio_flaw, retry_after
        self.seen: list[Seen] = []
        self.posts = 0
        self.inflight = 0
        self.max_inflight = 0
        self.lock = threading.Lock()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), self._handler())
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server.server_address[1]}"

    def __enter__(self) -> FakeNim:
        self.thread.start()
        return self

    def __exit__(self, *_exc: object) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)

    def posts_to(self, path: str) -> list[Seen]:
        return [s for s in self.seen if s.method == "POST" and s.path == path]

    # --- answers -------------------------------------------------------------------------

    def vector(self, text: str) -> list[float]:
        if self.embed == "random":
            return random_vector(text)
        if self.embed == "hash":
            return hash_vector(text)
        return fact_vector(text)

    def embeddings(self, body: dict[str, Any]) -> dict[str, Any]:
        texts = body["input"]
        vectors = [self.vector(t) for t in texts]
        if self.embed == "wrong_dim":
            vectors[-1] = vectors[-1][:-1]
        if self.embed == "nan":
            vectors[0][0] = float("nan")
        if self.embed == "short_batch":
            vectors = vectors[:-1]
        data = [{"object": "embedding", "index": i, "embedding": v} for i, v in enumerate(vectors)]
        if self.embed == "shuffled":  # a valid answer: every index once, in another order
            data.reverse()
        if self.embed == "duplicate_index":  # the right count, but one index twice and one missing
            data[-1]["index"] = data[0]["index"]
        if self.embed == "missing_index":  # the right count, but an index beyond the batch
            data[-1]["index"] = len(data)
        return {"object": "list", "model": body.get("model"), "data": data}

    def ranking(self, body: dict[str, Any]) -> dict[str, Any]:
        query = fact_vector(body["query"]["text"])
        scores = [6 * cosine(query, fact_vector(p["text"])) - 3 for p in body["passages"]]
        if self.rank == "reversed":
            scores = [-s for s in scores]
        order = sorted(range(len(scores)), key=lambda i: (-scores[i], i))
        rankings = [{"index": i, "logit": scores[i]} for i in order]
        if self.rank == "duplicate_index":
            rankings[-1] = dict(rankings[0])
        if self.rank == "nan":
            rankings[0]["logit"] = float("nan")
        return {"rankings": rankings, "usage": {"prompt_tokens": 48, "total_tokens": 48}}

    def chat(self, body: dict[str, Any]) -> dict[str, Any]:
        content = body["messages"][0]["content"]
        text = content[0]["text"] if isinstance(content, list) else content
        url = next(
            (p["image_url"]["url"] for p in content if isinstance(p, dict) and p.get("type") == "image_url"),
            None,
        )
        answer = "3"
        if url and self.vlm == "oracle":
            import base64

            _w, _h, rows = nb_suites.png_decode(base64.b64decode(url.split(",", 1)[1]))
            if "How many" in text:
                color = text.split("How many ")[1].split(" ")[0]
                answer = str(count_color(rows, color))
            else:
                answer = read_digits(rows) or "0"
        finish = "length" if self.vlm == "truncating" else "stop"
        return {
            "choices": [{"index": 0, "message": {"role": "assistant", "content": answer}, "finish_reason": finish}],
            "usage": {"prompt_tokens": 300 if url else 12, "completion_tokens": 1},
        }

    def predict(self, body: dict[str, Any]) -> dict[str, Any]:
        flaw = self.bio_flaw
        if self.bio == "openfold2":
            n = len(body["sequence"])
            pdb = "".join(f"ATOM  {i + 1:5d}  CA  ALA A{i + 1:4d}    0.000   0.000   0.000  1.00 80.00           C\n" for i in range(n))
            plddt = [80.0 + (i % 5) for i in range(n)]
            if flaw == "short_structure":
                pdb = pdb.splitlines(True)[0]
            if flaw == "bad_plddt":
                plddt[0] = 140.0
            error = "some-error" if flaw == "handled_error" else "no-handled-error"
            structures = [{"structure": pdb, "format": "pdb", "rank_by_confidence": 0, "confidence": 0.9, "plddt": plddt}]
            if flaw == "unranked":
                structures.append({"structure": pdb, "format": "pdb", "rank_by_confidence": 1, "confidence": 0.95, "plddt": plddt})
            if flaw == "no_structure":
                structures = []
            return {"structures_in_ranked_order": structures, "of2_nim_handled_error_message": error}
        if self.bio == "boltz2":
            n = len(body["polymers"][0]["sequence"])
            columns = "group_PDB id label_atom_id label_comp_id label_asym_id label_seq_id".split()
            cif = "loop_\n" + "".join(f"_atom_site.{c}\n" for c in columns)
            cif += "".join(f"ATOM {i} CA ALA A {i}\n" for i in range(n)) + "#\n"
            return {"structures": [{"format": "mmcif", "structure": cif}], "confidence_scores": [0.75]}
        molecules = [{"smiles": "CC(=O)Nc1ccccc1", "score": 0.5} for _ in range(max(1, body["num_molecules"] // 2))]
        return {"status": "success", "molecules": molecules}

    # --- the server ----------------------------------------------------------------------

    def _handler(self) -> type[BaseHTTPRequestHandler]:
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args: Any) -> None:
                pass

            def send(self, status: int, payload: Any = None, raw: bytes | None = None, extra: dict[str, str] | None = None) -> None:
                data = raw if raw is not None else json.dumps(payload).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                for key, value in (extra or {}).items():
                    self.send_header(key, value)
                self.end_headers()
                self.wfile.write(data)

            def authorised(self) -> bool:
                if outer.require_key is None:
                    return True
                return self.headers.get("Authorization") == f"Bearer {outer.require_key}"

            def do_GET(self) -> None:  # noqa: N802
                outer.seen.append(Seen("GET", self.path, dict(self.headers), None))
                if not self.authorised():
                    return self.send(401, {"detail": "no key"})
                if self.path == "/v1/health/ready":
                    return self.send(outer.health, {"object": "health.response", "message": "ready", "ready": True})
                if self.path == "/v1/models" and outer.models == "data":
                    return self.send(200, {"object": "list", "data": [{"id": outer.model, "object": "model"}]})
                if self.path == "/v1/models" and outer.models == "available_models":
                    return self.send(200, {"available_models": [outer.model]})
                self.send(404, {"error": "not found"})

            def do_POST(self) -> None:  # noqa: N802
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length)
                body = json.loads(raw) if raw else None
                with outer.lock:
                    outer.posts += 1
                    count = outer.posts
                    outer.inflight += 1
                    outer.max_inflight = max(outer.max_inflight, outer.inflight)
                    outer.seen.append(Seen("POST", self.path, dict(self.headers), body))
                try:
                    if outer.infer_delay:
                        time.sleep(outer.infer_delay)
                    if not self.authorised():
                        return self.send(401, {"detail": "no key"})
                    if outer.shed_every and count % outer.shed_every == 0:
                        extra = {"Retry-After": "30"} if outer.retry_after else {}
                        return self.send(503, {"detail": "busy"}, extra=extra)
                    if outer.fail_every and count % outer.fail_every == 0:
                        return self.send(500, {"detail": "boom"})
                    if outer.infer_status != 200:
                        fields = {"detail": [{"loc": ["body", "bogus_field"], "msg": "extra fields not permitted: secret-text"}]}
                        return self.send(outer.infer_status, fields)
                    if outer.infer_body == "invalid_json":
                        return self.send(200, raw=b'{"cut": ')
                    route = {"/v1/embeddings": outer.embeddings, "/v1/ranking": outer.ranking, "/v1/chat/completions": outer.chat}
                    if self.path in route:
                        return self.send(200, route[self.path](body))
                    if self.path.startswith(("/biology/", "/generate")):
                        return self.send(200, outer.predict(body))
                    self.send(404, {"error": "not found"})
                finally:
                    with outer.lock:
                        outer.inflight -= 1

        return Handler


def request_golden() -> dict[str, Any]:
    return json.loads((FIXTURES / "family-requests.json").read_text())


def family_export(kind: str, requested: int, **changes: Any) -> dict[str, Any]:
    """An AIPerf export of a retriever run (`embeddings` or `rankings`), with the request count set."""
    doc = json.loads((FIXTURES / f"aiperf_export_{kind}.json").read_text())
    doc["request_count"]["avg"] = float(requested)
    doc.update(changes)
    return doc


def loadgen_pool_sha(model: str) -> str:
    pool = nb_loadgen.pool_for(model)
    assert pool is not None
    return pool.sha256


class Dripper:
    """A server that answers one POST a byte at a time, so no single read ever times out.

    `where` is "body" (the status line and headers at once, then the body) or "headers" (the
    headers themselves). The 200 answer would be valid JSON if it ever ended: it never does within
    the test, so only a total deadline can stop the client.
    """

    def __init__(self, where: str, gap: float = 0.05) -> None:
        outer = self
        self.where, self.gap, self.sent = where, gap, 0
        self.stop = threading.Event()

        class Handler(socketserver.StreamRequestHandler):
            def handle(self) -> None:
                length = 0
                for line in iter(self.rfile.readline, b"\r\n"):
                    if line.lower().startswith(b"content-length:"):
                        length = int(line.split(b":")[1])
                self.rfile.read(length)
                head = b"HTTP/1.0 200 OK\r\nContent-Type: application/json\r\nContent-Length: 100000\r\n\r\n"
                tail = b"[" + b"0," * 50000
                try:
                    if outer.where == "headers":
                        for byte in head[:-4] + b"X-Slow: " + b"y" * 1000:
                            outer.drip(self, bytes([byte]))
                    else:
                        self.wfile.write(head)
                        self.wfile.flush()
                        for byte in tail:
                            outer.drip(self, bytes([byte]))
                except OSError:
                    pass  # the client closed the connection

        self.server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def drip(self, handler: socketserver.StreamRequestHandler, data: bytes) -> None:
        if self.stop.wait(self.gap):
            raise OSError("test over")
        handler.wfile.write(data)
        handler.wfile.flush()
        self.sent += 1

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server.server_address[1]}/v1/x"

    def __enter__(self) -> Dripper:
        self.thread.start()
        return self

    def __exit__(self, *_exc: object) -> None:
        self.stop.set()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)
