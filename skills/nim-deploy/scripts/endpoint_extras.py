#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The additive keys of the endpoint file, as one pure function of the run state.

`fields_for(state)` returns only the additive keys (the base keys and the schema string
`nim-deploy/endpoint-v1` belong to the code that writes the endpoint file; one line there,
`data.update(endpoint_extras.fields_for(state))`, adds these). EVERY run gets the family keys
(`family`, `family_source`, `profile_mode`, `verified`, `gpus`, `api`, `request_path`,
`health_path`, `smoke_level`, `smoke_checks`, `startup_seconds`, `nim_name`, `modalities`,
`runtime_env`; an embedding NIM also `dimension` and `input_type_required`); a model-free run
adds its source keys. No key holds a credential or the container-side `root` path of
`/v1/models`; `runtime_env` is the one place a value appears, and only for five allowlisted
non-secret names. The host path of a local model folder never leaves the run: the source is
written as `local:<basename>`. Stdlib only.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import families
import modelsource
import nd_common as nd
import nd_contract
import nextstep

REVISION = re.compile(r"^[A-Za-z0-9._-]{1,128}$")
MAX_LEN_LIMIT = 67_108_864


def max_model_len(value: Any) -> int | None:
    """An integer from 1 to 67,108,864, else None (a value read back from an endpoint)."""
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value if 1 <= value <= MAX_LEN_LIMIT else None


def revision_from(source: modelsource.ModelSource, model_url: Any) -> str | None:
    """The revision named in the source, else the one `/v1/metadata` reports after the last `:` of
    `modelInfo[0].modelUrl` (`main` is a moving branch, not a pin), else None."""
    if source.kind != "hf":
        return None
    if source.revision:
        return source.revision if REVISION.fullmatch(source.revision) else None
    if isinstance(model_url, str) and model_url.count(":") >= 2:
        candidate = model_url.rsplit(":", 1)[1]
        return candidate if REVISION.fullmatch(candidate) else None
    return None


def length_from_args(inputs: dict[str, Any]) -> int | None:
    from engineargs import strip_flag

    args = nd.parse_extra_args(inputs.get("extra_args"))
    value = strip_flag(args, "--max-model-len")[1]
    if value is None:
        env = inputs.get("env") if isinstance(inputs.get("env"), dict) else {}
        value = env.get("NIM_MAX_MODEL_LEN")
    return max_model_len(int(value)) if str(value).isdigit() else None


RUNTIME_ENV = (
    "NIM_PERFORMANCE_MODE",
    "NIM_MAX_CONCURRENT_REQUESTS",
    "NIM_MODEL_PROFILE",
    "NIM_ENGINE_PRECISION",
    "NIM_ENGINE_MODEL_NAME",
)  # the only names whose value reaches the endpoint file
ENV_VALUE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/:+-]{0,127}$")
MODALITIES = {
    "llm": ["text"], "vlm": ["text", "image"], "embedding": ["text"], "reranking": ["text"],
}  # fmt: skip


def runtime_env(inputs: dict[str, Any]) -> dict[str, str]:
    """The allowlisted non-secret settings the NIM was started with, with their values."""
    env = inputs.get("env") if isinstance(inputs.get("env"), dict) else {}
    named = {
        "NIM_MODEL_PROFILE": inputs.get("model_profile"),
        "NIM_ENGINE_MODEL_NAME": inputs.get("engine_model_name"),
        "NIM_ENGINE_PRECISION": inputs.get("precision"),
    }
    found = {}
    for name in RUNTIME_ENV:
        value = named.get(name) or env.get(name)
        if isinstance(value, (str, int)) and not isinstance(value, bool) and ENV_VALUE.fullmatch(str(value)):
            found[name] = str(value)
    return found


def family_fields(state: dict[str, Any]) -> dict[str, Any]:
    """The keys every run gets, from the recorded inputs, ready facts and smoke facts."""
    inputs = nd.run_inputs(state)
    family = nextstep.family_summary(state)
    row = families.spec(family["value"], inputs)
    ready = (state.get("verify") or {}).get("ready") or {}
    smoke = (state.get("verify") or {}).get("smoke") or {}
    steps = families.smoke_steps(row, None)
    level = smoke.get("smoke_level") or ("request" if smoke else None)
    checks = smoke.get("smoke_checks")
    if checks is None and smoke:
        checks = {"text": "pass"}  # a plain chat smoke
    found: dict[str, Any] = {
        "family": family["value"],
        "family_source": family["source"],
        "profile_mode": nd_contract.profile_mode(state),
        "verified": bool(smoke) and level != "health_only" and smoke.get("verified", True) is not False,
        "gpus": nd.gpu_count(state),
        "api": row["api"],
        "request_path": smoke.get("request_path") or (steps[0]["path"] if steps and smoke else None),
        "health_path": ready.get("health_path") or row["ready_path"],
        "smoke_level": level,
        "smoke_checks": checks,
        "startup_seconds": ready.get("startup_seconds"),
        "nim_name": None if modelsource.is_model_free(inputs.get("image"), inputs) else families.nim_name_of(inputs),
        "modalities": MODALITIES.get(family["value"]),
        "runtime_env": runtime_env(inputs),
    }
    if family["value"] == "embedding":
        found["dimension"] = smoke.get("dimension")
        found["input_type_required"] = True
    return found


def fields_for(state: dict[str, Any]) -> dict[str, Any]:
    """The additive endpoint keys of a run: the family keys, plus the model-free keys of a
    model-free run."""
    found = family_fields(state)
    inputs = nd.run_inputs(state)
    if not modelsource.is_model_free(inputs.get("image"), inputs):
        return found
    try:
        source = modelsource.parse_source(inputs.get("model_path"))
    except ValueError:
        return found
    ready = (state.get("verify") or {}).get("ready") or {}
    check = ready.get("profile_check") or {}
    shown = (
        f"local:{str(source.path).rsplit('/', 1)[-1]}" if source.kind == "local" else source.canonical
    )
    served = max_model_len(ready.get("max_model_len"))
    return {
        **found,
        "model_free": True,
        "model_source": shown,
        "model_revision": revision_from(source, check.get("model_url")),
        "engine": modelsource.engine_of(inputs.get("image")),
        "engine_args": nd.parse_extra_args(inputs.get("extra_args")),
        "max_model_len": served if served is not None else length_from_args(inputs),
        "tokenizer_hint": modelsource.tokenizer_hint(source),
    }


if __name__ == "__main__":
    nd.emit(True, "library", "done", {"note": "import this module; it has no command line"})
