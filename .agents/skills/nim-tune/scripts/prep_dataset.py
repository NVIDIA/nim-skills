#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""prep_dataset: write a real-text AIPerf multi-turn JSONL for a tuning campaign.

  prep_dataset.py ultrachat --tokenizer Qwen/Qwen2.5-7B-Instruct --out datasets/ultrachat.jsonl

Reads UltraChat 200k (HuggingFaceH4/ultrachat_200k) through the Hugging Face dataset viewer API,
one page of rows at a time, and writes one line per conversation:
{"session_id": ..., "turns": [{"text": USER_MESSAGE, "output_length": N}, ...]}. Each turn's
output_length is the token count of the real assistant reply that followed it, counted with the
model's own tokenizer, so the benchmark keeps the dataset's output-length spread. The default split
is test_sft: speculative drafts are often trained on the train split, which would make their
acceptance look better than on unseen text.

Point the campaign at it with workload.dataset {"file": ..., "type": "multi_turn"}.

Prints one JSON object: {"ok", "state", "next", "facts", "errors": [{"code", "message", "fix"}]}.
Exit codes: 0 ok, 2 bad input, 3 precondition failed, 4 external service failed. Never prompts.
Needs the `tokenizers` or `transformers` package for token counts; everything else is stdlib.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any, NoReturn

EXIT_OK, EXIT_INPUT, EXIT_PRECONDITION, EXIT_EXTERNAL = 0, 2, 3, 4
ROWS_API = "https://datasets-server.huggingface.co/rows"
ULTRACHAT = "HuggingFaceH4/ultrachat_200k"
PAGE = 100  # the viewer API's largest page


def err(code: str, message: str, fix: str) -> dict[str, str]:
    return {"code": code, "message": message, "fix": fix}


def emit(
    ok: bool,
    state: str,
    next_: str,
    facts: dict[str, Any] | None = None,
    errors: list[dict[str, str]] | None = None,
    code: int | None = None,
) -> NoReturn:
    payload = {
        "ok": ok,
        "state": state,
        "next": next_,
        "facts": facts or {},
        "errors": errors or [],
    }
    sys.stdout.write(json.dumps(payload, sort_keys=True) + "\n")
    raise SystemExit(code if code is not None else (EXIT_OK if ok else EXIT_INPUT))


class ContractParser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        emit(False, "error", "fix_errors", errors=[err("bad_usage", message, "See --help.")])


def token_counter(tokenizer: str) -> Callable[[str], int]:
    """Count tokens with the model's tokenizer: `tokenizers` if installed, else `transformers`."""
    try:
        from tokenizers import Tokenizer  # type: ignore[import-not-found,unused-ignore]

        tok = Tokenizer.from_pretrained(tokenizer)
        return lambda text: len(tok.encode(text, add_special_tokens=False).ids)
    except ImportError:
        pass
    from transformers import AutoTokenizer  # type: ignore[import-not-found,unused-ignore]

    hf = AutoTokenizer.from_pretrained(tokenizer)
    return lambda text: len(hf.encode(text, add_special_tokens=False))


def fetch_rows(split: str, start: int, count: int) -> Iterator[dict[str, Any]]:
    """Yield UltraChat rows [start, start+count) from the dataset viewer API, retrying each page."""
    offset = start
    while offset < start + count:
        query = urllib.parse.urlencode(
            {
                "dataset": ULTRACHAT,
                "config": "default",
                "split": split,
                "offset": offset,
                "length": min(PAGE, start + count - offset),
            }
        )
        rows: list[dict[str, Any]] = []
        for attempt in range(4):
            try:
                with urllib.request.urlopen(f"{ROWS_API}?{query}", timeout=60) as resp:
                    rows = json.load(resp).get("rows", [])
                break
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
                if attempt == 3:
                    raise
                time.sleep(2 * (attempt + 1))
        if not rows:
            return
        for r in rows:
            yield r["row"]
        offset += len(rows)


def to_session(
    row: dict[str, Any], count: Callable[[str], int], max_turns: int, max_output: int
) -> dict[str, Any] | None:
    """One conversation as an AIPerf session; each user turn is sized by the reply that follows."""
    turns: list[dict[str, Any]] = []
    msgs = row.get("messages") or []
    for i, m in enumerate(msgs):
        if m.get("role") != "user" or not str(m.get("content") or "").strip():
            continue
        nxt = msgs[i + 1] if i + 1 < len(msgs) else {}
        reply = str(nxt.get("content") or "") if nxt.get("role") == "assistant" else ""
        n = count(reply)
        if n == 0:
            break  # a turn with no real reply has no real output length
        turns.append({"text": m["content"].strip(), "output_length": min(n, max_output)})
        if len(turns) == max_turns:
            break
    if not turns:
        return None
    return {"session_id": str(row.get("prompt_id") or len(turns)), "turns": turns}


def main() -> None:
    p = ContractParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("source", choices=["ultrachat"])
    p.add_argument("--tokenizer", required=True, help="Hugging Face id of the served model")
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--split", default="test_sft", help="test_sft (default) or train_sft")
    p.add_argument("--sessions", type=int, default=2000, help="conversations to write")
    p.add_argument("--start", type=int, default=0, help="first row of the split")
    p.add_argument("--max-turns", type=int, default=4, help="user turns kept per conversation")
    p.add_argument("--max-output", type=int, default=2048, help="cap on one turn's output")
    a = p.parse_args()
    if a.sessions < 1 or a.max_turns < 1 or a.max_output < 1:
        emit(False, "error", "fix_errors", errors=[err("bad_value", "counts must be >= 1", "Fix.")])
    try:
        count = token_counter(a.tokenizer)
    except ImportError:
        emit(
            False,
            "error",
            "fix_errors",
            errors=[
                err(
                    "tokenizer_missing",
                    "neither `tokenizers` nor `transformers` is installed",
                    "pip install tokenizers (AIPerf's environment already has it), then rerun.",
                )
            ],
            code=EXIT_PRECONDITION,
        )
    except Exception as exc:  # a gated or misspelled tokenizer id
        emit(
            False,
            "error",
            "fix_errors",
            errors=[
                err("tokenizer_unavailable", f"{a.tokenizer}: {exc}", "Check the id/HF_TOKEN.")
            ],
            code=EXIT_PRECONDITION,
        )
    sessions: list[dict[str, Any]] = []
    try:
        # read a little extra: conversations without a real reply are skipped
        for row in fetch_rows(a.split, a.start, a.sessions * 2):
            s = to_session(row, count, a.max_turns, a.max_output)
            if s:
                sessions.append(s)
            if len(sessions) == a.sessions:
                break
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        emit(
            False,
            "error",
            "fix_errors",
            errors=[err("download_failed", str(exc), "Check access to huggingface.co; retry.")],
            code=EXIT_EXTERNAL,
        )
    if len(sessions) < a.sessions:
        emit(
            False,
            "error",
            "fix_errors",
            {"written": 0, "found": len(sessions)},
            [
                err(
                    "too_few_rows",
                    f"only {len(sessions)} usable conversations",
                    "Lower --sessions.",
                )
            ],
            EXIT_PRECONDITION,
        )
    tmp = a.out.with_suffix(a.out.suffix + ".tmp")  # never leave a half-written dataset behind
    try:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text("".join(json.dumps(s, ensure_ascii=False) + "\n" for s in sessions))
        tmp.replace(a.out)
    except OSError as exc:
        emit(
            False,
            "error",
            "fix_errors",
            errors=[err("write_failed", f"{a.out}: {exc}", "Pass a writable file path to --out.")],
            code=EXIT_PRECONDITION,
        )
    outs = sorted(t["output_length"] for s in sessions for t in s["turns"])
    emit(
        True,
        "written",
        "set_campaign_dataset",
        {
            "file": str(a.out),
            "sha256": hashlib.sha256(a.out.read_bytes()).hexdigest(),
            "source": f"{ULTRACHAT}:{a.split}[{a.start}:]",
            "sessions": len(sessions),
            "turns": len(outs),
            "output_length_p50": outs[len(outs) // 2],
            "output_length_p90": outs[int(len(outs) * 0.9)],
            "campaign_field": {"dataset": {"file": str(a.out), "type": "multi_turn"}},
        },
    )


if __name__ == "__main__":
    main()
