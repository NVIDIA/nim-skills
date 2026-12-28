# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""An embedding, reranking or BioNeMo NIM may be handed off without a pinned profile.

nim-select records `profile_mode` `automatic` for these NIMs when their image publishes no profile,
or one only (a pinned id that a newer image does not know would fail the start). Any other catalog
hand-off keeps its pin (tests/test_pin_and_select_guards.py), so the exception is narrow: the family
must be one of the three and the repository of the image must name the same family. The family is a
claim of a file that is hostile input: a file cannot unpin a chat image by calling it an embedding NIM.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import handoff
import nd_common as nd
import nd_contract
import pytest
from _testkit import TESTS
from _testkit import runs_home as runs_home

pytestmark = pytest.mark.usefixtures("runs_home")


def golden(name: str) -> dict[str, Any]:
    return json.loads((TESTS / "fixtures" / name).read_text())


NATIVE = golden("select-embedding-native.json")  # nemotron-embed: automatic, no profile
BIONEMO = golden("select-bionemo-openfold2.json")  # openfold2: automatic, no profile
EMBED_1X = golden("select-embedding-1x.json")  # llama-nemotron-embed-300m-v2: pinned
RERANK_1X = golden("select-rerank-1x.json")  # llama-nemotron-rerank-500m-v2: pinned
VLM = golden("select-vlm.json")  # a VLM: pinned
CHAT = golden("select-host.json")  # llama-3.1-8b-instruct: pinned, no family keys
NO_PIN = ("automatic", "args")


def select_file(tmp_path: Path, base: dict[str, Any], drop: tuple[str, ...] = (), **change: Any) -> str:
    data = copy.deepcopy(base)
    for key in drop:
        data["handoff"].pop(key, None)
    data["handoff"].update(change)
    path = tmp_path / "select.json"
    path.write_text(json.dumps(data))
    return str(path)


def checked(path: str) -> None:
    handoff.check_select(path, json.loads(Path(path).read_text()))


def refused(path: str) -> handoff.HandoffError:
    with pytest.raises(handoff.HandoffError) as raised:
        checked(path)
    return raised.value


def record_of(path: str) -> dict[str, Any]:
    return handoff.build([path], "docker", "docker", {}).record["profile"]


# --- what is accepted -------------------------------------------------------------------------


@pytest.mark.parametrize("base", [NATIVE, BIONEMO], ids=["embedding", "bionemo"])
def test_a_select_of_a_nim_that_publishes_no_profile_is_accepted_without_one(tmp_path: Path, base: dict[str, Any]) -> None:
    path = select_file(tmp_path, base)
    assert base["handoff"]["model_profile"] is None and base["handoff"]["profile_mode"] == "automatic"
    checked(path)
    profile = record_of(path)
    assert profile["mode"] == "automatic" and profile["id"] is None
    assert not nd_contract.pin_required({"handoff": {"profile": profile}})


@pytest.mark.parametrize("base", [EMBED_1X, RERANK_1X], ids=["embedding", "reranking"])
def test_a_select_of_a_nim_with_one_profile_may_say_automatic_and_keeps_the_profile(
    tmp_path: Path, base: dict[str, Any]
) -> None:
    path = select_file(tmp_path, base, profile_mode="automatic")
    checked(path)
    profile = record_of(path)
    assert profile["mode"] == "automatic" and profile["id"] == base["handoff"]["model_profile"]
    assert not nd_contract.pin_required({"handoff": {"profile": profile}})


@pytest.mark.parametrize("base", [EMBED_1X, RERANK_1X, VLM, CHAT], ids=["embedding", "reranking", "vlm", "chat"])
def test_a_pinned_select_of_any_family_is_accepted_and_stays_pinned(tmp_path: Path, base: dict[str, Any]) -> None:
    path = select_file(tmp_path, base)
    checked(path)
    profile = record_of(path)
    assert profile["mode"] == "pinned" and profile["id"] == base["handoff"]["model_profile"]
    assert nd_contract.pin_required({"handoff": {"profile": profile}})


# --- what is refused: a claim of the file that its image does not bear out -------------------------


@pytest.mark.parametrize("family", ["embedding", "reranking", "bionemo"])
@pytest.mark.parametrize("mode", NO_PIN)
def test_a_file_cannot_unpin_a_chat_image_by_claiming_a_family_without_a_pin(
    tmp_path: Path, family: str, mode: str
) -> None:
    claim = {"family": family, "family_source": "name", "profile_mode": mode}
    path = select_file(tmp_path, CHAT, drop=("model_profile",), **claim)
    error = refused(path)
    assert (error.code, error.exit_code) == ("select_no_profile", nd.EXIT_PRECONDITION)
    with pytest.raises(handoff.HandoffError) as raised:  # the same through the whole build
        handoff.build([path], "docker", "docker", {})
    assert raised.value.code == "select_no_profile"


@pytest.mark.parametrize("family", ["embedding", "reranking", "bionemo"])
def test_nor_can_a_file_that_keeps_its_profile_switch_the_pin_off(tmp_path: Path, family: str) -> None:
    path = select_file(tmp_path, CHAT, family=family, family_source="name", profile_mode="automatic")
    error = refused(path)
    assert (error.code, error.exit_code) == ("handoff_invalid", nd.EXIT_INPUT) and "profile_mode" in str(error)


@pytest.mark.parametrize(
    ("base", "family"),
    [(NATIVE, "reranking"), (NATIVE, "bionemo"), (BIONEMO, "embedding"), (BIONEMO, "reranking")],
)
def test_the_image_must_name_the_family_the_file_claims(tmp_path: Path, base: dict[str, Any], family: str) -> None:
    assert refused(select_file(tmp_path, base, family=family)).code == "select_no_profile"


def test_an_image_whose_name_says_nothing_is_not_taken_on_the_claim_alone(tmp_path: Path) -> None:
    path = select_file(tmp_path, NATIVE, image="images.example.com/acme/textvec:1")
    assert refused(path).code == "select_no_profile"
    checked(select_file(tmp_path, EMBED_1X, image="images.example.com/acme/textvec:1"))  # pinned: fine


@pytest.mark.parametrize("family", ["llm", "vlm", "other", "quantum", "", None, 7])
def test_no_other_family_may_go_without_a_pin(tmp_path: Path, family: Any) -> None:
    path = select_file(tmp_path, NATIVE, family=family)  # the image says embedding, the claim does not
    assert refused(path).code == "select_no_profile"


def test_may_skip_pin_reads_the_family_and_the_image_not_the_mode() -> None:
    embed = NATIVE["handoff"]
    assert handoff.may_skip_pin(embed)
    assert handoff.may_skip_pin({**embed, "profile_mode": "pinned"})
    assert handoff.may_skip_pin({**embed, "image": "registry.example.com:5000/nim/nvidia/nemotron-embed:2.5"})
    assert not handoff.may_skip_pin({**embed, "family": "llm"})
    assert not handoff.may_skip_pin({**embed, "image": CHAT["handoff"]["image"]})
    assert not handoff.may_skip_pin({**embed, "image": None})
    assert not handoff.may_skip_pin({"profile_mode": "automatic"})
    assert handoff.may_skip_pin({"model_free": True})
    assert not handoff.may_skip_pin({"model_free": "true"})  # only a real true counts
