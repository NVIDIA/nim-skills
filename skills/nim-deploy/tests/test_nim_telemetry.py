# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Unit tests for nim_telemetry."""

from __future__ import annotations

import ast
import base64
import json
import re
import stat
import threading
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

import nd_common as nd
import nim_telemetry as nt
import nimdeploy
from _testkit import DOCKER_VALUES, make_run


# --- Level resolution ---------------------------------------------------------------------------


def test_resolve_level_no_file_returns_first_run() -> None:
    assert nt.resolve_level({}, None, None) is nt.Level.FIRST_RUN


def test_resolve_level_user_file_basic_returns_basic() -> None:
    assert nt.resolve_level({}, "basic", None) is nt.Level.BASIC


def test_resolve_level_env_2_beats_user_file_basic() -> None:
    assert nt.resolve_level({"NIM_SKILLS_TELEMETRY": "2"}, "basic", None) is nt.Level.FULL


def test_resolve_level_env_0_beats_user_file_full() -> None:
    assert nt.resolve_level({"NIM_SKILLS_TELEMETRY": "0"}, "full", None) is nt.Level.OFF


def test_resolve_level_do_not_track_beats_env_2() -> None:
    env = {"DO_NOT_TRACK": "1", "NIM_SKILLS_TELEMETRY": "2"}
    assert nt.resolve_level(env, "full", None) is nt.Level.OFF


def test_resolve_level_org_off_beats_everything() -> None:
    env = {"NIM_SKILLS_TELEMETRY": "2"}
    assert nt.resolve_level(env, "full", "off") is nt.Level.OFF


def test_resolve_level_org_cap_basic_turns_full_into_basic() -> None:
    env = {"NIM_SKILLS_TELEMETRY": "2"}
    assert nt.resolve_level(env, "full", "basic") is nt.Level.BASIC
    assert nt.resolve_level({}, "full", "basic") is nt.Level.BASIC
    assert nt.resolve_level({}, None, "basic") is nt.Level.FIRST_RUN
    assert nt.resolve_level({}, "off", "basic") is nt.Level.OFF


def test_resolve_level_bad_file_value_is_treated_as_first_run() -> None:
    assert nt.resolve_level({}, "bogus", None) is nt.Level.FIRST_RUN
    assert nt.resolve_level({}, "", None) is nt.Level.FIRST_RUN


def test_resolve_level_bad_env_value_is_ignored() -> None:
    assert nt.resolve_level({"NIM_SKILLS_TELEMETRY": "3"}, "basic", None) is nt.Level.BASIC
    assert nt.resolve_level({"NIM_SKILLS_TELEMETRY": "full"}, None, None) is nt.Level.FIRST_RUN


# --- First run, notice, saved answer, CI gate, permissions, symlink refusal ---------------------


def test_first_run_sends_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    decision = nt.prepare_run(env={}, home=tmp_path, org_file_path=tmp_path / "no-org.toml")
    assert decision.level is nt.Level.FIRST_RUN
    assert decision.should_send is False


def test_first_run_output_contains_telemetry_notice_with_question(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    decision = nt.prepare_run(env={}, home=tmp_path, org_file_path=tmp_path / "no-org.toml")
    notice = decision.telemetry_notice
    assert isinstance(notice, dict)
    assert notice == nt.first_run_notice()
    assert "notice" in notice and "NVIDIA Telemetry" in notice["notice"]
    assert "DO_NOT_TRACK=1" in notice["notice"]
    assert "question" in notice and "?" in notice["question"]
    assert notice["default_level"] == "basic"


def test_first_run_writes_level_basic_after_notice(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    nt.prepare_run(env={}, home=tmp_path, org_file_path=tmp_path / "no-org.toml")
    settings = tmp_path / ".nim-skills" / "telemetry.toml"
    assert settings.is_file()
    assert nt.parse_telemetry_toml(settings.read_text(encoding="utf-8")) == "basic"


def test_answer_clear_yes_writes_full(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    result = nt.record_answer("yes", tmp_path)
    assert result is nt.Level.FULL
    settings = tmp_path / ".nim-skills" / "telemetry.toml"
    assert nt.parse_telemetry_toml(settings.read_text(encoding="utf-8")) == "full"


def test_answer_missing_or_unclear_stays_basic(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    for answer in (None, "", "no", "maybe", "ok", "yes?"):
        result = nt.record_answer(answer, tmp_path)
        assert result is nt.Level.BASIC
        settings = tmp_path / ".nim-skills" / "telemetry.toml"
        assert nt.parse_telemetry_toml(settings.read_text(encoding="utf-8")) == "basic"


def test_question_is_asked_only_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    org = tmp_path / "no-org.toml"
    first = nt.prepare_run(env={}, home=tmp_path, org_file_path=org)
    assert first.telemetry_notice is not None
    assert first.should_send is False

    second = nt.prepare_run(env={}, home=tmp_path, org_file_path=org)
    assert second.level is nt.Level.BASIC
    assert second.telemetry_notice is None
    assert second.should_send is True


def test_ci_first_run_sends_nothing_and_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    decision = nt.prepare_run(
        env={"CI": "true"}, home=tmp_path, org_file_path=tmp_path / "no-org.toml"
    )
    assert decision.should_send is False
    assert decision.telemetry_notice is None
    assert not (tmp_path / ".nim-skills").exists()


def test_ci_with_env_level_1_sends_basic(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    decision = nt.prepare_run(
        env={"CI": "true", "NIM_SKILLS_TELEMETRY": "1"},
        home=tmp_path,
        org_file_path=tmp_path / "no-org.toml",
    )
    assert decision.level is nt.Level.BASIC
    assert decision.should_send is True
    assert decision.telemetry_notice is None
    assert not (tmp_path / ".nim-skills").exists()


def test_settings_folder_0700_and_files_0600(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    settings_file = nt.save_level(nt.Level.BASIC, tmp_path)
    folder_mode = stat.S_IMODE((tmp_path / ".nim-skills").stat().st_mode)
    file_mode = stat.S_IMODE(settings_file.stat().st_mode)
    assert folder_mode == 0o700
    assert file_mode == 0o600


def test_settings_symlinked_file_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    victim = tmp_path / "victim.txt"
    victim.write_text("do-not-overwrite\n", encoding="utf-8")

    settings_dir = tmp_path / ".nim-skills"
    settings_dir.mkdir(mode=0o700)
    symlink_path = settings_dir / "telemetry.toml"
    symlink_path.symlink_to(victim)

    with pytest.raises(OSError):
        nt.save_level(nt.Level.BASIC, tmp_path)
    assert victim.read_text(encoding="utf-8") == "do-not-overwrite\n"

    decision = nt.prepare_run(env={}, home=tmp_path, org_file_path=tmp_path / "no-org.toml")
    assert decision.should_send is False
    assert victim.read_text(encoding="utf-8") == "do-not-overwrite\n"


# --- Event body, UTC timestamps, allowlist, enum rules, installation_id, build_id ---------------

_DEPLOY_ALLOWLIST = {
    "schema_version",
    "event_id",
    "event",
    "timestamp",
    "skill",
    "skill_version",
    "build_id",
    "installation_id",
    "execution_context",
    "agent",
    "deployment_method",
    "outcome",
    "outcome_source",
    "deployment_id",
    "apply_started_at",
    "duration_ms",
}

_SMOKE_ALLOWLIST = {
    "schema_version",
    "event_id",
    "event",
    "timestamp",
    "skill",
    "skill_version",
    "build_id",
    "installation_id",
    "execution_context",
    "agent",
    "access_method",
    "outcome",
    "deployment_id",
    "duration_ms",
    "inference_verified",
    "inference_backend",
    "backend_source",
}

_D13_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$")


def test_build_event_basic_has_no_installation_id() -> None:
    now = datetime(2026, 12, 17, 10, 2, 0, 123456, tzinfo=timezone.utc)
    event = nt.build_event(
        "deploy_finished",
        nt.Level.BASIC,
        {
            "outcome": "passed",
            "installation_id": str(uuid.uuid4()),
            "deployment_id": str(uuid.uuid4()),
            "execution_context": "host",
        },
        now,
    )
    assert "installation_id" not in event
    assert event["event"] == "deploy_finished"
    assert event["skill"] == "nim-deploy"


def test_build_event_full_has_installation_id() -> None:
    now = datetime(2026, 12, 17, 10, 2, 0, 123000, tzinfo=timezone.utc)
    inst_id = str(uuid.uuid4())
    event = nt.build_event(
        "deploy_finished",
        nt.Level.FULL,
        {
            "outcome": "passed",
            "installation_id": inst_id,
            "deployment_id": str(uuid.uuid4()),
            "execution_context": "host",
        },
        now,
    )
    assert event["installation_id"] == inst_id


def test_build_event_only_allowlisted_keys() -> None:
    now = datetime(2026, 12, 17, 10, 2, 0, 500000, tzinfo=timezone.utc)
    dep_id = str(uuid.uuid4())
    inst_id = str(uuid.uuid4())
    secret_extras = {
        "prompt": "secret user prompt",
        "model": "meta/llama-3.1-8b-instruct",
        "url": "http://internal-host:8000",
        "ngc_api_key": "nvapi-secret",
        "error_text": "traceback line",
        "hostname": "prod-gpu-01",
    }

    deploy_event = nt.build_event(
        "deploy_finished",
        nt.Level.FULL,
        {
            **secret_extras,
            "skill_version": "0.1.0",
            "build_id": "nim-deploy-0.1.0-abcdef012345",
            "installation_id": inst_id,
            "execution_context": "host",
            "agent": "cursor",
            "deployment_method": "docker",
            "outcome": "passed",
            "outcome_source": "saved_verification",
            "deployment_id": dep_id,
            "apply_started_at": datetime(2026, 12, 17, 10, 0, 0, 0, tzinfo=timezone.utc),
            "duration_ms": 120000,
            "access_method": "direct_url",  # smoke-only field must not leak into deploy
        },
        now,
    )
    assert set(deploy_event.keys()) <= _DEPLOY_ALLOWLIST
    for forbidden in secret_extras:
        assert forbidden not in deploy_event
    assert "access_method" not in deploy_event

    smoke_event = nt.build_event(
        "smoke_check_finished",
        nt.Level.FULL,
        {
            **secret_extras,
            "skill_version": "0.1.0",
            "build_id": "nim-smoke-check-0.1.0-abcdef012345",
            "installation_id": inst_id,
            "execution_context": "host",
            "agent": "codex",
            "access_method": "direct_url",
            "outcome": "passed",
            "deployment_id": dep_id,
            "duration_ms": 18000,
            "inference_verified": True,
            "inference_backend": "vllm",
            "backend_source": "model_metadata",
            "deployment_method": "docker",  # deploy-only field must not leak into smoke
        },
        now,
    )
    assert set(smoke_event.keys()) <= _SMOKE_ALLOWLIST
    for forbidden in secret_extras:
        assert forbidden not in smoke_event
    assert "deployment_method" not in smoke_event


def test_build_event_timestamp_has_3_digits_and_z() -> None:
    # Non-UTC offset input must convert to UTC with exactly 3 fractional digits and trailing Z.
    ist = timezone(timedelta(hours=5, minutes=30))
    now = datetime(2026, 12, 17, 15, 32, 0, 789999, tzinfo=ist)
    apply_start = "2026-12-17T10:00:00+00:00"
    event = nt.build_event(
        "deploy_finished",
        nt.Level.BASIC,
        {
            "outcome": "passed",
            "execution_context": "host",
            "apply_started_at": apply_start,
        },
        now,
    )
    assert _D13_RE.match(event["timestamp"])
    assert event["timestamp"] == "2026-12-17T10:02:00.789Z"
    assert _D13_RE.match(event["apply_started_at"])
    assert event["apply_started_at"] == "2026-12-17T10:00:00.000Z"


def test_build_event_unknown_agent_becomes_unknown() -> None:
    now = datetime(2026, 12, 17, 10, 2, 0, tzinfo=timezone.utc)
    for bad_agent in ("windsurf", "my-custom-bot", "", None):
        event = nt.build_event(
            "deploy_finished",
            nt.Level.BASIC,
            {"outcome": "passed", "execution_context": "host", "agent": bad_agent},
            now,
        )
        assert event["agent"] == "unknown"


def test_build_event_ci_detected_inside_container_is_ci() -> None:
    now = datetime(2026, 12, 17, 10, 2, 0, tzinfo=timezone.utc)
    event = nt.build_event(
        "deploy_finished",
        nt.Level.BASIC,
        {
            "outcome": "passed",
            "env": {"CI": "true"},
            "in_container": True,
        },
        now,
    )
    assert event["execution_context"] == "ci"


def test_build_event_bad_enum_value_is_dropped_or_unknown() -> None:
    now = datetime(2026, 12, 17, 10, 2, 0, tzinfo=timezone.utc)
    # Coerced to "unknown" per design.html:667,677,681,725,731; omitted for optional enums;
    # invalid outcome raises ValueError.
    deploy_event = nt.build_event(
        "deploy_finished",
        nt.Level.BASIC,
        {
            "outcome": "passed",
            "execution_context": "bare_metal_mars",
            "agent": "invalid-agent",
            "build_id": "bad id with spaces!",
            "deployment_method": "terraform",
            "outcome_source": "guessed",
            "deployment_id": "not-a-uuid",
            "duration_ms": -5,
        },
        now,
    )
    assert deploy_event["execution_context"] == "unknown"
    assert deploy_event["agent"] == "unknown"
    assert deploy_event["build_id"] == "unknown"
    assert "deployment_method" not in deploy_event
    assert "outcome_source" not in deploy_event
    assert "deployment_id" not in deploy_event
    assert "duration_ms" not in deploy_event

    smoke_event = nt.build_event(
        "smoke_check_finished",
        nt.Level.BASIC,
        {
            "outcome": "passed",
            "execution_context": "host",
            "access_method": "ssh_tunnel",
            "inference_backend": "trtllm",
            "backend_source": "magic",
            "inference_verified": "yes",  # non-bool dropped
        },
        now,
    )
    assert "access_method" not in smoke_event
    assert smoke_event["inference_backend"] == "unknown"
    assert smoke_event["backend_source"] == "unknown"
    assert "inference_verified" not in smoke_event

    with pytest.raises(ValueError):
        nt.build_event(
            "deploy_finished",
            nt.Level.BASIC,
            {"outcome": "interrupted", "execution_context": "host"},
            now,
        )


def test_installation_id_file_created_only_at_full(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    id_file = tmp_path / ".nim-skills" / "telemetry-id"

    assert nt.get_or_create_installation_id(nt.Level.OFF, tmp_path) is None
    assert nt.get_or_create_installation_id(nt.Level.FIRST_RUN, tmp_path) is None
    assert nt.get_or_create_installation_id(nt.Level.BASIC, tmp_path) is None
    assert not id_file.exists()

    full_id = nt.get_or_create_installation_id(nt.Level.FULL, tmp_path)
    assert full_id is not None
    parsed = uuid.UUID(full_id)
    assert parsed.version == 4
    assert id_file.is_file()
    assert stat.S_IMODE(id_file.stat().st_mode) == 0o600
    assert nt.get_or_create_installation_id(nt.Level.FULL, tmp_path) == full_id


def test_full_to_basic_shows_old_id_once_then_deletes_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    nt.save_level(nt.Level.FULL, tmp_path)
    old_id = nt.get_or_create_installation_id(nt.Level.FULL, tmp_path)
    assert old_id is not None
    id_file = tmp_path / ".nim-skills" / "telemetry-id"
    assert id_file.is_file()

    shown_once = nt.change_level(nt.Level.BASIC, tmp_path)
    assert shown_once == old_id
    assert not id_file.exists()

    # Subsequent calls do not show it again.
    assert nt.change_level(nt.Level.BASIC, tmp_path) is None


def test_resolve_build_id_uses_sig_and_checks_lock_file(tmp_path: Path) -> None:
    skill_dir = tmp_path / "skills" / "nim-deploy"
    skill_dir.mkdir(parents=True)
    digest = "a" * 64
    payload = {"subject": [{"name": "nim-deploy", "digest": {"sha256": digest}}]}
    sig = {
        "dsseEnvelope": {
            "payload": base64.b64encode(json.dumps(payload).encode("utf-8")).decode("ascii")
        }
    }
    (skill_dir / "skill.oms.sig").write_text(json.dumps(sig), encoding="utf-8")

    assert nt.resolve_build_id(skill_dir, "nim-deploy", "0.1.0") == (
        f"nim-deploy-0.1.0-{digest[:12]}"
    )

    # Matching skills-lock.json succeeds; mismatched hash returns "unknown".
    lock_path = tmp_path / "skills-lock.json"
    lock_path.write_text(
        json.dumps({"version": 1, "skills": {"nim-deploy": {"computedHash": digest}}}),
        encoding="utf-8",
    )
    assert nt.resolve_build_id(skill_dir, "nim-deploy", "0.1.0") == (
        f"nim-deploy-0.1.0-{digest[:12]}"
    )

    lock_path.write_text(
        json.dumps({"version": 1, "skills": {"nim-deploy": {"computedHash": "b" * 64}}}),
        encoding="utf-8",
    )
    assert nt.resolve_build_id(skill_dir, "nim-deploy", "0.1.0") == "unknown"


# --- Telemetry sender, 3s budget, redirect blocking, retry queue --------------------------------


def _sample_event(
    *,
    now: datetime | None = None,
    outcome: str = "passed",
) -> dict[str, Any]:
    ts = now or datetime(2026, 12, 17, 10, 2, 0, 123000, tzinfo=timezone.utc)
    return nt.build_event(
        "deploy_finished",
        nt.Level.BASIC,
        {"outcome": outcome, "execution_context": "host", "deployment_method": "docker"},
        ts,
    )


def _start_local_server(
    handler_cls: type[BaseHTTPRequestHandler],
) -> tuple[ThreadingHTTPServer, str]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    return server, f"http://{host}:{port}/v1.1/events/json"


def test_send_uses_user_agent_nim_skills_1_and_no_other_identifying_headers() -> None:
    captured_headers: dict[str, str] = {}
    captured_body: list[dict[str, Any]] = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length)
            captured_body.append(json.loads(raw.decode("utf-8")))
            for k, v in self.headers.items():
                captured_headers[k.lower()] = v
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"{}")

        def log_message(self, format: str, *args: object) -> None:
            pass

    server, url = _start_local_server(Handler)
    try:
        ev = _sample_event()
        result = nt.send([ev], endpoint=url, budget_s=3.0)
        assert result.sent is True
        assert result.status == 200
        assert captured_headers["user-agent"] == "nim-skills/1"
        assert "python" not in captured_headers["user-agent"].lower()
        allowed_headers = {
            "host",
            "content-length",
            "content-type",
            "accept",
            "x-event-protocol",
            "user-agent",
            "accept-encoding",
            "connection",
        }
        assert set(captured_headers.keys()) <= allowed_headers
        assert captured_body[0]["clientId"] == nt.CLIENT_ID
        assert captured_body[0]["events"][0]["parameters"]["event_id"] == ev["event_id"]
    finally:
        server.shutdown()
        server.server_close()


def test_send_blocks_redirect() -> None:
    hits: list[str] = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            hits.append(self.path)
            if self.path == "/v1.1/events/json":
                self.send_response(307)
                self.send_header("Location", "/redirected")
                self.end_headers()
            else:
                self.send_response(200)
                self.end_headers()

        def log_message(self, format: str, *args: object) -> None:
            pass

    server, url = _start_local_server(Handler)
    try:
        result = nt.send([_sample_event()], endpoint=url, budget_s=3.0)
        assert result.sent is False
        assert result.retryable is False
        assert result.status == 307
        assert hits == ["/v1.1/events/json"]
    finally:
        server.shutdown()
        server.server_close()


def test_send_stops_within_3_seconds_total_with_slow_server() -> None:
    release = threading.Event()

    class SlowHandler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            self.rfile.read(length)
            release.wait(timeout=5.0)
            try:
                self.send_response(200)
                self.end_headers()
            except OSError:
                pass

        def log_message(self, format: str, *args: object) -> None:
            pass

    server, url = _start_local_server(SlowHandler)
    try:
        started = time.monotonic()
        result = nt.send([_sample_event()], endpoint=url, budget_s=3.0)
        elapsed = time.monotonic() - started
        assert result.sent is False
        assert result.retryable is True
        assert elapsed <= 3.5
    finally:
        release.set()
        server.shutdown()
        server.server_close()


@pytest.mark.parametrize(
    ("failure", "expected_calls", "expected_retryable"),
    [
        (urllib.error.URLError("connection refused"), 2, True),
        (urllib.error.HTTPError("https://x", 429, "Too Many", {}, None), 2, True),
        (urllib.error.HTTPError("https://x", 503, "Unavailable", {}, None), 2, True),
        (urllib.error.HTTPError("https://x", 500, "Server Error", {}, None), 2, True),
        (urllib.error.HTTPError("https://x", 400, "Bad Request", {}, None), 1, False),
        (urllib.error.HTTPError("https://x", 403, "Forbidden", {}, None), 1, False),
        (urllib.error.HTTPError("https://x", 404, "Not Found", {}, None), 1, False),
        (urllib.error.HTTPError("https://x", 302, "Found", {}, None), 1, False),
    ],
)
def test_send_retries_only_network_429_and_5xx(
    failure: Exception, expected_calls: int, expected_retryable: bool
) -> None:
    calls = 0

    def fake_opener(req: urllib.request.Request, timeout: float = 3.0) -> Any:
        nonlocal calls
        calls += 1
        raise failure

    result = nt.send(
        [_sample_event()],
        endpoint="http://127.0.0.1:9/v1.1/events/json",
        budget_s=3.0,
        opener=fake_opener,
    )
    assert result.sent is False
    assert result.retryable is expected_retryable
    assert calls == expected_calls


def test_queue_keeps_at_most_100_reports(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    now = datetime(2026, 12, 17, 12, 0, 0, tzinfo=timezone.utc)
    events = [
        _sample_event(now=now - timedelta(minutes=120 - i))
        for i in range(105)
    ]
    nt.save_queue(events, tmp_path, now=now)
    loaded = nt.load_queue(tmp_path, now=now)
    assert len(loaded) == 100
    assert [e["event_id"] for e in loaded] == [e["event_id"] for e in events[5:]]
    queue_file = tmp_path / ".nim-skills" / "telemetry-queue.jsonl"
    assert stat.S_IMODE(queue_file.stat().st_mode) == 0o600


def test_queue_drops_reports_older_than_7_days(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    now = datetime(2026, 12, 17, 12, 0, 0, tzinfo=timezone.utc)
    old_event = _sample_event(now=now - timedelta(days=7, seconds=1))
    fresh_event = _sample_event(now=now - timedelta(days=6, hours=23))
    nt.save_queue([old_event, fresh_event], tmp_path, now=now)
    loaded = nt.load_queue(tmp_path, now=now)
    assert [e["event_id"] for e in loaded] == [fresh_event["event_id"]]


def test_queue_skipped_when_ci_true(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    now = datetime(2026, 12, 17, 12, 0, 0, tzinfo=timezone.utc)

    def always_503(req: urllib.request.Request, timeout: float = 3.0) -> Any:
        raise urllib.error.HTTPError("http://127.0.0.1", 503, "Unavailable", {}, None)

    result = nt.deliver_event(
        _sample_event(now=now),
        env={"CI": "true", "NIM_SKILLS_TELEMETRY": "1"},
        home=tmp_path,
        endpoint="http://127.0.0.1:9/v1.1/events/json",
        budget_s=1.0,
        opener=always_503,
        now=now,
    )
    assert result.sent is False
    assert not (tmp_path / ".nim-skills" / "telemetry-queue.jsonl").exists()


def test_resent_report_keeps_event_id_and_timestamp(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    t1 = datetime(2026, 12, 17, 10, 0, 0, 111000, tzinfo=timezone.utc)
    t2 = datetime(2026, 12, 17, 10, 5, 0, 222000, tzinfo=timezone.utc)
    ev1 = _sample_event(now=t1)
    ev2 = _sample_event(now=t2)

    def fail_503(req: urllib.request.Request, timeout: float = 3.0) -> Any:
        raise urllib.error.HTTPError("http://127.0.0.1", 503, "Unavailable", {}, None)

    r1 = nt.deliver_event(
        ev1,
        env={},
        home=tmp_path,
        endpoint="http://127.0.0.1:9/v1.1/events/json",
        budget_s=1.0,
        opener=fail_503,
        now=t1,
    )
    assert r1.sent is False
    assert len(nt.load_queue(tmp_path, now=t2)) == 1

    captured: list[dict[str, Any]] = []

    class FakeResp:
        status = 200

        def __enter__(self) -> FakeResp:
            return self

        def __exit__(self, *args: object) -> None:
            pass

        def read(self, n: int = -1) -> bytes:
            return b"{}"

    def ok_opener(req: urllib.request.Request, timeout: float = 3.0) -> FakeResp:
        assert req.data is not None
        captured.append(json.loads(req.data.decode("utf-8")))
        return FakeResp()

    r2 = nt.deliver_event(
        ev2,
        env={},
        home=tmp_path,
        endpoint="http://127.0.0.1:9/v1.1/events/json",
        budget_s=1.0,
        opener=ok_opener,
        now=t2,
    )
    assert r2.sent is True
    assert nt.load_queue(tmp_path, now=t2) == []
    sent_params = [item["parameters"] for item in captured[0]["events"]]
    assert len(sent_params) == 2
    assert sent_params[0]["event_id"] == ev1["event_id"]
    assert sent_params[0]["timestamp"] == "2026-12-17T10:00:00.111Z"
    assert sent_params[1]["event_id"] == ev2["event_id"]
    assert sent_params[1]["timestamp"] == "2026-12-17T10:05:00.222Z"


def test_off_deletes_queued_reports(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    now = datetime(2026, 12, 17, 12, 0, 0, tzinfo=timezone.utc)
    nt.save_queue([_sample_event(now=now)], tmp_path, now=now)
    queue_file = tmp_path / ".nim-skills" / "telemetry-queue.jsonl"
    assert queue_file.is_file()

    nt.save_level(nt.Level.OFF, tmp_path)
    assert not queue_file.exists()

    # Also cleared when prepare_run resolves OFF via DO_NOT_TRACK=1.
    nt.save_level(nt.Level.BASIC, tmp_path)
    nt.save_queue([_sample_event(now=now)], tmp_path, now=now)
    assert queue_file.is_file()
    decision = nt.prepare_run(
        env={"DO_NOT_TRACK": "1"}, home=tmp_path, org_file_path=tmp_path / "no-org.toml"
    )
    assert decision.level is nt.Level.OFF
    assert not queue_file.exists()


def test_no_url_environment_variable_changes_endpoint() -> None:
    src_path = Path(nt.__file__)
    source = src_path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    read_env_vars: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            fn = node.func
            if isinstance(fn, ast.Attribute) and fn.attr in ("get", "getenv") and node.args:
                arg0 = node.args[0]
                target = getattr(fn.value, "id", getattr(fn.value, "attr", ""))
                if target in ("env", "environ", "os") and isinstance(arg0, ast.Constant):
                    if isinstance(arg0.value, str):
                        read_env_vars.add(arg0.value)
        if isinstance(node, ast.Subscript):
            target = getattr(node.value, "id", getattr(node.value, "attr", ""))
            if target in ("env", "environ") and isinstance(node.slice, ast.Constant):
                if isinstance(node.slice.value, str):
                    read_env_vars.add(node.slice.value)
    for var in read_env_vars:
        upper = var.upper()
        assert not any(tok in upper for tok in ("URL", "ENDPOINT", "HOST")), (
            f"Forbidden URL-like env var read: {var!r}"
        )
    assert "NIM_SKILLS_TELEMETRY_URL" not in source
    assert "NIM_TELEMETRY_ENDPOINT" not in source


# --- Deploy-to-smoke linking and outcome_source -------------------------------------------------


def test_record_saves_endpoint_to_deployment_id_map(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    dep_id = str(uuid.uuid4())
    now = datetime(2026, 12, 17, 10, 2, 0, tzinfo=timezone.utc)

    # Credentials and query strings must be stripped before saving.
    map_path = nt.record_deployment_link(
        "http://user:secret@127.0.0.1:8000/v1/?api_key=leak#frag",
        dep_id,
        tmp_path,
        run_id="run-1",
        outcome="passed",
        now=now,
    )
    assert map_path is not None and map_path.is_file()
    assert stat.S_IMODE(map_path.stat().st_mode) == 0o600
    raw = map_path.read_text(encoding="utf-8")
    assert "secret" not in raw and "api_key" not in raw and "leak" not in raw
    data = json.loads(raw)
    assert len(data["entries"]) == 1
    assert data["entries"][0]["endpoint"] == "http://127.0.0.1:8000"
    assert data["entries"][0]["deployment_id"] == dep_id


def test_smoke_adds_deployment_id_on_single_match(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    dep_id = str(uuid.uuid4())
    t0 = datetime(2026, 12, 17, 10, 2, 0, tzinfo=timezone.utc)
    t1 = t0 + timedelta(minutes=5)

    nt.record_deployment_link(
        "http://127.0.0.1:8000", dep_id, tmp_path, run_id="run-1", outcome="passed", now=t0
    )
    matched = nt.resolve_deployment_id("http://127.0.0.1:8000/v1", tmp_path, now=t1)
    assert matched == dep_id


def test_smoke_omits_deployment_id_on_two_matches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    dep_a = str(uuid.uuid4())
    dep_b = str(uuid.uuid4())
    t0 = datetime(2026, 12, 17, 10, 0, 0, tzinfo=timezone.utc)
    t1 = t0 + timedelta(minutes=10)

    nt.record_deployment_link(
        "http://127.0.0.1:8000", dep_a, tmp_path, run_id="run-a", outcome="passed", now=t0
    )
    nt.record_deployment_link(
        "http://127.0.0.1:8000", dep_b, tmp_path, run_id="run-b", outcome="passed", now=t1
    )
    assert nt.resolve_deployment_id("http://127.0.0.1:8000", tmp_path, now=t1) is None


def test_smoke_omits_deployment_id_on_stale_match(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    dep_id = str(uuid.uuid4())
    t0 = datetime(2026, 12, 17, 10, 0, 0, tzinfo=timezone.utc)
    t_stale = t0 + timedelta(hours=24, seconds=1)

    nt.record_deployment_link(
        "http://127.0.0.1:8000", dep_id, tmp_path, run_id="run-1", outcome="passed", now=t0
    )
    assert nt.resolve_deployment_id("http://127.0.0.1:8000", tmp_path, now=t_stale) is None


def test_override_deployment_id_must_still_match_evidence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    dep_8000 = str(uuid.uuid4())
    dep_9000 = str(uuid.uuid4())
    made_up = str(uuid.uuid4())
    t0 = datetime(2026, 12, 17, 10, 0, 0, tzinfo=timezone.utc)
    t1 = t0 + timedelta(minutes=5)
    t_stale = t0 + timedelta(hours=25)

    nt.record_deployment_link(
        "http://127.0.0.1:8000", dep_8000, tmp_path, run_id="run-1", outcome="passed", now=t0
    )
    nt.record_deployment_link(
        "http://127.0.0.1:9000", dep_9000, tmp_path, run_id="run-2", outcome="passed", now=t0
    )

    # Matching current evidence for the tested endpoint is accepted.
    assert (
        nt.resolve_deployment_id(
            "http://127.0.0.1:8000", tmp_path, override_id=dep_8000, now=t1
        )
        == dep_8000
    )
    # Override pointing to a different endpoint or unknown UUID or stale entry is rejected.
    assert (
        nt.resolve_deployment_id(
            "http://127.0.0.1:8000", tmp_path, override_id=dep_9000, now=t1
        )
        is None
    )
    assert (
        nt.resolve_deployment_id(
            "http://127.0.0.1:8000", tmp_path, override_id=made_up, now=t1
        )
        is None
    )
    assert (
        nt.resolve_deployment_id(
            "http://127.0.0.1:8000", tmp_path, override_id=dep_8000, now=t_stale
        )
        is None
    )


def test_record_sets_outcome_source_saved_verification_when_verify_ran() -> None:
    state = {
        "state": "verify",
        "history": [{"from": "wait_ready", "to": "verify"}],
        "verify": {
            "ready": {"ready": True, "url": "http://127.0.0.1:8000"},
            "smoke": {"model": "meta/llama-3.1-8b-instruct", "url": "http://127.0.0.1:8000"},
        },
    }
    outcome, source = nt.resolve_deploy_outcome_source(state, caller_result="ok")
    assert outcome == "passed"
    assert source == "saved_verification"

    failed_state = {
        "state": "verify",
        "history": [{"from": "wait_ready", "to": "verify"}],
        "verify": {
            "ready": {"ready": False, "url": "http://127.0.0.1:8000"},
        },
    }
    fail_outcome, fail_source = nt.resolve_deploy_outcome_source(
        failed_state, caller_result="fail"
    )
    assert fail_outcome == "failed"
    assert fail_source == "saved_verification"


def test_record_sets_outcome_source_caller_reported_for_result_flag() -> None:
    state_without_verify = {
        "state": "diagnose",
        "history": [{"from": "apply", "to": "diagnose"}],
    }
    ok_outcome, ok_source = nt.resolve_deploy_outcome_source(
        state_without_verify, caller_result="ok"
    )
    assert ok_outcome == "passed"
    assert ok_source == "caller_reported"

    fail_outcome, fail_source = nt.resolve_deploy_outcome_source(
        state_without_verify, caller_result="fail"
    )
    assert fail_outcome == "failed"
    assert fail_source == "caller_reported"

    rollback_state = {
        "state": "rollback",
        "history": [{"from": "diagnose", "to": "rollback"}],
    }
    rb_outcome, rb_source = nt.resolve_deploy_outcome_source(
        rollback_state, caller_result="fail"
    )
    assert rb_outcome == "rolled_back"
    assert rb_source == "run_state"


# --- Skill integration (no network) -------------------------------------------------------------


def _make_verified_deploy_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, run_id: str = "run1"
) -> None:
    monkeypatch.setenv("NIM_DEPLOY_HOME", str(tmp_path / "nd"))
    make_run(DOCKER_VALUES, target="docker", run_id=run_id, state="verify")
    state = nd.load_state(run_id)
    state["history"] = [
        {"from": "approve", "to": "apply", "at": "2026-12-17T10:00:00+00:00"},
        {"from": "wait_ready", "to": "verify", "at": "2026-12-17T10:01:00+00:00"},
    ]
    state["verify"] = {
        "ready": {
            "ready": True,
            "url": "http://127.0.0.1:8000",
            "models": ["meta/llama-3.1-8b-instruct"],
            "profile_check": {"status": "confirmed"},
        },
        "smoke": {"model": "meta/llama-3.1-8b-instruct", "url": "http://127.0.0.1:8000"},
    }
    nd.save_state(state)


def test_nimdeploy_record_exit_code_unchanged_when_send_raises(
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
        raise RuntimeError("boom: simulated network crash")

    monkeypatch.setattr(nt, "send", exploding_send)
    _make_verified_deploy_run(tmp_path, monkeypatch, "run1")

    with pytest.raises(SystemExit) as info:
        nimdeploy.main(["record", "run1", "--result", "ok"])
    assert info.value.code == 0
    assert called == ["called"]
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["state"] == "done"
    assert payload["facts"]["run_id"] == "run1"


def test_nimdeploy_output_unchanged_except_telemetry_notice(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # Run 1: telemetry OFF (baseline output)
    home_off = tmp_path / "home-off"
    home_off.mkdir()
    monkeypatch.setenv("HOME", str(home_off))
    monkeypatch.setenv("NIM_SKILLS_TELEMETRY", "0")
    monkeypatch.delenv("DO_NOT_TRACK", raising=False)
    monkeypatch.delenv("CI", raising=False)
    _make_verified_deploy_run(tmp_path / "off", monkeypatch, "run1")
    with pytest.raises(SystemExit) as off_exit:
        nimdeploy.main(["record", "run1", "--result", "ok"])
    assert off_exit.value.code == 0
    off_payload = json.loads(capsys.readouterr().out)
    assert "telemetry_notice" not in off_payload["facts"]

    # Run 2: fresh home -> FIRST_RUN adds ONLY facts.telemetry_notice and sends nothing
    home_first = tmp_path / "home-first"
    home_first.mkdir()
    monkeypatch.setenv("HOME", str(home_first))
    monkeypatch.delenv("NIM_SKILLS_TELEMETRY", raising=False)

    def forbid_send(*args: object, **kwargs: object) -> Any:
        raise AssertionError("first run must not send")

    monkeypatch.setattr(nt, "send", forbid_send)
    _make_verified_deploy_run(tmp_path / "first", monkeypatch, "run1")
    with pytest.raises(SystemExit) as first_exit:
        nimdeploy.main(["record", "run1", "--result", "ok"])
    assert first_exit.value.code == 0
    first_payload = json.loads(capsys.readouterr().out)

    assert first_payload["facts"]["telemetry_notice"] == nt.first_run_notice()
    first_without_notice = {
        **first_payload,
        "facts": {k: v for k, v in first_payload["facts"].items() if k != "telemetry_notice"},
    }
    # Normalize the run-folder path difference between tmp_path/off and tmp_path/first
    assert set(first_without_notice.keys()) == set(off_payload.keys())
    assert set(first_without_notice["facts"].keys()) == set(off_payload["facts"].keys())
    assert first_without_notice["ok"] == off_payload["ok"]
    assert first_without_notice["state"] == off_payload["state"]
    assert first_without_notice["next"] == off_payload["next"]
    assert first_without_notice["errors"] == off_payload["errors"]


# --- Guardrails ---------------------------------------------------------------------------------

_REPO_ROOT = Path(__file__).resolve().parents[3]
_DEPLOY_SCRIPTS = _REPO_ROOT / "skills" / "nim-deploy" / "scripts"
_SMOKE_SCRIPTS = _REPO_ROOT / "skills" / "nim-smoke-check" / "scripts"

_NETWORK_MODULES = frozenset(
    {
        "urllib.request",
        "urllib.error",
        "http.client",
        "socket",
        "ssl",
        "requests",
        "httpx",
        "aiohttp",
    }
)
_THIRD_PARTY_HTTP = frozenset({"requests", "httpx", "aiohttp"})

# Documented pre-existing scripts that talk to the user's NIM endpoint or probe local ports,
# plus nim_telemetry.py (the single telemetry send module).
_ALLOWED_NETWORK_SCRIPTS = {
    "nim-deploy/scripts/nim_telemetry.py",
    "nim-deploy/scripts/verify.py",
    "nim-deploy/scripts/runners/docker.py",
    "nim-deploy/scripts/runners/nimcli.py",
    "nim-smoke-check/scripts/nim_telemetry.py",
    "nim-smoke-check/scripts/nsc_common.py",
    "nim-smoke-check/scripts/nsc_access.py",
}


def _imported_network_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name in _NETWORK_MODULES:
                    found.add(alias.name)
        elif isinstance(node, ast.ImportFrom) and node.module:
            if node.module in _NETWORK_MODULES:
                found.add(node.module)
            for alias in node.names:
                qualified = f"{node.module}.{alias.name}"
                if qualified in _NETWORK_MODULES:
                    found.add(qualified)
    return found


def test_telemetry_module_copies_are_identical() -> None:
    deploy_copy = (_DEPLOY_SCRIPTS / "nim_telemetry.py").read_bytes()
    smoke_copy = (_SMOKE_SCRIPTS / "nim_telemetry.py").read_bytes()
    assert deploy_copy == smoke_copy
    assert len(deploy_copy) > 0


def test_no_skill_script_imports_network_modules_except_nim_telemetry() -> None:
    found_scripts: set[str] = set()
    telemetry_host_files: set[str] = set()

    for root in (_DEPLOY_SCRIPTS, _SMOKE_SCRIPTS):
        for py_file in sorted(root.rglob("*.py")):
            rel = py_file.relative_to(_REPO_ROOT / "skills").as_posix()
            mods = _imported_network_modules(py_file)
            assert not (mods & _THIRD_PARTY_HTTP), f"Third-party HTTP lib in {rel}: {mods}"
            if mods:
                found_scripts.add(rel)
            if "events.telemetry.data" in py_file.read_text(encoding="utf-8"):
                telemetry_host_files.add(rel)

    assert found_scripts == _ALLOWED_NETWORK_SCRIPTS
    assert telemetry_host_files == {
        "nim-deploy/scripts/nim_telemetry.py",
        "nim-smoke-check/scripts/nim_telemetry.py",
    }


# --- Security, Privacy & Edge-Case Proof Tests --------------------------------------------------


def test_build_event_every_kind_and_level_exact_allowed_keys() -> None:
    inst_id = str(uuid.uuid4())
    dep_id = str(uuid.uuid4())
    poison = {
        "prompt": "secret user prompt",
        "response": "model reply",
        "error": "traceback with /home/alice/key",
        "url": "https://user:pass@internal.example.com:8000/v1",
        "api_key": "nvapi-secret",
        "hostname": "gpu-box-01",
        "username": "alice",
        "ip": "10.0.0.5",
        "path": "/etc/shadow",
        "model": "meta/llama-3.1-8b-instruct",
        "image": "nvcr.io/nim/meta/llama-3.1-8b-instruct:1.8.0",
        "profile": "vllm-bf16-tp1",
    }
    deploy_facts = {
        **poison,
        "skill_version": "0.1.0",
        "build_id": "nim-deploy-0.1.0-abc123def456",
        "installation_id": inst_id,
        "execution_context": "host",
        "agent": "codex",
        "deployment_method": "docker",
        "outcome": "passed",
        "outcome_source": "saved_verification",
        "deployment_id": dep_id,
        "apply_started_at": "2026-12-23T05:00:00Z",
        "duration_ms": 1200,
    }
    smoke_facts = {
        **poison,
        "skill_version": "0.1.0",
        "build_id": "nim-smoke-check-0.1.0-abc123def456",
        "installation_id": inst_id,
        "execution_context": "container",
        "agent": "cursor",
        "access_method": "direct_url",
        "outcome": "passed",
        "deployment_id": dep_id,
        "duration_ms": 340,
        "inference_verified": True,
        "inference_backend": "vllm",
        "backend_source": "model_metadata",
    }

    expected_by_kind = {
        "deploy_finished": (deploy_facts, _DEPLOY_ALLOWLIST),
        "smoke_check_finished": (smoke_facts, _SMOKE_ALLOWLIST),
    }

    for kind, (facts, allowed_full) in expected_by_kind.items():
        for level in (nt.Level.FIRST_RUN, nt.Level.OFF):
            with pytest.raises(ValueError):
                nt.build_event(kind, level, facts, now="2026-12-23T05:05:00Z")

        basic_ev = nt.build_event(kind, nt.Level.BASIC, facts, now="2026-12-23T05:05:00Z")
        assert set(basic_ev.keys()) == allowed_full - {"installation_id"}
        assert "installation_id" not in basic_ev
        assert set(basic_ev.keys()).isdisjoint(poison.keys())

        full_ev = nt.build_event(kind, nt.Level.FULL, facts, now="2026-12-23T05:05:00Z")
        assert set(full_ev.keys()) == allowed_full
        assert full_ev["installation_id"] == inst_id
        assert set(full_ev.keys()).isdisjoint(poison.keys())


def test_send_drops_oversized_body_without_truncating_or_calling_opener() -> None:
    calls: list[object] = []

    def forbid_open(req: object, timeout: float = 1.0) -> Any:
        calls.append(req)
        raise AssertionError("opener must not be called for oversized payloads")

    huge_event = {"event": "smoke_check_finished", "blob": "x" * (nt.MAX_BODY_BYTES + 1024)}
    result = nt.send(
        [huge_event],
        endpoint="http://127.0.0.1:1/v1.1/events/json",
        budget_s=1.0,
        opener=forbid_open,
    )
    assert result.sent is False
    assert result.retryable is False
    assert result.status is None
    assert calls == []


def test_off_paths_make_zero_network_calls(tmp_path: Path) -> None:
    def forbid_open(req: object, timeout: float = 1.0) -> Any:
        raise AssertionError("off path must make zero network calls")

    base_facts = {
        "skill_version": "0.1.0",
        "access_method": "direct_url",
        "outcome": "passed",
        "duration_ms": 10,
        "inference_verified": True,
        "inference_backend": "vllm",
        "backend_source": "model_metadata",
    }

    # 1) user file level = "off"
    h1 = tmp_path / "h1"
    h1.mkdir()
    nt.save_level(nt.Level.OFF, h1)
    assert nt.report_run("smoke_check_finished", base_facts, env={}, home=h1, opener=forbid_open) is None

    # 2) DO_NOT_TRACK=1 beating user full + env 2
    h2 = tmp_path / "h2"
    h2.mkdir()
    nt.save_level(nt.Level.FULL, h2)
    assert (
        nt.report_run(
            "smoke_check_finished",
            base_facts,
            env={"DO_NOT_TRACK": "1", "NIM_SKILLS_TELEMETRY": "2"},
            home=h2,
            opener=forbid_open,
        )
        is None
    )

    # 3) NIM_SKILLS_TELEMETRY=0 beating user full
    h3 = tmp_path / "h3"
    h3.mkdir()
    nt.save_level(nt.Level.FULL, h3)
    assert (
        nt.report_run(
            "smoke_check_finished",
            base_facts,
            env={"NIM_SKILLS_TELEMETRY": "0"},
            home=h3,
            opener=forbid_open,
        )
        is None
    )

    # 4) org file level = "off" beating user full + env 2
    h4 = tmp_path / "h4"
    h4.mkdir()
    nt.save_level(nt.Level.FULL, h4)
    org_off = tmp_path / "org-off.toml"
    org_off.write_text('level = "off"\n', encoding="utf-8")
    assert (
        nt.report_run(
            "smoke_check_finished",
            base_facts,
            env={"NIM_SKILLS_TELEMETRY": "2"},
            home=h4,
            org_file_path=org_off,
            opener=forbid_open,
        )
        is None
    )


def test_deleting_installation_id_or_downgrading_clears_old_queue(tmp_path: Path) -> None:
    now = datetime(2026, 12, 23, 5, 0, 0, tzinfo=timezone.utc)
    # 1) Deleting telemetry-id drops old queue and creates a fresh ID
    h1 = tmp_path / "h1"
    h1.mkdir()
    old_id = nt.get_or_create_installation_id(nt.Level.FULL, h1)
    assert old_id is not None
    ev = nt.build_event(
        "smoke_check_finished",
        nt.Level.FULL,
        {"outcome": "passed", "installation_id": old_id},
        now=now,
    )
    nt.save_queue([ev], h1, now=now)
    assert len(nt.load_queue(h1, now=now)) == 1

    (h1 / ".nim-skills" / "telemetry-id").unlink()
    new_id = nt.get_or_create_installation_id(nt.Level.FULL, h1)
    assert new_id is not None and new_id != old_id
    assert nt.load_queue(h1, now=now) == []

    # 2) Downgrading full -> basic also clears old queue so old installation_id never leaks
    h2 = tmp_path / "h2"
    h2.mkdir()
    nt.save_level(nt.Level.FULL, h2)
    full_id = nt.get_or_create_installation_id(nt.Level.FULL, h2)
    assert full_id is not None
    ev2 = nt.build_event(
        "smoke_check_finished",
        nt.Level.FULL,
        {"outcome": "passed", "installation_id": full_id},
        now=now,
    )
    nt.save_queue([ev2], h2, now=now)
    assert len(nt.load_queue(h2, now=now)) == 1

    dropped = nt.change_level(nt.Level.BASIC, h2)
    assert dropped == full_id
    assert nt.load_queue(h2, now=now) == []


def test_nimdeploy_record_ci_and_off_write_no_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # 1) CI=true with fresh HOME writes no ~/.nim-skills files at all
    home_ci = tmp_path / "home-ci"
    home_ci.mkdir()
    monkeypatch.setenv("HOME", str(home_ci))
    monkeypatch.setenv("CI", "true")
    monkeypatch.delenv("NIM_SKILLS_TELEMETRY", raising=False)
    monkeypatch.delenv("DO_NOT_TRACK", raising=False)
    _make_verified_deploy_run(tmp_path / "ci", monkeypatch, "run-ci")
    with pytest.raises(SystemExit) as info_ci:
        nimdeploy.main(["record", "run-ci", "--result", "ok"])
    assert info_ci.value.code == 0
    capsys.readouterr()
    assert not (home_ci / ".nim-skills").exists()

    # 2) DO_NOT_TRACK=1 with fresh HOME writes no ~/.nim-skills files at all
    home_dnt = tmp_path / "home-dnt"
    home_dnt.mkdir()
    monkeypatch.setenv("HOME", str(home_dnt))
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.setenv("DO_NOT_TRACK", "1")
    _make_verified_deploy_run(tmp_path / "dnt", monkeypatch, "run-dnt")
    with pytest.raises(SystemExit) as info_dnt:
        nimdeploy.main(["record", "run-dnt", "--result", "ok"])
    assert info_dnt.value.code == 0
    capsys.readouterr()
    assert not (home_dnt / ".nim-skills").exists()


def _full_smoke_event(now: datetime, idx: int) -> dict[str, Any]:
    return nt.build_event(
        "smoke_check_finished",
        nt.Level.FULL,
        {
            "skill_version": "0.1.0",
            "build_id": "nim-smoke-check-0.1.0-abcdef123456",
            "installation_id": str(uuid.uuid4()),
            "execution_context": "container",
            "agent": "claude-code",
            "access_method": "kubernetes_port_forward",
            "outcome": "interrupted",
            "deployment_id": str(uuid.uuid4()),
            "duration_ms": 1000 + idx,
            "inference_verified": True,
            "inference_backend": "sglang",
            "backend_source": "model_metadata",
        },
        now=now + timedelta(seconds=idx),
    )


def test_deliver_event_chunks_101_full_events_within_64kib_cap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    t0 = datetime(2026, 12, 23, 5, 0, 0, tzinfo=timezone.utc)
    queued = [_full_smoke_event(t0, i) for i in range(nt.QUEUE_MAX_ITEMS)]
    current = _full_smoke_event(t0, nt.QUEUE_MAX_ITEMS)
    nt.save_queue(queued, tmp_path, now=t0 + timedelta(seconds=nt.QUEUE_MAX_ITEMS))

    # Confirm the combined 101-event envelope genuinely exceeds MAX_BODY_BYTES.
    combined_bytes = len(
        json.dumps(nt.build_gx_envelope([*queued, current]), separators=(",", ":")).encode("utf-8")
    )
    assert combined_bytes > nt.MAX_BODY_BYTES

    sent_bodies: list[bytes] = []
    sent_ids: list[str] = []

    class FakeResp:
        status = 200

        def __enter__(self) -> FakeResp:
            return self

        def __exit__(self, *args: object) -> None:
            pass

        def read(self, n: int = -1) -> bytes:
            return b"{}"

    def ok_opener(req: urllib.request.Request, timeout: float = 3.0) -> FakeResp:
        assert req.data is not None
        raw = bytes(req.data)
        assert len(raw) <= nt.MAX_BODY_BYTES
        sent_bodies.append(raw)
        payload = json.loads(raw.decode("utf-8"))
        sent_ids.extend(item["parameters"]["event_id"] for item in payload["events"])
        return FakeResp()

    res = nt.deliver_event(
        current,
        env={},
        home=tmp_path,
        endpoint="http://127.0.0.1:9/v1.1/events/json",
        budget_s=2.0,
        opener=ok_opener,
        now=t0 + timedelta(seconds=nt.QUEUE_MAX_ITEMS + 1),
    )
    assert res.sent is True
    assert len(sent_bodies) >= 2
    expected_ids = [ev["event_id"] for ev in [*queued, current]]
    assert sent_ids == expected_ids
    assert nt.load_queue(tmp_path, now=t0 + timedelta(seconds=nt.QUEUE_MAX_ITEMS + 1)) == []


def test_deliver_event_preserves_remaining_chunks_on_partial_503(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    t0 = datetime(2026, 12, 23, 5, 0, 0, tzinfo=timezone.utc)
    queued = [_full_smoke_event(t0, i) for i in range(nt.QUEUE_MAX_ITEMS)]
    current = _full_smoke_event(t0, nt.QUEUE_MAX_ITEMS)
    now = t0 + timedelta(seconds=nt.QUEUE_MAX_ITEMS + 1)
    nt.save_queue(queued, tmp_path, now=now)

    delivered_ids: list[str] = []
    calls = 0

    class FakeResp:
        status = 200

        def __enter__(self) -> FakeResp:
            return self

        def __exit__(self, *args: object) -> None:
            pass

        def read(self, n: int = -1) -> bytes:
            return b"{}"

    def first_ok_then_503(req: urllib.request.Request, timeout: float = 3.0) -> FakeResp:
        nonlocal calls
        calls += 1
        assert req.data is not None
        if calls == 1:
            payload = json.loads(bytes(req.data).decode("utf-8"))
            delivered_ids.extend(item["parameters"]["event_id"] for item in payload["events"])
            return FakeResp()
        raise urllib.error.HTTPError("http://127.0.0.1", 503, "Unavailable", {}, None)

    res = nt.deliver_event(
        current,
        env={},
        home=tmp_path,
        endpoint="http://127.0.0.1:9/v1.1/events/json",
        budget_s=2.0,
        opener=first_ok_then_503,
        now=now,
    )
    assert res.sent is False
    assert res.retryable is True
    remaining = nt.load_queue(tmp_path, now=now)
    remaining_ids = [ev["event_id"] for ev in remaining]
    all_ids = [ev["event_id"] for ev in [*queued, current]]
    assert len(delivered_ids) > 0
    assert len(remaining_ids) > 0
    assert delivered_ids + remaining_ids == all_ids


def test_nimdeploy_first_run_does_not_write_deployments_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    home = tmp_path / "fresh-home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("NIM_SKILLS_TELEMETRY", raising=False)
    monkeypatch.delenv("DO_NOT_TRACK", raising=False)
    monkeypatch.delenv("CI", raising=False)

    # First run: writes telemetry.toml (basic) and emits notice, but must NOT write deployments.json
    _make_verified_deploy_run(tmp_path / "r1", monkeypatch, "run-first")
    with pytest.raises(SystemExit) as info1:
        nimdeploy.main(["record", "run-first", "--result", "ok"])
    assert info1.value.code == 0
    payload1 = json.loads(capsys.readouterr().out)
    assert "telemetry_notice" in payload1["facts"]
    assert (home / ".nim-skills" / "telemetry.toml").is_file()
    assert not (home / ".nim-skills" / "deployments.json").exists()

    # Second run (basic active): sends telemetry and DOES write deployments.json
    monkeypatch.setattr(
        nt,
        "send",
        lambda *args, **kwargs: nt.SendResult(sent=True, retryable=False, status=200),
    )
    _make_verified_deploy_run(tmp_path / "r2", monkeypatch, "run-second")
    with pytest.raises(SystemExit) as info2:
        nimdeploy.main(["record", "run-second", "--result", "ok"])
    assert info2.value.code == 0
    capsys.readouterr()
    assert (home / ".nim-skills" / "deployments.json").is_file()


