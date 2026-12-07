#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The fit check of a model-free Docker run: the NIM's own `list-model-profiles`, run once after
the user sent its token, or a listing the user ran by hand.

  command --run RUN            print the exact argv, what it does and the LISTING TOKEN
  run --run RUN --token T      verify the token, pull the image if the host lacks it (at most 480 s
                               per call; repeat the same command), run the listing, record
                               `fit_check` (the raw listing is never stored)
  check --run RUN --file F     record a listing the user ran by hand (source `file`)

The token is the first 8 hex of a sha256 over the run id, the exact argv and the NAMES of the
environment variables it passes: `run` rebuilds the argv, so a later `set` makes the token stale.
The container is read-only in effect (no `-d`, no `-p`, a private empty cache folder). Prints one
JSON object. Exit codes: 0 ok, 2 bad input, 3 precondition failed, 4 external tool failed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any, NoReturn

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engineargs
import modelsource
import nd_common as nd
import nd_contract
import nextstep
from runners import docker as docker_runner

LISTING = "list-model-profiles"
PULL_SECONDS, LISTING_SECONDS, READ_CAP = 480, 120, 1 << 20
SAFE_ENV = ("PATH", "HOME", "DOCKER_HOST", "DOCKER_CONFIG", "DOCKER_CONTEXT")
SECTIONS = (
    ("runnable", re.compile(r"compatible with system and runnable", re.I)),
    ("low_memory", re.compile(r"compatible with system but low memory", re.I)),
    ("compilable", re.compile(r"compilable to trt-?llm", re.I)),
    ("incompatible", re.compile(r"(?<!\w)incompatible with system", re.I)),
)
HEADING = re.compile(r"^\s*-\s+(.*?):\s*(?:<None>)?\s*$")
PROFILE_LINE = re.compile(r"^\s*-\s+([0-9A-Fa-f]{8,64})(?:\.{3})?\s+\((.*?)\)(?:\s*\[(.*)\])?\s*$")
GPU_LINE = re.compile(r"\[[0-9a-fA-F]{4}:[0-9a-fA-F]{4}\]\s*\((\d+)\)")
REQUIRES = re.compile(r"requires\s*>=\s*(\d+(?:\.\d+)?)\s*GB", re.I)
TRY_LEN = re.compile(r"--max-model-len[= ](\d+)")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PROFILE_ID = re.compile(r"^[0-9a-f]{64}$", re.I)
RANK = {"runnable": 0, "low_memory": 1, "compilable": 2, "incompatible": 3}
STATUS = {
    "runnable": "compatible",
    "low_memory": "low_memory",
    "compilable": "unparsed",
    "incompatible": "incompatible",
}
WHAT = (
    "pulls the image when the host lacks it (11.4 GB to download, 28.5 GB on disk for the public "
    "vLLM image; a pull that takes longer than 480 s ends with pull_in_progress: run the same "
    "command again); about 20 seconds once the image is local; uses the run's GPUs for a moment; "
    "network to the model source; credentials by NAME only"
)


def refuse(
    state: str, code: str, message: str, fix: str, exit_code: int, facts: dict[str, Any] | None = None
) -> NoReturn:
    nd.emit(False, state, "ask_user", facts, [nd.error(code, message, fix)], exit_code)


# --- the parser ------------------------------------------------------------------------------


def parse_listing(text: str) -> dict[str, Any]:
    """The profiles of a `list-model-profiles` output (format VERIFIED on 2.1.7).

    Optional `SYSTEM INFO` with `- Free GPUs:` entries; `MODEL PROFILES` with four top-level
    sections told apart by their text, never by indentation; `<None>` for an empty section; a
    profile line `- <64 hex> (<name>) [requires >=N GB/gpu]` at any indent; a nested
    `- With LoRA support:` line only groups. Returns {profiles, gpus_seen, sections}: every field
    optional, an odd annotation gives no number, never an error."""
    profiles: list[dict[str, Any]] = []
    sections: dict[str, int] = {}
    section: str | None = None
    gpus = 0
    in_system = False
    lora_group = False
    for line in text.splitlines():
        if line.strip().upper() == "SYSTEM INFO":
            in_system = True
            continue
        if line.strip().upper() == "MODEL PROFILES":
            in_system = False
            continue
        if in_system:
            gpus += 1 if GPU_LINE.search(line) else 0
            continue
        found = PROFILE_LINE.match(line)
        if found and section is not None:
            note = found[3] or ""
            required = REQUIRES.search(note)
            length = TRY_LEN.search(note)
            profiles.append(
                {
                    "id": found[1].lower(),
                    "name": found[2].strip(),
                    "section": section,
                    "lora_group": lora_group,
                    "requires_gb": float(required[1]) if required else None,
                    "try_max_model_len": int(length[1]) if length else None,
                    "line": nd.clip(line.strip(), 200),
                }
            )
            sections[section] = sections.get(section, 0) + 1
            continue
        head = HEADING.match(line)
        if head is None:
            continue
        label = head[1]
        named = next((key for key, pattern in SECTIONS if pattern.search(label)), None)
        if named is not None:
            section, lora_group = named, False
            sections.setdefault(named, 0)
        elif re.search(r"with lora support", label, re.I):
            lora_group = True
    return {"profiles": profiles, "gpus_seen": gpus if gpus else None, "sections": sections}


def classify(listing: dict[str, Any], inputs: dict[str, Any]) -> dict[str, Any]:
    """The status of the run's pin in a parsed listing.

    A pinned NAME (or id): in `runnable` it is `compatible`; in `low memory` `low_memory` with the
    NIM's own `try --max-model-len=M` hint; in `Compilable` `unparsed`; in `Incompatible`
    `incompatible` (blocks); profile lines parsed but the name in none: `not_listed` (blocks); no
    profile line: `unparsed`. Without a name (mode `args`) the tp, pp and LoRA of the arguments
    are matched against the tag of each profile name; no match is `unparsed`, never a refusal."""
    profiles = listing["profiles"]
    if not profiles:
        return {"status": "unparsed", "detail": "no profile line was recognised in the listing"}
    wanted = str(inputs.get("model_profile") or "")
    if wanted:
        by_id = bool(PROFILE_ID.match(wanted))
        hits = [p for p in profiles if (p["id"] == wanted.lower() if by_id else p["name"] == wanted)]
        if not hits:
            detail = f"the listing printed {len(profiles)} profiles but not {nd.clip(wanted)}"
            return {"status": "not_listed", "detail": detail}
    else:
        pin = engineargs.engine_pin(inputs)
        tp, pp = pin.tp or 1, pin.pp or 1
        tagged = [(p, engineargs.parse_profile_name(p["name"])) for p in profiles]
        if not any(tag for _, tag in tagged):
            return {"status": "unparsed", "detail": "no profile name carries a tp and pp tag"}
        hits = [p for p, tag in tagged if tag and tag[:2] == (tp, pp) and tag[2] == pin.lora]
        if not hits:
            detail = f"no listed profile has tensor parallel {tp}, pipeline parallel {pp}"
            return {"status": "unparsed", "detail": detail}
    best = min(hits, key=lambda p: RANK[p["section"]])
    status = STATUS[best["section"]]
    need = f"; requires >={best['requires_gb']:g} GB/gpu" if best["requires_gb"] else ""
    detail = f"{best['name']} is listed as {best['section'].replace('_', ' ')}{need}"
    result: dict[str, Any] = {"status": status, "detail": detail, "matched": best["line"]}
    if status == "low_memory" and best["try_max_model_len"]:
        result["suggested_max_model_len"] = best["try_max_model_len"]
        result["detail"] += f"; the NIM suggests --max-model-len={best['try_max_model_len']}"
    return result


# --- the command -----------------------------------------------------------------------------


def listing_cache(state: dict[str, Any]) -> Path:
    return nd.run_dir(state["run_id"]) / "listing-cache"


def listing_names(inputs: dict[str, Any]) -> list[str]:
    """The variable NAMES the listing container is given (HF_TOKEN, then NGC_API_KEY)."""
    keys = nd_contract.required_keys(inputs)
    names = [*keys["required"], *keys["optional"]]
    return sorted(names, key=lambda name: (name != "HF_TOKEN", name))


def listing_argv(state: dict[str, Any]) -> tuple[list[str], list[str]]:
    """(argv, env names): the exact `docker run` of the listing. `-u UID:0` lets the container
    read a model folder that only the host user can read; the cache folder is private, empty and
    never shared with the run."""
    inputs = nd.run_inputs(state)
    run = state["run_id"]
    names = listing_names(inputs)
    argv = [
        "docker", "run", "--rm", "--name", f"nim-deploy-listing-{run}",
        "--label", f"nim-deploy.run={run}",
        "--gpus", *shlex.split(docker_runner._gpus(inputs.get("gpus"))),
        "-u", f"{os.getuid()}:0", "--shm-size=8g",
        "-v", f"{listing_cache(state)}:{docker_runner.CONTAINER_CACHE}",
    ]  # fmt: skip
    for name in names:
        argv += ["-e", name]
    argv += ["-e", f"NIM_MODEL_PATH={inputs['model_path']}"]
    for mount in docker_runner.mounts(inputs)[1:]:  # only the model, read-only
        argv += ["-v", f"{mount['host']}:{mount['container']}:{mount['mode']}"]
    return [*argv, str(inputs["image"]), LISTING], names


def listing_token(run_id: str, argv: list[str], names: list[str]) -> str:
    text = json.dumps([run_id, argv, sorted(names)])
    return hashlib.sha256(text.encode()).hexdigest()[:8]


def open_state(run_id: str) -> dict[str, Any]:
    try:
        state = nd.load_state(run_id)
    except (FileNotFoundError, ValueError) as exc:
        refuse("unknown", "run_not_found", str(exc), "List runs with: nimdeploy.py list", nd.EXIT_INPUT)
    inputs = nd.run_inputs(state)
    if state["target"] != "docker" or not modelsource.is_model_free(inputs.get("image"), inputs):
        refuse(
            state["state"], "wrong_target",
            "the listing step is for a model-free run on the docker target",
            "Kubernetes runs have no listing (the summary says fit: not_applicable)",
            nd.EXIT_PRECONDITION,
        )  # fmt: skip
    if state["state"] not in ("render", "validate", "approve"):
        message = f"run is in {state['state']!r}; the listing runs in render, validate or approve"
        fix = "Run the next_command from nimdeploy.py status RUN"
        refuse(state["state"], "wrong_state", message, fix, nd.EXIT_PRECONDITION)
    missing = [key for key in ("image", "model_path", "gpus") if not inputs.get(key)]
    if missing:
        fix = "Ask the user for each value, run nimdeploy.py set RUN key=value, then try again"
        refuse(state["state"], "missing_input", f"missing run inputs: {', '.join(missing)}", fix, nd.EXIT_PRECONDITION)
    # The listing mounts the model folder like the run does: the same host checks come first
    # (an unsafe or missing folder is never mounted, and Docker would create a missing one).
    for problem in docker_runner.model_folder_errors(inputs)[:1]:
        refuse(state["state"], problem["code"], problem["message"], problem["fix"], nd.EXIT_PRECONDITION)
    return state


def cmd_command(args: argparse.Namespace) -> None:
    state = open_state(args.run)
    inputs = nd.run_inputs(state)
    argv, names = listing_argv(state)
    token = listing_token(state["run_id"], argv, names)
    image = str(inputs["image"])
    host = modelsource.registry_host(image)
    warnings = []
    if not image.startswith("nvcr.io/nim/"):
        warnings.append(
            f"the image is not under nvcr.io/nim/ (registry: {host or 'Docker Hub'}): it will be "
            "pulled and started from there"
        )
    facts = {
        "run_id": state["run_id"],
        "command": " ".join(shlex.quote(part) for part in argv),
        "argv": argv,
        "token": token,
        "run_command": nextstep.script(f"profiles.py run --run {state['run_id']} --token {token}"),
        "what_it_does": WHAT,
        "registry": host or "docker.io",
        "credentials": names,
        "warnings": warnings,
        "instruction": "Show the command, what_it_does, registry and warnings to the user. "
        "Run `run_command` only after the user sends this token; never type it yourself.",
    }
    nd.emit(True, state["state"], "ask_user", facts)


# --- running docker ----------------------------------------------------------------------------


def docker_tool(argv: list[str], timeout: float, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        argv, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout,
        env=env, check=False,
    )  # fmt: skip


def bounded_run(argv: list[str], env: dict[str, str], timeout: float) -> tuple[int | None, str]:
    """Run the listing; read at most READ_CAP bytes; (exit code, text); code None on a timeout."""
    proc = subprocess.Popen(  # noqa: S603 - a list argv, no shell
        argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env
    )
    chunks: list[bytes] = []

    def read() -> None:
        size = 0
        assert proc.stdout is not None
        for block in iter(lambda: proc.stdout.read(65536), b""):  # type: ignore[union-attr]
            if size < READ_CAP:
                chunks.append(block[: READ_CAP - size])
                size += len(chunks[-1])

    reader = threading.Thread(target=read, daemon=True)
    reader.start()
    code: int | None
    try:
        code = proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
        code = None
    reader.join(5)
    return code, b"".join(chunks).decode(errors="replace")


def tail_text(text: str, lines: int = 8) -> str:
    """The last lines of an output, scrubbed and without e-mail addresses."""
    kept = [EMAIL.sub("[email]", nd.clip(line, 200)) for line in text.strip().splitlines()[-lines:]]
    return " | ".join(kept)


def child_env(names: list[str]) -> dict[str, str]:
    keep = [*SAFE_ENV, *names]
    return {key: os.environ[key] for key in keep if key in os.environ}


def ensure_image(state: dict[str, Any], env: dict[str, str], token: str) -> None:
    """The image must be local before the listing: a pull of at most 480 s per call."""
    image = str(nd.input_value(state, "image"))
    run = state["run_id"]
    if docker_tool(["docker", "image", "inspect", image], 30, env).returncode == 0:
        return
    nd.log(f"profiles: pulling {image} (at most {PULL_SECONDS} s per call)")
    try:
        pulled = docker_tool(["docker", "pull", image], PULL_SECONDS, env)
    except subprocess.TimeoutExpired:
        again = nextstep.script(f"profiles.py run --run {run} --token {token}")
        refuse(
            state["state"], "pull_in_progress",
            f"the image pull passed its {PULL_SECONDS} s limit; layers already pulled are kept",
            f"Run the same command again: {again}", nd.EXIT_PRECONDITION,
            {"next_command": again},
        )  # fmt: skip
    if pulled.returncode != 0:
        detail = tail_text(pulled.stderr or pulled.stdout, 4)
        refuse(
            state["state"], "listing_failed", f"docker pull failed: {detail}",
            "Check the image name and tag, the registry login (docker login nvcr.io) and the network; "
            "ask the user", nd.EXIT_EXTERNAL,
        )  # fmt: skip


def record_fit(state: dict[str, Any], result: dict[str, Any], listing: dict[str, Any] | None,
               source: str, file_sha: str | None) -> dict[str, Any]:
    inputs = nd.run_inputs(state)
    record = {
        "status": result["status"],
        "source": source,
        "detail": result["detail"],
        "suggested_max_model_len": result.get("suggested_max_model_len"),
        "gpu_count_seen": (listing or {}).get("gpus_seen"),
        "basis_sha256": nd_contract.fit_basis(inputs),
        "checked_at": nd.utc_now().isoformat(),
        "confirmed": True,
        "file_sha256": file_sha,
    }  # fmt: skip
    state["fit_check"] = record
    nd.save_state(state)
    return record


def finish_fit(state: dict[str, Any], record: dict[str, Any], listing: dict[str, Any], matched: str | None) -> NoReturn:
    """Report the recorded check; an incompatible or unlisted pin is a refusal, and in approve it
    moves the run back to render, so it can never be approved unchanged."""
    facts = {
        "fit_check": record,
        "sections": listing["sections"],
        "profiles_listed": len(listing["profiles"]),
        "matched_line": matched,
        "next_command": nextstep.next_step(state)[1],
    }
    blocked = {
        "incompatible": (
            "model_does_not_fit",
            "The NIM's own listing says this profile is incompatible on the GPUs it saw. Ask the "
            "user: more or larger GPUs, a larger tensor parallel size, a shorter --max-model-len "
            "(see fit.detail) or another model",
        ),
        "not_listed": (
            "profile_not_listed",
            "The listing printed profiles but not the pinned name. Pin a name the listing prints "
            "(set model_profile=NAME), or check that the image tag is the one the name was "
            "derived for",
        ),
    }
    if record["status"] in blocked:
        code, fix = blocked[record["status"]]
        if state["state"] == "approve":
            try:
                nd.transition(state, "render")
            except ValueError:
                pass
        refuse(state["state"], code, record["detail"], fix, nd.EXIT_PRECONDITION, facts)
    nd.emit(True, state["state"], nextstep.next_step(state)[0], facts)


def cmd_run(args: argparse.Namespace) -> None:
    state = open_state(args.run)
    argv, names = listing_argv(state)
    if args.token != listing_token(state["run_id"], argv, names):
        shown = nextstep.script(f"profiles.py command --run {args.run}")
        refuse(
            state["state"], "listing_token_mismatch",
            "the token does not match the listing command of the current inputs",
            f"Run {shown}, show its summary and token to the user (it pulls the image if the host "
            "lacks it and starts a short container that uses the GPUs) and use the token the user "
            "sends", nd.EXIT_PRECONDITION,
        )  # fmt: skip
    if not shutil.which("docker"):
        refuse(state["state"], "docker_missing", "docker is not on PATH", "Ask the user to install Docker", nd.EXIT_PRECONDITION)
    missing = [name for name in names if not os.environ.get(name)]
    if missing:
        refuse(
            state["state"], "listing_failed",
            f"{', '.join(missing)} is named by the run but not exported in this shell",
            "Ask the user to export it themselves (never in a file, a command or the chat), or "
            "change pass_hf_token; then run the same command again", nd.EXIT_EXTERNAL,
        )  # fmt: skip
    env = child_env(names)
    ensure_image(state, env, args.token)
    cache, name = listing_cache(state), f"nim-deploy-listing-{state['run_id']}"
    shutil.rmtree(cache, ignore_errors=True)
    cache.mkdir(mode=0o700, parents=True)
    docker_tool(["docker", "rm", "-f", name], 30, env)  # a leftover of an earlier call, never the run's
    try:
        code, text = bounded_run(argv, env, LISTING_SECONDS)
    finally:
        shutil.rmtree(cache, ignore_errors=True)
    if code is None:
        docker_tool(["docker", "rm", "-f", name], 30, env)
        refuse(
            state["state"], "listing_failed",
            f"the listing did not finish within {LISTING_SECONDS} s and its container was removed",
            "Check the GPUs and the network, then retry once, or skip the fit check and say so "
            "(set skip_fit_listing=yes)", nd.EXIT_EXTERNAL,
        )  # fmt: skip
    if code != 0:
        refuse(
            state["state"], "listing_failed",
            f"the listing exited with code {code}: {tail_text(text)}",
            "Show the container's last lines to the user; check the GPUs, the network and the "
            "credentials named in the summary, then retry once, or skip the fit check and say so",
            nd.EXIT_EXTERNAL,
        )  # fmt: skip
    listing = parse_listing(text)
    result = classify(listing, nd.run_inputs(state))
    record = record_fit(state, result, listing, "list-model-profiles", None)
    finish_fit(state, record, listing, result.get("matched"))


def cmd_check(args: argparse.Namespace) -> None:
    state = open_state(args.run)
    path = Path(args.file).expanduser()
    if not path.is_file():
        refuse(state["state"], "bad_input", f"{path.name} is not a file", "Pass the file the user saved the listing in", nd.EXIT_INPUT)
    raw = path.read_bytes()[:READ_CAP]
    listing = parse_listing(raw.decode(errors="replace"))
    result = classify(listing, nd.run_inputs(state))
    result["detail"] = "supplied by the user, not run by the skill: " + result["detail"]
    record = record_fit(state, result, listing, "file", hashlib.sha256(raw).hexdigest())
    finish_fit(state, record, listing, result.get("matched"))


def build_parser() -> argparse.ArgumentParser:
    parser = nd.JsonArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Example: python3 scripts/profiles.py command --run RUN",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    command = sub.add_parser("command", help="print the exact listing command and its token")
    command.add_argument("--run", required=True)
    command.set_defaults(func=cmd_command)
    run = sub.add_parser("run", help="run the listing after the user sent the token")
    run.add_argument("--run", required=True)
    run.add_argument("--token", required=True)
    run.set_defaults(func=cmd_run)
    check = sub.add_parser("check", help="record a listing the user ran by hand")
    check.add_argument("--run", required=True)
    check.add_argument("--file", required=True)
    check.set_defaults(func=cmd_check)
    return parser


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
