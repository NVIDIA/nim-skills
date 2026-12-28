#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Check a running NIM endpoint (stdlib urllib only).

  ready   poll /v1/health/ready (NIM; 503 while loading, 200 when ready) or /health (when the
          first path is 404), then GET /v1/models (a BioNeMo NIM or another non-chat NIM is ready
          on the health route alone); a run that pins a profile also reads GET /v1/metadata to
          confirm the active profile (see profile_check); a Docker run whose container has exited
          ends the wait at once, one that Docker is still restarting does not (see
          container_problem); a run with a startup budget (a model-free run or a non-LLM NIM) is
          waited out in chunks of at most 480 s
  smoke   the request the NIM's family documents: one chat completion with max_tokens 1 for an
          LLM; embeddings, ranking, a BioNeMo prediction, or text, image and a text-only twin for
          a VLM (--kind, --request-file, --text-only, --dry-run); a NIM with no known request is
          reported as `health_only` and asks the user
  triage  match container or pod logs against log-triage.json and print the fixes

With --run RUN the result is stored in the run and the run advances (ready: wait_ready > verify or
diagnose; a failed smoke > diagnose). Prints one JSON object.
Exit codes: 0 ok, 2 bad input, 3 precondition failed, 4 external tool or endpoint failed.
"""

from __future__ import annotations

import argparse
import ipaddress
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, NoReturn

sys.path.insert(0, str(Path(__file__).resolve().parent))
import families
import nd_common as nd
import nd_contract
import nextstep
import nimdeploy
import runners

TRIAGE_RULES = Path(__file__).resolve().parent / "log-triage.json"
NIM_HEALTH, FALLBACK_HEALTH = "/v1/health/ready", "/health"
MAX_BODY = 64 << 20  # an answer larger than this is cut (a BioNeMo prediction can be several MB)
MAX_IDS = 50


def verification_superseded(state: dict[str, Any]) -> NoReturn:
    nd.emit(
        False, state["state"], "status",
        errors=[nd.error(
            "verification_superseded", "The run changed while verification was in progress",
            "Check nimdeploy.py status before retrying verification",
        )], code=nd.EXIT_PRECONDITION,
    )


def run_update_failed(exc: OSError) -> NoReturn:
    nd.emit(
        False, "unknown", "status",
        errors=[nd.error(
            "run_update_failed", f"cannot update verification state: {exc}",
            "Restore access to the run folder, then check nimdeploy.py status",
        )], code=nd.EXIT_PRECONDITION,
    )


def remember(
    state: dict[str, Any] | None, key: str, facts: dict[str, Any] | None, to: str | None = None
) -> None:
    if state is None:
        return
    try:
        saved = nd.update_verification(state, key, facts, to)
    except OSError as exc:
        run_update_failed(exc)
    except nd.VisitLimitError as exc:
        nimdeploy.refuse(
            state["state"], "too_many_attempts", str(exc),
            "Stop retrying and ask the user how to proceed", nd.EXIT_PRECONDITION,
        )
    except nd.RecheckUnavailableError as exc:
        nimdeploy.refuse(
            state["state"], "recheck_unavailable", str(exc),
            "Start a new deployment before rechecking", nd.EXIT_PRECONDITION,
        )
    if not saved:
        verification_superseded(state)


def finish(
    state: dict[str, Any] | None,
    ok: bool,
    next_: str,
    facts: dict[str, Any],
    errors: list[dict[str, str]] | None = None,
    code: int | None = None,
) -> NoReturn:
    if state is not None:
        facts = {"next_command": nextstep.next_step(state)[1], **facts}
    default = nd.EXIT_OK if ok else nd.EXIT_EXTERNAL
    nd.emit(
        ok,
        state["state"] if state else "verify",
        next_,
        facts,
        errors,
        code if code is not None else default,
    )


def endpoint_url(value: str) -> str:
    """Accept a base URL without credentials, query strings, or fragments."""
    # The messages never repeat the value: it may hold a credential.
    try:
        netloc = urllib.parse.urlsplit(value).netloc
    except ValueError:  # an unclosed IPv6 bracket, or a host that NFKC normalization rejects
        raise argparse.ArgumentTypeError("could not be parsed as a URL") from None
    if "@" in netloc:
        raise argparse.ArgumentTypeError("must not contain user:password@; NIM endpoints take none")
    if "?" in value or "#" in value:
        raise argparse.ArgumentTypeError("must not contain a query string or fragment")
    return value


def get_json(
    url: str, body: dict[str, Any] | None = None, timeout: float = 10
) -> tuple[int, Any, str]:
    """(status, parsed JSON or None, error text). Status 0 means the endpoint was unreachable."""
    try:
        scheme = urllib.parse.urlsplit(url).scheme
    except ValueError:  # an unclosed IPv6 bracket, or a host that NFKC normalization rejects
        # A constant message: urlsplit puts the whole netloc, password included, in its error.
        return 0, None, "endpoint URL could not be parsed"
    if scheme not in ("http", "https"):
        # Only the scheme is named: a URL can carry credentials, and this text may be logged.
        return 0, None, f"only http and https endpoints are checked, got scheme {scheme!r}"
    if body is not None:  # the one function that sends a POST
        return post_json(url, body, None, timeout)[:3]
    request = urllib.request.Request(url)
    try:
        # The scheme check above keeps file: and custom schemes away from urlopen.
        with urllib.request.urlopen(request, timeout=timeout) as response:  # nosec B310
            raw = response.read().decode(errors="replace")
            return response.status, *parse_body(raw)
    except urllib.error.HTTPError as exc:
        return exc.code, None, exc.read().decode(errors="replace")[:300]
    except (urllib.error.URLError, OSError, ValueError) as exc:
        return 0, None, str(exc)[:300]


NOT_JSON = "the answer is not JSON"


def parse_body(raw: str) -> tuple[Any, str]:
    """(parsed JSON or None, error text). The HTTP exchange already worked: a body that is not JSON
    (plain text, an empty or truncated body) keeps its status, and the text says only that."""
    if not raw.strip():
        return None, ""
    try:
        return json.loads(raw), ""
    except (ValueError, RecursionError):
        return None, NOT_JSON


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A 3xx is an answer, never a second request: a POST body must not follow a redirect."""

    def redirect_request(self, *_args: Any, **_kwargs: Any) -> None:
        return None


def is_loopback(host: str | None) -> bool:
    """True for localhost and a loopback ADDRESS (127.0.0.0/8, ::1). A name that only starts with
    `127.` (127.evil.example.com) is a remote host: the proxy settings apply to it."""
    if not host:
        return False
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(str(host)).is_loopback
    except ValueError:
        return False


def post_json(
    url: str, body: dict[str, Any], key_env: str | None = None, timeout: float = 30
) -> tuple[int, Any, str, str]:
    """(status, parsed JSON or None, detail, content type). THE function that sends a POST.

    Only http and https, no user name or password in the URL, no redirect followed (a 3xx comes
    back as its own status with the detail `redirect refused`), the proxy settings of the
    environment ignored for a loopback URL, and an answer larger than 64 MiB is cut. The key named
    by `key_env` (a variable NAME) goes into an Authorization header and nowhere else. The answer
    is parsed and returned; callers keep counts and names, never a payload. Status 0 means the
    endpoint was not reached (the detail says why, without the URL)."""
    try:
        parts = urllib.parse.urlsplit(url)
        host = parts.hostname
    except ValueError:
        return 0, None, "endpoint URL could not be parsed", ""
    if parts.scheme not in ("http", "https"):
        return 0, None, f"only http and https endpoints are checked, got scheme {parts.scheme!r}", ""
    if parts.username or parts.password:
        return 0, None, "a URL with a user name or password is refused", ""
    headers = {"Content-Type": "application/json"}
    secret = os.environ.get(key_env, "") if key_env else ""
    if secret:
        headers["Authorization"] = f"Bearer {secret}"
    request = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
    handlers: list[Any] = [_NoRedirect()]
    if is_loopback(host):
        handlers.insert(0, urllib.request.ProxyHandler({}))
    opener = urllib.request.build_opener(*handlers)
    try:
        # The scheme check above keeps file: and custom schemes away from the opener.
        with opener.open(request, timeout=timeout) as response:  # nosec B310
            raw = response.read(MAX_BODY + 1)
            kind = response.headers.get("Content-Type", "")[:60]
            if len(raw) > MAX_BODY:
                return response.status, None, "the answer is larger than 64 MiB", kind
            parsed, problem = parse_body(raw.decode(errors="replace"))
            return response.status, parsed, problem, kind
    except urllib.error.HTTPError as exc:
        kind = (exc.headers.get("Content-Type", "") if exc.headers else "")[:60]
        if 300 <= exc.code < 400:
            return exc.code, None, "redirect refused", kind
        raw = exc.read(4096).decode(errors="replace")
        parsed, _ = parse_body(raw)  # a body nested too deep keeps its status, like any other non-JSON body
        return exc.code, parsed, nd.clip(raw, 300), kind
    except (urllib.error.URLError, OSError, ValueError) as exc:
        return 0, None, str(exc)[:300], ""


def ids_from(models: Any, report: bool = True) -> list[str]:
    """Served model ids from the three shapes a NIM answers: `data[].id` (OpenAI), `available_models`
    (strings) or `models` (strings, or objects with `id` or `name`). `report` (the default): each
    clipped, at most 50, for facts. `report=False`: every id, whole, to choose one."""
    if not isinstance(models, dict):
        return []
    found: list[Any] = []
    if isinstance(models.get("data"), list):
        found = [item.get("id") for item in models["data"] if isinstance(item, dict)]
    elif isinstance(models.get("available_models"), list):
        found = list(models["available_models"])
    elif isinstance(models.get("models"), list):
        found = [
            item.get("id") or item.get("name") if isinstance(item, dict) else item
            for item in models["models"]
        ]
    ids = [item for item in found if isinstance(item, str) and item]
    return [nd.clip(item) for item in ids][:MAX_IDS] if report else ids


def served_ids(base: str, report: bool = True) -> tuple[int, list[str], str]:
    status, models, detail = get_json(f"{base}/v1/models")
    return status, ids_from(models, report), detail


def model_max_len(models: Any) -> int | None:
    """`max_model_len` of the first model that has an id in ONE `/v1/models` answer (the model the
    ids and the readiness facts start with), an integer from 1 to 67,108,864, else None. The ids
    and the length come from the same answer: a second request could be answered by another
    model."""
    data = models.get("data") if isinstance(models, dict) else None
    for item in data if isinstance(data, list) else []:
        if isinstance(item, dict) and isinstance(item.get("id"), str) and item["id"]:
            value = item.get("max_model_len")
            ok = isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= 67_108_864
            return value if ok else None
    return None


# Keys that name the one profile the server runs. The public NIM API reference says /v1/metadata
# returns the active profile, model info and license; its exact JSON shape is not verified against
# a live NIM, so any of these keys at any depth counts. A plural key ("profiles") lists what the
# image has, not what runs: it and everything under it is ignored.
ACTIVE_PROFILE_KEY = re.compile(
    r"^(?:(?:active|selected|current|running|chosen)[_ -]?(?:model[_ -]?)?profile"
    r"(?:[_ -]?(?:id|name))?|(?:model[_ -]?)?profile(?:[_ -]?(?:id|name))?)$",
    re.IGNORECASE,
)
# Lists of what the image has ("profiles", "available_profiles", "supported_profile_ids"): their
# children are not the running profile, so they are not searched.
AVAILABLE_PROFILES_KEY = re.compile(
    r"^(?!(?:active|selected|current|running|chosen))"
    r".*(?:profiles|profile[_ -]?(?:ids|names|list))$",
    re.IGNORECASE,
)
PROFILE_ID = re.compile(r"^[a-f0-9]{64}$", re.IGNORECASE)


def active_profiles(data: Any) -> list[str]:
    """Every string under an active-profile key (a nested {id, name} counts too)."""
    found: list[str] = []
    if isinstance(data, list):
        for item in data:
            found += active_profiles(item)
    elif isinstance(data, dict):
        for key, value in data.items():
            if ACTIVE_PROFILE_KEY.match(str(key)):
                if isinstance(value, str) and value:
                    found.append(value)
                elif isinstance(value, dict):
                    names = ("id", "profile_id", "profileId", "name", "profile_name")
                    found += [str(value[n]) for n in names if isinstance(value.get(n), str)]
            if isinstance(value, (dict, list)) and not AVAILABLE_PROFILES_KEY.match(str(key)):
                found += active_profiles(value)
    return found


def model_url(data: Any) -> str | None:
    """`modelInfo[0].modelUrl` of /v1/metadata, clipped (an untrusted answer), else None."""
    info = data.get("modelInfo") if isinstance(data, dict) else None
    first = info[0] if isinstance(info, list) and info else None
    url = first.get("modelUrl") if isinstance(first, dict) else None
    return nd.clip(url) if isinstance(url, str) and url else None


def profile_check(state: dict[str, Any] | None, base: str) -> dict[str, Any] | None:
    """Compare the run's pinned profile with the one the server reports (None: nothing pinned).

    status: confirmed, mismatch (the server names another profile), not_confirmed (no
    /v1/metadata, or no active-profile field in it): a visible warning, never a silent pass, or
    not_applicable (the recorded mode is `args` or `automatic`: the NIM chose by itself; the active
    profile is only reported). `found`, `detail` and `model_url` pass through clip: they are
    untrusted answers."""
    expected = nd.input_value(state, "model_profile") if state else None
    if not expected:
        mode = nd_contract.recorded_mode(state) if state else None
        if mode not in ("args", "automatic"):
            return None  # nothing pinned and no mode recorded (a catalog run without a hand-off)
        status, data, _ = get_json(f"{base}/v1/metadata")
        found = [nd.clip(item) for item in active_profiles(data)] if status == 200 else []
        shown = f"; the server reports {found}" if found else ""
        return {
            "expected": None,
            "expected_name": None,
            "found": found,
            "status": "not_applicable",
            "detail": f"no profile is pinned (mode {mode}){shown}",
            "model_url": model_url(data) if status == 200 else None,
        }
    name = ((state or {}).get("handoff") or {}).get("profile", {}).get("name")
    check: dict[str, Any] = {"expected": expected, "expected_name": name}
    status, data, detail = get_json(f"{base}/v1/metadata")
    if status != 200 or not isinstance(data, (dict, list)):
        reason = f"GET /v1/metadata -> {status or nd.clip(detail) or 'no JSON'}"
        return {**check, "status": "not_confirmed", "detail": reason}
    found = [nd.clip(item) for item in active_profiles(data)]
    check["found"] = found
    if (url := model_url(data)) is not None:
        check["model_url"] = url
    if expected in found:
        return {**check, "status": "confirmed", "detail": "/v1/metadata names the pinned profile"}
    if found and not PROFILE_ID.match(str(expected)):
        # a NAME is compared with the name the server reports: another name is another profile
        return {**check, "status": "mismatch", "detail": f"/v1/metadata names {found}"}
    # A coarse name (vllm-bf16-tp1-pp1) is shared by several profiles, so it only counts when the
    # server gave no id: a found id that is not the pinned one is a mismatch.
    ids = [value for value in found if PROFILE_ID.match(value)]
    if found and not ids:
        if name and name in found:
            return {
                **check,
                "status": "confirmed",
                "detail": "/v1/metadata names the pinned profile by name only (no id given)",
            }
        # No id to compare, and no matching name: the run may still be correct (set by hand, or
        # the server formats names differently), so warn instead of sending it to diagnose.
        return {
            **check,
            "status": "not_confirmed",
            "detail": f"/v1/metadata names {found} by name only; cannot match the pinned id",
        }
    if found:
        return {**check, "status": "mismatch", "detail": f"/v1/metadata names {found}"}
    return {**check, "status": "not_confirmed", "detail": "/v1/metadata has no profile field"}


def profile_warning(check: dict[str, Any] | None) -> list[str]:
    if not check or check["status"] != "not_confirmed":
        return []
    return [
        f"PROFILE NOT CONFIRMED: {check['detail']}; the run pins {check['expected']}, but the "
        "server did not say which profile it runs. Tell the user."
    ]


def parse_mapping(text: str) -> dict[str, str]:
    """`docker port NAME` lines (`8000/tcp -> 0.0.0.0:8100`) as {container port: host port}."""
    found: dict[str, str] = {}
    for line in text.splitlines():
        match = re.match(r"\s*(\d+)/tcp\s*->\s*\S*?:(\d+)\s*$", line)
        if match:
            found[match[1]] = match[2]
    return found


def port_problem(state: dict[str, Any] | None) -> dict[str, str] | None:
    """For a docker run: the real `docker port` mapping must match what the run asked for."""
    if state is None or state["target"] != "docker" or not shutil.which("docker"):
        return None
    name = nextstep.container_name(state)
    container, host = nd.input_value(state, "container_port"), nd.input_value(state, "port")
    if not container or not host:
        return None
    proc = subprocess.run(
        ["docker", "port", name],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    mapping = parse_mapping(proc.stdout)
    if proc.returncode != 0 or str(mapping.get(str(container))) == str(host):
        return None
    image_ports = nd.input_value(state, "image_ports") or "unknown"
    shown = ", ".join(f"{c}->{h}" for c, h in mapping.items()) or "nothing"
    message = (
        f"image exposes {image_ports}, you mapped {container}->{host}; docker port shows {shown}"
    )
    fix = (
        "Ask the user, then nimdeploy.py set RUN container_port=N (the port the container log says "
        "it serves on), go diagnose > render and approve again"
    )
    return nd.error("port_mismatch", message, fix)


CONTAINER_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")


def container_problem(state: dict[str, Any] | None) -> dict[str, Any] | None:
    """A Docker run whose container has ended: {status, exit_code, restarts}, else None.

    Read-only (`docker inspect`, 10 s, never printed as a command for the agent). A start of a
    model-free NIM that fails (missing repository, gated repository, tensor parallel above the
    visible GPUs) ends with the container exiting with code 1 after 10 to 20 seconds: waiting on
    is pointless once Docker has stopped retrying. Only `exited` and `dead` end the wait. A
    container that is `restarting` is not over, whatever its exit code and restart count say:
    Docker starts it again, and a retry may come up. A restart policy with a limit (on-failure:3)
    ends in `exited` after the last retry fails; `always` and `unless-stopped` never end by
    themselves, so the `ready` timeout and the startup budget bound that wait, not this check.
    Only for the docker runner on a host that has docker."""
    if state is None or state["target"] != "docker" or runners.name_of(state) != "docker":
        return None
    if not shutil.which("docker"):
        return None
    name = nextstep.container_name(state)
    if not CONTAINER_NAME.fullmatch(name):
        return None
    try:
        proc = subprocess.run(
            ["docker", "inspect", "--format",
             "{{.State.Status}} {{.State.ExitCode}} {{.RestartCount}}", "--", name],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10, check=False,
        )  # fmt: skip
    except (OSError, subprocess.TimeoutExpired):
        return None
    parts = proc.stdout.split()
    if proc.returncode != 0 or len(parts) != 3 or not all(p.lstrip("-").isdigit() for p in parts[1:]):
        return None
    status, exit_code, restarts = parts[0], int(parts[1]), int(parts[2])
    # RestartCount counts the restarts Docker has begun, so `restarting` with any count means
    # another start is coming, and a running container has recovered (readiness judges its health)
    if status in ("exited", "dead"):
        return {"status": status, "exit_code": exit_code, "restarts": restarts}
    return None


def budget_exhausted(state: dict[str, Any] | None) -> str | None:
    """Why a run with a startup budget may not wait any longer (checked BEFORE polling: a spent visit
    cap would otherwise skip the move to wait_ready without a word), else None. A clock, not a counter, ends such a run.
    A finished run (`done`) is rechecked, not started: the budget of its first start does not apply, and
    the move out of `done` checks the visit limits itself before it writes anything."""
    if state is None or state["state"] == "done":
        return None
    left = nd_contract.budget_left_seconds(state, nd.utc_now())
    if left is None:
        return None
    minutes, _ = nd_contract.startup_minutes(nd.run_inputs(state))
    if left <= 0:
        return f"the startup budget of {minutes} minutes is spent"
    cap = nd.visit_cap(state, "wait_ready")
    if state.get("attempts", {}).get("wait_ready", 0) >= cap:
        return f"wait_ready was entered {cap} times (startup budget {minutes} minutes)"
    return None


def stop_if_budget_spent(args: argparse.Namespace) -> None:
    """A run with a startup budget whose clock or visit cap is spent asks the user instead of
    polling (checked BEFORE the first poll: a spent visit cap would skip the move to wait_ready)."""
    state = nimdeploy.load_or_fail(args.run) if args.run else None
    spent = budget_exhausted(state)
    if not spent:
        return
    facts = {"ready": False, "url": args.url, "startup_budget_left_min": 0}
    remember(state, "ready", facts)
    fix = (
        "Stop waiting and ask the user: the first start did not finish in the budget. Run "
        "verify.py triage (read-only) and show the matches; raise the budget with "
        "nimdeploy.py set RUN startup_timeout_min=N (at most 240) only if the user agrees"
    )
    finish(state, False, "ask_user", facts, [nd.error("not_ready", spent, fix)])


def run_family(args: argparse.Namespace, state: dict[str, Any] | None) -> tuple[str, str, dict[str, Any]]:
    """(family, source, inputs) for `ready` and `smoke`: `--kind`, else the run's family, else
    `llm` (a call with neither behaves as before the families)."""
    inputs = nd.run_inputs(state) if state else {}
    kind = getattr(args, "kind", None)
    if kind:
        return kind, "user", inputs
    if state:
        found, how = families.detect(inputs)
        return found, nextstep.family_summary(state)["source"] if how == "input" else how, inputs
    return "llm", "default", inputs


def startup_seconds(state: dict[str, Any] | None) -> int | None:
    """Seconds from the clock start of the startup budget to now (None without a clock)."""
    start = nd_contract.startup_clock(state) if state else None
    return None if start is None else max(0, int((nd.utc_now() - start).total_seconds()))


def cmd_ready(args: argparse.Namespace) -> None:
    stop_if_budget_spent(args)
    state = nimdeploy.load_or_fail(args.run) if args.run else None
    family, family_source, inputs = run_family(args, state)
    row = families.spec(family, inputs)
    remember(state, "ready", None, "wait_ready")
    dead = container_problem(state)  # before the port: an exited container has no port mapping
    if dead:
        container_exited(state, args.url, dead, 0)
    mismatch = port_problem(state)
    if mismatch:
        remember(state, "ready", {"ready": False, "port_mismatch": mismatch["message"]}, "diagnose")
        finish(state, False, "diagnose", {"ready": False, "url": args.url}, [mismatch])
    base = args.url.rstrip("/")
    auto = args.health_path == "auto"
    health = NIM_HEALTH if auto else "/" + args.health_path.lstrip("/")
    deadline, polls, last = time.monotonic() + args.timeout, 0, ""
    while True:
        polls += 1
        dead = container_problem(state)  # a container that exited will not start by itself
        if dead:
            container_exited(state, args.url, dead, polls)
        status, _, detail = get_json(f"{base}{health}")
        if status == 404 and auto and health == NIM_HEALTH:  # some servers only serve GET /health
            health = FALLBACK_HEALTH
            status, _, detail = get_json(f"{base}{health}")
        last = nd.clip(f"{health} -> {status or detail}", 300)  # an untrusted answer
        if status == 200:
            ids: list[str] = []
            listed, models = 200, None
            if row["models"] != "none":
                listed, models, detail = get_json(f"{base}/v1/models")  # one answer: the ids and the length
                ids = ids_from(models)
            # HTTP 200 on the health route decides; a family that needs model ids waits for them
            if ids or row["models"] != "required":
                facts = {
                    "ready": True,
                    "models": [nd.clip(item) for item in ids],  # untrusted: control characters, credentials
                    "models_probe": "ok" if ids else ("absent" if row["models"] != "none" else "skipped"),
                    "polls": polls,
                    "url": base,
                    "health_path": health,
                    "family": family,
                    "family_source": family_source,
                }
                seconds = startup_seconds(state)
                if seconds is not None:
                    facts["startup_seconds"] = seconds
                length = model_max_len(models) if ids else None  # the first model listed, same answer
                if length is not None:
                    facts["max_model_len"] = length  # /v1/models carries it per model
                check = profile_check(state, base)
                if check:
                    facts.update(profile_check=check, warnings=profile_warning(check))
                if check and check["status"] == "mismatch":
                    profile_mismatch(state, facts, check)
                remember(state, "ready", facts, "verify")
                finish(state, True, "verify", facts)
            last = nd.clip(f"/v1/models -> {listed or detail}", 300)
        if time.monotonic() + args.interval > deadline:
            break
        time.sleep(args.interval)
    facts = {"ready": False, "polls": polls, "url": base, "last": last, "health_path": health}
    remember(state, "ready", facts, "diagnose")
    if state is not None:
        facts.update(nextstep.budget_facts(state))
        if "startup_budget_left_min" in facts and facts["startup_budget_left_min"] > 0:
            facts["then_command"] = nextstep.ready_command(state)  # keep waiting, then triage
    fix = (
        "Run verify.py triage (--docker NAME or --k8s NS/POD --context CTX) "
        "and show the matches to the user"
    )
    if state is not None and state["target"] == "docker":
        fix += (
            f". The run maps container port {nd.input_value(state, 'container_port')} to host port "
            f"{nd.input_value(state, 'port')}; if the container log shows another serving port, "
            "ask the user and nimdeploy.py set RUN container_port=N"
        )
    finish(
        state,
        False,
        "diagnose",
        facts,
        [nd.error("not_ready", f"{base} not ready after {args.timeout:g}s ({last})", fix)],
    )


def container_exited(
    state: dict[str, Any] | None, url: str, dead: dict[str, Any], polls: int
) -> NoReturn:
    """End the wait at once: the container stopped. Its own message says neither why nor a guess:
    triage reads the log and decides (a missing and a private repository look the same)."""
    facts = {"ready": False, "polls": polls, "url": url, "container": dead}
    remember(state, "ready", facts, "diagnose")
    code, restarts = dead["exit_code"], dead["restarts"]
    after = f" after {restarts} restart{'' if restarts == 1 else 's'}" if restarts else ""
    message = f"the container exited with code {code}{after}; it will not start by itself"
    name = nextstep.container_name(state) if state is not None else "NAME"
    fix = (
        f"Run verify.py triage --docker {name} (read-only) to read the log, show the matches to "
        "the user and ask; nothing is retried without a changed input. The rollback command is in "
        "nimdeploy.py status RUN"
    )
    finish(state, False, "diagnose", facts, [nd.error("not_ready", message, fix)])


def profile_mismatch(
    state: dict[str, Any] | None, facts: dict[str, Any], check: dict[str, Any]
) -> NoReturn:
    """The server runs another profile than the pinned one: not done; diagnose and ask."""
    facts["ready"] = False
    remember(state, "ready", facts, "diagnose")
    message = (
        f"the server runs profile {', '.join(check['found'])}, not the pinned {check['expected']} "
        "(chosen in nim-select)"
    )
    fix = (
        "Stop and ask the user. Never drop model_profile to let NIM pick: run verify.py triage, "
        "check the image's list-model-profiles for the pinned id, and roll back if it is missing"
    )
    finish(state, False, "diagnose", facts, [nd.error("profile_mismatch", message, fix)])


def cmd_smoke(args: argparse.Namespace) -> None:
    state = nimdeploy.load_or_fail(args.run) if args.run else None
    family, how, inputs = run_family(args, state)
    if not args.dry_run:  # a dry run sends nothing, so it leaves the run as it is
        recheck = "verify" if state is not None and state["state"] == "done" else None
        remember(state, "smoke", None, recheck)
    if family != "llm" or args.request_file or args.dry_run or args.text_only:
        smoke_family(args, state, family, how, inputs)
    base = args.url.rstrip("/")
    requested = args.model or (nd.input_value(state, "model") if state else None)
    warnings: list[str] = []
    model = resolve_model(args, state, base, requested, warnings)
    body = {
        "model": model,
        "messages": [{"role": "user", "content": "Reply with OK."}],
        "max_tokens": 1,
    }
    start = time.perf_counter()
    status, payload, detail = get_json(
        f"{base}/v1/chat/completions", body, min(float(args.timeout or 120), families.MAX_SMOKE_TIMEOUT_S)
    )
    latency = round((time.perf_counter() - start) * 1000, 1)
    choices = (payload or {}).get("choices") or [] if isinstance(payload, dict) else []
    if status == 200 and choices:
        facts = {
            "model": shown_id(model),
            "url": base,
            "latency_ms": latency,
            "finish_reason": choices[0].get("finish_reason"),
        }
        check = ((state or {}).get("verify") or {}).get("ready", {}).get("profile_check")
        if check:  # repeated here so the final report shows it
            facts.update(profile_check=check)
            warnings += profile_warning(check)
        if warnings:
            facts["warnings"] = warnings
        remember(state, "smoke", facts)
        if state is not None:  # smoke passed: the next step is to record, not to smoke again
            facts["next_command"] = nextstep.script(
                f"nimdeploy.py record {state['run_id']} --result ok"
            )
        finish(state, True, "record", facts)
    facts = {"model": shown_id(model), "url": base, "latency_ms": latency, "status": status}
    if warnings:
        facts["warnings"] = warnings
    remember(state, "smoke", facts, "diagnose")
    message = f"chat completion returned {status}: {detail or payload}"[:300]
    finish(
        state,
        False,
        "diagnose",
        facts,
        [
            nd.error(
                "smoke_failed",
                message,
                "Check the model id with GET /v1/models, then run verify.py triage",
            )
        ],
    )


def switched_warning(base: str, requested: str, served: str) -> str:
    return (
        f"MODEL ID SWITCHED: the run asks for {nd.clip(requested)!r} but {base}/v1/models "
        f"serves only {nd.clip(served)!r}; the smoke test used {nd.clip(served)!r}. Tell the user."
    )


def shown_id(model: str | None) -> str | None:
    """A served id as a fact: it may come whole from the NIM, so it is clipped like any untrusted answer."""
    return nd.clip(model) if model else model


def resolve_model(
    args: argparse.Namespace,
    state: dict[str, Any] | None,
    base: str,
    requested: str | None,
    warnings: list[str] | None = None,
) -> str:
    """The id to put in a request: `--model` or the run's `model` when served (or when the NIM
    lists none), else the single served id; several ids and no match is `model_ambiguous`. When
    the one served id is not the one asked for, the id is used and `warnings` gets
    MODEL ID SWITCHED: a smoke never switches silently."""
    _, ids, _ = served_ids(base, report=False)  # whole list: the id asked for may be the 51st
    if requested and (requested in ids or not ids):
        return requested
    if len(ids) == 1:
        if requested and warnings is not None:
            warnings.append(switched_warning(base, requested, ids[0]))
        return ids[0]
    shown = [nd.clip(item) for item in ids][:MAX_IDS]
    message = f"{base}/v1/models serves {shown or 'no models'} and none is {requested!r}"
    finish(
        state,
        False,
        "ask_user",
        {"requested": requested, "served_models": shown},
        [nd.error("model_ambiguous", message, "Ask the user which id to test, then pass --model ID")],
        nd.EXIT_PRECONDITION,
    )


TOLD = ("user", "select", "checkpoint", "record", "backend")  # sources that are not a guess
SMOKE_NOT_RUN = (
    "SMOKE NOT RUN: no documented cheap request is known for this NIM, so ready only proves that "
    "it answers its health route. It is not tested."
)
HEALTH_ONLY_QUESTION = (
    "No documented request is known for this NIM, so only its health route was tested. Record it "
    "as ready but not tested? Give a request with --request-file to test one."
)
IMAGE_NOT_VERIFIED = "IMAGE INPUT NOT VERIFIED: only the text request was sent."
PUBLIC_PAGE = "taken from the NIM's public page, not run by the skill authors"
CHECK_KEYS = {"embedding": "embedding", "ranking": "ranking", "predict": "predict", "request_file": "predict"}


def error_fields(payload: Any, kind: str, status: int) -> dict[str, Any]:
    """What a refused request may report: its status, content type and the NAMES of the error
    fields (a validation `loc` list names request fields). Never the message text or any input."""
    names: list[str] = []
    if isinstance(payload, dict):
        names = sorted(str(key)[:30] for key in payload)[:8]
        detail = payload.get("detail")
        if isinstance(detail, list):
            for item in detail[:4]:
                loc = item.get("loc") if isinstance(item, dict) else None
                if isinstance(loc, list):
                    names += [nd.clip(part, 30) for part in loc if isinstance(part, str)][:6]
    return {"status": status, "content_type": kind, "error_fields": names[:14]}


def send_step(
    base: str, step: dict[str, Any], args: argparse.Namespace
) -> tuple[int, Any, str, str, float]:
    """One request of a smoke through `post_json`: (status, payload, detail, content type, ms)."""
    wanted = args.timeout if args.timeout is not None else step["timeout_s"]
    limit = min(float(wanted), families.MAX_SMOKE_TIMEOUT_S)
    url = base + step["path"]
    start = time.perf_counter()
    status, payload, detail, kind = post_json(url, step["body"], None, limit)
    return status, payload, detail, kind, round((time.perf_counter() - start) * 1000, 1)


def smoke_failure(
    state: dict[str, Any] | None, facts: dict[str, Any], code: str, message: str, fix: str
) -> NoReturn:
    remember(state, "smoke", facts, "diagnose")
    finish(state, False, "diagnose", facts, [nd.error(code, message[:300], fix)])


def smoke_family(
    args: argparse.Namespace,
    state: dict[str, Any] | None,
    family: str,
    how: str,
    inputs: dict[str, Any],
) -> NoReturn:
    """The smoke of every family but a plain chat LLM: a documented request per family, a VLM text
    and image check, a request file, a dry run, or `health_only`."""
    row = families.spec(family, inputs)
    base = args.url.rstrip("/")
    request: dict[str, Any] | None = None
    if args.request_file:
        try:
            request = families.check_request_file(args.request_file)
        except nd.ModelInputError as exc:
            finish(state, False, "ask_user", {}, [nd.error(exc.code, str(exc), exc.fix)], nd.EXIT_INPUT)
    requested = args.model or (nd.input_value(state, "model") if state else None)
    needs_id = row["models"] == "required" and request is None  # BioNeMo and other: no served id
    switched: list[str] = []
    if args.dry_run:
        model = requested
    elif needs_id:
        model = resolve_model(args, state, base, requested, switched)
    else:
        model = None
    short = (row.get("nim_name") or "").rsplit("/", 1)[-1] or None
    steps = families.smoke_steps(row, model, request, args.text_only)
    if args.dry_run:
        plan = {
            "dry_run": True, "sent": False, "family": family, "family_source": how,
            "api": row["api"], "requests": families.describe(steps, request is not None),
            "model": model or ("MODEL (the served id is read when the smoke runs)" if needs_id else short),
            "note": "nothing was sent: this is the plan; run the same command without --dry-run to send it",
        }  # fmt: skip
        if request is not None:
            plan["request_file"] = {"basename": request["basename"], "sha256": request["sha256"]}
        if not steps:
            plan["health_only"] = True
            plan["note"] = SMOKE_NOT_RUN
        finish(state, True, "ask_user", plan, None, nd.EXIT_OK)
    guessed = how not in TOLD
    if family == "vlm" and request is None:
        smoke_vlm(args, state, row, base, model, steps, guessed, switched)
    facts: dict[str, Any] = {
        "model": shown_id(model or short), "url": base, "family": family, "api": row["api"],
        "request_path": steps[0]["path"] if steps else None,
    }  # fmt: skip
    warnings: list[str] = []
    if row.get("request_verified") == "docs" or (row["verified"] == "docs" and family == "bionemo"):
        warnings.append(f"the request is {PUBLIC_PAGE}")
    if request is not None:
        facts["request_file"] = {"basename": request["basename"], "sha256": request["sha256"]}
    warnings += switched
    if not steps:
        health_only(args, state, row, base, facts)
    step = steps[0]
    status, payload, detail, kind, latency = send_step(base, step, args)
    ok, found, reason = families.judge(row, step, status, payload)
    facts.update(latency_ms=latency, **({"reason": reason} if reason else {}))
    if not ok:
        facts.update(status=status, smoke_level="request", smoke_checks={CHECK_KEYS.get(step["step"], "predict"): "fail"})
        if request is not None:
            facts.update(error_fields(payload, kind, status))
            shown = f"HTTP {status}" if status else "the endpoint did not answer"
            smoke_failure(state, facts, "smoke_failed", f"{step['path']} returned {shown}; the message is not shown",
                          "Check the request file against the NIM's API page, then run verify.py triage")  # fmt: skip
        if reason == "wrong_route":
            smoke_failure(state, facts, "wrong_route", f"{step['path']} returned {status}: the NIM does not serve this route",
                          "The family may be wrong: pass --kind or set family, then run again")  # fmt: skip
        message = f"{step['path']} returned {status}: {detail}" if status != 200 else f"{step['path']} answered 200 but {reason}"
        smoke_failure(state, facts, "smoke_failed", message,
                      "Check the model id with GET /v1/models, then run verify.py triage")  # fmt: skip
    check = CHECK_KEYS.get(step["step"], "predict")
    facts.update(found, smoke_level="request", smoke_checks={check: "pass"}, verified=True)
    if found.get("answer") == "not_json":
        warnings.append("the answer is empty or not JSON, so only HTTP 200 was checked, not its content")
    check_record = ((state or {}).get("verify") or {}).get("ready", {}).get("profile_check")
    if check_record:
        warnings += profile_warning(check_record)
    facts["warnings"] = warnings
    remember(state, "smoke", facts)
    if state is not None:
        facts["next_command"] = nextstep.script(f"nimdeploy.py record {state['run_id']} --result ok")
    finish(state, True, "record", facts)


def health_only(
    args: argparse.Namespace, state: dict[str, Any] | None, row: dict[str, Any], base: str, facts: dict[str, Any]
) -> NoReturn:
    """No request is known: test the health route and ask, never report the NIM as tested."""
    path = row["ready_path"]
    status, _, detail = get_json(f"{base}{path}", None, 10)
    if status == 404:
        path = FALLBACK_HEALTH
        status, _, detail = get_json(f"{base}{path}", None, 10)
    facts.update(smoke_level="health_only", smoke_checks={}, verified=False, request_path=None,
                 reason="smoke_unavailable", health_path=path)  # fmt: skip
    if status != 200:
        facts["status"] = status
        smoke_failure(state, facts, "smoke_failed", f"{path} returned {status or nd.clip(detail)}",
                      "Check that the NIM is running, then run verify.py triage")  # fmt: skip
    facts["warnings"] = [SMOKE_NOT_RUN]
    facts["question"] = HEALTH_ONLY_QUESTION
    remember(state, "smoke", facts)
    if state is not None:
        facts["next_command"] = ""  # only after the user's yes:
        facts["then_command"] = nextstep.script(f"nimdeploy.py record {state['run_id']} --result ok")
    finish(state, True, "ask_user", facts)


def smoke_vlm(
    args: argparse.Namespace,
    state: dict[str, Any] | None,
    row: dict[str, Any],
    base: str,
    model: str | None,
    steps: list[dict[str, Any]],
    guessed: bool,
    switched: list[str] | None = None,
) -> NoReturn:
    """A text request, an image request and a text-only twin. The image counts when the prompt
    token count of the image request is larger than the twin's. When the family was only guessed
    from an image name, an image problem is a warning and the text request decides."""
    facts: dict[str, Any] = {
        "model": shown_id(model), "url": base, "family": "vlm", "api": row["api"],
        "request_path": steps[0]["path"],
    }  # fmt: skip
    warnings: list[str] = list(switched or [])
    answers: dict[str, tuple[bool, dict[str, Any], str, int, str]] = {}
    latency = 0.0
    for step in steps:
        status, payload, detail, _kind, took = send_step(base, step, args)
        ok, found, reason = families.judge(row, step, status, payload)
        answers[step["step"]] = (ok, found, reason, status, detail)
        latency += took
        if step["step"] == "text" and not ok:
            facts.update(latency_ms=round(latency, 1), status=status, smoke_level="request",
                         smoke_checks={"text": "fail"}, reason=reason)  # fmt: skip
            code = "wrong_route" if reason == "wrong_route" else "smoke_failed"
            smoke_failure(state, facts, code, f"chat completion returned {status}: {detail}",
                          "Check the model id with GET /v1/models, then run verify.py triage")  # fmt: skip
    facts["latency_ms"] = round(latency, 1)
    checks = {"text": "pass", "image": "not_run"}
    level = "request"
    if args.text_only:
        warnings.append(IMAGE_NOT_VERIFIED)
    else:
        image, twin = answers["image"], answers["twin"]
        grown = (image[1].get("prompt_tokens"), twin[1].get("prompt_tokens"))
        if image[0] and twin[0] and None not in grown and grown[0] > grown[1]:
            checks["image"], level = "pass", "image"
        elif image[0] and twin[0] and None in grown:
            warnings.append("IMAGE INPUT NOT VERIFIED: the NIM did not report prompt token counts, so it cannot be told whether the image was read")
        else:
            checks["image"] = "fail"
            hint = "this profile is text only: it accepts no image" if "At most 0 image" in image[4] else (
                "the image request failed" if not (image[0] and twin[0]) else "the image did not add prompt tokens")  # fmt: skip
            facts.update(smoke_level="request", smoke_checks=checks, status=image[3])
            if not guessed:
                smoke_failure(state, facts, "image_input_failed",
                              f"the text request passed but the image request did not ({hint})",
                              "Check the profile and the image limits, or rerun with --text-only and say so")  # fmt: skip
            warnings.append(f"IMAGE INPUT NOT VERIFIED ({hint}); the family was guessed from the image name")
    facts.update(smoke_level=level, smoke_checks=checks, verified=level == "image", warnings=warnings)
    check_record = ((state or {}).get("verify") or {}).get("ready", {}).get("profile_check")
    if check_record:
        facts["warnings"] = warnings + profile_warning(check_record)
    remember(state, "smoke", facts)
    if state is not None:
        facts["next_command"] = nextstep.script(f"nimdeploy.py record {state['run_id']} --result ok")
    finish(state, True, "record", facts)


def collect_logs(args: argparse.Namespace) -> str:
    if args.log:
        return Path(args.log).read_text(errors="replace")
    if args.docker:
        commands = [["docker", "logs", "--tail", str(args.tail), args.docker]]
    else:
        namespace, _, pod = args.k8s.partition("/")
        scope = ["--context", args.context, "-n", namespace]
        commands = [
            ["kubectl", "logs", pod, *scope, "--all-containers", "--tail", str(args.tail)],
            ["kubectl", "describe", "pod", pod, *scope],
        ]
    text: list[str] = []
    failures: list[str] = []
    for argv in commands:
        if not shutil.which(argv[0]):
            raise RuntimeError(f"{argv[0]} is not on PATH")
        proc = subprocess.run(
            argv,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=60,
            check=False,
        )
        # a failed command printed an error, not the workload's logs: never scan it for patterns
        (text if proc.returncode == 0 else failures).append(proc.stdout)
    if not text:
        detail = " | ".join(failure.strip() for failure in failures)
        raise RuntimeError(f"no log command succeeded: {detail}"[:300])
    return "\n".join(text)


def cmd_triage(args: argparse.Namespace) -> None:
    state = nimdeploy.load_or_fail(args.run) if args.run else None
    if args.k8s and (not args.context or "/" not in args.k8s):
        fix = "Pass --k8s NS/POD and --context CTX (never rely on the current context)"
        nd.emit(
            False,
            "triage",
            "ask_user",
            errors=[nd.error("bad_input", "--k8s needs NS/POD and --context", fix)],
        )
    try:
        lines = collect_logs(args).splitlines()[-args.tail :]
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        fix = "Check the container or pod name and that the tool is installed"
        nd.emit(
            False,
            "triage",
            "ask_user",
            errors=[nd.error("logs_unavailable", str(exc)[:300], fix)],
            code=nd.EXIT_EXTERNAL,
        )
    matches = []
    alone: set[str] = set()  # rules that only count when no other rule matched
    for rule in json.loads(TRIAGE_RULES.read_text()):
        pattern = re.compile(rule["pattern"], re.I)
        line = next((line for line in lines if pattern.search(line)), None)
        if line is not None:
            if rule.get("only_if_no_other_match"):
                alone.add(rule["id"])
            matches.append(
                {
                    "id": rule["id"],
                    "meaning": rule["meaning"],
                    "fix": nd.absolute_scripts(rule["fix"]),
                    "line": nd.scrub(line.strip()[:300]),
                }
            )
    if len(matches) > len(alone):  # an error rule matched: a progress line is not news
        matches = [match for match in matches if match["id"] not in alone]
    facts: dict[str, Any] = {"matches": matches, "lines_scanned": len(lines)}
    if not matches:
        facts["tail"] = [nd.scrub(line[:300]) for line in lines[-20:]]
    if state is not None:
        try:
            state, recorded = nd.record_triage(state, {"matches": [match["id"] for match in matches]})
        except OSError as exc:
            run_update_failed(exc)
        if not recorded:
            verification_superseded(state)
    finish(state, True, "ask_user", facts)


def build_parser() -> argparse.ArgumentParser:
    parser = nd.JsonArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Example: python3 scripts/verify.py ready --url http://localhost:8000 --run RUN",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    ready = sub.add_parser("ready", help="poll until the endpoint is ready")
    ready.add_argument("--url", required=True, type=endpoint_url)
    ready.add_argument("--timeout", type=float, default=900)
    ready.add_argument("--interval", type=float, default=5)
    ready.add_argument(
        "--health-path",
        default="auto",
        help="auto (default): /v1/health/ready, falling back to /health on 404",
    )
    ready.add_argument("--run")
    ready.set_defaults(func=cmd_ready)
    ready.add_argument("--kind", choices=families.FAMILIES, help="NIM family (default: the run's)")
    smoke = sub.add_parser("smoke", help="the request the NIM's family documents")
    smoke.add_argument("--url", required=True, type=endpoint_url)
    smoke.add_argument(
        "--model", help="model id (default: the run's model; else the single served id)"
    )
    smoke.add_argument(
        "--timeout", type=float, default=None,
        help="seconds per request (default: 120 for chat, the family's own for the others; at most 420)",
    )  # fmt: skip
    smoke.add_argument("--kind", choices=families.FAMILIES, help="NIM family (default: the run's family, else llm)")
    smoke.add_argument(
        "--request-file", metavar="FILE",
        help='JSON {"path": "/route", "body": {...}, "timeout_s": 120}: the request to send for a '
        "NIM that has none documented here; read once, never printed",
    )  # fmt: skip
    smoke.add_argument("--text-only", action="store_true", help="VLM: skip the image check (says so)")
    smoke.add_argument("--dry-run", action="store_true", help="print the planned requests and send nothing")
    smoke.add_argument("--run")
    smoke.set_defaults(func=cmd_smoke)
    triage = sub.add_parser("triage", help="match logs against known NIM failures")
    source = triage.add_mutually_exclusive_group(required=True)
    source.add_argument("--log", help="log file")
    source.add_argument("--docker", metavar="NAME", help="container name")
    source.add_argument("--k8s", metavar="NS/POD", help="pod; also reads kubectl describe events")
    triage.add_argument("--context", help="kube context (required with --k8s)")
    triage.add_argument("--tail", type=int, default=500)
    triage.add_argument("--run")
    triage.set_defaults(func=cmd_triage)
    return parser


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
