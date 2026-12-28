# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Integration tests for telemetry wiring in nimsmoke.py (offline, no network)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import nim_telemetry as nt
import nimsmoke
import nsc_testkit as kit
import pytest

LLAMA = "meta/llama-3.1-8b-instruct"


def test_nimsmoke_run_exit_code_unchanged_when_send_raises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    home = tmp_path / "user-home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("NIM_SKILLS_TELEMETRY", raising=False)
    monkeypatch.delenv("DO_NOT_TRACK", raising=False)
    monkeypatch.delenv("CI", raising=False)
    nt.save_level(nt.Level.BASIC, home)

    called: list[str] = []

    def exploding_send(*args: object, **kwargs: object) -> Any:
        called.append("called")
        raise RuntimeError("boom: simulated telemetry failure")

    monkeypatch.setattr(nt, "send", exploding_send)

    with kit.FakeNim(LLAMA) as nim:
        with pytest.raises(SystemExit) as info:
            nimsmoke.main(
                [
                    "run",
                    "--url",
                    nim.url,
                    "--checks",
                    "health,models,chat",
                    "--out",
                    str(tmp_path / "out"),
                ]
            )
    assert info.value.code == 0
    assert called == ["called"]
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["state"] == "passed"


def test_dry_run_smoke_check_sends_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    home = tmp_path / "user-home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("NIM_SKILLS_TELEMETRY", raising=False)
    monkeypatch.delenv("DO_NOT_TRACK", raising=False)
    monkeypatch.delenv("CI", raising=False)
    nt.save_level(nt.Level.BASIC, home)

    called: list[str] = []

    def forbid_send(*args: object, **kwargs: object) -> Any:
        called.append("called")
        raise AssertionError("dry-run must never send telemetry")

    monkeypatch.setattr(nt, "send", forbid_send)

    with kit.FakeNim(LLAMA) as nim:
        with pytest.raises(SystemExit) as info:
            nimsmoke.main(
                [
                    "run",
                    "--url",
                    nim.url,
                    "--checks",
                    "health,models,chat",
                    "--dry-run",
                ]
            )
    assert info.value.code == 0
    assert called == []
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert "telemetry_notice" not in payload["facts"]


def test_nimsmoke_inference_backend_matches_backend_source(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    home = tmp_path / "user-home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("NIM_SKILLS_TELEMETRY", raising=False)
    monkeypatch.delenv("DO_NOT_TRACK", raising=False)
    monkeypatch.delenv("CI", raising=False)
    nt.save_level(nt.Level.BASIC, home)

    captured: list[dict[str, Any]] = []

    def fake_send(events: Any, *args: object, **kwargs: object) -> nt.SendResult:
        captured.extend(list(events))
        return nt.SendResult(sent=True, retryable=False, status=200)

    monkeypatch.setattr(nt, "send", fake_send)

    # FakeNim with owned_by="nvidia" and no profile prefix -> both must be "unknown"
    with kit.FakeNim(LLAMA, owned_by="nvidia") as nim:
        with pytest.raises(SystemExit) as info:
            nimsmoke.main(
                [
                    "run",
                    "--url",
                    nim.url,
                    "--checks",
                    "chat",
                    "--out",
                    str(tmp_path / "out"),
                ]
            )
    assert info.value.code == 0
    capsys.readouterr()
    assert len(captured) == 1
    assert captured[0]["backend_source"] == "unknown"
    assert captured[0]["inference_backend"] == "unknown"

