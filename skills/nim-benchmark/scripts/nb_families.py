#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""nb_families: the one table of NIM families, with the caps and the pure helpers around it.

A family says which API a NIM serves, so which load fits it and which numbers mean something:
  llm, vlm   chat completions, streaming: first-token time, token gaps, tokens per second.
  embedding  NeMo Retriever /v1/embeddings through AIPerf: latency, inputs per second.
  reranking  NeMo Retriever /v1/ranking through AIPerf: latency, passages per second.
  bionemo    a BioNeMo REST NIM, loaded by the small closed-loop client of nb_loadgen.py.
Nothing else in the skill hard-codes a family fact. `guess(text)` reads a family from a name only,
so a plan for a chat NIM is refused when the name plainly belongs to another family.
Run it to print the table: python3 scripts/nb_families.py --table.
Exit codes: 0 ok, 2 bad input. Never prompts. Stdlib only.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from nb_common import ContractParser, emit, error

FAMILIES = ("llm", "vlm", "embedding", "reranking", "bionemo")
NON_CHAT = ("embedding", "reranking", "bionemo")
CHAT = ("llm", "vlm")
DEFAULT_FAMILY = "llm"

# AIPerf export key -> (short name, lower is better)
CHAT_METRICS = {
    "time_to_first_token": ("ttft", True),
    "inter_token_latency": ("itl", True),
    "request_latency": ("e2e", True),
    "output_token_throughput": ("otps", False),
    "request_throughput": ("rps", False),
}
# A non-streaming endpoint that makes no tokens has no first-token or output-token metrics.
RETRIEVAL_METRICS = {
    "request_latency": ("e2e", True),
    "request_throughput": ("rps", False),
    "input_token_throughput": ("itps", False),
}
LOADGEN_METRICS = {
    "request_latency": ("e2e", True),
    "request_throughput": ("rps", False),
    "shed_count": ("shed", True),
}
# the direction of every short name the skill knows; an unknown name reads as a latency (lower)
DIRECTION = {
    "ttft": True,
    "itl": True,
    "e2e": True,
    "shed": True,
    "otps": False,
    "rps": False,
    "itps": False,
    "ips": False,
}
UNKNOWN_DIRECTION = True

ROWS: dict[str, dict[str, Any]] = {
    "llm": {
        "endpoint_type": "chat",
        "streaming": True,
        "uses_osl": True,
        "uses_salt": True,
        "aiperf": True,
        "needs_tokenizer": True,
        "metrics": CHAT_METRICS,
        "optional_metrics": (),
        "latency_keys": ("time_to_first_token", "inter_token_latency", "request_latency"),
        "key_metrics": ("ttft_p99", "itl_p99", "otps_avg"),
        "columns": "chat",
        "default_loads": (8, 32, 128),
        "default_isl": 1024,
        "default_osl": 256,
    },
    "vlm": {
        "endpoint_type": "chat",
        "streaming": True,
        "uses_osl": True,
        "uses_salt": True,
        "aiperf": True,
        "needs_tokenizer": True,
        "metrics": CHAT_METRICS,
        "optional_metrics": (),
        "latency_keys": ("time_to_first_token", "inter_token_latency", "request_latency"),
        "key_metrics": ("ttft_p99", "itl_p99", "otps_avg"),
        "columns": "chat",
        "default_loads": (2, 8, 32),
        "default_isl": 256,
        "default_osl": 128,
        "default_images": 1,
    },
    "embedding": {
        "endpoint_type": "nim_embeddings",
        "streaming": False,
        "uses_osl": False,
        "uses_salt": False,
        "aiperf": True,
        "needs_tokenizer": True,
        "metrics": RETRIEVAL_METRICS,
        "optional_metrics": ("input_token_throughput",),
        "latency_keys": ("request_latency",),
        "key_metrics": ("e2e_p99", "ips_avg"),
        "columns": "retrieval",
        "default_shape": "passage",
        "shapes": {
            "passage": {"loads": (1, 4, 16), "items_per_request": 32, "isl": 512},
            "query": {"loads": (1, 8, 32), "items_per_request": 1, "isl": 32},
        },
        "default_truncate": "END",
    },
    "reranking": {
        "endpoint_type": "nim_rankings",
        "streaming": False,
        "uses_osl": False,
        "uses_salt": False,
        "aiperf": True,
        "needs_tokenizer": True,
        "metrics": RETRIEVAL_METRICS,
        "optional_metrics": ("input_token_throughput",),
        "latency_keys": ("request_latency",),
        "key_metrics": ("e2e_p99", "ips_avg"),
        "columns": "retrieval",
        "default_loads": (1, 4, 16),
        "default_passages": 40,
        "default_passage_tokens": 256,
        "default_query_tokens": 32,
        "default_truncate": "END",
    },
    "bionemo": {
        "endpoint_type": "loadgen",
        "streaming": False,
        "uses_osl": False,
        "uses_salt": False,
        "aiperf": False,
        "needs_tokenizer": False,
        "metrics": LOADGEN_METRICS,
        "optional_metrics": (),
        "latency_keys": ("request_latency",),
        "key_metrics": ("e2e_p50", "rps_avg"),
        "columns": "bionemo",
        "default_gpus": 1,
        "default_request_timeout_s": 600,
        "warmup_requests": 1,
    },
}

# An approved plan covers what it says, so a mistake must not be able to start 100,000 threads.
MAX_LOAD = 256
MAX_REQUESTS = 20_000
MAX_REPEATS = 20  # for the families that are new; a chat run keeps its old, uncapped --repeats
MAX_ITEMS_PER_REQUEST = 512
MAX_PASSAGES = 512
MAX_REQUEST_TIMEOUT_S = 900
MAX_IMAGE_SIDE = 2048
MAX_REQUEST_FILE_BYTES = 1024 * 1024
MAX_REQUEST_FILE_BODIES = 20

# a field that an old plan or manifest does not have compares as its legacy value
MATCH_DEFAULTS = {"family": "llm", "endpoint_type": "chat"}

# name table (the same markers as the other skills; the golden file family-detection.json pins it)
OTHER_FIRST = ("nvclip", "cosmos-embed")
RERANKING_MARKERS = ("rerank", "rerankqa", "reranker")
EMBEDDING_MARKERS = ("embed", "embedqa", "embedding", "bge")
BIONEMO_MARKERS = (
    "evo", "alphafold", "openfold", "proteinmpnn", "proteina", "rfdiffusion", "rfd4", "boltz",
    "diffdock", "msa-search", "genmol", "molmim", "esm",
)  # fmt: skip
VLM_MARKERS = ("vl", "vision", "cosmos-reason", "omni", "multimodal")
OTHER_MARKERS = (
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
    (RERANKING_MARKERS, "reranking"),
    (EMBEDDING_MARKERS, "embedding"),
    (BIONEMO_MARKERS, "bionemo"),
    (VLM_MARKERS, "vlm"),
    (OTHER_MARKERS, "other"),
)


def row(family: str) -> dict[str, Any]:
    """The table row of a family; an unknown name reads as the chat default."""
    return ROWS.get(family, ROWS[DEFAULT_FAMILY])


def name_parts(text: str) -> list[str]:
    return [part for part in re.split(r"[-_./\s]+", (text or "").lower()) if part]


def word_matches(word: str, part: str) -> bool:
    """A marker word matches the same word, or the word followed only by digits (`evo2`)."""
    return part == word or (word.isalpha() and part.startswith(word) and part[len(word) :].isdigit())


def marker_in(text: str, markers: tuple[str, ...]) -> bool:
    parts = name_parts(text)
    for marker in markers:
        words = marker.split("-")
        for start in range(len(parts) - len(words) + 1):
            if all(word_matches(w, p) for w, p in zip(words, parts[start:], strict=False)):
                return True
    return False


def guess(text: str) -> str | None:
    """The family a name tells (`other` for speech, vision and the like), or None."""
    for markers, family in GROUPS:
        if marker_in(text, markers):
            return family
    return None


def endpoint_type(family: str) -> str:
    return str(row(family)["endpoint_type"])


def key_metrics(family: str) -> tuple[str, ...]:
    """The short names that decide a load's speed verdict."""
    return tuple(row(family)["key_metrics"])


def lower_is_better(short_name: str) -> bool:
    """Whether a smaller value of a metric is better. An unknown name reads as a latency."""
    return DIRECTION.get(short_name.split("_")[0], UNKNOWN_DIRECTION)


def is_chat(family: str) -> bool:
    return family in CHAT


def uses_aiperf(family: str) -> bool:
    return bool(row(family)["aiperf"])


def defaults_for(
    family: str, *, shape: str | None = None, gpus: int | None = None
) -> dict[str, Any]:
    """The workload a family gets when the user typed nothing: loads, lengths, images."""
    entry = row(family)
    if family == "embedding":
        chosen = shape or entry["default_shape"]
        spec = entry["shapes"][chosen]
        return {
            "shape": chosen,
            "loads": list(spec["loads"]),
            "items_per_request": spec["items_per_request"],
            "isl": spec["isl"],
            "input_type": chosen,
            "truncate": entry["default_truncate"],
        }
    if family == "reranking":
        return {
            "loads": list(entry["default_loads"]),
            "passages": entry["default_passages"],
            "passage_tokens": entry["default_passage_tokens"],
            "query_tokens": entry["default_query_tokens"],
            "truncate": entry["default_truncate"],
        }
    if family == "bionemo":
        count = gpus or entry["default_gpus"]
        return {
            "loads": [count, count + 1],
            "gpus": count,
            "request_timeout_s": entry["default_request_timeout_s"],
            "warmup_requests": entry["warmup_requests"],
        }
    out = {
        "loads": list(entry["default_loads"]),
        "isl": entry["default_isl"],
        "osl": entry["default_osl"],
    }
    if "default_images" in entry:
        out["images_per_request"] = entry["default_images"]
    return out


def requests_for(load: int, family: str = DEFAULT_FAMILY) -> int:
    """Requests per run: ten per concurrent slot and at least 40; BioNeMo is slow, so 4 per slot, 8."""
    if family == "bionemo":
        return max(8, 4 * load)
    return max(40, 10 * load)


def cap_errors(
    *,
    loads: list[int] | None = None,
    requests: int | None = None,
    repeats: int | None = None,
    items_per_request: int | None = None,
    passages: int | None = None,
    request_timeout: float | None = None,
    image_sides: tuple[int | None, ...] = (),
) -> list[dict[str, str]]:
    """The caps of an approved plan. One error per value over its limit."""
    found: list[dict[str, str]] = []

    def over(flag: str, value: float | None, limit: float, what: str) -> None:
        if value is not None and value > limit:
            found.append(
                error(
                    "bad_input",
                    f"{flag} {value:g} is above the limit of {limit:g} {what}",
                    f"Use {flag} at most {limit:g}",
                )
            )

    over("--loads", max(loads) if loads else None, MAX_LOAD, "concurrent requests")
    over("--requests", requests, MAX_REQUESTS, "requests per run")
    over("--repeats", repeats, MAX_REPEATS, "runs per load")
    over("--batch-size", items_per_request, MAX_ITEMS_PER_REQUEST, "inputs per request")
    over("--passages", passages, MAX_PASSAGES, "passages per request")
    over("--request-timeout", request_timeout, MAX_REQUEST_TIMEOUT_S, "seconds")
    for side in image_sides:
        over("--image-width and --image-height", side, MAX_IMAGE_SIDE, "pixels")
    return found


def main(argv: list[str] | None = None) -> None:
    parser = ContractParser(
        description="The family table of nim-benchmark. Run it to print the table.",
        epilog="Example: python3 scripts/nb_families.py --table",
    )
    parser.add_argument("--table", action="store_true", help="print the families and the caps")
    parser.parse_args(argv)
    emit(
        True,
        "table",
        "done",
        {
            "families": {
                name: {
                    "endpoint_type": ROWS[name]["endpoint_type"],
                    "key_metrics": list(ROWS[name]["key_metrics"]),
                }
                for name in FAMILIES
            },
            "caps": {
                "loads": MAX_LOAD,
                "requests": MAX_REQUESTS,
                "items_per_request": MAX_ITEMS_PER_REQUEST,
                "passages": MAX_PASSAGES,
                "request_timeout_s": MAX_REQUEST_TIMEOUT_S,
                "image_side": MAX_IMAGE_SIDE,
            },
        },
    )


if __name__ == "__main__":
    main()
