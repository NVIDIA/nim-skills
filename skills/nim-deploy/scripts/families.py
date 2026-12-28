#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The NIM family table of nim-deploy: what a run needs and how to test it, per family.

One module holds every family fact, so no other script hard-codes one:

  detect(inputs)        (family, how) from the run inputs; `how` is input, label, name or default
  protocol(inputs)      native-v1 or triton, for a retriever
  spec(family, inputs)  the row of the table: ready route, keys, user, mounts, budgets, refusals
  docker_plan(inputs)   what the docker script changes for a NeMo Retriever, BioNeMo or other NIM
  refusal / runner_refusal  where a family is refused: Helm and the Operator, the nim CLI runner
  smoke_steps / judge   the documented request of each family and the rule that decides it
  check_request_file    a request file given by the user, read once and checked

A catalog LLM and a model-free run (any family) are NOT in this table: `docker_plan` returns None
for them and the docker script keeps its own logic. The functions that read a file or a folder
(`weights_problem`, `cache_warnings`, `check_request_file`) say so; the rest is pure. Stdlib only.
"""

from __future__ import annotations

import base64
import hashlib
import json
import math
import os
import re
import stat
import struct
import zlib
from pathlib import Path
from typing import Any

import modelsource
import nd_state as ns
from nd_render import ModelInputError, RenderError, flag_input

FAMILIES = ("llm", "vlm", "embedding", "reranking", "bionemo", "other")
STARTUP_DEFAULT_MINUTES = 30
GENERIC_BIONEMO_MINUTES = 60
MAX_SMOKE_TIMEOUT_S = 420

# --- detection ------------------------------------------------------------------------------
# A name is split at - _ . / and spaces; a marker is one part or several joined by `-`; a marker
# word also matches the word followed only by digits (`embed` matches `embed1`). The groups are
# tried in this order and the first hit wins. `parse` and `content-safety` are served by a chat
# engine and stay `llm`.
OTHER_FIRST = ("nvclip", "cosmos-embed")
RERANKING = ("rerank", "rerankqa", "reranker")
EMBEDDING = ("embed", "embedqa", "embedding", "bge")
BIONEMO = (
    "evo", "alphafold", "openfold", "proteinmpnn", "proteina", "rfdiffusion", "rfd4", "boltz",
    "diffdock", "msa-search", "genmol", "molmim", "esm",
)  # fmt: skip
VLM = ("vl", "vision", "cosmos-reason", "omni", "multimodal")
OTHER = (
    "asr", "tts", "nmt", "parakeet", "canary", "whisper", "magpie", "fastpitch", "hifigan",
    "chatterbox", "transcribe", "voicechat", "bnr", "audio2face", "studio-voice",
    "active-speaker", "eye-contact", "riva-translate-1", "gliner", "semantic-split", "jailbreak",
    "ocr", "paddleocr", "yolox", "tesseract", "detection", "detect", "page-elements",
    "graphic-elements", "table-structure", "body-pose", "relighting", "harmonizer", "vsr",
    "vista3d", "maisi", "flux", "image", "stable-diffusion", "trellis", "wan", "generator",
    "predict", "transfer", "alchemi", "fourcastnet", "corrdiff", "domino", "kumo", "cuopt", "mace",
    "genos", "rdt",
)  # fmt: skip
GROUPS = (
    (OTHER_FIRST, "other"),
    (RERANKING, "reranking"),
    (EMBEDDING, "embedding"),
    (BIONEMO, "bionemo"),
    (VLM, "vlm"),
    (OTHER, "other"),
)
# The value of the image label `com.nvidia.nim.type` -> family (a VLM image says `llm`: no entry).
LABEL_FAMILY = {"embedding": "embedding", "ranking": "reranking", "bionemo": "bionemo", "vlm": "vlm"}
NATIVE_V1_REPOS = (
    "nvidia/nemotron-embed",
    "nvidia/nemotron-rerank",
    "nvidia/nemotron-3-embed-1b",
    "nvidia/llama-nemotron-embed-vl-1b-v2",
)
NATIVE_PROTOCOL = "native-v1"


def _parts(text: str) -> list[str]:
    return [part for part in re.split(r"[-_./\s]+", (text or "").lower()) if part]


def _word(word: str, part: str) -> bool:
    return part == word or (word.isalpha() and part.startswith(word) and part[len(word) :].isdigit())


def _has_marker(text: str, markers: tuple[str, ...]) -> bool:
    parts = _parts(text)
    for marker in markers:
        words = marker.split("-")
        for start in range(len(parts) - len(words) + 1):
            if all(_word(w, p) for w, p in zip(words, parts[start:])):
                return True
    return False


def family_from_name(text: Any) -> str | None:
    """The family a repository path or a served id names, or None when no marker matches."""
    for markers, family in GROUPS:
        if _has_marker(str(text or ""), markers):
            return family
    return None


def repository_path(image: Any) -> str | None:
    """`nvcr.io/nim/nvidia/nemotron-embed:2.5@sha256:x` -> `nim/nvidia/nemotron-embed`."""
    if not image:
        return None
    text = str(image).split("@", 1)[0]
    first, _, rest = text.partition("/")
    if rest and ("." in first or ":" in first or first == "localhost"):
        text = rest
    head, _, leaf = text.rpartition("/")
    leaf = leaf.partition(":")[0]
    return f"{head}/{leaf}" if head else leaf


def nim_name_of(inputs: dict[str, Any]) -> str | None:
    """`ORG/NAME` of the NGC repository (`mit/boltz2`): the hand-off value, else the image path."""
    given = inputs.get("nim_name")
    if isinstance(given, str) and given:
        return given
    path = repository_path(inputs.get("image")) or ""
    path = path[4:] if path.startswith("nim/") else path
    return path if path.count("/") == 1 else None


def normalize(value: Any) -> str:
    """A value outside the six reads as `other` (a reader never crashes on a new value)."""
    text = str(value or "").strip().lower()
    return text if text in FAMILIES else "other"


def detect(inputs: dict[str, Any]) -> tuple[str, str]:
    """(family, how): the input `family` (`input`), else a model-free image (always `llm`,
    `default`: its name and labels say nothing), else the image label (`label`), else the image
    repository, then the model (`name`), else `llm` (`default`). The model is read like the image,
    without its registry and tag: `nvcr.io/nim/nvidia/nemotron-embed:2.5` names an embedding NIM."""
    if str(inputs.get("family") or "").strip():
        return normalize(inputs.get("family")), "input"
    if modelsource.is_model_free(inputs.get("image"), inputs):
        return "llm", "default"
    label = LABEL_FAMILY.get(str(inputs.get("image_type") or "").strip().lower())
    if label:
        return label, "label"
    for text in (repository_path(inputs.get("image")), repository_path(inputs.get("model"))):
        found = family_from_name(text) if text else None
        if found:
            return found, "name"
    return "llm", "default"


def protocol(inputs: dict[str, Any]) -> tuple[str, str]:
    """(`native-v1` or `triton`, how): the image label, else the repository name, else a guess."""
    label = str(inputs.get("image_protocol") or "").strip().lower()
    if label:
        return (NATIVE_PROTOCOL if label == NATIVE_PROTOCOL else "triton"), "label"
    path = repository_path(inputs.get("image")) or ""
    path = path[4:] if path.startswith("nim/") else path
    if path in NATIVE_V1_REPOS:
        return NATIVE_PROTOCOL, "name"
    return "triton", "default"


# --- the rows -------------------------------------------------------------------------------

KEY_ANY = (("HF_TOKEN", "NGC_API_KEY"),)


def _row(**change: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "api": "custom", "ready_path": "/v1/health/ready", "models": "none", "smoke": None,
        "smoke_text": "none: only the health route is tested", "level_expected": "health_only",
        "smoke_timeout_s": 120, "startup_minutes": STARTUP_DEFAULT_MINUTES,
        "keys": {"required": [], "any_of": [], "optional": []},
        "user": "host_uid_gid0", "shm": "16g", "ulimits": [], "restart": "on-failure:3",
        "cache_container": "/opt/nim/.cache", "cache_default": "~/.cache/nim",
        "weights_mode": "ro", "weights_subdir": "", "bind": "127.0.0.1", "cache_mode_default": None,
        "verified": "docs", "profile": "unknown", "target": "docker", "extra_mounts": [],
        "env": [], "output_container": None, "output_env": None, "request_verified": None,
        "docs": "",
    }  # fmt: skip
    row.update(change)
    return row


ROWS: dict[str, dict[str, Any]] = {
    "llm": _row(
        api="openai-chat", models="required", smoke_text="POST /v1/chat/completions, max_tokens 1",
        level_expected="request", startup_minutes=0, user="host_uid_gid0", restart="unless-stopped",
        bind=None, profile="listed", target="docker, helm, nim-operator", verified="run",
        keys={"required": ["NGC_API_KEY"], "any_of": [], "optional": []},
    ),
    "vlm": _row(
        api="openai-chat", models="required", smoke="vlm", level_expected="image",
        smoke_text="POST /v1/chat/completions: a text request, an image request and a text-only twin",
        smoke_timeout_s=120, restart="unless-stopped", bind=None, profile="listed",
        target="docker, helm, nim-operator", verified="run", docs="vision-language-models",
        keys={"required": ["NGC_API_KEY"], "any_of": [], "optional": []},
    ),
    "embedding.native": _row(
        api="openai-embeddings", models="required", smoke="embedding", level_expected="request",
        smoke_text="POST /v1/embeddings with input_type query", smoke_timeout_s=30,
        keys={"required": [], "any_of": [list(g) for g in KEY_ANY], "optional": []},
        user="host_uid", cache_container="/opt/cache", weights_subdir="embed", profile="none",
        verified="run", docs="nemo-retriever/embedding",
    ),
    "embedding.triton": _row(
        api="openai-embeddings", models="required", smoke="embedding", level_expected="request",
        smoke_text="POST /v1/embeddings with input_type query", smoke_timeout_s=30,
        keys={"required": ["NGC_API_KEY"], "any_of": [], "optional": []},
        profile="listed", docs="nemo-retriever",
    ),
    "reranking.native": _row(
        api="ranking", models="required", smoke="reranking", level_expected="request",
        smoke_text="POST /v1/ranking with a query and three passages", smoke_timeout_s=30,
        keys={"required": [], "any_of": [list(g) for g in KEY_ANY], "optional": []},
        user="host_uid", cache_container="/opt/cache", weights_subdir="", profile="none",
        verified="run", docs="nemo-retriever/reranking",
    ),
    "reranking.triton": _row(
        api="ranking", models="required", smoke="reranking", level_expected="request",
        smoke_text="POST /v1/ranking with a query and three passages", smoke_timeout_s=30,
        keys={"required": ["NGC_API_KEY"], "any_of": [], "optional": []},
        profile="listed", docs="nemo-retriever",
    ),
    # a BioNeMo NIM that is not in BIONEMO_ROWS: health only, the image user, a private cache
    "bionemo": _row(
        api="bionemo-rest", models="optional", startup_minutes=GENERIC_BIONEMO_MINUTES,
        keys={"required": [], "any_of": [], "optional": ["NGC_API_KEY"]},
        user="image", cache_default="~/.cache/nim/bionemo/{run}", cache_mode_default="private",
        profile="single", docs="bionemo",
    ),
    "other": _row(keys={"required": [], "any_of": [], "optional": ["NGC_API_KEY"]}),
}

# BioNeMo rows keyed by the NGC repository without `nim/`. `verified` says what each fact rests on:
# `run` for a start recorded from a real run, `docs` for a public page only. `extra_mounts` is
# empty until a start shows where the NIM keeps its weights; a row may name roles later.
BIONEMO_ROWS: dict[str, dict[str, Any]] = {
    "openfold/openfold2": {
        "smoke": "bionemo.openfold2", "smoke_timeout_s": 300, "startup_minutes": 45,
        "keys": {"required": [], "any_of": [], "optional": ["NGC_API_KEY"]}, "verified": "run",
        "smoke_text": "POST /biology/openfold/openfold2/predict-structure-from-msa-and-template "
        "with one authored sequence", "level_expected": "request", "request_verified": "run",
    },
    "mit/boltz2": {
        "smoke": "bionemo.boltz2", "smoke_timeout_s": 420, "startup_minutes": 60,
        "keys": {"required": ["NGC_API_KEY"], "any_of": [], "optional": []},
        "output_container": "/opt/nim/output", "output_env": ("NIM_OUTPUT_PATH", "/opt/nim/output"),
        "smoke_text": "POST /biology/mit/boltz2/predict with one authored sequence",
        "level_expected": "request", "request_verified": "docs",
    },
    "nvidia/genmol": {
        "smoke": "bionemo.genmol", "smoke_timeout_s": 120, "startup_minutes": 30, "shm": "2g",
        "ulimits": ["memlock=-1", "stack=67108864"],
        "keys": {"required": ["NGC_API_KEY"], "any_of": [], "optional": []},
        "smoke_text": "POST /generate with one authored masked fragment",
        "level_expected": "request", "request_verified": "docs",
    },
}  # fmt: skip
ULIMIT = re.compile(r"^(memlock|stack|nofile)=-?[0-9]+$")
ENGINE_VALUE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,127}$")
BIND_ADDRESSES = ("127.0.0.1", "0.0.0.0")  # nosec B104 - the second is an explicit user choice
CACHE_MODES = ("private", "world_writable")
DOWNLOAD_PROVIDERS = ("hf", "ngc")
PROVIDER_ENV = "NIM_ENGINE_MODEL_DOWNLOAD_PROVIDER"
IMAGE_FAILS_AS_HOST_USER = (
    "this family's image fails with a host user (recorded start: permission denied under "
    "/opt/nim/workspace)"
)


def spec(family: str, inputs: dict[str, Any] | None = None) -> dict[str, Any]:
    """The table row of `family` for these inputs, with every key of the table (see _row).

    A retriever is native or Triton by `protocol`; a BioNeMo NIM merges its row by `nim_name`.
    `keys.any_of` is dropped when `weights_dir` is set (the weights are mounted: no credential).
    The row also carries `family`, `protocol`, `protocol_how`, `nim_name` and `row` (which BioNeMo
    row was used, else None)."""
    inputs = inputs or {}
    family = normalize(family)
    how = "default"
    kind = ""
    if family in ("embedding", "reranking"):
        kind, how = protocol(inputs)
        key = f"{family}.{'native' if kind == NATIVE_PROTOCOL else 'triton'}"
    else:
        key = family
    row = json.loads(json.dumps(ROWS[key]))
    row["keys"]["any_of"] = [list(group) for group in row["keys"]["any_of"]]
    nim = nim_name_of(inputs)
    found = None
    if family == "bionemo":
        found = BIONEMO_ROWS.get(nim or "")
        if found:
            row.update(json.loads(json.dumps(found)))
            row["keys"]["any_of"] = []
    if row["keys"]["any_of"] and str(inputs.get("weights_dir") or "").strip():
        row["keys"]["any_of"] = []
    named = row["keys"]["optional"] + [name for group in row["keys"]["any_of"] for name in group]
    if ns.hf_token_wanted(inputs) and "HF_TOKEN" not in named:
        row["keys"]["optional"].append("HF_TOKEN")  # asked for by the user, so passed by name
    row.update(family=family, protocol=kind or None, protocol_how=how, nim_name=nim,
               row=nim if found else None)  # fmt: skip
    return row


# --- startup, keys --------------------------------------------------------------------------


def startup_minutes(inputs: dict[str, Any]) -> int | None:
    """The default budget of the run's family in minutes; None for a catalog LLM (it keeps the
    legacy `ready` default)."""
    family, _ = detect(inputs)
    if family == "llm":
        return None
    return int(spec(family, inputs)["startup_minutes"])


def keys(inputs: dict[str, Any]) -> dict[str, list]:
    """Credential NAMES of a family run, {required, any_of, optional}; never values."""
    family, _ = detect(inputs)
    found = spec(family, inputs)["keys"]
    return {name: list(found.get(name) or []) for name in ("required", "any_of", "optional")}


# --- the docker plan ------------------------------------------------------------------------


def _bind(inputs: dict[str, Any], row: dict[str, Any]) -> str | None:
    value = str(inputs.get("bind_address") or "").strip()
    if not value:
        return row["bind"]
    if value not in BIND_ADDRESSES:
        raise RenderError("bind_address must be 127.0.0.1 or 0.0.0.0")
    return value


LLM_IGNORED = ("engine_model_name", "precision", "weights_dir", "output_dir", "download_provider", "cache_mode")


def legacy_bind(inputs: dict[str, Any]) -> str | None:
    """The bind address of a run that has no family plan (a catalog LLM or VLM, a model-free run):
    None (every interface, as before) unless the user set `bind_address`. Raises RenderError."""
    value = str(inputs.get("bind_address") or "").strip()
    if not value:
        return None
    if value not in BIND_ADDRESSES:
        raise RenderError("bind_address must be 127.0.0.1 or 0.0.0.0")
    return value


def ignored_inputs(inputs: dict[str, Any]) -> list[str]:
    """One warning for each input that is set but that the plan of this run does not use: the
    inputs of a non-LLM family on a run that renders the chat start (llm, vlm, model-free), and
    `output_dir` on a family that has no output folder. Never silent: the user asked for it."""
    family, _ = detect(inputs)
    free = modelsource.is_model_free(inputs.get("image"), inputs)
    if family in ("llm", "vlm") or free:
        kind = "model-free" if free else f"{family}"
        names = [key for key in LLM_IGNORED if str(inputs.get(key) or "").strip()]
        hint = "" if free else (
            "; if this is not a chat NIM, set family=embedding, reranking, bionemo or other")
        return [f"{key} is ignored for a {kind} NIM: nothing in the start uses it{hint}" for key in names]
    row = spec(family, inputs)
    if str(inputs.get("output_dir") or "").strip() and not row["output_container"]:
        return [f"output_dir is ignored for a {family} NIM: it has no output folder"]
    return []


def _engine_env(inputs: dict[str, Any], row: dict[str, Any]) -> list[tuple[str, str]]:
    env: list[tuple[str, str]] = []
    for key, variable in (("engine_model_name", "NIM_ENGINE_MODEL_NAME"), ("precision", "NIM_ENGINE_PRECISION")):
        value = inputs.get(key)
        if value in (None, ""):
            continue
        if not isinstance(value, str) or not ENGINE_VALUE.fullmatch(value):
            raise RenderError(f"{key} must look like nvidia/Nemotron-3.5-Embed-1B-BF16 (letters, digits, . _ / -)")
        env.append((variable, value))
    provider = inputs.get("download_provider")
    if provider not in (None, ""):
        if provider not in DOWNLOAD_PROVIDERS:
            raise RenderError("download_provider must be hf or ngc")
        env.append((PROVIDER_ENV, str(provider)))
    pair = row.get("output_env")
    if pair and str(inputs.get("output_dir") or "").strip():
        env.append((str(pair[0]), str(pair[1])))
    return env


def docker_plan(inputs: dict[str, Any]) -> dict[str, Any] | None:
    """What the docker script takes from the family table, or None for a catalog LLM, a catalog
    VLM and every model-free run (the script keeps its own logic for them).

    Keys: family, spec, user_flag (the text after `-u`, or None), shm, ulimits, env (list of
    (NAME, value)), restart, bind (an address or None), cache_container, cache_default,
    mkdir_mode (None or `0777`), keys, roles (the extra mounts: {role, container, input, mode}),
    warnings. Raises RenderError for an input the table refuses."""
    family, _ = detect(inputs)
    if family in ("llm", "vlm") or modelsource.is_model_free(inputs.get("image"), inputs):
        return None
    row = spec(family, inputs)
    warnings: list[str] = []
    user = row["user"]
    user_flag: str | None
    if str(inputs.get("run_as_host_user", "")).strip():
        if flag_input(inputs, "run_as_host_user", True):
            user, user_flag = "host_uid_gid0", '"$(id -u):0"'
            if row["user"] == "image":
                warnings.append(IMAGE_FAILS_AS_HOST_USER)
        else:
            user, user_flag = "image", None
    else:
        user_flag = {"host_uid_gid0": '"$(id -u):0"', "host_uid": '"$(id -u)"', "image": None}[user]
    mode = str(inputs.get("cache_mode") or row["cache_mode_default"] or "private")
    if mode not in CACHE_MODES:
        raise RenderError("cache_mode must be private or world_writable")
    world = str(inputs.get("cache_mode") or "") == "world_writable"
    bind = _bind(inputs, row)
    if bind == "0.0.0.0":  # nosec B104
        warnings.append("published on every interface: this API has no authentication")
    ulimits = list(row["ulimits"])
    for item in ulimits:
        if not ULIMIT.fullmatch(item):
            raise RenderError(f"ulimit {item!r} is not memlock=N, stack=N or nofile=N")
    roles: list[dict[str, str]] = []
    if str(inputs.get("weights_dir") or "").strip():
        roles.append({"role": "weights", "container": "/model", "input": "weights_dir",
                      "mode": row["weights_mode"]})  # fmt: skip
    if str(inputs.get("output_dir") or "").strip() and row["output_container"]:
        roles.append({"role": "output", "container": row["output_container"], "input": "output_dir",
                      "mode": "rw"})  # fmt: skip
    for extra in row["extra_mounts"]:
        if str(inputs.get(extra["input"]) or "").strip():
            roles.append({**extra, "mode": extra.get("mode", "rw")})
    if world:
        warnings.append(
            "this NIM runs as its own user, not yours: its cache folder is created writable by "
            "every local user; it holds only this NIM's files"
        )
    run = str(inputs.get("run_id") or "run")
    return {
        "family": family,
        "spec": row,
        "user": user,
        "user_flag": user_flag,
        "shm": row["shm"],
        "ulimits": ulimits,
        "env": _engine_env(inputs, row),
        "restart": row["restart"],
        "bind": bind,
        "cache_container": row["cache_container"],
        "cache_default": str(row["cache_default"]).replace("{run}", run),
        "mkdir_mode": "0777" if world else None,
        "keys": row["keys"],
        "roles": roles,
        "warnings": warnings,
    }


def refusal(family: str, target: str, how: str) -> tuple[str, str, str] | None:
    """(code, message, fix) when Helm or the NIM Operator is not supported for the family, else
    None. `other` is refused only when the family was told (`input`, `select`, `label`): a guess
    from the name alone gives a warning, not a refusal (see `guess_warning`)."""
    if target not in ("helm", "nim-operator") or family in ("llm", "vlm"):
        return None
    if family == "other" and how not in ("input", "label"):
        return None
    article = "an" if family[0] in "aeiou" else "a"
    wrong = (
        f" If the {how} gave the wrong family, set family=llm (or vlm) and render again."
        if how in ("name", "label") else ""
    )
    if target == "helm":
        return (
            "helm_chart_not_supported",
            f"the nim-llm chart values do not fit {article} {family} NIM",
            "Use Docker (the verified path for this family), or the NIM's own chart from its "
            "docs; it needs a /model mount and the NIM's own settings that this chart lacks." + wrong,
        )
    return (
        "family_target_unsupported",
        f"the NIM Operator path was not verified for the {family} family",
        "Use Docker, or ask the platform team for the NIM's own manifest; the Operator path "
        "would need the /model mount and the NIM's own settings rendered." + wrong,
    )


PLAN_RUNNER = "docker"  # the one runner whose script renders `docker_plan`
RUNNER_LABELS = {"nimcli": "the nim CLI runner"}


def runner_label(runner: str) -> str:
    return RUNNER_LABELS.get(runner, f"the {runner} runner")


def runner_refusal(family: str, runner: str, how: str) -> tuple[str, str, str] | None:
    """(code, message, fix) when the runner of a run on the docker target cannot start the family,
    else None.

    Only the docker runner renders `docker_plan` (the bind address 127.0.0.1, the user, the weights
    and output mounts, the restart policy, the engine variables). The nim CLI runner starts
    `nim run MODEL -p PORT`, which publishes on every address and passes none of them, and the API
    of a NeMo Retriever, BioNeMo or other NIM has no authentication. The rule is that of `refusal`:
    `other` is refused only when the family was told (`input`, `label`); a guess from the name
    gives the warning of `runner_note` in the approval summary."""
    if runner == PLAN_RUNNER or family in ("llm", "vlm"):
        return None
    if family == "other" and how not in ("input", "label"):
        return None
    article = "an" if family[0] in "aeiou" else "a"
    wrong = (
        f" If the {how} gave the wrong family, set family=llm (or vlm) and render again."
        if how in ("name", "label") else ""
    )
    return (
        "family_runner_unsupported",
        f"{runner_label(runner)} cannot start {article} {family} NIM: it passes none of the start flags "
        "this family needs, and it publishes the API on every interface although this API has no "
        "authentication",
        "Use the docker runner: add --set runner=docker to nimdeploy.py new, or run nimdeploy.py set RUN "
        "runner=docker on an existing run, and render again. It publishes on 127.0.0.1 only and passes "
        "the user, the mounts and the restart policy this family needs." + wrong,
    )


def runner_note(runner: str) -> str:
    """The approval-summary warning for a run whose runner does not render the family plan (a
    vision-language NIM, or an `other` NIM guessed from its name, that `runner_refusal` let through)."""
    return f"{runner_label(runner)} passes no bind address, -u, --shm-size or --restart; use the docker runner to set them"


def guess_warning(family: str, how: str) -> str | None:
    if family == "other" and how == "name":
        return "family guessed from the name: Helm and the Operator were not refused"
    return None


# --- host checks (read-only) ----------------------------------------------------------------


def weights_problem(path: str, subdir: str = "") -> tuple[tuple[str, str] | None, list[str], int]:
    """Check a folder of model files that is mounted at `/model`: ((code, message) or None,
    warnings, number of files). Walks it with `modelsource.check_model_folder` but DROPS its
    `local_model_no_config` result: a retriever folder has no root `config.json` (the embedding
    layout is `W/embed/config.json`). Keeps `local_model_symlink_escape`, `local_model_too_large`
    and `local_model_not_regular`; a folder that is missing is `retriever_weights_missing` and one
    with no file `retriever_weights_empty`. A missing expected `subdir` is a warning."""
    found, files, _ = modelsource.check_model_folder(path)
    if found is not None and found[0] == "local_model_missing":
        message = f"{path} is not a folder on this host"
        return ("retriever_weights_missing", message), [], 0
    if found is not None and found[0] != "local_model_no_config":
        return found, [], files
    if files == 0:
        return ("retriever_weights_empty", f"{path} holds no file"), [], 0
    notes: list[str] = []
    if subdir and not os.path.isdir(os.path.join(os.path.realpath(path), subdir)):
        notes.append(f"{path} has no {subdir}/ folder: the embedding NIM reads its files from there")
    return None, notes, files


def cache_warnings(inputs: dict[str, Any], plan: dict[str, Any] | None = None) -> list[str]:
    """Warnings, never errors, about a cache folder of a family whose image runs as its own user:
    the NIM may be unable to write there. Reads only the owner and mode of an existing folder."""
    plan = plan if plan is not None else docker_plan(inputs)
    if not plan or plan["user"] != "image":
        return []
    found: list[str] = []
    who = str(inputs.get("image_user") or "").strip()
    folder = os.path.expanduser(str(inputs.get("cache_dir") or plan["cache_default"]))
    if not who:
        found.append("the image user is not known: cannot tell if the NIM can write to its cache folder")
    elif not who.isdigit():
        found.append(f"the image runs as the user {modelsource_clip(who)}: the owner of the cache "
                     "folder was not compared")  # fmt: skip
    elif who == "0":
        found.append("the image runs as root: files owned by root will appear in the cache folder")
    else:
        try:
            info = os.stat(folder)
        except OSError:
            return found + [
                "this NIM runs as its own user; the cache folder is created for you and may not "
                "be writable by it (a permission error at start means so)"
            ]
        if info.st_uid != int(who) and not info.st_mode & stat.S_IWOTH:
            found.append(
                f"the cache folder is owned by user {info.st_uid}, the image runs as {who}, and the "
                "folder is not writable by everyone: cannot tell if the NIM can write here"
            )
    return found


def modelsource_clip(text: str) -> str:
    return "".join(c for c in text if c.isprintable())[:40]


# --- the documented requests ----------------------------------------------------------------
# A copy of tests/fixtures/family-requests.json (the test compares them).
REQUESTS: dict[str, Any] = {
    "embedding": {
        "api": "openai-embeddings", "method": "POST", "path": "/v1/embeddings", "timeout_s": 30,
        "body": {"input": ["hello world", "a second passage"], "input_type": "query",
                 "model": "MODEL", "truncate": "END"},
    },
    "reranking": {
        "api": "ranking", "method": "POST", "path": "/v1/ranking", "timeout_s": 30,
        "body": {"model": "MODEL", "query": {"text": "Which animal barks?"},
                 "passages": [{"text": "The moon orbits the Earth."},
                              {"text": "A dog barks at strangers."},
                              {"text": "Bananas are yellow."}], "truncate": "END"},
    },
    "bionemo": {
        "openfold2": {
            "api": "bionemo-rest", "method": "POST", "timeout_s": 300,
            "path": "/biology/openfold/openfold2/predict-structure-from-msa-and-template",
            "body": {"selected_models": [1],
                     "sequence": "MKEELLKRAEELLKKAEELIKKAEELLRKAEELAKKAEELLKRAEELLKKAEELLKKASR"},
        },
        "boltz2": {
            "api": "bionemo-rest", "method": "POST", "timeout_s": 420,
            "path": "/biology/mit/boltz2/predict",
            "body": {"diffusion_samples": 1, "output_format": "mmcif",
                     "polymers": [{"id": "A", "molecule_type": "protein",
                                   "sequence": "MKEELLKRAEELLKKAEELIKKAEELLRKAEELAKKAEELLKRAEELLKKAEELLKKASR"}],
                     "recycling_steps": 1, "sampling_steps": 10, "step_scale": 1.638},
        },
        "genmol": {
            "api": "bionemo-rest", "method": "POST", "timeout_s": 120, "path": "/generate",
            "body": {"noise": 1.0, "num_molecules": 10, "scoring": "QED",
                     "smiles": "CC(=O)Nc1ccccc1.[*{12-12}]", "temperature": 1.0},
        },
    },
    "vlm": {
        "api": "openai-chat", "timeout_s": 120,
        "text": {"method": "POST", "path": "/v1/chat/completions",
                 "body": {"max_tokens": 1, "messages": [{"content": "Reply with OK.", "role": "user"}],
                          "model": "MODEL"}},
        "image": {"method": "POST", "path": "/v1/chat/completions", "max_tokens": 32,
                  "prompt": "What is the main color of this image? Answer with one word.",
                  "content_order": ["text", "image_url"],
                  "image": {"kind": "solid_png", "rgb": [255, 0, 0], "size": 64}},
        "twin": {"max_tokens": 1,
                 "prompt": "What is the main color of this image? Answer with one word."},
    },
}  # fmt: skip


def png_data_url(size: int = 64, rgb: tuple[int, int, int] = (255, 0, 0)) -> str:
    """A solid-colour PNG of `size` x `size` pixels as a data URL (zlib and struct, no files)."""
    if not (isinstance(size, int) and 1 <= size <= 512):
        raise ValueError("size must be a whole number from 1 to 512")
    row = b"\x00" + bytes(rgb) * size

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(row * size, 9)) + chunk(b"IEND", b"")
    return "data:image/png;base64," + base64.b64encode(png).decode()


def _filled(body: Any, model: str | None) -> Any:
    """A copy of a request body with the placeholder MODEL replaced by the served id."""
    if isinstance(body, dict):
        return {key: _filled(value, model) for key, value in body.items()}
    if isinstance(body, list):
        return [_filled(value, model) for value in body]
    return model if body == "MODEL" and model else body


def request_key(row: dict[str, Any]) -> str | None:
    """The key into REQUESTS of the row's smoke request, `family` or `family.name`."""
    return row.get("smoke")


def smoke_steps(
    row: dict[str, Any],
    model: str | None,
    request_file: dict[str, Any] | None = None,
    text_only: bool = False,
) -> list[dict[str, Any]]:
    """The ordered requests of a smoke: dicts {step, method, path, body, timeout_s}. `step` is
    `request_file`, `chat`, `embedding`, `ranking`, `predict`, or `text`, `image`, `twin` for a
    VLM. An empty list means that no request is known (a health-only result)."""
    if request_file is not None:
        return [{"step": "request_file", "method": "POST", "path": request_file["path"],
                 "body": request_file["body"], "timeout_s": request_file["timeout_s"]}]  # fmt: skip
    key = request_key(row)
    family = row.get("family")
    if family == "llm":
        text = REQUESTS["vlm"]["text"]
        return [{"step": "chat", "method": "POST", "path": text["path"],
                 "body": _filled(text["body"], model), "timeout_s": 120}]  # fmt: skip
    if family == "vlm":
        spec_ = REQUESTS["vlm"]
        text = spec_["text"]
        steps = [{"step": "text", "method": "POST", "path": text["path"],
                  "body": _filled(text["body"], model), "timeout_s": spec_["timeout_s"]}]  # fmt: skip
        if text_only:
            return steps
        image, twin = spec_["image"], spec_["twin"]
        content = [
            {"type": "text", "text": image["prompt"]},
            {"type": "image_url", "image_url": {"url": png_data_url(
                image["image"]["size"], tuple(image["image"]["rgb"]))}},
        ]  # fmt: skip
        steps.append({"step": "image", "method": "POST", "path": image["path"],
                      "body": {"model": model or "MODEL", "max_tokens": image["max_tokens"],
                               "messages": [{"role": "user", "content": content}]},
                      "timeout_s": spec_["timeout_s"]})  # fmt: skip
        steps.append({"step": "twin", "method": "POST", "path": image["path"],
                      "body": {"model": model or "MODEL", "max_tokens": twin["max_tokens"],
                               "messages": [{"role": "user", "content": twin["prompt"]}]},
                      "timeout_s": spec_["timeout_s"]})  # fmt: skip
        return steps
    if not key:
        return []
    request = REQUESTS[key.split(".")[0]]
    if "." in key:
        request = request[key.split(".", 1)[1]]
    step = {"embedding": "embedding", "reranking": "ranking"}.get(key, "predict")
    return [{"step": step, "method": request["method"], "path": request["path"],
             "body": _filled(request["body"], model),
             "timeout_s": min(int(request["timeout_s"]), MAX_SMOKE_TIMEOUT_S)}]  # fmt: skip


def describe(steps: list[dict[str, Any]], from_file: bool = False) -> list[dict[str, Any]]:
    """The planned requests for `smoke --dry-run`: method, path, the shape of the body, the size
    of an image and the timeout. A body from a request file shows its key names only."""
    shown = []
    for step in steps:
        body = step["body"] if isinstance(step["body"], dict) else {}
        item: dict[str, Any] = {"step": step["step"], "method": step["method"], "path": step["path"],
                                "timeout_s": step["timeout_s"]}  # fmt: skip
        if from_file:
            item["body_keys"] = sorted(str(key) for key in body)
        else:
            item["body_shape"] = {str(key): _shape(value) for key, value in sorted(body.items())}
            image = _image_bytes(body)
            if image:
                item["image_bytes"] = image
        shown.append(item)
    return shown


def _shape(value: Any) -> str:
    if isinstance(value, list):
        return f"list of {len(value)}"
    if isinstance(value, dict):
        return "object"
    if isinstance(value, str):
        return "text"
    return "number"


def _image_bytes(body: dict[str, Any]) -> int | None:
    for message in body.get("messages") or []:
        content = message.get("content") if isinstance(message, dict) else None
        for part in content if isinstance(content, list) else []:
            url = (part.get("image_url") or {}).get("url") if isinstance(part, dict) else None
            if isinstance(url, str) and url.startswith("data:image/png;base64,"):
                return len(base64.b64decode(url.split(",", 1)[1]))
    return None


# --- judging an answer ----------------------------------------------------------------------


def _finite(value: Any) -> bool:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:  # an integer too large for a float is not a usable number
        return False


def judge(row: dict[str, Any], step: dict[str, Any], status: int, payload: Any) -> tuple[bool, dict[str, Any], str]:
    """(ok, facts, reason) for the answer to one step. Never keeps a payload: the facts hold
    counts, a dimension and short names only."""
    name = step["step"]
    if status in (404, 405):
        return False, {"status": status}, "wrong_route"
    if status != 200:
        return False, {"status": status}, "bad_status"
    if name in ("text", "image", "twin", "chat"):
        return _judge_chat(payload)
    if name == "request_file" and payload is None:
        # the user's route may answer plain text or a PDB file (the reader keeps status 200 and
        # no payload): HTTP 200 is all that is known, and the facts and a warning say so
        return True, {"answer": "not_json"}, ""
    if not isinstance(payload, dict):
        return False, {"status": status}, "bad_response"
    if name == "embedding":
        return _judge_embedding(step, payload)
    if name == "ranking":
        return _judge_ranking(step, payload)
    if name == "request_file":
        return _judge_generic(payload)
    return _judge_predict(row, payload)


def _judge_chat(payload: Any) -> tuple[bool, dict[str, Any], str]:
    choices = payload.get("choices") if isinstance(payload, dict) else None
    usage = payload.get("usage") if isinstance(payload, dict) else None
    tokens = usage.get("prompt_tokens") if isinstance(usage, dict) else None
    facts: dict[str, Any] = {}
    if isinstance(tokens, int) and not isinstance(tokens, bool):
        facts["prompt_tokens"] = tokens
    if isinstance(choices, list) and choices:
        return True, facts, ""
    return False, facts, "bad_response"


def _judge_embedding(step: dict[str, Any], payload: dict[str, Any]) -> tuple[bool, dict[str, Any], str]:
    data = payload.get("data")
    wanted = len(step["body"].get("input") or [])
    if not isinstance(data, list) or len(data) != wanted:
        return False, {"returned": len(data) if isinstance(data, list) else None}, "batch_mismatch"
    sizes = set()
    for item in data:
        vector = item.get("embedding") if isinstance(item, dict) else None
        if not isinstance(vector, list) or not vector or not all(_finite(x) for x in vector):
            return False, {}, "empty_embedding"
        sizes.add(len(vector))
    if len(sizes) != 1:
        return False, {}, "dimension_mismatch"
    return True, {"dimension": sizes.pop()}, ""


def _judge_ranking(step: dict[str, Any], payload: dict[str, Any]) -> tuple[bool, dict[str, Any], str]:
    ranks = payload.get("rankings")
    wanted = len(step["body"].get("passages") or [])
    if not isinstance(ranks, list) or len(ranks) != wanted:
        return False, {}, "ranking_invalid"
    seen = []
    for item in ranks:
        index = item.get("index") if isinstance(item, dict) else None
        if isinstance(index, bool) or not isinstance(index, int) or not _finite(item.get("logit")):
            return False, {}, "ranking_invalid"
        seen.append(index)
    if sorted(seen) != list(range(wanted)):
        return False, {}, "ranking_invalid"
    return True, {"passages": wanted}, ""


def _handled(payload: dict[str, Any]) -> str:
    """A reason when a BioNeMo body reports its own failure on HTTP 200, else an empty string."""
    status = payload.get("status")
    if isinstance(status, str) and status.lower() in ("failed", "fail", "error"):
        return "prediction_failed"
    if payload.get("error"):
        return "prediction_failed"
    note = payload.get("of2_nim_handled_error_message")
    if isinstance(note, str) and note not in ("", "no-handled-error"):
        return "prediction_failed"
    return ""


def _judge_generic(payload: dict[str, Any]) -> tuple[bool, dict[str, Any], str]:
    reason = _handled(payload)
    return (not reason), {}, reason


def _judge_predict(row: dict[str, Any], payload: dict[str, Any]) -> tuple[bool, dict[str, Any], str]:
    reason = _handled(payload)
    if reason:
        return False, {}, reason
    key = request_key(row) or ""
    if key == "bionemo.openfold2":
        items = payload.get("structures_in_ranked_order")
        first = items[0] if isinstance(items, list) and items else None
        ok = isinstance(first, dict) and bool(first.get("structure"))
    elif key == "bionemo.boltz2":
        items = payload.get("structures")
        scores = payload.get("confidence_scores")
        first = items[0] if isinstance(items, list) and items else None
        ok = (isinstance(first, dict) and bool(first.get("structure"))
              and isinstance(scores, list) and len(scores) == 1 and _finite(scores[0]))  # fmt: skip
    elif key == "bionemo.genmol":
        items = payload.get("molecules")
        first = items[0] if isinstance(items, list) and items else None
        ok = payload.get("status") == "success" and isinstance(first, dict) and bool(first.get("smiles"))
    else:
        ok = True
    return (ok, {}, "") if ok else (False, {}, "prediction_empty")


# --- the request file -----------------------------------------------------------------------

CREDENTIAL_SHAPES = re.compile(
    r"(?<![A-Za-z0-9])(?:nvapi-|glpat-|hf_[A-Za-z0-9]{8,}|ghp_[A-Za-z0-9]{8,}|sk-[A-Za-z0-9_-]{8,})"
    r"|AKIA[0-9A-Z]{16}|(?i:(?:^|[\s:=\"'])bearer\s+[A-Za-z0-9._~+/=-]{8,})"
)
ROUTE = re.compile(r"^/[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*$")
MAX_REQUEST_FILE = 1 << 20


def _fail(message: str) -> ModelInputError:
    return ModelInputError(
        "request_file_invalid", message,
        "Fix the file: a JSON object {\"path\": \"/route\", \"body\": {...}, \"timeout_s\": 120}; "
        "its content is never printed",
    )  # fmt: skip


MAX_BODY_DEPTH = 32


def _non_standard(literal: str) -> Any:
    """`json.loads(parse_constant=...)`: NaN, Infinity and -Infinity are not JSON."""
    raise ValueError(literal)


def _looks_like_credential(text: str) -> bool:
    return bool(CREDENTIAL_SHAPES.search(text) or _secret_value(text))


def _string_values(node: Any) -> list[str]:
    """Every string VALUE under `node` (key names are tested by the caller: only the top-level
    ones are printed), walked with an explicit stack so that no depth hides a value. Raises
    ModelInputError for a body nested deeper than MAX_BODY_DEPTH levels or holding a number that
    is not finite (`1e999`): such a body is refused before anything is sent."""
    found: list[str] = []
    stack: list[tuple[Any, int]] = [(node, 0)]
    while stack:
        item, depth = stack.pop()
        if isinstance(item, str):
            found.append(item)
        elif isinstance(item, float) and not math.isfinite(item):
            raise _fail("the body holds a number that is not finite")
        elif isinstance(item, (dict, list)):
            if depth >= MAX_BODY_DEPTH:
                raise _fail(f"the body is nested deeper than {MAX_BODY_DEPTH} levels")
            children = item.values() if isinstance(item, dict) else item
            stack.extend((child, depth + 1) for child in children)
    return found


def check_request_file(path: str) -> dict[str, Any]:
    """Read a request file ONCE and check it (reads the file): a regular file (no link) of at most
    1 MiB holding {"path", "body", "timeout_s"}; the path matches `ROUTE` with no `.` or `..`
    segment; neither the route, a top-level key (the dry run prints both) nor any STRING value
    looks like a credential (`max_tokens` is a normal key); no number is NaN or infinite;
    `timeout_s` is a number from 1 to 420. Returns {path, body, timeout_s,
    basename, sha256}. Raises ModelInputError `request_file_invalid`; its text never carries the
    file's content."""
    try:
        info = os.lstat(path)
    except OSError:
        raise _fail("the request file cannot be read") from None
    if not stat.S_ISREG(info.st_mode):
        raise _fail("the request file is not a regular file (a link or a device is refused)")
    if info.st_size > MAX_REQUEST_FILE:
        raise _fail("the request file is larger than 1 MiB")
    try:
        # never follow a link that appeared after the check above; a FIFO must not block the open
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        descriptor = os.open(path, flags)
        with os.fdopen(descriptor, "rb") as handle:
            opened = os.fstat(handle.fileno())
            if not stat.S_ISREG(opened.st_mode):
                raise _fail("the request file is not a regular file (a link or a device is refused)")
            raw = handle.read(MAX_REQUEST_FILE + 1)
    except OSError:
        raise _fail("the request file cannot be read") from None
    if len(raw) > MAX_REQUEST_FILE:
        raise _fail("the request file is larger than 1 MiB")
    try:
        data = json.loads(raw.decode("utf-8"), parse_constant=_non_standard)
    except (ValueError, UnicodeDecodeError):
        raise _fail("the request file is not JSON") from None
    except (RecursionError, MemoryError):  # a file of 100,000 '[' is under 1 MiB
        raise _fail("the request file is nested too deeply to read") from None
    if not isinstance(data, dict):
        raise _fail("the request file is not a JSON object")
    route, body, timeout = data.get("path"), data.get("body"), data.get("timeout_s", 120)
    if not isinstance(route, str) or not ROUTE.fullmatch(route) or {".", ".."} & set(route.split("/")):
        raise _fail("path must be a route like /generate (letters, digits, . _ -; no `.` or `..`)")
    if not isinstance(body, dict):
        raise _fail("body must be a JSON object")
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not (1 <= timeout <= MAX_SMOKE_TIMEOUT_S):
        raise _fail(f"timeout_s must be a number from 1 to {MAX_SMOKE_TIMEOUT_S}")
    if _looks_like_credential(route) or any(_looks_like_credential(str(key)) for key in body):
        raise _fail("the route or a key of the body looks like a credential; credentials are never sent from a file")
    if any(_looks_like_credential(text) for text in _string_values(body)):
        raise _fail("a value in the body looks like a credential; credentials are never sent from a file")
    return {"path": route, "body": body, "timeout_s": timeout,
            "basename": modelsource_clip(os.path.basename(path)),
            "sha256": hashlib.sha256(raw).hexdigest()}  # fmt: skip


def _secret_value(text: str) -> bool:
    import nd_state

    return bool(nd_state.SECRET_VALUE.search(text))
