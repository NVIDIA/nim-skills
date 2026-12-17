# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Tests for scripts/families.py: detection, the family table, the documented requests, the rule
that judges each answer and the request file. No network, no Docker, no GPU."""

from __future__ import annotations

import base64
import json
import math
import os
import re
import struct
import zlib
from pathlib import Path
from typing import Any

import families
import nd_contract
import pytest
from _testkit import FAKE_HF, FAKE_NVAPI

FIXTURES = Path(__file__).resolve().parent / "fixtures"
DETECTION = json.loads((FIXTURES / "family-detection.json").read_text())
REQUESTS = json.loads((FIXTURES / "family-requests.json").read_text())
# The golden also feeds nim-smoke-check, whose own flag is `--kind`; these keys have no input here.
SKIP_KEYS = ("record_kind",)
CATALOG = "nvcr.io/nim/meta/llama-3.1-8b-instruct:1.8"
NATIVE_EMBED = "nvcr.io/nim/nvidia/nemotron-embed:2.5"
NATIVE_RERANK = "nvcr.io/nim/nvidia/nemotron-rerank:2.5"
OPENFOLD = "nvcr.io/nim/openfold/openfold2:2.7.0"


# --- detection --------------------------------------------------------------------------------


@pytest.mark.parametrize("case", DETECTION["names"], ids=lambda case: case["text"])
def test_names_golden(case: dict[str, Any]) -> None:
    assert families.family_from_name(case["text"]) == case.get("family")


def case_inputs(case: dict[str, Any]) -> dict[str, Any]:
    """The flat run inputs a precedence case stands for: `user` and `select` both become the
    input `family` (the user wins); labels become the recorded image hint."""
    inputs: dict[str, Any] = {}
    if case.get("image"):
        inputs["image"] = case["image"]
    if (case.get("labels") or {}).get("type"):
        inputs["image_type"] = case["labels"]["type"]
    if case.get("served_id"):
        inputs["model"] = case["served_id"]
    if case.get("user") is not None:
        inputs["family"] = case["user"]
    elif case.get("select") is not None:
        inputs["family"] = case["select"]
    return inputs


@pytest.mark.parametrize("case", DETECTION["precedence"], ids=lambda case: case["id"])
def test_detect_precedence_golden(case: dict[str, Any]) -> None:
    held = [key for key in SKIP_KEYS if key in case]
    if held:
        pytest.skip(f"{case['id']}: deploy has no input for {held}")
    family, how = families.detect(case_inputs(case))
    expect = case["expect"]
    assert family == expect["family"], case["id"]
    if expect["source"] in ("user", "select"):
        assert how == "input"
        assert expect["source"] == ("user" if case.get("user") is not None else "select")
    else:
        assert how == expect["source"], case["id"]


def test_the_golden_has_a_case_for_every_branch_of_detect() -> None:
    sources = {case["expect"]["source"] for case in DETECTION["precedence"]}
    assert {"user", "select", "label", "name", "default"} <= sources


def test_protocol_native_by_label_then_name_then_default() -> None:
    assert families.protocol({"image": CATALOG, "image_protocol": "native-v1"}) == ("native-v1", "label")
    assert families.protocol({"image": NATIVE_EMBED, "image_protocol": "triton-http"}) == ("triton", "label")
    assert families.protocol({"image": NATIVE_EMBED}) == ("native-v1", "name")
    assert families.protocol({"image": "nvcr.io/nim/nvidia/nemotron-3-embed-1b:1.0"}) == ("native-v1", "name")
    assert families.protocol({"image": "nvcr.io/nim/nvidia/llama-nemotron-embed-300m-v2:1.13.0"}) == ("triton", "default")
    assert families.protocol({}) == ("triton", "default")


def test_an_unknown_family_value_reads_as_other_and_an_absent_one_as_llm() -> None:
    assert families.detect({"family": "quantum"}) == ("other", "input")
    assert families.detect({"family": "  Embedding "}) == ("embedding", "input")
    assert families.detect({}) == ("llm", "default")
    assert nd_contract.family_of({"family": "quantum", "image": NATIVE_EMBED}) == "other"


def test_nim_name_comes_from_the_hand_off_or_the_repository() -> None:
    assert families.nim_name_of({"image": OPENFOLD}) == "openfold/openfold2"
    assert families.nim_name_of({"image": OPENFOLD, "nim_name": "mit/boltz2"}) == "mit/boltz2"
    assert families.nim_name_of({"image": "images.example.com:5000/nim/mit/boltz2:1.10.0"}) == "mit/boltz2"
    assert families.nim_name_of({"image": "acme/chat:1"}) == "acme/chat"
    assert families.nim_name_of({"image": "chat:1"}) is None


# --- the table --------------------------------------------------------------------------------

VARIANTS = {
    "llm": {"image": CATALOG},
    "vlm": {"family": "vlm", "image": CATALOG},
    "embedding.native": {"image": NATIVE_EMBED},
    "embedding.triton": {"image": "nvcr.io/nim/nvidia/llama-nemotron-embed-300m-v2:1.13.0"},
    "reranking.native": {"image": NATIVE_RERANK},
    "reranking.triton": {"image": "nvcr.io/nim/nvidia/llama-nemotron-rerank-500m-v2:1.10.0"},
    "bionemo.openfold2": {"image": OPENFOLD},
    "bionemo.generic": {"image": "nvcr.io/nim/mit/diffdock:2.3"},
    "other": {"image": "nvcr.io/nim/nvidia/parakeet-ctc-1.1b-asr:1.0"},
}


def test_spec_has_every_key_for_every_family() -> None:
    keysets = {name: set(families.spec(families.detect(inputs)[0], inputs)) for name, inputs in VARIANTS.items()}
    first = next(iter(keysets.values()))
    assert all(keys == first for keys in keysets.values()), keysets
    for key in ("api", "ready_path", "models", "smoke", "smoke_timeout_s", "startup_minutes", "keys", "user",
                "shm", "ulimits", "restart", "cache_container", "weights_mode", "weights_subdir", "bind",
                "cache_mode_default", "verified", "profile", "target", "extra_mounts"):
        assert key in first
    for inputs in VARIANTS.values():
        assert families.spec(families.detect(inputs)[0], inputs)["smoke_timeout_s"] <= 420


def test_spec_llm_equals_todays_behavior() -> None:
    row = families.spec("llm", {"image": CATALOG})
    assert row["keys"] == {"required": ["NGC_API_KEY"], "any_of": [], "optional": []}
    assert (row["user"], row["restart"], row["cache_container"], row["bind"]) == (
        "host_uid_gid0", "unless-stopped", "/opt/nim/.cache", None)
    assert families.docker_plan({"image": CATALOG}) is None
    assert families.docker_plan({"image": CATALOG, "family": "vlm"}) is None
    assert families.startup_minutes({"image": CATALOG}) is None
    assert nd_contract.required_keys({"image": CATALOG}) == {"required": ["NGC_API_KEY"], "any_of": [], "optional": []}
    assert nd_contract.required_keys({"image": CATALOG, "pass_hf_token": "yes"})["optional"] == ["HF_TOKEN"]


def test_a_model_free_run_has_no_family_plan_whatever_its_family() -> None:
    free = {"image": "nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.7", "model_path": "hf://o/m"}
    assert families.docker_plan({**free, "family": "vlm"}) is None
    assert families.docker_plan({**free, "family": "embedding"}) is None  # CS: never embedding
    assert nd_contract.startup_minutes(free) == (60, "default")
    assert nd_contract.required_keys({**free, "family": "embedding"})["any_of"] == []


def test_bionemo_row_keys_match_repository_names() -> None:
    assert set(families.BIONEMO_ROWS) == {"openfold/openfold2", "mit/boltz2", "nvidia/genmol"}
    for name, row in families.BIONEMO_ROWS.items():
        assert re.fullmatch(r"[a-z0-9]+/[a-z0-9]+", name)
        family, how = families.detect({"image": f"nvcr.io/nim/{name}:1.0"})
        assert (family, how) == ("bionemo", "name"), name
        assert row["smoke"].split(".", 1)[1] in families.REQUESTS["bionemo"]
        assert families.spec("bionemo", {"image": f"nvcr.io/nim/{name}:1.0"})["row"] == name
    assert families.BIONEMO_ROWS["openfold/openfold2"]["startup_minutes"] == 45
    assert families.BIONEMO_ROWS["openfold/openfold2"]["keys"]["required"] == []


def test_unknown_bionemo_gets_the_generic_row() -> None:
    row = families.spec("bionemo", {"image": "nvcr.io/nim/mit/diffdock:2.3"})
    assert row["row"] is None and row["smoke"] is None and row["level_expected"] == "health_only"
    assert (row["startup_minutes"], row["user"], row["verified"]) == (60, "image", "docs")
    assert row["keys"] == {"required": [], "any_of": [], "optional": ["NGC_API_KEY"]}


def test_startup_minutes_rows() -> None:
    minutes = {
        "embedding.native": 30, "embedding.triton": 30, "reranking.native": 30, "reranking.triton": 30,
        "bionemo.openfold2": 45, "bionemo.generic": 60, "other": 30,
    }  # fmt: skip
    for name, expected in minutes.items():
        assert families.startup_minutes(VARIANTS[name]) == expected, name
        assert nd_contract.startup_minutes(VARIANTS[name]) == (expected, "default")
    assert nd_contract.startup_minutes({"image": "nvcr.io/nim/mit/boltz2:1.10.0"}) == (60, "default")
    assert nd_contract.startup_minutes({"image": "nvcr.io/nim/nvidia/genmol:2.0.0"}) == (30, "default")
    assert nd_contract.startup_minutes({"family": "vlm", "image": CATALOG}) == (30, "default")
    assert nd_contract.startup_minutes({"image": CATALOG}) == (None, "default")
    assert nd_contract.startup_minutes({**VARIANTS["bionemo.openfold2"], "startup_timeout_min": "90"}) == (90, "user")


def test_required_keys_rows() -> None:
    native = nd_contract.required_keys(VARIANTS["embedding.native"])
    assert native == {"required": [], "any_of": [["HF_TOKEN", "NGC_API_KEY"]], "optional": []}
    mounted = nd_contract.required_keys({**VARIANTS["embedding.native"], "weights_dir": "/data/w"})
    assert mounted == {"required": [], "any_of": [], "optional": []}
    assert nd_contract.required_keys(VARIANTS["reranking.native"])["any_of"] == [["HF_TOKEN", "NGC_API_KEY"]]
    triton = nd_contract.required_keys(VARIANTS["embedding.triton"])
    assert triton == {"required": ["NGC_API_KEY"], "any_of": [], "optional": []}
    assert nd_contract.required_keys({**VARIANTS["embedding.triton"], "pass_hf_token": "yes"})["optional"] == ["HF_TOKEN"]
    assert nd_contract.required_keys(VARIANTS["bionemo.openfold2"]) == {"required": [], "any_of": [], "optional": ["NGC_API_KEY"]}
    assert nd_contract.required_keys({"image": "nvcr.io/nim/mit/boltz2:1.10.0"})["required"] == ["NGC_API_KEY"]
    assert nd_contract.required_keys({"image": "nvcr.io/nim/nvidia/genmol:2.0.0"})["required"] == ["NGC_API_KEY"]
    assert nd_contract.required_keys(VARIANTS["bionemo.generic"])["optional"] == ["NGC_API_KEY"]


def test_every_credential_name_is_a_name_not_a_value() -> None:
    for inputs in VARIANTS.values():
        found = nd_contract.required_keys(inputs)
        names = [*found["required"], *found["optional"], *[n for group in found["any_of"] for n in group]]
        assert all(re.fullmatch(r"[A-Z][A-Z0-9_]*", name) for name in names)


# --- the documented requests ------------------------------------------------------------------


def contained(held: Any, golden: Any, where: str = "") -> None:
    """Every key the table holds equals the golden's (the golden also names a source and a rule)."""
    if isinstance(held, dict):
        assert isinstance(golden, dict), where
        for key, value in held.items():
            assert key in golden, f"{where}/{key}"
            contained(value, golden[key], f"{where}/{key}")
    else:
        assert held == golden, where


def test_requests_golden_equals_the_table() -> None:
    contained(families.REQUESTS, REQUESTS)
    assert set(REQUESTS) - {"schema", "note"} == set(families.REQUESTS)
    assert set(REQUESTS["bionemo"]) == set(families.REQUESTS["bionemo"])


def test_smoke_steps_carry_the_golden_bodies() -> None:
    embed = families.smoke_steps(families.spec("embedding", VARIANTS["embedding.native"]), "org/E")
    assert [step["step"] for step in embed] == ["embedding"]
    assert embed[0]["path"] == "/v1/embeddings" and embed[0]["body"]["model"] == "org/E"
    assert embed[0]["body"] == {**REQUESTS["embedding"]["body"], "model": "org/E"}
    rank = families.smoke_steps(families.spec("reranking", VARIANTS["reranking.native"]), "org/R")
    assert rank[0]["path"] == "/v1/ranking" and rank[0]["body"] == {**REQUESTS["reranking"]["body"], "model": "org/R"}
    bio = families.smoke_steps(families.spec("bionemo", VARIANTS["bionemo.openfold2"]), None)
    assert bio[0]["body"] == REQUESTS["bionemo"]["openfold2"]["body"] and bio[0]["timeout_s"] == 300
    assert "model" not in bio[0]["body"]
    assert families.smoke_steps(families.spec("bionemo", VARIANTS["bionemo.generic"]), None) == []
    assert families.smoke_steps(families.spec("other", VARIANTS["other"]), None) == []


def test_smoke_steps_of_a_vlm() -> None:
    row = families.spec("vlm", {"family": "vlm"})
    steps = families.smoke_steps(row, "org/V")
    assert [step["step"] for step in steps] == ["text", "image", "twin"]
    assert steps[0]["body"] == {**REQUESTS["vlm"]["text"]["body"], "model": "org/V"}
    content = steps[1]["body"]["messages"][0]["content"]
    assert [part["type"] for part in content] == REQUESTS["vlm"]["image"]["content_order"]
    assert content[0]["text"] == REQUESTS["vlm"]["image"]["prompt"] == steps[2]["body"]["messages"][0]["content"]
    assert steps[1]["body"]["max_tokens"] == 32 and steps[2]["body"]["max_tokens"] == 1
    assert [step["step"] for step in families.smoke_steps(row, "org/V", text_only=True)] == ["text"]


def test_the_planned_requests_show_shapes_and_never_the_values_of_a_request_file(tmp_path: Path) -> None:
    steps = families.smoke_steps(families.spec("vlm", {"family": "vlm"}), "org/V")
    shown = families.describe(steps)
    assert shown[1]["image_bytes"] > 100 and "body_shape" in shown[0]
    rank = families.describe(families.smoke_steps(families.spec("reranking", VARIANTS["reranking.native"]), "m"))
    assert rank[0]["body_shape"]["passages"] == "list of 3" and rank[0]["method"] == "POST"
    secret_text = "just a private sentence"
    path = tmp_path / "r.json"
    path.write_text(json.dumps({"path": "/x", "body": {"note": secret_text}}))
    request = families.check_request_file(str(path))
    given = families.describe(families.smoke_steps({}, None, request), from_file=True)
    assert given[0]["body_keys"] == ["note"] and secret_text not in json.dumps(given)


def test_png_data_url_is_a_64_square_png() -> None:
    url = families.png_data_url()
    assert url.startswith("data:image/png;base64,")
    raw = base64.b64decode(url.split(",", 1)[1])
    assert raw.startswith(b"\x89PNG\r\n\x1a\n")
    width, height = struct.unpack(">II", raw[16:24])
    assert (width, height) == (64, 64)
    with pytest.raises(ValueError):
        families.png_data_url(0)


def test_png_decodes_to_the_requested_pixels() -> None:
    """Decode, never compare bytes: the bytes of a zlib stream differ between zlib builds."""
    for size, rgb in ((64, (255, 0, 0)), (3, (1, 2, 3))):
        raw = base64.b64decode(families.png_data_url(size, rgb).split(",", 1)[1])
        pos, chunks = 8, {}
        while pos < len(raw):
            length, kind = struct.unpack(">I4s", raw[pos : pos + 8])
            data = raw[pos + 8 : pos + 8 + length]
            assert struct.unpack(">I", raw[pos + 8 + length : pos + 12 + length])[0] == zlib.crc32(kind + data)
            chunks[kind] = data
            pos += 12 + length
        assert struct.unpack(">IIBBBBB", chunks[b"IHDR"]) == (size, size, 8, 2, 0, 0, 0)
        rows = zlib.decompress(chunks[b"IDAT"])
        stride = 1 + 3 * size
        assert len(rows) == stride * size
        for line in range(size):
            assert rows[line * stride] == 0 and rows[line * stride + 1 : (line + 1) * stride] == bytes(rgb) * size


# --- judging the answers ----------------------------------------------------------------------


def judge(family_row: dict[str, Any], step: dict[str, Any], status: int, payload: Any) -> tuple[bool, dict, str]:
    return families.judge(family_row, step, status, payload)


EMBED = families.spec("embedding", VARIANTS["embedding.native"])
EMBED_STEP = families.smoke_steps(EMBED, "m")[0]
RANK = families.spec("reranking", VARIANTS["reranking.native"])
RANK_STEP = families.smoke_steps(RANK, "m")[0]


def vectors(*sizes: int) -> dict[str, Any]:
    return {"data": [{"object": "embedding", "embedding": [0.5] * n} for n in sizes]}


def test_judge_embedding() -> None:
    assert judge(EMBED, EMBED_STEP, 200, vectors(8, 8)) == (True, {"dimension": 8}, "")
    assert judge(EMBED, EMBED_STEP, 200, vectors(8))[2] == "batch_mismatch"
    assert judge(EMBED, EMBED_STEP, 200, {"data": "x"})[2] == "batch_mismatch"
    assert judge(EMBED, EMBED_STEP, 200, vectors(8, 0))[2] == "empty_embedding"
    assert judge(EMBED, EMBED_STEP, 200, vectors(8, 7))[2] == "dimension_mismatch"
    nan = vectors(2, 2)
    nan["data"][1]["embedding"][0] = math.nan
    assert judge(EMBED, EMBED_STEP, 200, nan)[2] == "empty_embedding"
    boolean = vectors(2, 2)
    boolean["data"][0]["embedding"] = [True, False]
    assert judge(EMBED, EMBED_STEP, 200, boolean)[2] == "empty_embedding"
    assert judge(EMBED, EMBED_STEP, 200, [1, 2])[2] == "bad_response"
    assert judge(EMBED, EMBED_STEP, 404, {})[2] == "wrong_route"
    assert judge(EMBED, EMBED_STEP, 405, None)[2] == "wrong_route"
    assert judge(EMBED, EMBED_STEP, 503, None)[2] == "bad_status"


def ranking(*pairs: tuple[Any, Any]) -> dict[str, Any]:
    return {"rankings": [{"index": index, "logit": logit} for index, logit in pairs]}


def test_judge_ranking() -> None:
    assert judge(RANK, RANK_STEP, 200, ranking((1, -3.4), (2, -3.7), (0, -3.8)))[0] is True
    assert judge(RANK, RANK_STEP, 200, ranking((1, 0.1), (1, 0.2), (0, 0.3)))[2] == "ranking_invalid"  # repeated index
    assert judge(RANK, RANK_STEP, 200, ranking((1, 0.1), (2, 0.2)))[2] == "ranking_invalid"  # one passage missing
    assert judge(RANK, RANK_STEP, 200, ranking((0, 0.1), (1, 0.2), (3, 0.3)))[2] == "ranking_invalid"  # not 0..n-1
    assert judge(RANK, RANK_STEP, 200, ranking((0, math.nan), (1, 0.2), (2, 0.3)))[2] == "ranking_invalid"
    assert judge(RANK, RANK_STEP, 200, ranking((0, "x"), (1, 0.2), (2, 0.3)))[2] == "ranking_invalid"
    assert judge(RANK, RANK_STEP, 200, ranking((True, 1.0), (1, 0.2), (2, 0.3)))[2] == "ranking_invalid"
    assert judge(RANK, RANK_STEP, 200, {"rankings": "x"})[2] == "ranking_invalid"


def test_judge_bionemo() -> None:
    row = families.spec("bionemo", VARIANTS["bionemo.openfold2"])
    step = families.smoke_steps(row, None)[0]
    ok = {"of2_nim_handled_error_message": "no-handled-error", "structures_in_ranked_order": [{"structure": "ATOM"}]}
    assert judge(row, step, 200, ok)[0] is True
    assert judge(row, step, 200, {**ok, "of2_nim_handled_error_message": "sequence too long"})[2] == "prediction_failed"
    assert judge(row, step, 200, {**ok, "structures_in_ranked_order": []})[2] == "prediction_empty"
    assert judge(row, step, 200, {**ok, "structures_in_ranked_order": [{}]})[2] == "prediction_empty"
    assert judge(row, step, 200, {**ok, "error": "boom"})[2] == "prediction_failed"
    assert judge(row, step, 200, {**ok, "status": "failed"})[2] == "prediction_failed"
    gen = families.spec("bionemo", {"image": "nvcr.io/nim/nvidia/genmol:2.0.0"})
    gstep = families.smoke_steps(gen, None)[0]
    good = {"status": "success", "molecules": [{"smiles": "CCO"}]}
    assert judge(gen, gstep, 200, good)[0] is True
    assert judge(gen, gstep, 200, {"status": "failed", "error": "bad mask"})[2] == "prediction_failed"
    assert judge(gen, gstep, 200, {"status": "success", "molecules": []})[2] == "prediction_empty"
    boltz = families.spec("bionemo", {"image": "nvcr.io/nim/mit/boltz2:1.10.0"})
    bstep = families.smoke_steps(boltz, None)[0]
    assert judge(boltz, bstep, 200, {"structures": [{"structure": "x"}], "confidence_scores": [0.8]})[0] is True
    assert judge(boltz, bstep, 200, {"structures": [{"structure": "x"}], "confidence_scores": []})[2] == "prediction_empty"


def test_judge_request_file_and_chat() -> None:
    step = {"step": "request_file", "method": "POST", "path": "/x", "body": {}, "timeout_s": 5}
    assert judge({}, step, 200, {"anything": 1})[0] is True
    assert judge({}, step, 200, {"status": "fail"})[2] == "prediction_failed"
    assert judge({}, step, 200, {"error": "x"})[2] == "prediction_failed"
    assert judge({}, step, 200, [])[2] == "bad_response"
    chat = {"step": "image"}
    assert judge({}, chat, 200, {"choices": [{}], "usage": {"prompt_tokens": 90}}) == (True, {"prompt_tokens": 90}, "")
    assert judge({}, chat, 200, {"choices": []})[2] == "bad_response"


# --- the request file -------------------------------------------------------------------------


def write(tmp_path: Path, data: Any, name: str = "request.json") -> str:
    path = tmp_path / name
    path.write_text(data if isinstance(data, str) else json.dumps(data))
    return str(path)


def refused(path: str) -> str:
    with pytest.raises(families.ModelInputError) as raised:
        families.check_request_file(path)
    assert raised.value.code == "request_file_invalid"
    return str(raised.value)


def test_check_request_file(tmp_path: Path) -> None:
    good = write(tmp_path, {"path": "/generate", "body": {"smiles": "CCO", "max_tokens": 64, "num_tokens": 2}, "timeout_s": 90})
    found = families.check_request_file(good)
    assert (found["path"], found["timeout_s"], found["basename"]) == ("/generate", 90, "request.json")
    assert len(found["sha256"]) == 64
    assert families.check_request_file(write(tmp_path, {"path": "/a/b", "body": {}}, "d.json"))["timeout_s"] == 120
    refused(write(tmp_path, [1, 2], "list.json"))
    refused(write(tmp_path, "{not json", "bad.json"))
    refused(write(tmp_path, {"path": "/x", "body": []}, "body.json"))
    refused(write(tmp_path, {"path": "/x", "body": {}, "timeout_s": 421}, "slow.json"))
    refused(write(tmp_path, {"path": "/x", "body": {}, "timeout_s": True}, "bool.json"))
    big = write(tmp_path, {"path": "/x", "body": {"pad": "a" * (families.MAX_REQUEST_FILE + 1)}}, "big.json")
    assert "1 MiB" in refused(big)
    refused(str(tmp_path / "missing.json"))
    refused(str(tmp_path))  # a folder is not a regular file


def test_request_file_accepts_max_tokens_and_num_tokens(tmp_path: Path) -> None:
    """The key names are never tested: `max_tokens` is a normal key (the secret test of the run
    inputs would flag it)."""
    body = {"max_tokens": 64, "num_tokens": 3, "nested": {"token_count": 1, "key_points": ["a"], "password_hint": 2}}
    assert families.check_request_file(write(tmp_path, {"path": "/x", "body": body}))["body"] == body


def test_request_file_refuses_a_credential_shaped_string_value(tmp_path: Path) -> None:
    for value in (FAKE_HF, FAKE_NVAPI, "Bearer " + "z" * 12, "AKIA" + "A" * 16, "ghp_" + "b" * 20, "glpat-" + "c" * 10, "sk-" + "d" * 20):
        message = refused(write(tmp_path, {"path": "/x", "body": {"deep": [{"v": value}]}}))
        assert value not in message and "credential" in message
    # a key NAME that looks secret is fine; only string VALUES are tested
    assert families.check_request_file(write(tmp_path, {"path": "/x", "body": {"hf_token_note": "none"}}, "ok.json"))


def test_request_file_path_regex_refuses_double_slash_and_dot_segments(tmp_path: Path) -> None:
    for route in ("//evil.example/x", "/a/../b", "/./a", "/a//b", "a/b", "/", "", "/a b", "/a?x=1", "/a#f", "http://x/y", "/a/.."):
        refused(write(tmp_path, {"path": route, "body": {}}))
    for route in ("/generate", "/biology/mit/boltz2/predict", "/v1/x.y_z-1"):
        assert families.check_request_file(write(tmp_path, {"path": route, "body": {}}, "r2.json"))["path"] == route


def test_request_file_refuses_symlink_and_non_regular(tmp_path: Path) -> None:
    real = write(tmp_path, {"path": "/x", "body": {}})
    link = tmp_path / "link.json"
    link.symlink_to(real)
    assert "regular file" in refused(str(link))
    fifo = tmp_path / "fifo"
    os.mkfifo(fifo)
    assert "regular file" in refused(str(fifo))  # never opened: a FIFO would block the reader


def test_request_file_error_never_carries_the_content(tmp_path: Path) -> None:
    sentence = "a private sentence about a patient"
    for data in ({"path": "bad path", "body": {"note": sentence}}, {"path": "/x", "body": {"note": sentence}, "timeout_s": 9999},
                 '{"path": "/x", "body": {"note": "' + sentence + '"'):
        assert sentence not in refused(write(tmp_path, data))
