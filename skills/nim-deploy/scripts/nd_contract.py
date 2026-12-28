#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The cross-skill contract of a model-free run as pure functions: the pin rule, the keys a run
needs, the startup budget and the family.

`profile_mode`, `pin_required` and `pin_problems` read the run state (they need the recorded
hand-off). `startup_minutes`, `family_of` and `required_keys` take the flat inputs
(`nd.run_inputs(state)`): the renderers have no state. Nothing here touches a file or the clock
except through the arguments. Stdlib only.
"""

from __future__ import annotations

import math
from datetime import datetime
from typing import Any

import engineargs
import families
import modelsource
from nd_render import ModelInputError, parse_extra_args

PROFILE_MODES = ("pinned", "args", "automatic")
FAMILIES = families.FAMILIES
LONG_START_VISITS_MIN = 30  # the base of visit_cap
CHUNK_SECONDS = 480  # one printed `ready` command waits at most this long
DEFAULT_MINUTES_REMOTE, DEFAULT_MINUTES_LOCAL = 60, 20
MODEL_FREE_RESTART = "on-failure:3"


def normalize_mode(value: Any) -> str:
    """An unknown or absent recorded mode is `pinned` (fail closed: a profile is then required)."""
    return value if value in PROFILE_MODES else "pinned"


def recorded_mode(state: dict[str, Any]) -> str | None:
    """The mode the hand-off recorded (normalised), or None without a hand-off."""
    record = state.get("handoff")
    if not isinstance(record, dict):
        return None
    profile = record.get("profile")
    return normalize_mode(profile.get("mode") if isinstance(profile, dict) else None)


def _inputs(state: dict[str, Any]) -> dict[str, Any]:
    import nd_state as ns

    return ns.run_inputs(state)


def _model_free(state: dict[str, Any]) -> bool:
    inputs = _inputs(state)
    return modelsource.is_model_free(inputs.get("image"), inputs)


def profile_mode(state: dict[str, Any]) -> str:
    """`pinned`, `args` or `automatic`: pinned when `model_profile` is set; else the recorded
    hand-off mode; else (no hand-off) `args` for a model-free run, `automatic` otherwise."""
    if _inputs(state).get("model_profile"):
        return "pinned"
    mode = recorded_mode(state)
    if mode is not None:
        return mode
    return "args" if _model_free(state) else "automatic"


def pin_required(state: dict[str, Any]) -> bool:
    """THE rule: a hand-off is recorded and its (normalised) mode is `pinned`."""
    return recorded_mode(state) == "pinned"


def pin_problems(state: dict[str, Any]) -> list[engineargs.Problem]:
    """Model-free runs only: (code, message, fix) for each problem of the pin (the truth table of
    the contract): engine_not_pinned, parallel_size_mismatch, parallel_size_unsupported."""
    import nd_state as ns

    inputs = _inputs(state)
    if not modelsource.is_model_free(inputs.get("image"), inputs):
        return []
    return engineargs.pin_issues(inputs, ns.gpu_count(state), recorded_mode(state))


# --- keys -----------------------------------------------------------------------------------


def _source_kind(inputs: dict[str, Any]) -> str:
    try:
        return modelsource.parse_source(inputs.get("model_path")).kind
    except ModelInputError:
        return "hf"


def required_keys(inputs: dict[str, Any]) -> dict[str, list]:
    """Credential NAMES a Docker run needs: {required, any_of, optional}; never values.

    A catalog LLM or VLM run needs NGC_API_KEY. A model-free `hf://` or local start needs none (an
    anonymous image pull works); an `ngc://` source needs NGC_API_KEY. HF_TOKEN follows
    `pass_hf_token`. A NeMo Retriever, BioNeMo or other NIM takes its names from the family table
    (`families.keys`: a native retriever needs one of HF_TOKEN or NGC_API_KEY unless `weights_dir`
    is set; an `any_of` group passes only the first name that is set)."""
    import nd_state as ns

    required: list[str] = []
    optional: list[str] = []
    model_free = modelsource.is_model_free(inputs.get("image"), inputs)
    if not model_free and families.detect(inputs)[0] not in ("llm", "vlm"):
        return families.keys(inputs)
    if model_free:
        if _source_kind(inputs) == "ngc":
            required.append("NGC_API_KEY")
    else:
        required.append("NGC_API_KEY")
    if ns.hf_token_wanted(inputs):
        optional.append("HF_TOKEN")
    return {"required": required, "any_of": [], "optional": optional}


# --- startup budget -------------------------------------------------------------------------


def user_minutes(inputs: dict[str, Any]) -> int | None:
    raw = inputs.get("startup_timeout_min")
    try:
        minutes = int(str(raw).strip())
    except (TypeError, ValueError):
        return None
    return minutes if 1 <= minutes <= 240 else None


def startup_minutes(inputs: dict[str, Any]) -> tuple[int | None, str]:
    """(minutes, source) of the startup budget; source is `user` or `default`.

    A model-free `hf`, `ngc` or other remote source defaults to 60 minutes (a first start
    downloads the weights), a local folder to 20. A catalog LLM has no default (None: it keeps the
    900 s `ready` default and 3 visits) unless the user set `startup_timeout_min`; any other
    family has the budget of its row (a retriever 30, a VLM 30, BioNeMo 60 or its row's own)."""
    given = user_minutes(inputs)
    if given is not None:
        return given, "user"
    if modelsource.is_model_free(inputs.get("image"), inputs):
        local = _source_kind(inputs) == "local"
        return (DEFAULT_MINUTES_LOCAL if local else DEFAULT_MINUTES_REMOTE), "default"
    return families.startup_minutes(inputs), "default"


def budget_run(inputs: dict[str, Any]) -> bool:
    return startup_minutes(inputs)[0] is not None


def chunks_for(minutes: int) -> int:
    return math.ceil(minutes * 60 / CHUNK_SECONDS)


def visit_cap_for(inputs: dict[str, Any], to: str, default: int, earlier: int = 0) -> int:
    """How often `to` may be entered: `max(30, chunks + 5)` for wait_ready and diagnose of a
    budget run, else `default` (3). The startup clock restarts at an apply and so does this cap:
    `earlier`, how often `to` was entered before the most recent apply (see `earlier_visits`), is
    added to it."""
    if to in ("wait_ready", "diagnose"):
        minutes, _ = startup_minutes(inputs)
        if minutes is not None:
            return max(LONG_START_VISITS_MIN, chunks_for(minutes) + 5) + earlier
    return default


def earlier_visits(state: dict[str, Any], to: str) -> int:
    """How often `to` was entered before the most recent entry into `apply`, 0 for a run that was
    never applied. For `wait_ready` and `diagnose` these are the visits of earlier deployments of
    the run: none until the run is applied a second time."""
    history = state.get("history") or []
    applies = [i for i, entry in enumerate(history) if entry.get("to") == "apply"]
    if not applies:
        return 0
    return sum(1 for entry in history[: applies[-1]] if entry.get("to") == to)


def startup_clock(state: dict[str, Any]) -> datetime | None:
    """The first entry into `wait_ready` that follows the most recent entry into `apply`, or the
    entry from `done` that rechecks a finished run (it has a budget of its own); a diagnose ->
    wait_ready round trip does not restart it, a new apply or a recheck does."""
    history = state.get("history") or []
    last_apply = max((i for i, h in enumerate(history) if h.get("to") == "apply"), default=-1)
    recheck = max(
        (i for i, h in enumerate(history) if (h.get("from"), h.get("to")) == ("done", "wait_ready")),
        default=-1,
    )
    for entry in history[max(last_apply + 1, recheck) :]:
        if entry.get("to") == "wait_ready":
            try:
                moment = datetime.fromisoformat(str(entry.get("at")))
            except ValueError:
                return None
            return moment
    return None


def budget_left_seconds(state: dict[str, Any], now: datetime) -> int | None:
    """Seconds left in the startup budget (the full budget before the clock starts), None for a
    run without a budget."""
    minutes, _ = startup_minutes(_inputs(state))
    if minutes is None:
        return None
    start = startup_clock(state)
    spent = 0 if start is None else max(0, int((now - start).total_seconds()))
    return max(0, minutes * 60 - spent)


def chunk_seconds(left: int) -> int:
    """The timeout printed on one `ready` command: at most 480 s, at least 1."""
    return max(1, min(CHUNK_SECONDS, left))


# --- family ---------------------------------------------------------------------------------


def family_of(inputs: dict[str, Any]) -> str:
    """The family of a run (`families.detect`): the input `family`, else the image label, else the
    image or served name, else `llm`. A value outside the six reads as `other`, never `llm` (an
    unknown NIM must not get chat requests) and never an error."""
    return families.detect(inputs)[0]


# --- input checks ---------------------------------------------------------------------------


def check_inputs(inputs: dict[str, Any], target: str) -> modelsource.ModelSource | None:
    """The checks of a model-free run, shared by the renderers and `nimdeploy.py set`: the source
    grammar, the engine arguments and env tables, duplicated inputs. Raises ModelInputError.
    A catalog run is never checked (its behavior is unchanged)."""
    import nd_state as ns

    if modelsource.model_free_image(inputs.get("image")) and not modelsource.is_model_free(inputs.get("image"), inputs):
        # One `set` must not switch off every model-free table on a model-free image (the input
        # may add the marker for a mirror with another name, never remove it from this one)
        raise ModelInputError(
            "bad_input",
            "model_free=no is refused for a model-free image: it would skip the source, "
            "argument and env checks",
            "Leave model_free unset (the image repository decides), or use the catalog image of a model",
        )
    if not modelsource.is_model_free(inputs.get("image"), inputs):
        return None
    source = None
    if inputs.get("model_path"):
        source = modelsource.check_source(inputs["model_path"], target)
    env = inputs.get("env") if isinstance(inputs.get("env"), dict) else {}
    try:
        confirm = ns.flag(inputs.get("confirm_remote_code", False))
    except ValueError:
        confirm = False
    engine = modelsource.engine_of(inputs.get("image"))
    try:
        args = parse_extra_args(inputs.get("extra_args"))
    except ValueError as exc:
        raise ModelInputError("engine_arg_refused", str(exc), engineargs.ARG_FIX) from None
    engineargs.check_engine_args(args, engine, confirm, source)
    engineargs.check_env(env, engine, confirm, source)
    if inputs.get("served_model_name"):
        modelsource.check_served_name(inputs["served_model_name"])
    for key, name in (
        ("served_model_name", "NIM_SERVED_MODEL_NAME"),
        ("model_path", "NIM_MODEL_PATH"),
        ("model_profile", "NIM_MODEL_PROFILE"),
    ):
        if inputs.get(key) and name in env:
            raise ModelInputError(
                "model_input_duplicate",
                f"{key} and env {name} both set the same value",
                f"Set it once: {key} or env.{name}, not both",
            )
    length_arg = _max_len_arg(args)
    if length_arg is not None and "NIM_MAX_MODEL_LEN" in env:
        if str(env["NIM_MAX_MODEL_LEN"]) != length_arg:
            raise ModelInputError(
                "model_input_duplicate",
                "--max-model-len and env NIM_MAX_MODEL_LEN name different values",
                "Set the context length once: --max-model-len in extra_args or env NIM_MAX_MODEL_LEN",
            )
    return source


def _max_len_arg(args: list[str]) -> str | None:
    _, value = engineargs.strip_flag(args, "--max-model-len")
    return value


def merged_env(inputs: dict[str, Any]) -> dict[str, Any]:
    """The `env` input without a NIM_MAX_MODEL_LEN that repeats `--max-model-len` (the argument
    is kept and the env dropped when both name the same value)."""
    env = dict(inputs.get("env") or {}) if isinstance(inputs.get("env"), dict) else {}
    if "NIM_MAX_MODEL_LEN" in env:
        try:
            value = _max_len_arg(parse_extra_args(inputs.get("extra_args")))
        except ValueError:
            value = None
        if value is not None and value == str(env["NIM_MAX_MODEL_LEN"]):
            del env["NIM_MAX_MODEL_LEN"]
    return env


# --- the fit check of the listing step -------------------------------------------------------

FIT_STATUSES = (
    "compatible",
    "low_memory",
    "incompatible",
    "not_listed",
    "unparsed",
    "not_checked",
    "not_applicable",
    "skipped",
)
FIT_SOURCES = ("list-model-profiles", "file", "none")
NOT_CHECKED_DETAIL = (
    "run profiles.py command --run RUN, ask the user, then profiles.py run --run RUN --token T"
)


FIT_REFUSALS = {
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


def fit_basis(inputs: dict[str, Any]) -> str:
    """sha256 over what the listing depends on, so a later `set` makes the check stale."""
    import hashlib
    import json

    basis = {
        key: inputs.get(key)
        for key in ("image", "model_path", "model_profile", "extra_args", "gpus")
    }
    basis["env"] = merged_env(inputs)  # NIM_MAX_MODEL_LEN and the like change what the NIM loads
    return hashlib.sha256(json.dumps(basis, sort_keys=True, default=str).encode()).hexdigest()


def fit_view(state: dict[str, Any]) -> dict[str, Any]:
    """The `fit` block of the summary: the recorded check, or why there is none. A check made for
    other inputs is `not_checked`; the raw listing is never stored."""
    import nd_state as ns

    inputs = ns.run_inputs(state)
    run = state.get("run_id", "RUN")
    detail = NOT_CHECKED_DETAIL.replace("RUN", str(run))
    if state.get("target") != "docker":
        return {"status": "not_applicable", "source": "none", "detail": "no listing step on Kubernetes"}
    try:
        skipped = ns.flag(inputs.get("skip_fit_listing", False))
    except ValueError:
        skipped = False
    if skipped:
        return {"status": "skipped", "source": "none", "detail": "fit check skipped by the user"}
    record = state.get("fit_check")
    if not isinstance(record, dict):
        return {"status": "not_checked", "source": "none", "detail": detail}
    if record.get("basis_sha256") != fit_basis(inputs):
        stale = "the inputs changed after the listing; run profiles.py command again"
        return {"status": "not_checked", "source": "none", "detail": stale}
    return dict(record)
