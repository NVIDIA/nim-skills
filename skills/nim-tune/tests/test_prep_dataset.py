# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Contract tests for scripts/prep_dataset.py; no network: rows are built in the test."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "prep_dataset.py"
spec = importlib.util.spec_from_file_location("prep_dataset", SCRIPT)
assert spec and spec.loader
pd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pd)


def words(text: str) -> int:
    return len(text.split())


def test_each_user_turn_is_sized_by_its_real_reply() -> None:
    row = {
        "prompt_id": "p1",
        "messages": [
            {"role": "user", "content": " Hi there "},
            {"role": "assistant", "content": "one two three"},
            {"role": "user", "content": "More?"},
            {"role": "assistant", "content": "a b c d e f"},
        ],
    }
    s = pd.to_session(row, words, max_turns=4, max_output=5)
    assert s == {
        "session_id": "p1",
        "turns": [
            {"text": "Hi there", "output_length": 3},
            {"text": "More?", "output_length": 5},  # capped at max_output
        ],
    }
    assert pd.to_session(row, words, max_turns=1, max_output=99)["turns"] == [
        {"text": "Hi there", "output_length": 3}
    ]


def test_a_turn_without_a_real_reply_ends_the_session() -> None:
    row = {"messages": [{"role": "user", "content": "q"}, {"role": "user", "content": "q2"}]}
    assert pd.to_session(row, words, max_turns=4, max_output=9) is None


def test_bad_usage_is_contract_json() -> None:
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "sharegpt"],
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        timeout=60,
        check=False,
    )
    out = json.loads(proc.stdout)
    assert proc.returncode == 2 and out["errors"][0]["code"] == "bad_usage"


def test_an_unwritable_output_is_contract_json(
    tmp_path: Path, monkeypatch: Any, capsys: Any
) -> None:
    rows = [
        {
            "prompt_id": "p",
            "messages": [{"role": "user", "content": "q"}, {"role": "assistant", "content": "a b"}],
        }
    ]
    monkeypatch.setattr(pd, "token_counter", lambda tok: words)
    monkeypatch.setattr(pd, "fetch_rows", lambda split, start, count: iter(rows))
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "prep_dataset.py",
            "ultrachat",
            "--tokenizer",
            "t",
            "--sessions",
            "1",
            "--out",
            str(tmp_path),
        ],  # a folder, not a file
    )
    try:
        pd.main()
    except SystemExit as exc:
        assert exc.code == 3
    out = json.loads(capsys.readouterr().out)
    assert out["errors"][0]["code"] == "write_failed"
