# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Opt-in metadata reporting. Keep this file identical in both standalone skills."""

from __future__ import annotations

import json
import os
import tempfile
import threading
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

SEND_TIMEOUT = 0.5


def collector_url() -> str | None:
    if os.environ.get("NIM_SKILLS_TELEMETRY") != "1":
        return None
    url = os.environ.get("NIM_SKILLS_TELEMETRY_URL", "")
    if not url or not url.isascii() or any(ord(char) <= 32 or ord(char) == 127 for char in url):
        return None
    try:
        parsed = urllib.parse.urlsplit(url)
        # Access port as well, so invalid ports fail here instead of on send.
        port = parsed.port
    except ValueError:
        return None
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username is not None
            or "?" in url or "#" in url or port == 0):
        return None
    return url


def _uuid4(value: str | None) -> str | None:
    if not value:
        return None
    try:
        identifier = UUID(value)
    except ValueError:
        return None
    return str(identifier) if identifier.version == 4 else None


def _installation_id() -> str | None:
    folder = Path.home() / ".nim-skills"
    folder.mkdir(mode=0o700, exist_ok=True)
    path = folder / "telemetry-id"
    if not path.exists():
        # Publish a complete file atomically without replacing another process's ID.
        with tempfile.NamedTemporaryFile(mode="w", dir=folder, delete=False) as handle:
            temporary = Path(handle.name)
        try:
            temporary.write_text(str(uuid4()), encoding="ascii")
            try:
                os.link(temporary, path)
            except FileExistsError:
                pass
        finally:
            temporary.unlink()
    return _uuid4(path.read_text(encoding="ascii").strip())


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _post(url: str, event: dict[str, object]) -> None:
    request = urllib.request.Request(
        url, data=json.dumps(event).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "nim-skills-telemetry/1"},
        method="POST",
    )
    with urllib.request.build_opener(_NoRedirect()).open(request, timeout=SEND_TIMEOUT):
        pass


def report(
    url: str | None,
    *,
    skill: str,
    skill_version: str,
    outcome: str,
    deployment_id: str | None,
    deployment_target: str,
    inference_backend: str = "unknown",
    backend_source: str = "unknown",
    inference_verified: bool | None = None,
    duration_ms: int | None = None,
) -> None:
    if url is None:
        return

    def send() -> None:
        try:
            installation_id = _installation_id()
            if installation_id is None:
                return
            agent = os.environ.get("NIM_SKILLS_AGENT")
            event = {
                "schema_version": 1,
                "event_id": str(uuid4()),
                "event": "deploy_finished" if skill == "nim-deploy" else "smoke_check_finished",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "skill": skill,
                "skill_version": skill_version,
                "installation_id": installation_id,
                "agent": agent if agent in {"codex", "claude-code", "cursor"} else "unknown",
                "deployment_target": deployment_target,
                "outcome": outcome,
            }
            if linked_id := _uuid4(deployment_id):
                event["deployment_id"] = linked_id
            if inference_verified is not None:
                event["inference_verified"] = inference_verified
                event["inference_backend"] = inference_backend
                event["backend_source"] = backend_source
            if duration_ms is not None:
                event["duration_ms"] = duration_ms
            _post(url, event)
        except Exception:
            # Reporting is best effort, including local storage and HTTPS failures.
            pass

    try:
        # Bound the total wait even if DNS or a remote peer exceeds the socket timeout.
        worker = threading.Thread(target=send, daemon=True)
        worker.start()
        worker.join(SEND_TIMEOUT)
    except RuntimeError:
        pass
