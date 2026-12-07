#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The model-free keys of the endpoint file, as one pure function of the run state.

`fields_for(state)` returns only the additive keys (the base keys and the schema string
`nim-deploy/endpoint-v1` belong to the code that writes the endpoint file; one line there,
`data.update(endpoint_extras.fields_for(state))`, adds these). No key holds an environment value,
a credential or the container-side `root` path of `/v1/models`. The host path of a local model
folder never leaves the run: the source is written as `local:<basename>`. Branch 2 extends this
function for the other families. Stdlib only.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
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


def fields_for(state: dict[str, Any]) -> dict[str, Any]:
    """The model-free keys of the endpoint file; an empty dict for any other run."""
    inputs = nd.run_inputs(state)
    if not modelsource.is_model_free(inputs.get("image"), inputs):
        return {}
    try:
        source = modelsource.parse_source(inputs.get("model_path"))
    except ValueError:
        return {}
    ready = (state.get("verify") or {}).get("ready") or {}
    check = ready.get("profile_check") or {}
    family = nextstep.family_summary(state)
    shown = (
        f"local:{str(source.path).rsplit('/', 1)[-1]}" if source.kind == "local" else source.canonical
    )
    served = max_model_len(ready.get("max_model_len"))
    return {
        "family": family["value"],
        "family_source": family["source"],
        "profile_mode": nd_contract.profile_mode(state),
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
