#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The requests and the judges of the kinds that do not serve chat: `import nsc_families as nfam`.

Pure: no request is sent, no file is read. The checks that send them are in
nsc_family_checks.py; the records that hold the documented request of each NIM are in
family_features.json (nsc_features.load_family_table).

  embed_body, rank_body, bio_body      the request of a check, from the record's documented body
  judge_embedding, judge_ranking       a documented answer: the reason it breaks, or None
  judge_bio                            the answer of a BioNeMo NIM, by the record's `expect`
  cosine, finite_numbers               small numeric helpers
  is_zero_vector                       an all-zero vector: it has no direction
  EMBED_TRIPLES, RANK_SETS, ...        the authored texts of the checks (public, written here)
  FAMILY_FIELDS, NEVER_SEND            the request fields each route may carry

Stdlib only. Run directly, it prints a notice: it has no command of its own.
Exit codes: 0 ok, 2 bad input.
"""

from __future__ import annotations

import copy
import math
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nsc_common as nsc

MODEL_PLACEHOLDER = "MODEL"  # in a record's body: the served id read from /v1/models
EMBED_PATH = "/v1/embeddings"
RANK_PATH = "/v1/ranking"
# The only top-level fields a request to these routes may carry (the documented request bodies).
# A BioNeMo route has no list here: its fields are the top-level keys of the record's own
# documented body, fixed when the table loads.
FAMILY_FIELDS: dict[str, frozenset[str]] = {
    EMBED_PATH: frozenset({"model", "input", "input_type", "modality", "embedding_type",
                           "encoding_format", "dimensions", "truncate"}),
    RANK_PATH: frozenset({"model", "query", "passages", "truncate"}),
}
# Never sent to any family route: an identifier we have no use for, and image-size settings.
NEVER_SEND = frozenset({"user", "longest_edge", "image_longest_edge", "nvext"})
MAX_INPUTS = 32  # texts of one embedding request, a bound far below any documented limit

# --- the authored texts of the checks --------------------------------------------------------
# (query, the passage that answers it, a passage about something else). Written for this skill;
# the contrast is large, because the check is a sanity check of the behavior, not a quality score.
EMBED_TRIPLES: tuple[tuple[str, str, str], ...] = (
    ("What is the capital of France?",
     "Paris is the capital and largest city of France.",
     "Bananas are rich in potassium and grow in warm climates."),
    ("How do plants make food from sunlight?",
     "Plants make food from sunlight in a process called photosynthesis.",
     "The stock exchange closes at four o'clock in the afternoon."),
    ("Which animal barks at strangers?",
     "A dog barks at strangers to warn its owner.",
     "The moon orbits the Earth about once a month."),
)
EMBED_BATCH_TEXTS = ("The first sentence.", "A second, different sentence.", "Third and last.")
# After the record's own golden request (relevant index in the record), two more sets with a
# larger contrast: (query, passages, index of the passage that answers the query).
RANK_SETS: tuple[tuple[str, tuple[str, ...], int], ...] = (
    ("Which city is the capital of France?",
     ("Paris is the capital of France.", "The Pacific is the largest ocean on Earth.",
      "Honey is made by bees.", "Mount Everest is the tallest mountain above sea level."), 0),
    ("What do bees make?",
     ("Granite is a hard igneous rock.", "Bees make honey from the nectar of flowers.",
      "The train to the coast leaves at noon.", "A triangle has three sides."), 1),
)
RANK_BATCH_QUERY = "Which of these is a fruit?"
RANK_BATCH_PASSAGES = (
    "An apple is a fruit that grows on trees.", "A hammer is a tool for driving nails.",
    "The river runs north to the sea.", "A violin has four strings.",
    "Rain fell on the town all night.", "The library opens at nine.",
    "Steel is made from iron and carbon.", "The bus stops outside the school.",
)
MIN_TRIPLES_WON = 2  # of 3 triples (or 3 sets): one coin toss must not decide a hand-over


# --- requests ----------------------------------------------------------------------------------


def _body(record: Mapping[str, Any]) -> dict[str, Any]:
    body = record.get("request")
    if not isinstance(body, Mapping):
        raise ValueError(f"record {record.get('id')!r} has no documented request")
    return copy.deepcopy(dict(body))


def embed_body(record: Mapping[str, Any], model: str, texts: Sequence[str],
               input_type: str) -> dict[str, Any]:
    """The embedding request of the record's documented body for `texts` and `input_type`."""
    if not 1 <= len(texts) <= MAX_INPUTS:
        raise ValueError(f"an embedding request takes 1 to {MAX_INPUTS} texts")
    body = _body(record)
    body.update(model=model, input=list(texts), input_type=input_type)
    return body


def rank_body(record: Mapping[str, Any], model: str, query: str,
              passages: Sequence[str]) -> dict[str, Any]:
    """The ranking request of the record's documented body for a query and its passages."""
    if not passages:
        raise ValueError("a ranking request needs a passage")
    body = _body(record)
    body.update(model=model, query={"text": query}, passages=[{"text": text} for text in passages])
    return body


def golden_rank_body(record: Mapping[str, Any], model: str) -> dict[str, Any]:
    """The record's documented ranking request as it is, with the served id."""
    body = _body(record)
    body["model"] = model
    return body


def golden_embed_body(record: Mapping[str, Any], model: str) -> dict[str, Any]:
    """The record's documented embedding request as it is, with the served id."""
    body = _body(record)
    body["model"] = model
    return body


def bio_body(record: Mapping[str, Any]) -> dict[str, Any]:
    """The documented request of a BioNeMo record, as it is: it names no model."""
    return _body(record)


# --- numbers -----------------------------------------------------------------------------------


MAX_MAGNITUDE = 1e100  # a number beyond this is not a vector value or a logit; its square fits


def is_number(value: Any) -> bool:
    """A finite int or float of a magnitude below MAX_MAGNITUDE. The bound also keeps an integer
    too large for a float (a hostile answer) from raising OverflowError in math.isfinite or in
    cosine: such a value is not a number here."""
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and abs(value) < MAX_MAGNITUDE)


def finite_numbers(value: Any) -> bool:
    """A non-empty list of finite numbers (a vector)."""
    return isinstance(value, list) and bool(value) and all(is_number(item) for item in value)


def cosine(left: Sequence[float], right: Sequence[float]) -> float:
    """The cosine of two vectors of one length; 0.0 when either has no length."""
    dot = sum(a * b for a, b in zip(left, right))
    norm = math.sqrt(sum(a * a for a in left)) * math.sqrt(sum(b * b for b in right))
    return dot / norm if norm else 0.0


def is_zero_vector(vector: Sequence[float]) -> bool:
    """Whether a vector has no length: every number is 0, or so small that its square is 0.0 in
    a float. Such a vector has no direction, so no cosine says anything about it (cosine gives
    0.0), and it says nothing about the text it came back for."""
    return math.sqrt(sum(a * a for a in vector)) == 0.0


# --- judges ------------------------------------------------------------------------------------


def judge_embedding(payload: Any, count: int) -> tuple[str | None, str, list[list[float]]]:
    """(reason, message, vectors) of an answer to `count` inputs. reason None: the answer is as
    documented: one item per input, each a non-empty list of finite numbers under `embedding`
    that are not all zero (a zero vector has no direction), one length, `index` 0, 1, 2 ... when
    it is there. Else bad_response_shape, batch_mismatch (the count, the index or the length) or
    empty_embedding (empty, not finite numbers, or all zeros)."""
    data = payload.get("data") if isinstance(payload, Mapping) else None
    if not isinstance(data, list):
        return "bad_response_shape", 'the body has no "data" list of embeddings', []
    if len(data) != count:
        return "batch_mismatch", f"{len(data)} embeddings for {count} inputs", []
    vectors: list[list[float]] = []
    for number, item in enumerate(data):
        if not isinstance(item, Mapping):
            return "bad_response_shape", f"data[{number}] is not an object", []
        vector = item.get("embedding")
        if not finite_numbers(vector):
            return "empty_embedding", (f"data[{number}].embedding is empty or not a list of "
                                       "finite numbers"), []
        if is_zero_vector(vector):
            return "empty_embedding", (f"data[{number}].embedding is all zeros, which says "
                                       "nothing about the text"), []
        if item.get("index") not in (None, number):
            return "batch_mismatch", f"data[{number}].index is not {number}", []
        vectors.append(vector)
    if len({len(vector) for vector in vectors}) > 1:
        return "batch_mismatch", "the embeddings have different lengths", []
    return None, "", vectors


def judge_ranking(payload: Any, count: int, count_reason: str = "ranking_invalid"
                  ) -> tuple[str | None, str, list[tuple[int, float]]]:
    """(reason, message, ranking) of an answer to `count` passages. The ranking is the list of
    (passage index, logit) sorted by logit, highest first: the client sorts, as the docs do not
    guarantee an order. reason None: one item per passage, every index 0..count-1 once, every
    logit a finite number. Else `count_reason` for a wrong count, ranking_invalid for the rest,
    bad_response_shape for a body without a `rankings` list."""
    items = payload.get("rankings") if isinstance(payload, Mapping) else None
    if not isinstance(items, list):
        return "bad_response_shape", 'the body has no "rankings" list', []
    if len(items) != count:
        return count_reason, f"{len(items)} rankings for {count} passages", []
    found: list[tuple[int, float]] = []
    for number, item in enumerate(items):
        index = item.get("index") if isinstance(item, Mapping) else None
        logit = item.get("logit") if isinstance(item, Mapping) else None
        if not isinstance(index, int) or isinstance(index, bool) or not 0 <= index < count:
            return "ranking_invalid", f"rankings[{number}].index is not 0 to {count - 1}", []
        if not is_number(logit):
            return "ranking_invalid", f"rankings[{number}].logit is not a finite number", []
        found.append((index, float(logit)))
    if len({index for index, _ in found}) != count:
        return "ranking_invalid", "an index is repeated or missing", []
    return None, "", sorted(found, key=lambda pair: (-pair[1], pair[0]))


def at_path(payload: Any, path: str) -> Any:
    """The value at a dotted path of keys and list positions ("structures.0.structure"); None
    when a step is not there."""
    value = payload
    for step in path.split("."):
        if isinstance(value, Mapping):
            value = value.get(step)
        elif isinstance(value, list) and step.isdigit() and int(step) < len(value):
            value = value[int(step)]
        else:
            return None
    return value


def judge_bio(record: Mapping[str, Any], status: int, payload: Any) -> tuple[str | None, str]:
    """(reason, message) of the HTTP 200 answer of a BioNeMo NIM, by the record's `expect`;
    reason None: it is as documented. A body with status failed (or fail) or a non-empty error
    is prediction_failed whatever the HTTP status says; so is a documented ok_field with another
    value. A missing ok_field, or a required text, list or number that is missing, empty or not
    a finite number is prediction_empty. A body that is not an object is bad_response_shape."""
    if status != 200:
        return "http_error", f"HTTP {status}"
    if not isinstance(payload, Mapping):
        return "bad_response_shape", "the body is not a JSON object"
    error = payload.get("error")
    if payload.get("status") in ("failed", "fail") or (error not in (None, "", [], {})):
        return "prediction_failed", "the NIM answered 200 with a failure marker (status or error)"
    expect = record.get("expect") or {}
    for name, wanted in (expect.get("ok_field") or {}).items():
        if name not in payload:
            return "prediction_empty", f"{name} is missing from the answer"
        if payload[name] != wanted:
            return "prediction_failed", f"{name} is not {wanted!r}"
    for path in expect.get("required") or []:
        value = at_path(payload, path)
        if not (isinstance(value, (str, list, dict)) and value):
            return "prediction_empty", f"{path} is missing or empty"
    for path in expect.get("numbers") or []:
        if not is_number(at_path(payload, path)):
            return "prediction_empty", f"{path} is missing or not a finite number"
    return None, ""


def main(argv: list[str] | None = None) -> None:
    parser = nsc.JsonArgumentParser(
        description="The requests and judges of the non-chat kinds of nim-smoke-check; import "
        "it, do not run it.",
        epilog="Example: python3 scripts/nsc_families.py --help",
    )
    parser.parse_args(argv)
    nsc.emit(True, "library", "done", {"note": "import this module; it has no command of its own"})


if __name__ == "__main__":
    main()
