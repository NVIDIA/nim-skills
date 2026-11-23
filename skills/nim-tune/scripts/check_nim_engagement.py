#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""check_nim_engagement: decide whether a NIM candidate's settings reached the live engine.

Read-only. Takes the container (`docker inspect`) or pod (`kubectl get pod -o json`) spec and the
startup log, then checks three things for each expected setting: it was delivered (the variable or
argument is on the container), and the engine launch line (`Launching vLLM: vllm serve ...`) shows
it. Variables with a known engine flag are checked in the launch line; others need --log-pattern.
--require-launch only asks for a launch line (a case with no settings, such as an untuned NIM).

Status: engaged (exit 0), unconfirmed (delivered but not visible in the engine, exit 3) or
mismatch (absent or a different value, exit 3).

Prints one JSON object: {"ok", "state", "next", "facts", "errors": [{"code", "message", "fix"}]}.
Exit codes: 0 ok, 2 bad input, 3 precondition failed, 4 external tool failed, 5 refused.
Never prompts. Logs go to stderr. Stdlib only.
"""

from __future__ import annotations

import argparse
import ast
import contextlib
import json
import re
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Any, NoReturn

sys.path.insert(0, str(Path(__file__).resolve().parent))
from targets import SECRET_NAME, Scrubber

SCRUB = Scrubber()

EXIT_OK, EXIT_INPUT, EXIT_PRECONDITION, EXIT_EXTERNAL, EXIT_REFUSED = 0, 2, 3, 4, 5
# An engine launch: any command after "Launching vLLM:" / "Launching SGLang:" (the marker says it
# is one, whatever the entrypoint), or a known engine command at the start of a log message. A
# sentence that only names the command is not a launch: NIM 2.1.6 prints "Restart vllm serve with
# --enable-scale-out ..." after startup.
LAUNCH_COMMAND = re.compile(
    r"Launching (?:vLLM|SGLang):\s*\S+\s+\S"
    r"|^(?:vllm serve|sglang serve|(?:\S*/)?python3?(?:\.\d+)? -m "
    r"(?:sglang\.launch_server|vllm\.entrypoints\.openai\.api_server))\s+\S"
)
# NIM variables whose effect shows as an engine flag in the launch line (vLLM backend, NIM 2.1.x)
ENV_TO_FLAG = {
    "NIM_TENSOR_PARALLEL_SIZE": "--tensor-parallel-size",
    "NIM_PIPELINE_PARALLEL_SIZE": "--pipeline-parallel-size",
    "NIM_KVCACHE_PERCENT": "--gpu-memory-utilization",
    "NIM_MAX_MODEL_LEN": "--max-model-len",
    "NIM_SERVED_MODEL_NAME": "--served-model-name",
}


def emit(
    ok: bool,
    state: str,
    next_: str,
    facts: dict[str, Any] | None = None,
    errors: list[dict[str, str]] | None = None,
    code: int | None = None,
) -> NoReturn:
    """Print the contract JSON (ok, state, next, facts, errors), then exit."""
    payload = {
        "ok": ok,
        "state": state,
        "next": next_,
        "facts": facts or {},
        "errors": errors or [],
    }
    # a launch line can carry a secret flag (--api-key X): never print it
    sys.stdout.write(SCRUB.dumps(payload, sort_keys=True) + "\n")
    raise SystemExit(code if code is not None else (EXIT_OK if ok else EXIT_INPUT))


def fail(code: str, message: str, fix: str, exit_code: int) -> NoReturn:
    """Print one contract error and exit with the given code."""
    emit(
        False,
        "error",
        "fix_errors",
        errors=[{"code": code, "message": message, "fix": fix}],
        code=exit_code,
    )


def mask(key: str, value: str | None) -> str | None:
    """The value, or <redacted> when the name looks like a credential."""
    if value is not None and SECRET_NAME.search(key):
        return "<redacted>"
    return value


def run(cmd: list[str], with_stderr: bool = False) -> str:
    """Run a command and return its stdout (and stderr if asked); a failure ends the check."""
    print("running: " + " ".join(cmd[:6]), file=sys.stderr)
    try:
        done = subprocess.run(
            cmd, capture_output=True, text=True, timeout=90, check=False, stdin=subprocess.DEVNULL
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        fail(
            "tool_failed",
            f"cannot run {cmd[0]}: {exc}",
            f"Install {cmd[0]} or check access, then rerun.",
            EXIT_EXTERNAL,
        )
    if done.returncode != 0:
        fail(
            "tool_failed",
            f"{' '.join(cmd[:4])} failed: {done.stderr.strip()[:300]}",
            "Check the target name, namespace and context, then rerun.",
            EXIT_EXTERNAL,
        )
    return done.stdout + done.stderr if with_stderr else done.stdout


def parse_pairs(items: list[str]) -> dict[str, str]:
    """Turn KEY=VALUE items into a dict; an item without = ends the check."""
    out: dict[str, str] = {}
    for item in items:
        key, sep, value = item.partition("=")
        if not key or not sep:
            fail(
                "bad_env",
                f"--env {item!r} is not KEY=VALUE",
                "Pass each variable as --env KEY=VALUE.",
                EXIT_INPUT,
            )
        out[key] = value
    return out


def parse_arg(text: str) -> tuple[str, str | None]:
    """'--tp 2' or '--tp=2' -> ('--tp', '2'); a switch has no value; a JSON value stays whole."""
    flag, _, rest = text.replace("=", " ", 1).partition(" ")
    if flag.startswith("--") and rest.strip().startswith(("{", "[")):
        return flag, rest.strip()  # --speculative-config {"method": "ngram", ...}
    parts = shlex.split(text.replace("=", " ", 1)) if text.startswith("--") else []
    if not parts or not parts[0].startswith("--") or len(parts) > 2:
        fail(
            "bad_arg",
            f"--arg {text!r} is not a flag with at most one value",
            "Pass --arg '--flag VALUE' or --arg '--flag' for a switch.",
            EXIT_INPUT,
        )
    return parts[0], parts[1] if len(parts) == 2 else None


def flag_value(tokens: list[str], flag: str) -> tuple[bool, str | None]:
    """Whether `flag` is present and its value; the last copy wins, as in the engine's argparse."""
    found, value = False, None
    for i, tok in enumerate(tokens):
        if tok == flag:
            nxt = tokens[i + 1] if i + 1 < len(tokens) else None
            found, value = True, None if nxt is None or nxt.startswith("--") else nxt
        elif tok.startswith(flag + "="):
            found, value = True, tok.split("=", 1)[1]
    return found, value


def structured(text: str | None) -> Any:
    """A JSON or Python-literal object or list, else None."""
    if not text or not text.lstrip().startswith(("{", "[")):
        return None
    try:
        return json.loads(text)
    except ValueError:
        pass
    try:
        return ast.literal_eval(text)
    except (ValueError, SyntaxError):
        return None


def raw_object(line: str, flag: str) -> str | None:
    """The balanced {...} or [...] right after `flag` in a log line, however it was quoted."""
    i = line.rfind(flag)  # the last copy wins
    if i < 0:
        return None
    j = i + len(flag)
    while j < len(line) and line[j] in " ='\"":
        j += 1
    if j >= len(line) or line[j] not in "{[":
        return None
    close = {"{": "}", "[": "]"}
    depth, quote = [], ""
    for k in range(j, len(line)):
        ch = line[k]
        if quote:
            quote = "" if ch == quote and line[k - 1] != "\\" else quote
        elif ch in "\"'":
            quote = ch
        elif ch in close:
            depth.append(close[ch])
        elif depth and ch == depth[-1]:
            depth.pop()
            if not depth:
                return line[j : k + 1]
    return None


def same(want: str | None, have: str | None) -> bool:
    """True when the wanted setting equals the live one: structured, numeric or plain text match."""
    if want is None:
        return True
    if have is None:
        return False
    if structured(want) is not None:
        return bool(structured(want) == structured(have))
    try:
        return float(want) == float(have)
    except ValueError:
        return want == have


def read_spec(
    mode: str, spec: Any, container: str | None = None
) -> tuple[dict[str, str], list[str], list[str], dict[str, Any]]:
    """Return (env, value_from names, args, identity) from docker inspect or a pod object.

    In a pod, only the selected container (`container`, else the first) is read, so evidence
    from different containers is never mixed.
    """
    if mode == "docker":
        info = spec[0] if isinstance(spec, list) else spec
        if not info:
            fail(
                "no_target",
                "docker inspect returned nothing",
                "Check the container name with `docker ps -a`.",
                EXIT_PRECONDITION,
            )
        cfg = info.get("Config", {})
        docker_env = dict(e.partition("=")[::2] for e in cfg.get("Env") or [])
        docker_args = list(info.get("Args") or cfg.get("Cmd") or [])
        ident = {
            "image": cfg.get("Image"),
            "image_id": info.get("Image"),
            "running": info.get("State", {}).get("Running"),
            "restart_count": info.get("RestartCount"),
        }
        return docker_env, [], docker_args, ident
    containers = spec.get("spec", {}).get("containers", [])
    if not containers:
        fail(
            "no_target",
            "pod has no containers",
            "Check the pod name with `kubectl get pods`.",
            EXIT_PRECONDITION,
        )
    chosen = [c for c in containers if c.get("name") == container] if container else containers[:1]
    if not chosen:
        fail(
            "no_target",
            f"pod has no container {container!r}",
            "Pass a container name from the pod's spec.containers.",
            EXIT_PRECONDITION,
        )
    c = chosen[0]
    env: dict[str, str] = {}
    value_from: list[str] = []
    for e in c.get("env", []):
        if "value" in e:
            env[e["name"]] = e["value"]
        else:
            value_from.append(e["name"])
    args = list(c.get("command") or []) + list(c.get("args") or [])
    statuses = [
        st
        for st in spec.get("status", {}).get("containerStatuses", [])
        if st.get("name") in (None, c.get("name"))
    ][:1]
    ident = {
        "image": c.get("image"),
        "image_id": statuses[0].get("imageID") if statuses else None,
        "pod_uid": spec.get("metadata", {}).get("uid"),
        "phase": spec.get("status", {}).get("phase"),
        "restart_count": sum(s.get("restartCount", 0) for s in statuses),
    }
    return env, value_from, args, ident


def log_messages(log: str) -> list[str]:
    """Each log line's message: JSON lines (also after a "(Worker pid=N)" prefix) give their
    `message`; vLLM's own "LEVEL MM-DD hh:mm:ss [file.py:N]" prefix is dropped."""
    out = []
    for raw in log.splitlines():
        line = raw
        k = raw.find("{")
        if k >= 0:
            with contextlib.suppress(json.JSONDecodeError, AttributeError):
                line = str(json.loads(raw[k:]).get("message", raw))
        line = re.sub(r"^\(\w+ pid=\d+\)\s*", "", line)
        line = re.sub(r"^[A-Z]+ \d\d-\d\d [\d:]+ \[[^\]]+\]\s*", "", line)
        out.append(line.strip())
    return out


def launch_line(log: str) -> str | None:
    """The last engine launch: a log can hold several (restarts, saved logs); the last one runs.
    Only a command-shaped message counts (LAUNCH_COMMAND), from the "Launching ..." marker or the
    command on; text before it on the line (a timestamp or logger prefix) is dropped."""
    found = None
    for line in log_messages(log):
        match = LAUNCH_COMMAND.search(line)
        if match:
            found = line[match.start() :].strip()
    return found


# The engine quietly switching to another code path because of a setting (a confounder: the
# result then measures the setting plus the fallback). Reported, never a failure on its own.
FALLBACK = re.compile(
    r"(?:not (?:yet )?support\w*.*(?:instead|disabled)|will be disabled|falling back|"
    r"using the V1 model runner)",
    re.IGNORECASE,
)


def fallbacks(log: str) -> list[str]:
    """The log messages that say the engine fell back from a setting, without repeats."""
    seen: list[str] = []
    for m in log_messages(log):
        if FALLBACK.search(m) and m[:300] not in seen:
            seen.append(m[:300])
    return seen


class ContractParser(argparse.ArgumentParser):
    """Argument parser that reports a usage error as the contract JSON."""

    def error(self, message: str) -> NoReturn:
        """Report a usage error as a bad_usage contract error and exit."""
        fail("bad_usage", message, "Run with --help and fix the arguments.", EXIT_INPUT)


def join_flag_values(argv: list[str]) -> list[str]:
    """Turn `--arg --flag=1` into `--arg=--flag=1`; argparse rejects values that start with `--`."""
    out: list[str] = []
    it = iter(argv)
    for tok in it:
        if tok in ("--arg", "--log-pattern"):
            out.append(f"{tok}={next(it, '')}")
        else:
            out.append(tok)
    return out


def main(argv: list[str] | None = None) -> None:
    """Read the live engine's settings and report whether the candidate's settings reached it."""
    parser = ContractParser(
        description="Check that a NIM candidate's settings reached the live engine (read-only).",
        epilog=(
            "Example: python3 scripts/check_nim_engagement.py k8s nimtune-mnt4096-abc12 "
            "-n nim-tuning --context my-cluster --arg '--max-num-batched-tokens 4096'\n"
            "Example: python3 scripts/check_nim_engagement.py docker nimbench-kv085 --sudo "
            "--env NIM_KVCACHE_PERCENT=0.85"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "mode",
        choices=["docker", "k8s"],
        help="docker container or Kubernetes pod (NIM Operator or Helm)",
    )
    parser.add_argument("target", help="container name or pod name")
    parser.add_argument(
        "--env", action="append", default=[], metavar="KEY=VALUE", help="variable that must be set"
    )
    parser.add_argument(
        "--arg",
        action="append",
        default=[],
        metavar="'--flag VALUE'",
        help="engine argument that must be launched",
    )
    parser.add_argument(
        "--log-pattern",
        action="append",
        default=[],
        metavar="REGEX",
        help="regex the startup log must match; engine evidence for a variable with no launch flag",
    )
    parser.add_argument(
        "--require-launch",
        action="store_true",
        help="the log must hold an engine launch line; the check for a case with no settings",
    )
    parser.add_argument("-n", "--namespace", help="Kubernetes namespace (required for k8s)")
    parser.add_argument("--context", help="kubectl context (required for k8s)")
    parser.add_argument("--container", help="container in the pod, when there are several")
    parser.add_argument("--sudo", action="store_true", help="run docker as `sudo -n docker`")
    parser.add_argument(
        "--spec-file", type=Path, help="saved docker inspect or pod JSON instead of a live lookup"
    )
    parser.add_argument("--log-file", type=Path, help="saved startup log instead of a live lookup")
    args = parser.parse_args(join_flag_values(sys.argv[1:] if argv is None else argv))

    if not (args.env or args.arg or args.log_pattern or args.require_launch):
        fail(
            "nothing_to_check",
            "no --env, --arg, --log-pattern or --require-launch given",
            "Pass the candidate's changed setting, e.g. --arg '--tensor-parallel-size 2'.",
            EXIT_INPUT,
        )
    if (
        args.mode == "k8s"
        and not (args.spec_file and args.log_file)
        and not (args.namespace and args.context)
    ):
        fail(
            "unpinned_kubectl",
            "k8s mode needs -n and --context",
            "Pin the namespace and kube context: -n NAMESPACE --context CONTEXT.",
            EXIT_INPUT,
        )

    expected_env = parse_pairs(args.env)
    expected_args = [parse_arg(a) for a in args.arg]
    patterns = []
    for p in args.log_pattern:
        try:
            patterns.append((p, re.compile(p)))
        except re.error as exc:
            fail(
                "bad_pattern",
                f"--log-pattern {p!r}: {exc}",
                "Pass a valid Python regex.",
                EXIT_INPUT,
            )

    docker = ["sudo", "-n", "docker"] if args.sudo else ["docker"]
    kubectl = ["kubectl", "--context", str(args.context), "-n", str(args.namespace)]
    if args.spec_file:
        spec = json.loads(args.spec_file.read_text())
    elif args.mode == "docker":
        spec = json.loads(run([*docker, "inspect", args.target]))
    else:
        spec = json.loads(run([*kubectl, "get", "pod", args.target, "-o", "json"]))
    if args.log_file:
        log = args.log_file.read_text(errors="replace")
    elif args.mode == "docker":
        log = run([*docker, "logs", args.target], with_stderr=True)
    else:
        log = run(
            kubectl + ["logs", args.target] + (["-c", args.container] if args.container else []),
            with_stderr=True,
        )

    env, value_from, container_args, ident = read_spec(args.mode, spec, args.container)
    launch = launch_line(log)
    launch_tokens = (
        shlex.split(launch.split("vllm serve", 1)[-1])
        if launch and "vllm serve" in launch
        else (shlex.split(launch) if launch else [])
    )

    checks: list[dict[str, Any]] = []
    for key, want in expected_env.items():
        have = env.get(key)
        row: dict[str, Any] = {
            "setting": key,
            "expected": mask(key, want),
            "delivered": mask(key, have),
        }
        if key in value_from:
            row["status"], row["note"] = (
                "unconfirmed",
                "set from a secret or reference; value not readable here",
            )
        elif not same(want, have):
            row["status"] = "mismatch"
        elif key in ENV_TO_FLAG:
            found, val = flag_value(launch_tokens, ENV_TO_FLAG[key])
            row["engine"] = f"{ENV_TO_FLAG[key]} {val}" if found else None
            row["status"] = (
                "engaged" if found and same(want, val) else ("mismatch" if found else "unconfirmed")
            )
            if found and not same(want, val):
                row["note"] = (
                    "engine got another value; NIM may have clamped it (see the dry-run provenance)"
                )
        else:
            row["status"] = "unconfirmed" if not patterns else "engaged_by_pattern"
        checks.append(row)
    for flag, want_arg in expected_args:
        delivered, dval = flag_value(container_args, flag)
        found, val = flag_value(launch_tokens, flag)
        if structured(want_arg) is not None and launch:
            # a JSON value has spaces and quotes that shlex splits apart; read it from the line
            raw = raw_object(launch, flag)
            found, val = (True, raw) if raw is not None else (found, val)
        row = {
            "setting": flag,
            "expected": want_arg,
            "delivered": dval if delivered else None,
            "engine": (f"{flag} {val}" if val is not None else flag) if found else None,
        }
        row["status"] = (
            "engaged"
            if found and same(want_arg, val)
            else "mismatch"
            if (found or delivered) and not same(want_arg, val if found else dval)
            else "unconfirmed"
        )
        checks.append(row)
    pattern_hits = {p: bool(rx.search(log)) for p, rx in patterns}
    for row in checks:
        if row["status"] == "engaged_by_pattern":
            row["status"] = "engaged" if all(pattern_hits.values()) else "unconfirmed"

    statuses = {r["status"] for r in checks} | (
        {"unconfirmed"}
        if not all(pattern_hits.values()) or (args.require_launch and launch is None)
        else set()
    )
    status = (
        "mismatch"
        if "mismatch" in statuses
        else "unconfirmed"
        if "unconfirmed" in statuses
        else "engaged"
    )
    facts = {
        "mode": args.mode,
        "target": args.target,
        "status": status,
        "identity": ident,
        "checks": checks,
        "log_patterns": pattern_hits,
        "launch_line": launch[:600] if launch else None,
        "engine_fallbacks": fallbacks(log),
        "effective_nim_env": {
            k: mask(k, v) for k, v in sorted(env.items()) if k.startswith("NIM_")
        },
    }
    if status == "engaged":
        emit(True, "engaged", "smoke_test", facts)
    errors = []
    if launch is None:
        errors.append(
            {
                "code": "no_launch_line",
                "message": "no engine launch line in the startup log",
                "fix": "Wait for the NIM to be ready and rerun, or pass --log-file.",
            }
        )
    for r in checks:
        if r["status"] == "mismatch":
            errors.append(
                {
                    "code": "setting_mismatch",
                    "message": f"{r['setting']}: expected {r['expected']}, "
                    f"delivered {r.get('delivered')}, engine {r.get('engine')}",
                    "fix": "Fix the manifest or command so this value is delivered; redeploy.",
                }
            )
        elif r["status"] == "unconfirmed":
            errors.append(
                {
                    "code": "setting_unconfirmed",
                    "message": f"{r['setting']} is not visible in the engine",
                    "fix": "Pass --log-pattern for the engine line showing it; no benchmark yet.",
                }
            )
    for p, hit in pattern_hits.items():
        if not hit:
            errors.append(
                {
                    "code": "pattern_missing",
                    "message": f"log does not match {p!r}",
                    "fix": "Check the pattern against the log; the setting may not have acted.",
                }
            )
    emit(
        False,
        status,
        "fix_candidate" if status == "mismatch" else "find_engine_evidence",
        facts,
        errors,
        EXIT_PRECONDITION,
    )


if __name__ == "__main__":
    main()
