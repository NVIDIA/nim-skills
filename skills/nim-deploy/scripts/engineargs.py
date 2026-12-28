#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Engine arguments and environment of a model-free run: the shared refusal tables, the parallel
size pin, and the checks that tie a profile NAME, the arguments and the GPUs together.

Two copies exist (nim-deploy and nim-tune) with one shared test table. A flag is refused when its
normalised name equals a refused name, or is a prefix of one with at least 3 characters after the
dashes (conservative: the NIM's parser may accept `_` and unique prefixes). Pure functions.
Stdlib only.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from nd_render import ModelInputError

REFUSED_ARGS = (
    "--model",
    "--host",
    "--port",
    "--served-model-name",
    "--api-key",
    "--hf-token",
    "--ssl-",
    "--middleware",
    "--logits-processors",
    "--worker-cls",
    "--allowed-local-media-path",
    "--code-revision",
    "--hf-overrides",
    "--hf-config-path",
    "--load-format",
    "--config",
    "--chat-template",
    "--tokenizer",
    "--tokenizer-mode",
    "--lora-modules",
    "--speculative-config",
    "--otlp-traces-endpoint",
    "--kv-transfer-config",
    "--kv-events-config",
    "--data-parallel-address",
    "--master-addr",
    "--headless",
    "--distributed-executor-backend",
    "--root-path",
    "--trust-remote-code",  # only by the code-loading rule
)
PIN_FLAGS = {
    "--tensor-parallel-size": "tp",
    "-tp": "tp",
    "--pipeline-parallel-size": "pp",
    "-pp": "pp",
}
PIN_ENV = {"tp": "NIM_TENSOR_PARALLEL_SIZE", "pp": "NIM_PIPELINE_PARALLEL_SIZE"}
DOCUMENTED_ARGS = frozenset(
    {
        "--tensor-parallel-size",
        "-tp",
        "--pipeline-parallel-size",
        "-pp",
        "--max-model-len",
        "--enable-lora",
        "--gpu-memory-utilization",
        "--kv-cache-dtype",
        "--max-num-seqs",
        "--max-num-batched-tokens",
        "--enable-prefix-caching",
        "--enable-chunked-prefill",
        "--dtype",
        "--quantization",
        "--enable-auto-tool-choice",
        "--tool-call-parser",
        "--reasoning-parser",
    }
)
REFUSED_ENV = frozenset(
    {
        "NIM_PASSTHROUGH_ARGS",
        "HF_ENDPOINT",
        "HF_HUB_ENDPOINT",
        "AWS_ENDPOINT_URL",
        "AWS_ENDPOINT_URL_S3",
        "MODELSCOPE_ENDPOINT",
        "REQUESTS_CA_BUNDLE",
        "SSL_CERT_FILE",
        "SSL_CERT_DIR",
        "CURL_CA_BUNDLE",
        "PYTHONPATH",
        "PYTHONSTARTUP",
        "PYTHONHOME",
        "LD_PRELOAD",
        "LD_LIBRARY_PATH",
        "VLLM_PLUGINS",
        "VLLM_ALLOW_RUNTIME_LORA_UPDATING",
        "VLLM_USE_MODELSCOPE",
        "HF_HOME",
        "HF_HUB_CACHE",
        "TRANSFORMERS_CACHE",
        "NIM_CACHE_PATH",
        "NIM_REPOSITORY_OVERRIDE",  # name unverified: refused as a precaution
    }
)
CODE_LOADING_ENV = "NIM_TRUST_CUSTOM_CODE"
PROXY_ENV = frozenset({"HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY"})
DOCUMENTED_ENV = frozenset(
    {
        "NIM_MODEL_PATH",
        "NIM_SERVED_MODEL_NAME",
        "NIM_MODEL_PROFILE",
        "NIM_MAX_MODEL_LEN",
        "NIM_LOG_LEVEL",
        "NIM_HTTP_API_PORT",
    }
)
SUPPORTED_TP = (1, 2, 4, 8)
NUMBER = re.compile(r"-\d+(\.\d+)?")
PROFILE_SIZE = re.compile(r"(?<![A-Za-z0-9])tp(\d+)-pp(\d+)(?![0-9])")
TRUE_TEXT = {"true", "1", "yes", "on"}
ARG_FIX = (
    "Remove that argument: the source goes in model_path, the served name in served_model_name, "
    "host, port and API key are set by NIM; code-loading, plugin and file-reading arguments are "
    "refused. Write the full flag name (a shortened form is refused too). --trust-remote-code "
    "needs the user's explicit yes (confirm_remote_code=yes), a revision pinned to a "
    "40-character commit and the warning in the summary"
)
ENV_FIX = (
    "Set that variable yourself outside the skill, or ask the user: it can redirect model "
    "downloads, change the cache or load code (HF_ENDPOINT, the CA bundle variables, "
    "NIM_PASSTHROUGH_ARGS, PYTHONPATH, NIM_TRUST_CUSTOM_CODE without the explicit yes)"
)


def normalise_flag(token: Any) -> str | None:
    """The name of a flag token (text before the first `=`, lower case, `_` as `-`), else None
    for a value."""
    text = str(token)
    if not text.startswith("-") or NUMBER.fullmatch(text):
        return None  # a value, including a negative number
    return text.split("=", 1)[0].lower().replace("_", "-")


def refused_by(name: str) -> str | None:
    """The refused name a normalised flag matches (equal, prefix of at least 3 characters after
    the dashes, a `plugin` name or an `--ssl-` flag), else None."""
    if "plugin" in name:
        return "plugin"
    if name.startswith("--ssl-"):
        return "--ssl-*"
    bare = name.lstrip("-")
    for refused in REFUSED_ARGS:
        if name == refused or refused.rstrip("-") == name:
            return refused
        if len(bare) >= 3 and name.startswith("--") and refused.startswith(name):
            return refused
    return None


def _pin_prefix(name: str) -> str | None:
    """The pin flag that an abbreviated flag stands for (`--tensor-parallel`), else None."""
    bare = name.lstrip("-")
    if len(bare) < 3 or not name.startswith("--") or name in PIN_FLAGS:
        return None
    return next((flag for flag in PIN_FLAGS if flag.startswith(name) and flag != name), None)


def code_loading_allowed(confirm: bool, source: Any) -> bool:
    """`--trust-remote-code` and NIM_TRUST_CUSTOM_CODE need the user's yes and an hf source
    pinned to a 40-character commit (the code can change after the user looked)."""
    from modelsource import has_pinned_revision

    return bool(confirm) and source is not None and has_pinned_revision(source)


def check_engine_args(
    args: list[str], engine: str | None, confirm_remote_code: bool, source: Any
) -> None:
    """Raise ModelInputError(engine_arg_refused) for an argument the refusal table forbids."""
    if args and not str(args[0]).startswith("-"):
        raise ModelInputError(
            "engine_arg_refused",
            f"the first engine argument {str(args[0])[:40]!r} is not an option (a model path "
            "goes in model_path)",
            ARG_FIX,
        )
    for token in args:
        name = normalise_flag(token)
        if name is None:
            continue
        spelled = str(token).split("=", 1)[0]
        refused = refused_by(name)
        if refused == "--trust-remote-code" and name == "--trust-remote-code":
            if code_loading_allowed(confirm_remote_code, source):
                _check_spelling(spelled)  # the NIM's parser rejects underscores and capitals here too
                continue
            raise ModelInputError(
                "engine_arg_refused",
                "--trust-remote-code runs code from the model repository inside the container; "
                "it needs confirm_remote_code=yes and a source pinned to a 40-character commit",
                ARG_FIX,
            )
        pinned = _pin_prefix(name)
        if refused or pinned:
            what = refused or pinned
            raise ModelInputError(
                "engine_arg_refused",
                f"engine argument {str(token).split('=', 1)[0][:60]!r} is refused (it matches {what})",
                ARG_FIX,
            )
        _check_spelling(spelled)


def _check_spelling(spelled: str) -> None:
    """The NIM's own parser is case sensitive and takes hyphens only: `--max_model_len` and
    `--Max-Model-Len` end in `unrecognized arguments` (exit 2; the underscore form was seen on a
    real start). Refuse them here, where the fix is cheap. Short flags are left alone."""
    if not spelled.startswith("--"):
        return
    if "_" in spelled:
        # Observed on a real start: the NIM's own parser rejects `--max_model_len` (unrecognized arguments, exit 2)
        fixed = spelled.replace("_", "-").lower()
        what = "uses underscores"
    elif spelled != spelled.lower():
        fixed = spelled.lower()
        what = "uses capital letters"
    else:
        return
    raise ModelInputError(
        "engine_arg_refused",
        f"engine argument {spelled[:60]!r} {what}: the NIM rejects that spelling",
        f"Write the option in lower case with hyphens ({fixed[:60]}), as the documentation does; "
        "then nimdeploy.py set RUN extra_args=... and render again",
    )


def check_env(
    env: dict[str, Any] | None, engine: str | None, confirm_remote_code: bool, source: Any
) -> None:
    """Raise ModelInputError(env_refused) for an environment name the refusal table forbids."""
    for name, value in (env or {}).items():
        upper = str(name).upper()
        if upper in REFUSED_ENV:
            raise ModelInputError(
                "env_refused", f"env {name} is refused: it can redirect downloads or load code", ENV_FIX
            )
        if upper == CODE_LOADING_ENV and str(value).strip().lower() in TRUE_TEXT:
            if not code_loading_allowed(confirm_remote_code, source):
                raise ModelInputError(
                    "env_refused",
                    f"env {name}=true runs code from the model repository inside the container; "
                    "it needs confirm_remote_code=yes and a source pinned to a 40-character commit",
                    ENV_FIX,
                )


def unreviewed_args(args: list[str]) -> list[str]:
    """Flags outside the documented set, for the approval summary (never silent)."""
    found = []
    for token in args or []:
        name = normalise_flag(token)
        if name is not None and name not in DOCUMENTED_ARGS and name not in found:
            found.append(name)
    return found


def env_unreviewed(env: dict[str, Any] | None) -> list[str]:
    """Env NAMES outside the documented set (proxy names have their own warning)."""
    return sorted(
        str(name)
        for name in (env or {})
        if str(name) not in DOCUMENTED_ENV and str(name).upper() not in PROXY_ENV
    )


def proxy_names(env: dict[str, Any] | None) -> list[str]:
    return sorted(str(name) for name in (env or {}) if str(name).upper() in PROXY_ENV)


# --- the pin --------------------------------------------------------------------------------


def parse_profile_name(profile: Any) -> tuple[int, int, bool] | None:
    """(tp, pp, lora) from a generated profile NAME, or None when it does not parse (an id, a
    description of another shape): the size checks are then skipped."""
    text = str(profile or "")
    found = PROFILE_SIZE.search(text)
    if not found:
        return None
    return int(found[1]), int(found[2]), "feat_lora" in text


def pin_from_args(args: list[str]) -> dict[str, int]:
    """tp and pp from `--tensor-parallel-size N`, `--tensor-parallel-size=N`, `-tp N` and the
    pipeline forms; the last occurrence wins. A value that is not a whole number is 0."""
    found: dict[str, int] = {}
    tokens = [str(token) for token in args or []]
    for index, token in enumerate(tokens):
        name = normalise_flag(token)
        key = PIN_FLAGS.get(name or "")
        if key is None:
            continue
        if "=" in token:
            raw = token.split("=", 1)[1]
        elif index + 1 < len(tokens):
            raw = tokens[index + 1]
        else:
            raw = ""
        found[key] = int(raw) if raw.isdigit() else 0
    return found


def pin_from_env(env: dict[str, Any] | None) -> dict[str, int]:
    found: dict[str, int] = {}
    for key, name in PIN_ENV.items():
        raw = str((env or {}).get(name, ""))
        if raw:
            found[key] = int(raw) if raw.isdigit() else 0
    return found


def strip_pin_args(args: list[str]) -> list[str]:
    """The arguments without the pin flags and their values (for Kubernetes, where the pin is
    rendered as env and the same value is never rendered twice)."""
    out: list[str] = []
    skip = False
    tokens = [str(token) for token in args or []]
    for index, token in enumerate(tokens):
        if skip:
            skip = False
            continue
        name = normalise_flag(token)
        if name in PIN_FLAGS:
            skip = "=" not in token and index + 1 < len(tokens)
            continue
        out.append(token)
    return out


def strip_flag(args: list[str], flag: str) -> tuple[list[str], str | None]:
    """The arguments without one flag (any spelling) and its last value."""
    out: list[str] = []
    value: str | None = None
    tokens = [str(token) for token in args or []]
    skip = False
    for index, token in enumerate(tokens):
        if skip:
            skip = False
            continue
        if normalise_flag(token) == flag:
            if "=" in token:
                value = token.split("=", 1)[1]
            elif index + 1 < len(tokens):
                value, skip = tokens[index + 1], True
            continue
        out.append(token)
    return out, value


@dataclass(frozen=True)
class Pin:
    mode: str  # pinned | args | automatic
    via: str  # env NIM_MODEL_PROFILE | engine_args | env | implicit_single_gpu | none
    profile: str | None
    tp: int | None
    pp: int | None
    lora: bool


def engine_pin(inputs: dict[str, Any]) -> Pin:
    """The effective pin of a run, first match: (1) `model_profile` set; (2) tp and pp from
    `extra_args` (last wins) or env NIM_TENSOR_PARALLEL_SIZE and NIM_PIPELINE_PARALLEL_SIZE
    (arguments win over env; `pin_issues` refuses an env value that disagrees); (3) nothing:
    implicit single GPU when exactly one GPU is named."""
    from nd_render import parse_extra_args

    profile = str(inputs.get("model_profile") or "") or None
    try:
        args = parse_extra_args(inputs.get("extra_args"))
    except ValueError:
        args = []
    env = inputs.get("env") if isinstance(inputs.get("env"), dict) else {}
    from_args, from_env = pin_from_args(args), pin_from_env(env)
    tp = from_args.get("tp", from_env.get("tp"))
    pp = from_args.get("pp", from_env.get("pp"))
    lora = "--enable-lora" in args
    if profile:
        parsed = parse_profile_name(profile)
        if parsed:
            tp, pp = tp or parsed[0], pp or parsed[1]
            lora = lora or parsed[2]
        return Pin("pinned", "env NIM_MODEL_PROFILE", profile, tp, pp, lora)
    if tp is not None or pp is not None:
        via = "engine_args" if ("tp" in from_args or "pp" in from_args) else "env"
        return Pin("args", via, None, tp, pp if pp is not None else 1, lora)
    return Pin("automatic", "none", None, None, None, lora)


Problem = tuple[str, str, str]  # (code, message, fix)

MISMATCH_FIX = (
    "Tensor parallel size times pipeline parallel size must equal the GPUs named (set RUN "
    "gpus=N); a profile name and an explicit tensor parallel argument must agree: the argument "
    "would win and run another profile"
)
SOURCES_FIX = (
    "Set the parallel size once: --tensor-parallel-size (or --pipeline-parallel-size) in "
    "extra_args, or the env NIM_TENSOR_PARALLEL_SIZE (or NIM_PIPELINE_PARALLEL_SIZE), not both "
    "with different values. The argument would win over the env"
)
UNSUPPORTED_FIX = (
    "The generated profiles cover tensor parallel 1, 2, 4 and 8 and pipeline parallel 1: use a "
    "supported size and set gpus to match"
)
NOT_PINNED_FIX = (
    "Name the GPUs and pin the profile: set model_profile to the profile name nim-select handed "
    "off (or copied from the listing), or set extra_args='--tensor-parallel-size N' (N = the GPUs "
    "named). With several GPUs the NIM would choose by what it sees"
)


def _size_text(size: int) -> str:
    return str(size) if size else "0 or not a whole number"


def source_disagreements(from_args: dict[str, int], from_env: dict[str, int]) -> list[Problem]:
    """A parallel size that `extra_args` and the env name with different values. The summary shows
    the argument (it wins over env), so the env value would be a surprise: this is refused."""
    found: list[Problem] = []
    for key, shown in (("tp", "tensor"), ("pp", "pipeline")):
        if key in from_args and key in from_env and from_args[key] != from_env[key]:
            msg = (
                f"{shown} parallel size: extra_args say {_size_text(from_args[key])}, "
                f"env {PIN_ENV[key]} says {_size_text(from_env[key])}"
            )
            found.append(("parallel_size_mismatch", msg, SOURCES_FIX))
    return found


def pin_issues(
    inputs: dict[str, Any], gpus: int | None, recorded_mode: str | None
) -> list[Problem]:
    """The pin checks of a model-free run (nim-deploy truth table, section 2.3 of the contract).

    `gpus` is the number of GPUs the run names (None for `all` or unknown); `recorded_mode` is the
    mode the hand-off recorded (None without a hand-off). An argument and an env variable that
    name different parallel sizes are reported first, whatever the profile or the mode."""
    from nd_render import parse_extra_args

    profile = str(inputs.get("model_profile") or "")
    try:
        args = parse_extra_args(inputs.get("extra_args"))
    except ValueError:
        args = []
    env = inputs.get("env") if isinstance(inputs.get("env"), dict) else {}
    from_args, from_env = pin_from_args(args), pin_from_env(env)
    problems: list[Problem] = source_disagreements(from_args, from_env)
    if profile:
        parsed = parse_profile_name(profile)
        if parsed is None:
            return problems  # a 64-hex id or another shape: the size checks are skipped
        name_tp, name_pp, _ = parsed
        tp = from_args.get("tp", from_env.get("tp", name_tp))
        pp = from_args.get("pp", from_env.get("pp", name_pp))
        for key, shown in (("tp", "tensor"), ("pp", "pipeline")):
            given = from_args.get(key)
            wanted = name_tp if key == "tp" else name_pp
            if given is not None and given != wanted:
                msg = f"{shown} parallel size: the profile {profile} says {wanted}, extra_args say {given}"
                problems.append(("parallel_size_mismatch", msg, MISMATCH_FIX))
    else:
        if recorded_mode == "automatic":
            return problems
        tp, pp = from_args.get("tp", from_env.get("tp")), from_args.get("pp", from_env.get("pp"))
        if tp is None and pp is None:
            if gpus == 1:
                return []  # TP 1 is implied by exactly one named GPU
            named = "all GPUs" if gpus is None else f"{gpus} GPUs"
            msg = f"a model-free run on {named} has no profile and no tensor parallel size"
            return [("engine_not_pinned", msg, NOT_PINNED_FIX)]
        pp = 1 if pp is None else pp
        tp = 1 if tp is None else tp
    if tp not in SUPPORTED_TP or pp != 1:
        msg = f"tensor parallel {tp} and pipeline parallel {pp} are not generated profiles"
        problems.append(("parallel_size_unsupported", msg, UNSUPPORTED_FIX))
    elif gpus is not None and tp * pp != gpus and not problems:
        msg = f"tensor parallel {tp} x pipeline parallel {pp} needs {tp * pp} GPU(s), the run names {gpus}"
        problems.append(("parallel_size_mismatch", msg, MISMATCH_FIX))
    return problems
