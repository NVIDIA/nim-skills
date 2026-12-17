# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Tests for scripts/nb_families.py: the family table, the name guess, the defaults and the caps."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import nb_common  # noqa: E402
import nb_families  # noqa: E402
import nb_perf  # noqa: E402

FIXTURES = Path(__file__).resolve().parent / "fixtures"
SKILLS = Path(__file__).resolve().parents[2]
ROW_KEYS = {
    "endpoint_type",
    "streaming",
    "uses_osl",
    "uses_salt",
    "aiperf",
    "needs_tokenizer",
    "metrics",
    "optional_metrics",
    "latency_keys",
    "key_metrics",
    "columns",
}


def test_table_has_every_family_and_key() -> None:
    assert nb_families.FAMILIES == ("llm", "vlm", "embedding", "reranking", "bionemo")
    for family in nb_families.FAMILIES:
        assert ROW_KEYS <= set(nb_families.ROWS[family]), family
    types = {f: nb_families.endpoint_type(f) for f in nb_families.FAMILIES}
    assert types == {
        "llm": "chat",
        "vlm": "chat",
        "embedding": "nim_embeddings",
        "reranking": "nim_rankings",
        "bionemo": "loadgen",
    }
    # only the chat families stream, make tokens and use a cache salt
    for family in nb_families.NON_CHAT:
        row = nb_families.row(family)
        assert not (row["streaming"] or row["uses_osl"] or row["uses_salt"]), family
    assert not nb_families.uses_aiperf("bionemo") and nb_families.uses_aiperf("embedding")
    assert nb_families.row("nonsense") is nb_families.row("llm")


def test_guess_names_golden() -> None:
    golden = json.loads((FIXTURES / "family-detection.json").read_text())
    assert golden["names"]
    for case in golden["names"]:
        assert nb_families.guess(case["text"]) == case["family"], case["text"]


def test_family_goldens_equal_the_sibling_copies() -> None:
    """The two shared goldens are byte-equal copies. A sibling folder or file that is absent skips."""
    compared = 0
    for name in ("family-detection.json", "family-requests.json"):
        mine = (FIXTURES / name).read_bytes()
        for sibling in ("nim-deploy", "nim-select", "nim-smoke-check"):
            other = SKILLS / sibling / "tests" / "fixtures" / name
            if other.is_file():
                assert other.read_bytes() == mine, f"{name} differs from the {sibling} copy"
                compared += 1
    if not compared:
        pytest.skip("no sibling skill folder has the goldens")


def test_defaults_per_family() -> None:
    llm = nb_families.defaults_for("llm")
    assert llm == {"loads": [8, 32, 128], "isl": 1024, "osl": 256}
    vlm = nb_families.defaults_for("vlm")
    assert vlm == {"loads": [2, 8, 32], "isl": 256, "osl": 128, "images_per_request": 1}
    passage = nb_families.defaults_for("embedding")
    assert passage == {
        "shape": "passage",
        "loads": [1, 4, 16],
        "items_per_request": 32,
        "isl": 512,
        "input_type": "passage",
        "truncate": "END",
    }
    query = nb_families.defaults_for("embedding", shape="query")
    assert (query["loads"], query["items_per_request"], query["isl"]) == ([1, 8, 32], 1, 32)
    rerank = nb_families.defaults_for("reranking")
    assert (rerank["loads"], rerank["passages"], rerank["passage_tokens"], rerank["query_tokens"]) == (
        [1, 4, 16],
        40,
        256,
        32,
    )
    # a BioNeMo load is the GPU count and one above
    assert nb_families.defaults_for("bionemo")["loads"] == [1, 2]
    assert nb_families.defaults_for("bionemo", gpus=4)["loads"] == [4, 5]
    assert nb_families.defaults_for("bionemo")["request_timeout_s"] == 600


def test_requests_per_run_by_family() -> None:
    assert nb_families.requests_for(1) == 40 and nb_families.requests_for(128) == 1280
    assert nb_families.requests_for(16, "embedding") == 160
    assert nb_families.requests_for(1, "bionemo") == 8 and nb_families.requests_for(4, "bionemo") == 16
    assert nb_perf.requests_for(2, "bionemo") == 8


def test_key_metrics_exist_in_the_metric_tables() -> None:
    """Every key metric is a number the family's summary writes, and has a direction."""
    for family in nb_families.FAMILIES:
        shorts = {short for short, _ in nb_families.row(family)["metrics"].values()}
        for key in nb_families.key_metrics(family):
            name = key.split("_")[0]
            assert name in shorts or name == "ips", (family, key)
            assert name in nb_families.DIRECTION
    assert nb_families.key_metrics("embedding") == ("e2e_p99", "ips_avg")
    assert nb_families.key_metrics("bionemo") == ("e2e_p50", "rps_avg")
    assert nb_families.key_metrics("llm") == ("ttft_p99", "itl_p99", "otps_avg")


def test_direction_of_a_metric_and_an_unknown_name() -> None:
    assert nb_families.lower_is_better("e2e_p99") and nb_families.lower_is_better("shed_avg")
    assert not nb_families.lower_is_better("ips_avg") and not nb_families.lower_is_better("itps_avg")
    # an unknown name reads as a latency and never raises
    assert nb_families.lower_is_better("brand_new_avg")


def test_match_defaults_are_the_legacy_values() -> None:
    assert nb_families.MATCH_DEFAULTS == {"family": "llm", "endpoint_type": "chat"}


@pytest.mark.parametrize(
    ("kwargs", "flag"),
    [
        ({"loads": [8, 257]}, "--loads"),
        ({"requests": 20_001}, "--requests"),
        ({"items_per_request": 513}, "--batch-size"),
        ({"passages": 513}, "--passages"),
        ({"request_timeout": 901}, "--request-timeout"),
        ({"image_sides": (2049,)}, "--image-width"),
    ],
)
def test_each_cap_refuses_one_value(kwargs: dict[str, object], flag: str) -> None:
    found = nb_families.cap_errors(**kwargs)  # type: ignore[arg-type]
    assert [e["code"] for e in found] == ["bad_input"] and flag in found[0]["message"]


def test_values_at_the_caps_pass() -> None:
    assert not nb_families.cap_errors(
        loads=[256],
        requests=20_000,
        items_per_request=512,
        passages=512,
        request_timeout=900,
        image_sides=(2048, None),
    )


def test_hosted_url_check() -> None:
    assert nb_common.is_hosted("https://integrate.api.nvidia.com/v1")
    assert nb_common.is_hosted("https://INTEGRATE.api.nvidia.com./v1")
    assert not nb_common.is_hosted("http://10.0.0.5:8000/v1")
    assert not nb_common.is_hosted("https://example.com/api.nvidia.com")


def test_script_prints_the_table(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as stop:
        nb_families.main(["--table"])
    out = json.loads(capsys.readouterr().out)
    assert stop.value.code == 0 and out["facts"]["caps"]["loads"] == 256
