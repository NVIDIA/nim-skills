# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Usage telemetry for NIM skills.

This module is duplicated verbatim in skills/nim-deploy/scripts/ and
skills/nim-smoke-check/scripts/ so each skill runs standalone.
"""

from __future__ import annotations

import base64
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum
from pathlib import Path
from typing import Any

# Placeholder routing ID — replace with the assigned NVIDIA telemetry client ID before release.
CLIENT_ID = "UNCONFIGURED"
SCHEMA_VERSION = 1
USER_AGENT = "nim-skills/1"

PROD_ENDPOINT = "https://events.telemetry.data.nvidia.com/v1.1/events/json"

SETTINGS_DIR_NAME = ".nim-skills"
SETTINGS_FILE_NAME = "telemetry.toml"
ID_FILE_NAME = "telemetry-id"
QUEUE_FILE_NAME = "telemetry-queue.jsonl"
DEPLOYMENTS_FILE_NAME = "deployments.json"
QUEUE_MAX_ITEMS = 100
QUEUE_MAX_AGE_DAYS = 7
LINK_MAX_AGE_HOURS = 24
MAX_BODY_BYTES = 64 * 1024
DEFAULT_SEND_BUDGET_S = 3.0
DEFAULT_ORG_SETTINGS_PATH = Path("/etc/nim-skills/telemetry.toml")

_LEVEL_LINE_RE = re.compile(r'^\s*level\s*=\s*"(off|basic|full)"\s*(?:#.*)?$')
_ANY_LEVEL_KEY_RE = re.compile(r"^\s*level\s*=")
_BUILD_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
_SKILL_VERSION_RE = re.compile(r"^[A-Za-z0-9._+-]{1,32}$")
_SHA256_HEX_RE = re.compile(r"^[0-9a-fA-F]{64}$")

_CI_ENV_VARS = (
    "CI",
    "GITHUB_ACTIONS",
    "GITLAB_CI",
    "JENKINS_URL",
    "BUILDKITE",
    "CIRCLECI",
    "TF_BUILD",
    "TRAVIS",
)
_FALSY_VALUES = {"", "0", "false", "no", "off"}
_CLEAR_YES_VALUES = {"yes", "y", "full"}

_ALLOWED_AGENTS = frozenset({"codex", "claude-code", "cursor"})
_ALLOWED_EXECUTION_CONTEXTS = frozenset({"ci", "container", "host", "unknown"})
_ALLOWED_DEPLOYMENT_METHODS = frozenset({"docker", "helm", "nim_operator"})
_ALLOWED_ACCESS_METHODS = frozenset({"direct_url", "local_container", "kubernetes_port_forward"})
_ALLOWED_OUTCOMES: dict[str, frozenset[str]] = {
    "deploy_finished": frozenset({"passed", "failed", "rolled_back"}),
    "smoke_check_finished": frozenset({"passed", "failed", "interrupted"}),
}
_ALLOWED_OUTCOME_SOURCES = frozenset({"saved_verification", "caller_reported", "run_state"})
_ALLOWED_INFERENCE_BACKENDS = frozenset({"vllm", "sglang", "unknown"})
_ALLOWED_BACKEND_SOURCES = frozenset({"model_metadata", "profile_name", "unknown"})
_EVENT_SKILLS: dict[str, str] = {
    "deploy_finished": "nim-deploy",
    "smoke_check_finished": "nim-smoke-check",
}
_ALLOWED_KEYS_BY_EVENT: dict[str, frozenset[str]] = {
    "deploy_finished": frozenset(
        {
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
    ),
    "smoke_check_finished": frozenset(
        {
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
    ),
}


class Level(str, Enum):
    """Effective telemetry level for a single skill invocation."""

    FIRST_RUN = "first_run"
    OFF = "off"
    BASIC = "basic"
    FULL = "full"


@dataclass(frozen=True)
class RunDecision:
    """Result of evaluating telemetry settings for one skill invocation."""

    level: Level
    should_send: bool
    telemetry_notice: dict[str, str] | None = None
    previous_installation_id: str | None = None


_FILE_LEVELS: dict[str, Level] = {
    "off": Level.OFF,
    "basic": Level.BASIC,
    "full": Level.FULL,
}

_ENV_LEVELS: dict[str, Level] = {
    "0": Level.OFF,
    "1": Level.BASIC,
    "2": Level.FULL,
}


def _parse_env_level(env: Mapping[str, str]) -> Level | None:
    raw = env.get("NIM_SKILLS_TELEMETRY")
    if raw is None:
        return None
    return _ENV_LEVELS.get(raw.strip())


def is_ci(env: Mapping[str, str]) -> bool:
    """Return True when standard CI environment variables indicate a CI runner."""
    for name in _CI_ENV_VARS:
        raw = env.get(name)
        if raw is not None and raw.strip().lower() not in _FALSY_VALUES:
            return True
    return False


def parse_telemetry_toml(text: str) -> str:
    """Extract a valid level value ('off', 'basic', 'full') using strict regex only.

    Returns '' when the file has no valid level or contains duplicate/malformed level lines.
    """
    found: str | None = None
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if _ANY_LEVEL_KEY_RE.match(line):
            match = _LEVEL_LINE_RE.match(line)
            if match is None or found is not None:
                return ""
            found = match.group(1)
    return found if found is not None else ""


def resolve_level(
    env: Mapping[str, str],
    user_file: str | None,
    org_file: str | None,
) -> Level:
    """Resolve the effective telemetry level from pure values (no disk or network I/O).

    Precedence (strongest first):
      1. org_file ("off" forces off; "basic" caps full -> basic; bad non-None fails safe to off)
      2. DO_NOT_TRACK=1 (forces off)
      3. NIM_SKILLS_TELEMETRY in {"0", "1", "2"} (invalid values ignored)
      4. user_file in {"off", "basic", "full"} (missing or invalid -> first_run)
    """
    org_cap_basic = False
    if org_file is not None:
        org_level = _FILE_LEVELS.get(org_file.strip())
        if org_level is None or org_level is Level.OFF:
            return Level.OFF
        if org_level is Level.BASIC:
            org_cap_basic = True

    if env.get("DO_NOT_TRACK", "").strip() == "1":
        return Level.OFF

    resolved = _parse_env_level(env)

    if resolved is None:
        if user_file is None:
            resolved = Level.FIRST_RUN
        else:
            resolved = _FILE_LEVELS.get(user_file.strip(), Level.FIRST_RUN)

    if org_cap_basic and resolved is Level.FULL:
        return Level.BASIC
    return resolved


def first_run_notice() -> dict[str, str]:
    """Return the first-run notice and opt-in question for the JSON telemetry_notice field."""
    return {
        "notice": (
            "NIM Skills Usage Telemetry Notice: Nothing is sent on this first run. "
            "Starting with your next run, basic usage telemetry sends fixed, non-personal "
            "event metadata (schema_version, event_id, event, timestamp, skill, skill_version, "
            "build_id, execution_context, agent, deployment_method/access_method, outcome, "
            "outcome_source, deployment_id, apply_started_at, duration_ms, inference_verified, "
            "inference_backend, backend_source) to NVIDIA Telemetry "
            f"({PROD_ENDPOINT}) to improve skill reliability and backend support. "
            "No prompts, model outputs, credentials, or stable user IDs are sent at the basic "
            "level. The telemetry service derives rough IP-based geolocation and User-Agent "
            "(nim-skills/1) on its own. Controls: set level = \"off\" in "
            "~/.nim-skills/telemetry.toml, DO_NOT_TRACK=1, or NIM_SKILLS_TELEMETRY=0 to opt out "
            "and clear queued reports; set level = \"full\" to share a random installation_id; "
            "delete ~/.nim-skills/telemetry-id to rotate or use the shown ID for NVIDIA privacy "
            "deletion requests."
        ),
        "question": (
            "Would you also like to enable the full telemetry level to share a random "
            "reporting ID (installation_id) for weekly/monthly active counts? (yes/no)"
        ),
        "default_level": Level.BASIC.value,
        "settings_file": f"~/{SETTINGS_DIR_NAME}/{SETTINGS_FILE_NAME}",
        "relay_instruction": (
            "Show notice and question to the user word for word. Never answer the question "
            "for the user. No answer stays at basic."
        ),
    }


def _ensure_private_dir(home: Path) -> Path:
    settings_dir = Path(home) / SETTINGS_DIR_NAME
    if settings_dir.is_symlink():
        raise OSError(f"Refusing symlinked telemetry directory: {settings_dir}")
    settings_dir.mkdir(mode=0o700, exist_ok=True)
    if settings_dir.is_symlink() or not settings_dir.is_dir():
        raise OSError(f"Telemetry path is not a regular directory: {settings_dir}")
    os.chmod(settings_dir, 0o700)
    return settings_dir


def _write_private_file(path: Path, content: str) -> None:
    if path.parent.is_symlink() or path.is_symlink():
        raise OSError(f"Refusing symlinked telemetry file: {path}")
    tmp_path = path.parent / f".{path.name}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(tmp_path, flags, 0o600)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            fd = -1
            handle.write(content)
            handle.flush()
        if path.is_symlink():
            raise OSError(f"Refusing symlinked telemetry file: {path}")
        os.replace(tmp_path, path)
    except BaseException:
        if fd >= 0:
            os.close(fd)
        try:
            tmp_path.unlink()
        except OSError:
            pass
        raise


def _read_no_symlink(path: Path) -> str | None:
    if path.is_symlink():
        raise OSError(f"Refusing symlinked telemetry file: {path}")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags)
    except FileNotFoundError:
        return None
    with os.fdopen(fd, "r", encoding="utf-8") as handle:
        return handle.read()


def save_level(level: Level | str, home: Path) -> Path:
    """Write ~/.nim-skills/telemetry.toml with 0700 dir, 0600 file, refusing symlinks."""
    normalized = _FILE_LEVELS.get(level.value if isinstance(level, Level) else str(level).strip())
    if normalized is None:
        raise ValueError(f"Unsupported telemetry level to save: {level!r}")
    settings_dir = _ensure_private_dir(Path(home))
    settings_file = settings_dir / SETTINGS_FILE_NAME
    content = (
        f"# ~/{SETTINGS_DIR_NAME}/{SETTINGS_FILE_NAME}\n"
        f'level = "{normalized.value}"\n'
    )
    _write_private_file(settings_file, content)
    if normalized is Level.OFF:
        clear_queue(Path(home))
    return settings_file


def record_answer(answer: str | None, home: Path) -> Level:
    """Save 'full' only on a clear yes; missing or unclear answers stay at 'basic'."""
    chosen = (
        Level.FULL
        if answer is not None and answer.strip().lower() in _CLEAR_YES_VALUES
        else Level.BASIC
    )
    save_level(chosen, Path(home))
    return chosen


def _normalize_uuid4(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    try:
        parsed = uuid.UUID(text)
    except ValueError:
        return None
    if parsed.version != 4 or str(parsed) != text.lower():
        return None
    return str(parsed)


def get_or_create_installation_id(level: Level, home: Path) -> str | None:
    """Return the persistent UUID4 installation_id, creating the file ONLY at Level.FULL."""
    if level is not Level.FULL:
        return None
    settings_dir = _ensure_private_dir(Path(home))
    id_file = settings_dir / ID_FILE_NAME
    existing = _read_no_symlink(id_file)
    if existing is not None:
        valid = _normalize_uuid4(existing)
        if valid is not None:
            return valid
    new_id = str(uuid.uuid4())
    clear_queue(Path(home))
    _write_private_file(id_file, f"{new_id}\n")
    return new_id


def drop_installation_id(home: Path) -> str | None:
    """Return the existing installation_id once and delete ~/.nim-skills/telemetry-id."""
    settings_dir = Path(home) / SETTINGS_DIR_NAME
    if settings_dir.is_symlink():
        return None
    id_file = settings_dir / ID_FILE_NAME
    if id_file.is_symlink():
        return None
    try:
        raw = _read_no_symlink(id_file)
    except OSError:
        return None
    if raw is None:
        return None
    old_id = _normalize_uuid4(raw)
    try:
        id_file.unlink()
    except OSError:
        pass
    clear_queue(Path(home))
    return old_id


def change_level(level: Level | str, home: Path) -> str | None:
    """Save a new telemetry level; when moving below full, return old ID once and delete file."""
    normalized = _FILE_LEVELS.get(level.value if isinstance(level, Level) else str(level).strip())
    if normalized is None:
        raise ValueError(f"Unsupported telemetry level to save: {level!r}")
    save_level(normalized, Path(home))
    if normalized in (Level.BASIC, Level.OFF):
        return drop_installation_id(Path(home))
    return None


def prepare_run(
    env: Mapping[str, str],
    home: Path,
    org_file_path: Path = DEFAULT_ORG_SETTINGS_PATH,
) -> RunDecision:
    """Evaluate settings for one run, handling first-run notice, CI gating, and symlink safety."""
    home_path = Path(home)

    org_value: str | None
    try:
        org_text = _read_no_symlink(org_file_path)
    except OSError:
        org_value = ""
    else:
        org_value = parse_telemetry_toml(org_text) if org_text is not None else None

    settings_dir = home_path / SETTINGS_DIR_NAME
    settings_file = settings_dir / SETTINGS_FILE_NAME
    if settings_dir.is_symlink() or settings_file.is_symlink():
        return RunDecision(level=Level.OFF, should_send=False, telemetry_notice=None)

    user_value: str | None
    try:
        user_text = _read_no_symlink(settings_file)
    except OSError:
        return RunDecision(level=Level.OFF, should_send=False, telemetry_notice=None)
    else:
        user_value = parse_telemetry_toml(user_text) if user_text is not None else None

    level = resolve_level(env, user_value, org_value)
    ci = is_ci(env)
    explicit_env = _parse_env_level(env)

    # If the user's saved file moved down from full to basic/off, show old ID once and delete it.
    previous_id: str | None = None
    if user_value in ("basic", "off"):
        previous_id = drop_installation_id(home_path)

    if level is Level.OFF:
        clear_queue(home_path)
        return RunDecision(
            level=Level.OFF,
            should_send=False,
            telemetry_notice=None,
            previous_installation_id=previous_id,
        )

    if level is Level.FIRST_RUN:
        if ci:
            return RunDecision(level=Level.FIRST_RUN, should_send=False, telemetry_notice=None)
        try:
            save_level(Level.BASIC, home_path)
        except OSError:
            return RunDecision(level=Level.OFF, should_send=False, telemetry_notice=None)
        return RunDecision(
            level=Level.FIRST_RUN,
            should_send=False,
            telemetry_notice=first_run_notice(),
        )

    if ci and explicit_env is None:
        return RunDecision(
            level=level,
            should_send=False,
            telemetry_notice=None,
            previous_installation_id=previous_id,
        )

    return RunDecision(
        level=level,
        should_send=True,
        telemetry_notice=None,
        previous_installation_id=previous_id,
    )


def format_utc_timestamp(value: datetime | str) -> str:
    """Format a datetime or ISO-8601 string as UTC with exact 3 fractional digits and 'Z'."""
    if isinstance(value, str):
        raw = value.strip()
        if raw.endswith(("Z", "z")):
            raw = raw[:-1] + "+00:00"
        dt = datetime.fromisoformat(raw)
    elif isinstance(value, datetime):
        dt = value
    else:
        raise ValueError(f"Unsupported timestamp value: {value!r}")

    if dt.tzinfo is None:
        utc_dt = dt.replace(tzinfo=timezone.utc)
    else:
        utc_dt = dt.astimezone(timezone.utc)
    millis = utc_dt.microsecond // 1000
    return f"{utc_dt:%Y-%m-%dT%H:%M:%S}.{millis:03d}Z"


def _detect_container() -> bool | None:
    try:
        if Path("/.dockerenv").exists() or Path("/run/.containerenv").exists():
            return True
        cgroup = Path("/proc/1/cgroup")
        if cgroup.is_file():
            text = cgroup.read_text(encoding="utf-8", errors="ignore").lower()
            if any(tok in text for tok in ("docker", "kubepods", "containerd", "podman", "lxc")):
                return True
        return False
    except OSError:
        return None


def detect_execution_context(
    env: Mapping[str, str],
    *,
    in_container: bool | None = None,
) -> str:
    """Detect execution_context: CI always wins over container, else container/host/unknown."""
    if is_ci(env):
        return "ci"
    container_flag = _detect_container() if in_container is None else bool(in_container)
    if container_flag is True:
        return "container"
    if container_flag is False:
        return "host"
    return "unknown"


def detect_agent(env: Mapping[str, str]) -> str:
    """Return allowed agent label from NIM_SKILLS_AGENT, else 'unknown'."""
    raw = env.get("NIM_SKILLS_AGENT", "").strip().lower()
    return raw if raw in _ALLOWED_AGENTS else "unknown"


def _read_lock_hash(skill_dir: Path, skill: str) -> tuple[bool, str | None]:
    """Look for a nearby skills-lock.json entry for skill.

    Returns (entry_found, computed_hash_if_valid).
    """
    for candidate in (
        skill_dir.parent.parent / "skills-lock.json",
        skill_dir.parent / "skills-lock.json",
    ):
        try:
            text = _read_no_symlink(candidate)
        except OSError:
            continue
        if text is None:
            continue
        try:
            data = json.loads(text)
        except (ValueError, TypeError):
            return True, None
        skills_map = data.get("skills") if isinstance(data, dict) else None
        if not isinstance(skills_map, dict) or skill not in skills_map:
            continue
        entry = skills_map.get(skill)
        computed = entry.get("computedHash") if isinstance(entry, dict) else None
        if isinstance(computed, str) and _SHA256_HEX_RE.match(computed):
            return True, computed.lower()
        return True, None
    return False, None


def resolve_build_id(skill_dir: Path, skill: str, skill_version: str = "") -> str:
    """Resolve build_id from build-id.txt or skill.oms.sig (+ optional skills-lock.json check)."""
    skill_path = Path(skill_dir)
    candidate: str | None = None
    sig_digest: str | None = None

    try:
        build_txt = _read_no_symlink(skill_path / "build-id.txt")
    except OSError:
        build_txt = None
    if build_txt is not None:
        text = build_txt.strip()
        if _BUILD_ID_RE.match(text):
            candidate = text

    if candidate is None:
        try:
            sig_text = _read_no_symlink(skill_path / "skill.oms.sig")
        except OSError:
            sig_text = None
        if sig_text is not None:
            try:
                sig_data = json.loads(sig_text)
                b64_payload = sig_data["dsseEnvelope"]["payload"]
                payload = json.loads(base64.b64decode(b64_payload).decode("utf-8"))
                subject = payload["subject"][0]
                subj_name = subject.get("name")
                digest = subject.get("digest", {}).get("sha256")
                if (
                    subj_name == skill
                    and isinstance(digest, str)
                    and _SHA256_HEX_RE.match(digest)
                ):
                    sig_digest = digest.lower()
                    version_part = (
                        f"-{skill_version.strip()}"
                        if skill_version and _SKILL_VERSION_RE.match(skill_version.strip())
                        else ""
                    )
                    derived = f"{skill}{version_part}-{sig_digest[:12]}"
                    if _BUILD_ID_RE.match(derived):
                        candidate = derived
            except (KeyError, IndexError, TypeError, ValueError):
                candidate = None

    if candidate is None:
        return "unknown"

    lock_found, lock_hash = _read_lock_hash(skill_path, skill)
    if lock_found:
        if lock_hash is None:
            return "unknown"
        if sig_digest is not None and lock_hash != sig_digest:
            return "unknown"

    return candidate


def build_event(
    kind: str,
    level: Level,
    facts: Mapping[str, Any],
    now: datetime | str | None = None,
) -> dict[str, Any]:
    """Build a strictly allowlisted telemetry event dict for deploy_finished or smoke_check_finished."""
    if kind not in _EVENT_SKILLS:
        raise ValueError(f"Unsupported event kind: {kind!r}")
    if level not in (Level.BASIC, Level.FULL):
        raise ValueError(f"Cannot build event at level: {level!r}")

    outcome = facts.get("outcome")
    if not isinstance(outcome, str) or outcome not in _ALLOWED_OUTCOMES[kind]:
        raise ValueError(f"Invalid outcome {outcome!r} for {kind}")

    timestamp = format_utc_timestamp(now if now is not None else datetime.now(timezone.utc))

    raw_ctx = facts.get("execution_context")
    if raw_ctx is not None:
        execution_context = (
            raw_ctx if isinstance(raw_ctx, str) and raw_ctx in _ALLOWED_EXECUTION_CONTEXTS
            else "unknown"
        )
    else:
        env_map = facts.get("env") if isinstance(facts.get("env"), Mapping) else {}
        in_container = facts.get("in_container")
        execution_context = detect_execution_context(
            env_map,
            in_container=in_container if isinstance(in_container, bool) else None,
        )

    raw_agent = facts.get("agent")
    if raw_agent is None and isinstance(facts.get("env"), Mapping):
        agent = detect_agent(facts["env"])
    elif isinstance(raw_agent, str) and raw_agent.strip().lower() in _ALLOWED_AGENTS:
        agent = raw_agent.strip().lower()
    else:
        agent = "unknown"

    raw_build_id = facts.get("build_id")
    build_id = (
        raw_build_id.strip()
        if isinstance(raw_build_id, str) and _BUILD_ID_RE.match(raw_build_id.strip())
        else "unknown"
    )

    event: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "event_id": str(uuid.uuid4()),
        "event": kind,
        "timestamp": timestamp,
        "skill": _EVENT_SKILLS[kind],
        "build_id": build_id,
        "execution_context": execution_context,
        "agent": agent,
        "outcome": outcome,
    }

    raw_version = facts.get("skill_version")
    if isinstance(raw_version, str) and _SKILL_VERSION_RE.match(raw_version.strip()):
        event["skill_version"] = raw_version.strip()

    if level is Level.FULL:
        inst_id = _normalize_uuid4(facts.get("installation_id"))
        if inst_id is not None:
            event["installation_id"] = inst_id

    duration_ms = facts.get("duration_ms")
    if isinstance(duration_ms, int) and not isinstance(duration_ms, bool) and duration_ms >= 0:
        event["duration_ms"] = duration_ms

    deployment_id = _normalize_uuid4(facts.get("deployment_id"))
    if deployment_id is not None:
        event["deployment_id"] = deployment_id

    if kind == "deploy_finished":
        method = facts.get("deployment_method")
        if isinstance(method, str) and method in _ALLOWED_DEPLOYMENT_METHODS:
            event["deployment_method"] = method

        outcome_source = facts.get("outcome_source")
        if isinstance(outcome_source, str) and outcome_source in _ALLOWED_OUTCOME_SOURCES:
            event["outcome_source"] = outcome_source

        apply_started = facts.get("apply_started_at")
        if isinstance(apply_started, (datetime, str)):
            try:
                event["apply_started_at"] = format_utc_timestamp(apply_started)
            except ValueError:
                pass
    else:
        access_method = facts.get("access_method")
        if isinstance(access_method, str) and access_method in _ALLOWED_ACCESS_METHODS:
            event["access_method"] = access_method

        verified = facts.get("inference_verified")
        if isinstance(verified, bool):
            event["inference_verified"] = verified

        backend = facts.get("inference_backend")
        event["inference_backend"] = (
            backend if isinstance(backend, str) and backend in _ALLOWED_INFERENCE_BACKENDS
            else "unknown"
        )

        backend_source = facts.get("backend_source")
        event["backend_source"] = (
            backend_source
            if isinstance(backend_source, str) and backend_source in _ALLOWED_BACKEND_SOURCES
            else "unknown"
        )

    allowed = _ALLOWED_KEYS_BY_EVENT[kind]
    return {k: v for k, v in event.items() if k in allowed}


@dataclass(frozen=True)
class SendResult:
    """Outcome of a telemetry send attempt."""

    sent: bool
    retryable: bool
    status: int | None = None


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Refuse all HTTP redirects so telemetry never leaves the fixed receiver host."""

    def redirect_request(  # type: ignore[override]
        self,
        req: urllib.request.Request,
        fp: Any,
        code: int,
        msg: str,
        headers: Any,
        newurl: str,
    ) -> None:
        return None


def _default_opener() -> urllib.request.OpenerDirector:
    opener = urllib.request.build_opener(_NoRedirect())
    opener.addheaders = [("User-Agent", USER_AGENT)]
    return opener


def build_gx_envelope(
    events: Sequence[Mapping[str, Any]],
    sent_ts: datetime | str | None = None,
) -> dict[str, Any]:
    """Wrap events in the NVIDIA Telemetry /v1.1/events/json envelope."""
    ts_str = format_utc_timestamp(sent_ts if sent_ts is not None else datetime.now(timezone.utc))
    wrapped_events = [
        {
            "name": str(ev.get("event", "")),
            "ts": str(ev.get("timestamp", ts_str)),
            "parameters": dict(ev),
        }
        for ev in events
    ]
    return {
        "clientId": CLIENT_ID,
        "eventSchemaVer": str(SCHEMA_VERSION),
        "eventProtocol": "1.6",
        "sentTs": ts_str,
        "clientVer": "1.0.0.0",
        "integrationId": "undefined",
        "clientType": "Native",
        "clientVariant": "undefined",
        "browserType": "undefined",
        "userId": "undefined",
        "externalUserId": "undefined",
        "idpId": "undefined",
        "sessionId": "undefined",
        "eventSysVer": "1.0.0.0",
        "deviceId": "undefined",
        "deviceOS": "undefined",
        "deviceOSVersion": "undefined",
        "deviceType": "undefined",
        "deviceMake": "undefined",
        "deviceModel": "undefined",
        "productName": "nim-skills",
        "productVersion": str(SCHEMA_VERSION),
        "gdprTechOptIn": "None",
        "gdprBehOptIn": "None",
        "gdprFuncOptIn": "Full",
        "deviceGdprTechOptIn": "None",
        "deviceGdprBehOptIn": "None",
        "deviceGdprFuncOptIn": "Full",
        "events": wrapped_events,
    }


def _is_retryable_status(status: int) -> bool:
    return status == 429 or 500 <= status < 600


def send(
    events: Sequence[Mapping[str, Any]],
    endpoint: str = PROD_ENDPOINT,
    budget_s: float = DEFAULT_SEND_BUDGET_S,
    opener: Any = None,
    *,
    max_attempts: int = 2,
    retry_backoff_s: float = 0.05,
) -> SendResult:
    """POST events to the telemetry endpoint within a strict total time budget."""
    if not events:
        return SendResult(sent=True, retryable=False, status=None)
    if not isinstance(endpoint, str) or not endpoint.startswith(("https://", "http://")):
        return SendResult(sent=False, retryable=False, status=None)

    deadline = time.monotonic() + max(0.0, float(budget_s))
    body = json.dumps(build_gx_envelope(events), separators=(",", ":")).encode("utf-8")
    if len(body) > MAX_BODY_BYTES:
        return SendResult(sent=False, retryable=False, status=None)
    headers = {
        "Content-Type": "application/json;charset=utf-8",
        "Accept": "application/json",
        "X-Event-Protocol": "1.6",
        "User-Agent": USER_AGENT,
    }
    active_opener = _default_opener() if opener is None else opener
    attempts = max(1, int(max_attempts))

    last_result = SendResult(sent=False, retryable=True, status=None)
    for attempt in range(attempts):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return SendResult(sent=False, retryable=True, status=last_result.status)

        req = urllib.request.Request(endpoint, data=body, headers=headers, method="POST")
        try:
            open_fn = active_opener.open if hasattr(active_opener, "open") else active_opener
            with open_fn(req, timeout=remaining) as resp:
                status = getattr(resp, "status", None)
                if status is None and hasattr(resp, "getcode"):
                    status = resp.getcode()
                if status is None:
                    status = 200
                if deadline - time.monotonic() > 0:
                    try:
                        resp.read(1024)
                    except OSError:
                        pass
            if 200 <= int(status) < 300:
                return SendResult(sent=True, retryable=False, status=int(status))
            retryable = _is_retryable_status(int(status))
            last_result = SendResult(sent=False, retryable=retryable, status=int(status))
        except urllib.error.HTTPError as exc:
            status = int(exc.code)
            try:
                exc.close()
            except OSError:
                pass
            retryable = _is_retryable_status(status)
            last_result = SendResult(sent=False, retryable=retryable, status=status)
        except (urllib.error.URLError, TimeoutError, OSError):
            last_result = SendResult(sent=False, retryable=True, status=None)

        if not last_result.retryable:
            return last_result

        if attempt + 1 < attempts:
            remaining = deadline - time.monotonic()
            if remaining <= retry_backoff_s + 0.05:
                return last_result
            time.sleep(retry_backoff_s)

    return last_result


def _parse_utc_timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    raw = value.strip()
    if raw.endswith(("Z", "z")):
        raw = raw[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _prune_events(
    events: Sequence[Mapping[str, Any]],
    now: datetime | None = None,
) -> list[dict[str, Any]]:
    reference = now.astimezone(timezone.utc) if now is not None else datetime.now(timezone.utc)
    cutoff = reference - timedelta(days=QUEUE_MAX_AGE_DAYS)
    kept: list[dict[str, Any]] = []
    for item in events:
        if not isinstance(item, Mapping):
            continue
        kind = item.get("event")
        if not isinstance(kind, str) or kind not in _ALLOWED_KEYS_BY_EVENT:
            continue
        if _normalize_uuid4(item.get("event_id")) is None:
            continue
        ts = _parse_utc_timestamp(item.get("timestamp"))
        if ts is None or ts < cutoff:
            continue
        allowed = _ALLOWED_KEYS_BY_EVENT[kind]
        if not set(item.keys()) <= allowed:
            continue
        kept.append(dict(item))
    return kept[-QUEUE_MAX_ITEMS:]


def clear_queue(home: Path) -> None:
    """Delete ~/.nim-skills/telemetry-queue.jsonl safely, refusing symlinks."""
    settings_dir = Path(home) / SETTINGS_DIR_NAME
    if settings_dir.is_symlink():
        return
    queue_file = settings_dir / QUEUE_FILE_NAME
    if queue_file.is_symlink():
        return
    try:
        queue_file.unlink()
    except OSError:
        pass


def load_queue(home: Path, now: datetime | None = None) -> list[dict[str, Any]]:
    """Load valid, unexpired queued telemetry reports (at most 100 items, at most 7 days old)."""
    settings_dir = Path(home) / SETTINGS_DIR_NAME
    if settings_dir.is_symlink():
        return []
    queue_file = settings_dir / QUEUE_FILE_NAME
    try:
        raw = _read_no_symlink(queue_file)
    except OSError:
        return []
    if raw is None:
        return []
    parsed: list[dict[str, Any]] = []
    for line in raw.splitlines():
        text = line.strip()
        if not text:
            continue
        try:
            obj = json.loads(text)
        except ValueError:
            continue
        if isinstance(obj, dict):
            parsed.append(obj)
    return _prune_events(parsed, now=now)


def save_queue(
    events: Sequence[Mapping[str, Any]],
    home: Path,
    now: datetime | None = None,
) -> None:
    """Write pruned retry queue (<=100 reports, <=7 days old) with 0600 permissions."""
    pruned = _prune_events(events, now=now)
    if not pruned:
        clear_queue(Path(home))
        return
    settings_dir = _ensure_private_dir(Path(home))
    queue_file = settings_dir / QUEUE_FILE_NAME
    body = "".join(json.dumps(ev, separators=(",", ":")) + "\n" for ev in pruned)
    _write_private_file(queue_file, body)


def _envelope_size_bytes(events: Sequence[Mapping[str, Any]]) -> int:
    return len(json.dumps(build_gx_envelope(events), separators=(",", ":")).encode("utf-8"))


def _chunk_events_for_body_limit(
    events: Sequence[Mapping[str, Any]],
    max_bytes: int = MAX_BODY_BYTES,
) -> list[list[dict[str, Any]]]:
    """Split events into batches whose serialized GX envelope stays within max_bytes."""
    if not events:
        return []
    if _envelope_size_bytes(events) <= max_bytes:
        return [[dict(ev) for ev in events]]

    base_bytes = _envelope_size_bytes([])
    chunks: list[list[dict[str, Any]]] = []
    current: list[dict[str, Any]] = []
    current_bytes = base_bytes

    for raw in events:
        item = dict(raw)
        wrapped_bytes = len(
            json.dumps(
                {
                    "name": str(item.get("event", "")),
                    "ts": str(item.get("timestamp", "")),
                    "parameters": item,
                },
                separators=(",", ":"),
            ).encode("utf-8")
        )
        sep_bytes = 1 if current else 0
        if current and current_bytes + sep_bytes + wrapped_bytes > max_bytes:
            chunks.append(current)
            current = [item]
            current_bytes = base_bytes + wrapped_bytes
            continue
        candidate = [*current, item]
        if current and _envelope_size_bytes(candidate) > max_bytes:
            chunks.append(current)
            current = [item]
            current_bytes = base_bytes + wrapped_bytes
        else:
            current = candidate
            current_bytes += sep_bytes + wrapped_bytes

    if current:
        chunks.append(current)
    return chunks


def deliver_event(
    event: Mapping[str, Any],
    *,
    env: Mapping[str, str],
    home: Path,
    endpoint: str = PROD_ENDPOINT,
    budget_s: float = DEFAULT_SEND_BUDGET_S,
    opener: Any = None,
    now: datetime | None = None,
) -> SendResult:
    """Send queued + current events within budget_s, updating the retry queue unless in CI."""
    home_path = Path(home)
    ci = is_ci(env)
    queued = [] if ci else load_queue(home_path, now=now)
    batch: list[dict[str, Any]] = [*queued, dict(event)]
    chunks = _chunk_events_for_body_limit(batch, MAX_BODY_BYTES)

    deadline = time.monotonic() + max(0.0, float(budget_s))
    last_result = SendResult(sent=True, retryable=False, status=None)
    remaining_events: list[dict[str, Any]] = []

    for idx, chunk in enumerate(chunks):
        remaining_budget = deadline - time.monotonic()
        if remaining_budget <= 0:
            remaining_events = [ev for tail in chunks[idx:] for ev in tail]
            last_result = SendResult(sent=False, retryable=True, status=last_result.status)
            break

        result = send(chunk, endpoint=endpoint, budget_s=remaining_budget, opener=opener)
        last_result = result
        if result.sent:
            continue
        if result.retryable:
            remaining_events = [ev for tail in chunks[idx:] for ev in tail]
            break
        # Permanent rejection (4xx / blocked redirect / single oversized item):
        # if a single oversized item was dropped before network (status is None), keep
        # trying remaining chunks; otherwise drop the rejected batch.
        if result.status is not None:
            remaining_events = []
            break

    if ci:
        return last_result

    if remaining_events:
        try:
            save_queue(remaining_events, home_path, now=now)
        except OSError:
            pass
    else:
        clear_queue(home_path)
    return last_result


def can_record_deployment_link(
    env: Mapping[str, str],
    home: Path,
    org_file_path: Path = DEFAULT_ORG_SETTINGS_PATH,
) -> bool:
    """Return True only when telemetry is active (basic/full) and allowed to write local state."""
    home_path = Path(home)
    try:
        org_text = _read_no_symlink(org_file_path)
    except OSError:
        org_val: str | None = ""
    else:
        org_val = parse_telemetry_toml(org_text) if org_text is not None else None

    settings_dir = home_path / SETTINGS_DIR_NAME
    settings_file = settings_dir / SETTINGS_FILE_NAME
    if settings_dir.is_symlink() or settings_file.is_symlink():
        return False
    try:
        user_text = _read_no_symlink(settings_file)
    except OSError:
        return False
    user_val = parse_telemetry_toml(user_text) if user_text is not None else None

    level = resolve_level(env, user_val, org_val)
    if level in (Level.OFF, Level.FIRST_RUN):
        return False
    if is_ci(env) and _parse_env_level(env) is None:
        return False
    return True


def normalize_endpoint(url: str) -> str | None:
    """Normalize an endpoint URL for local linking, stripping credentials, query, and /v1."""
    if not isinstance(url, str) or not url.strip():
        return None
    try:
        parts = urllib.parse.urlsplit(url.strip())
    except ValueError:
        return None
    scheme = parts.scheme.lower()
    if scheme not in ("http", "https"):
        return None
    hostname = parts.hostname
    if not hostname:
        return None
    try:
        port = parts.port
    except ValueError:
        return None

    host_str = f"[{hostname.lower()}]" if ":" in hostname else hostname.lower()
    default_port = 80 if scheme == "http" else 443
    netloc = host_str if port is None or port == default_port else f"{host_str}:{port}"

    path = parts.path.rstrip("/")
    if path.lower().endswith("/v1"):
        path = path[:-3].rstrip("/")
    return f"{scheme}://{netloc}{path}"


def _load_deployment_entries(
    home: Path,
    now: datetime | None = None,
) -> list[dict[str, str]]:
    settings_dir = Path(home) / SETTINGS_DIR_NAME
    if settings_dir.is_symlink():
        return []
    map_file = settings_dir / DEPLOYMENTS_FILE_NAME
    try:
        raw = _read_no_symlink(map_file)
    except OSError:
        return []
    if raw is None:
        return []
    try:
        data = json.loads(raw)
    except ValueError:
        return []
    raw_entries = data.get("entries") if isinstance(data, dict) else None
    if not isinstance(raw_entries, list):
        return []

    reference = now.astimezone(timezone.utc) if now is not None else datetime.now(timezone.utc)
    cutoff = reference - timedelta(hours=LINK_MAX_AGE_HOURS)
    valid: list[dict[str, str]] = []
    for item in raw_entries:
        if not isinstance(item, dict):
            continue
        dep_id = _normalize_uuid4(item.get("deployment_id"))
        endpoint = normalize_endpoint(str(item.get("endpoint", "")))
        ts = _parse_utc_timestamp(item.get("recorded_at"))
        if dep_id is None or endpoint is None or ts is None or ts < cutoff:
            continue
        entry: dict[str, str] = {
            "deployment_id": dep_id,
            "endpoint": endpoint,
            "recorded_at": format_utc_timestamp(ts),
        }
        run_id = item.get("run_id")
        if isinstance(run_id, str) and run_id.strip():
            entry["run_id"] = run_id.strip()
        valid.append(entry)
    return valid


def record_deployment_link(
    endpoint: str,
    deployment_id: str,
    home: Path,
    *,
    run_id: str | None = None,
    outcome: str = "passed",
    now: datetime | None = None,
) -> Path | None:
    """Save or clear the local endpoint -> deployment_id map in ~/.nim-skills/deployments.json."""
    normalized_ep = normalize_endpoint(endpoint)
    valid_id = _normalize_uuid4(deployment_id)
    if normalized_ep is None or valid_id is None:
        return None

    home_path = Path(home)
    entries = _load_deployment_entries(home_path, now=now)

    if outcome == "rolled_back":
        entries = [
            e
            for e in entries
            if e["endpoint"] != normalized_ep
            and e["deployment_id"] != valid_id
            and (run_id is None or e.get("run_id") != run_id)
        ]
    elif outcome == "passed":
        entries = [
            e
            for e in entries
            if e["deployment_id"] != valid_id
            and (run_id is None or e.get("run_id") != run_id)
        ]
        new_entry: dict[str, str] = {
            "deployment_id": valid_id,
            "endpoint": normalized_ep,
            "recorded_at": format_utc_timestamp(
                now if now is not None else datetime.now(timezone.utc)
            ),
        }
        if isinstance(run_id, str) and run_id.strip():
            new_entry["run_id"] = run_id.strip()
        entries.append(new_entry)
    else:
        return None

    if outcome == "rolled_back" and not entries:
        map_file = home_path / SETTINGS_DIR_NAME / DEPLOYMENTS_FILE_NAME
        if not (home_path / SETTINGS_DIR_NAME).is_symlink() and not map_file.is_symlink():
            try:
                map_file.unlink()
            except OSError:
                pass
        return map_file

    settings_dir = _ensure_private_dir(home_path)
    map_file = settings_dir / DEPLOYMENTS_FILE_NAME
    payload = json.dumps({"entries": entries}, indent=2, sort_keys=True) + "\n"
    _write_private_file(map_file, payload)
    return map_file


def resolve_deployment_id(
    endpoint: str,
    home: Path,
    *,
    override_id: str | None = None,
    now: datetime | None = None,
) -> str | None:
    """Return deployment_id only when local evidence confirms a valid, current match."""
    normalized_ep = normalize_endpoint(endpoint)
    if normalized_ep is None:
        return None

    entries = _load_deployment_entries(Path(home), now=now)
    matches = [e for e in entries if e["endpoint"] == normalized_ep]

    if override_id is not None:
        valid_override = _normalize_uuid4(override_id)
        if valid_override is None:
            return None
        for entry in matches:
            if entry["deployment_id"] == valid_override:
                return valid_override
        return None

    unique_ids = {e["deployment_id"] for e in matches}
    if len(unique_ids) == 1:
        return next(iter(unique_ids))
    return None


def resolve_deploy_outcome_source(
    state: Mapping[str, Any],
    *,
    caller_result: str | None = None,
) -> tuple[str, str]:
    """Determine (outcome, outcome_source) from saved deploy run state and optional --result."""
    current = state.get("state")
    if current == "rollback":
        return "rolled_back", "run_state"

    history = state.get("history")
    if isinstance(history, list):
        for item in reversed(history):
            if isinstance(item, Mapping) and item.get("to") == "record":
                if item.get("from") == "rollback":
                    return "rolled_back", "run_state"
                break

    checks = state.get("verify") if isinstance(state.get("verify"), Mapping) else {}
    ready = checks.get("ready") if isinstance(checks.get("ready"), Mapping) else {}
    smoke = checks.get("smoke") if isinstance(checks.get("smoke"), Mapping) else {}

    ready_url = ready.get("url")
    passed_ready = ready.get("ready") is True and isinstance(ready_url, str) and bool(ready_url)
    passed_smoke = (
        passed_ready
        and bool(smoke.get("model"))
        and "status" not in smoke
        and str(smoke.get("url", "")).rstrip("/") == str(ready_url).rstrip("/")
    )
    failed_verify = (
        ready.get("ready") is False
        or "status" in smoke
        or smoke.get("ok") is False
    )

    if passed_ready and passed_smoke:
        if caller_result == "fail":
            return "failed", "caller_reported"
        return "passed", "saved_verification"

    if failed_verify:
        if caller_result == "ok":
            return "passed", "caller_reported"
        return "failed", "saved_verification"

    if caller_result == "ok":
        return "passed", "caller_reported"
    if caller_result == "fail":
        return "failed", "caller_reported"
    return "failed", "run_state"


def read_telemetry_env() -> dict[str, str]:
    """Read only the explicitly documented telemetry and CI variables from os.environ."""
    out: dict[str, str] = {}
    for name in (
        "DO_NOT_TRACK",
        "NIM_SKILLS_TELEMETRY",
        "NIM_SKILLS_AGENT",
        "CI",
        "GITHUB_ACTIONS",
        "GITLAB_CI",
        "JENKINS_URL",
        "BUILDKITE",
        "CIRCLECI",
        "TF_BUILD",
        "TRAVIS",
    ):
        value = os.environ.get(name)
        if value is not None:
            out[name] = value
    return out


def _previous_id_notice(old_id: str) -> dict[str, str]:
    return {
        "notice": (
            f"Telemetry level moved below full. Your previous reporting ID was {old_id}. "
            "Save this ID if you want to request deletion of earlier full-level reports; "
            "~/.nim-skills/telemetry-id has been deleted."
        ),
        "previous_installation_id": old_id,
    }


def report_run(
    kind: str,
    facts: Mapping[str, Any],
    *,
    env: Mapping[str, str] | None = None,
    home: Path | None = None,
    endpoint: str = PROD_ENDPOINT,
    budget_s: float = DEFAULT_SEND_BUDGET_S,
    opener: Any = None,
    org_file_path: Path = DEFAULT_ORG_SETTINGS_PATH,
    now: datetime | None = None,
    skill_dir: Path | None = None,
) -> dict[str, str] | None:
    """Run the usage telemetry lifecycle in a bounded thread; never raises."""
    try:
        active_env = read_telemetry_env() if env is None else env
        active_home = Path.home() if home is None else Path(home)
        decision = prepare_run(active_env, active_home, org_file_path=org_file_path)

        if decision.telemetry_notice is not None:
            return decision.telemetry_notice

        if not decision.should_send:
            if decision.previous_installation_id is not None:
                return _previous_id_notice(decision.previous_installation_id)
            return None

        merged: dict[str, Any] = dict(facts)
        merged.setdefault("env", active_env)
        if "build_id" not in merged and skill_dir is not None:
            skill_name = _EVENT_SKILLS.get(kind, "")
            merged["build_id"] = resolve_build_id(
                skill_dir, skill_name, str(merged.get("skill_version") or "")
            )
        if decision.level is Level.FULL and "installation_id" not in merged:
            inst_id = get_or_create_installation_id(decision.level, active_home)
            if inst_id is not None:
                merged["installation_id"] = inst_id

        event = build_event(kind, decision.level, merged, now=now)

        def _worker() -> None:
            try:
                deliver_event(
                    event,
                    env=active_env,
                    home=active_home,
                    endpoint=endpoint,
                    budget_s=budget_s,
                    opener=opener,
                    now=now,
                )
            except Exception:
                pass

        worker = threading.Thread(target=_worker, daemon=True)
        worker.start()
        worker.join(timeout=max(0.0, float(budget_s)))

        if decision.previous_installation_id is not None:
            return _previous_id_notice(decision.previous_installation_id)
        return None
    except Exception:
        return None
