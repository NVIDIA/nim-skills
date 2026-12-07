# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The NIM families (embedding, reranking, BioNeMo, vision-language) in nim-select: the family and
the support and pull signals of resolve, select and fit; the no-profile state of a NIM whose
metadata NGC does not publish; the hand-off keys; and the goldens (the whole select.json of five
requests on the 8 x H100 NVL host, rebuilt from the recorded NGC answers; nim-deploy holds
byte-equal copies, skipped when that skill is absent). Offline: NGC is a local fake."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import families
import fit
import listing
import nimselect
import pytest
from ns_testkit import (
    LIGHTNING_ID,
    TESTS,
    boltz2_routes,
    cosmos_routes,
    embed_1x_routes,
    embed_routes,
    fixture,
    fixture_json,
    lightning_routes,
    openfold2_routes,
    rerank_1x_routes,
    rerank_routes,
    run_cli,
    serve,
    set_ngc_base,
    vlm_routes,
)

ENV = fixture("env-host.json")
GOLDEN_DIR = TESTS / "fixtures" / "family"
DEPLOY_FIXTURES = TESTS.parents[1] / "nim-deploy" / "tests" / "fixtures"
EMBED_MODEL = "nvidia/Nemotron-3.5-Embed-1B-BF16"
# golden file -> (route builder, the arguments of its request); nim-deploy keeps the same names
GOLDEN_RUNS = {
    "select-embedding-native.json": (
        embed_routes, ["select", "nvidia/nemotron-embed", "--engine-model-name", EMBED_MODEL, "--precision", "fp16"],
    ),
    "select-embedding-1x.json": (embed_1x_routes, ["select", "nvidia/llama-nemotron-embed-300m-v2"]),
    "select-rerank-1x.json": (rerank_1x_routes, ["select", "nvidia/llama-nemotron-rerank-500m-v2"]),
    "select-bionemo-openfold2.json": (openfold2_routes, ["select", "openfold/openfold2"]),
    "select-vlm.json": (vlm_routes, ["select", "nvidia/nemotron-nano-12b-v2-vl"]),
}  # fmt: skip


def write_env(tmp_path: Path, env: dict[str, Any]) -> str:
    path = tmp_path / "env.json"
    path.write_text(json.dumps(env), encoding="utf-8")
    return str(path)


def host_env(*groups: dict[str, Any]) -> dict[str, Any]:
    """The 8 x H100 NVL host with its GPU groups replaced by `groups` (each a change to the one
    group of the fixture)."""
    env = copy.deepcopy(json.loads(ENV.read_text(encoding="utf-8")))
    base = env["groups"][0]
    env["groups"] = [{**copy.deepcopy(base), **group} for group in groups] or env["groups"]
    return env


def run(
    routes: dict[str, Any], command: str, model: str, *args: str, env_file: str | None = None
) -> tuple[int, dict[str, Any], list[str]]:
    """`nimselect.py COMMAND MODEL ARGS` against `routes`; (exit code, payload, NGC requests)."""
    with serve(routes) as ngc:
        code, payload = run_cli(
            "nimselect.py", command, model, *args,
            *(() if command == "resolve" else ("--env", env_file or str(ENV))),
            env={"TEST_NGC_BASE": ngc.base},
        )  # fmt: skip
    return code, payload, ngc.requests


def select(routes: dict[str, Any], model: str, *args: str, env_file: str | None = None) -> dict[str, Any]:
    code, payload, _ = run(routes, "select", model, *args, env_file=env_file)
    assert code == 0, payload
    return payload


# --- resolve: family, support state, pull -----------------------------------------------------


def test_resolve_reports_family_support_and_pull() -> None:
    code, payload, _ = run(embed_1x_routes(), "resolve", "nvidia/llama-nemotron-embed-300m-v2")
    facts = payload["facts"]
    assert code == 0
    assert (facts["family"], facts["family_source"]) == ("embedding", "name")
    assert (facts["support_state"], facts["pull"]) == ("end_of_support", "guest")
    assert facts["nim_name"] == "nvidia/llama-nemotron-embed-300m-v2"
    assert families.END_OF_SUPPORT_WARNING in facts["warnings"]
    code, payload, _ = run(embed_routes(), "resolve", "nvidia/nemotron-embed")
    facts = payload["facts"]
    assert (facts["family"], facts["support_state"], facts["pull"]) == ("embedding", "current", "guest")
    assert families.END_OF_SUPPORT_WARNING not in facts["warnings"]
    code, payload, _ = run(openfold2_routes(), "resolve", "openfold/openfold2")
    assert payload["facts"]["family"] == "bionemo"


@pytest.mark.parametrize(
    ("repo", "state"),
    [
        ({"description": "**End of Support** This container no longer receives new versions."}, "end_of_support"),
        ({"description": '  **End of Support** — "no longer supported"'}, "end_of_support"),
        ({"description": "__End of Support__: old"}, "end_of_support"),
        ({"displayName": "vLLM Model-Free NIM (End of Support)"}, "end_of_support"),
        ({"description": "A NIM. End of Support for the old line is in 2027."}, "current"),
        ({"displayName": "Embed", "description": "Plain text"}, "current"),
        ({"displayName": "Embed", "labels": ["Experimental"]}, "current"),
        ({}, "current"),
        (None, "current"),
    ],
)
def test_end_of_support_description_is_flagged(repo: dict[str, Any] | None, state: str) -> None:
    assert families.support_state(repo) == state


def test_experimental_is_a_support_state_and_end_of_support_wins() -> None:
    assert families.support_state({"displayName": "X"}, experimental=True) == "experimental"
    assert families.support_state({"displayName": "X (Experimental)"}) == "experimental"
    both = {"description": "**End of Support** old"}
    assert families.support_state(both, experimental=True) == "end_of_support"


def test_pull_needs_login_when_the_guest_flag_is_absent() -> None:
    assert families.pull_state({"canGuestPull": True}) == "guest"
    assert families.pull_state({"canGuestPull": False}) == "needs_login"
    assert families.pull_state({}) == "needs_login"  # NGC shows such a repository as listed only
    assert families.pull_state(None) == "unknown"  # no record was read
    code, payload, _ = run(cosmos_routes(), "resolve", "nvidia/cosmos-reason2-2b")
    facts = payload["facts"]
    assert code == 0 and facts["pull"] == "needs_login" and facts["family"] == "vlm"
    assert families.LOGIN_WARNING not in facts["warnings"]  # like an LLM: the hand-off carries it
    routes = embed_1x_routes()
    key = "/v2/repos/nim/nvidia/llama-nemotron-embed-300m-v2"
    routes[key] = (200, {**routes[key][1], "canGuestPull": False})
    code, payload, _ = run(routes, "resolve", "nvidia/llama-nemotron-embed-300m-v2")
    assert payload["facts"]["pull"] == "needs_login"
    assert families.LOGIN_WARNING in payload["facts"]["warnings"]


def test_an_llm_with_no_guest_flag_gets_no_login_warning() -> None:
    """NGC shows most LLM repositories as listed only; Locality already covers their key."""
    routes = lightning_routes()
    routes[f"/v2/repos/{LIGHTNING_ID}"] = (
        200, {**routes[f"/v2/repos/{LIGHTNING_ID}"][1], "canGuestPull": None},
    )  # fmt: skip
    code, payload, _ = run(routes, "resolve", LIGHTNING_ID)
    facts = payload["facts"]
    assert code == 0 and facts["pull"] == "needs_login" and facts["family"] == "llm"
    assert families.LOGIN_WARNING not in facts["warnings"]


# --- select: a native retriever publishes no profile list -------------------------------------


def test_native_retriever_hands_off_automatic() -> None:
    payload = select(embed_routes(), "nvidia/nemotron-embed", "--engine-model-name", EMBED_MODEL, "--precision", "fp16")
    facts = payload["facts"]
    handoff = facts["handoff"]
    assert (facts["family"], facts["family_source"]) == ("embedding", "name")
    assert handoff["profile_mode"] == "automatic" and handoff["model_profile"] is None
    assert handoff["image"] == "nvcr.io/nim/nvidia/nemotron-embed:2.5.0"
    assert (handoff["gpus"], handoff["gpu_ids"], handoff["gpu_count"]) == ("device=0", [0], 1)
    assert handoff["tunable"] is False and handoff["confirm_with"] is None
    assert (handoff["engine_model_name"], handoff["precision"]) == (EMBED_MODEL, "fp16")
    assert (handoff["family"], handoff["family_source"]) == ("embedding", "name")
    assert (handoff["nim_name"], handoff["support_state"], handoff["pull"]) == (
        "nvidia/nemotron-embed", "current", "guest",
    )  # fmt: skip
    assert handoff["profile_scope"] is None and "model_free" not in handoff
    assert "schema" not in facts


def test_no_profile_state_exit_code_next_and_frozen_note() -> None:
    payload = select(rerank_routes(), "nvidia/nemotron-rerank")
    facts = payload["facts"]
    assert (payload["ok"], payload["state"], payload["next"]) == (True, "unknown", "confirm_with_user")
    assert payload["errors"] == []
    assert facts["verdict"] == "unknown" and facts["metadata"] == "not_published"
    assert facts["notes"][0] == families.FROZEN_NOTE == "metadata not published; docs or first start are the test"
    assert facts["image_choice"]["reason"] == "newest version; the NIM publishes no profile list"
    assert facts["recommended"] is None and facts["shortlist"] == [] and facts["profiles_total"] == 0
    assert facts["image_facts"]["pull"] == "guest"
    assert facts["handoff"]["engine_model_name"] is None and facts["handoff"]["precision"] is None
    assert facts["family"] == "reranking"
    assert all(item["metadata"] == "not_published" for item in facts["images_considered"])


def test_no_profile_state_with_a_tag_checks_that_image_alone() -> None:
    code, payload, requests = run(
        embed_routes(), "select", "nvcr.io/nim/nvidia/nemotron-embed:2.4.1"
    )
    facts = payload["facts"]
    assert (code, payload["state"], facts["metadata"]) == (0, "unknown", "not_published")
    assert facts["image"] == "nvcr.io/nim/nvidia/nemotron-embed:2.4.1"
    assert facts["image_choice"]["kind"] == "requested"
    assert [item["tag"] for item in facts["images_considered"]] == ["2.4.1"]
    assert [r for r in requests if "/nim/metadata" in r] == [
        "/v2/nim/metadata?resourceId=nim/nvidia/nemotron-embed&tag=2.4.1"
    ]


def test_no_profile_state_never_states_a_memory_figure() -> None:
    """Hard rule 3: no VRAM figure from memory; the verdict stays unknown and the support page is
    named instead."""
    facts = select(embed_routes(), "nvidia/nemotron-embed")["facts"]
    text = json.dumps(facts)
    assert facts["verdict"] == "unknown"
    assert "min_vram" not in text and "GiB" not in text
    assert facts["support_page"].startswith("https://docs.nvidia.com/nim/nemo-retriever/")


def test_the_no_profile_state_also_serves_fit() -> None:
    code, payload, requests = run(embed_routes(), "fit", "nvidia/nemotron-embed", "--tag", "2.5.0")
    facts = payload["facts"]
    assert (code, payload["state"], payload["next"]) == (0, "unknown", "confirm_with_user")
    assert facts["metadata"] == "not_published" and facts["handoff"]["profile_mode"] == "automatic"
    assert facts["handoff"]["image"] == "nvcr.io/nim/nvidia/nemotron-embed:2.5.0"
    assert not [r for r in requests if "/search/" in r]  # fit checks one image: no variant search


def test_no_profile_gpu_choice_most_memory_then_env_order(tmp_path: Path) -> None:
    small = {"name": "NVIDIA L40S", "memory_mib": 46068, "count": 2, "idle": 2, "idle_indices": [4, 5], "indices": [4, 5]}
    big = {"name": "NVIDIA H100 NVL", "memory_mib": 95830, "count": 2, "idle": 2, "idle_indices": [6, 7], "indices": [6, 7]}
    twin = {**big, "name": "NVIDIA H100 NVL again", "idle_indices": [0, 1], "indices": [0, 1]}
    env = write_env(tmp_path, host_env(small, big, twin))
    handoff = select(embed_routes(), "nvidia/nemotron-embed", env_file=env)["facts"]["handoff"]
    assert (handoff["gpu_name"], handoff["gpu_ids"], handoff["gpus"]) == ("NVIDIA H100 NVL", [6], "device=6")
    # the same memory: environment order
    env = write_env(tmp_path, host_env(twin, big))
    handoff = select(embed_routes(), "nvidia/nemotron-embed", env_file=env)["facts"]["handoff"]
    assert (handoff["gpu_name"], handoff["gpu_ids"]) == ("NVIDIA H100 NVL again", [0])
    # the group with the most memory has no idle GPU: the next one is used
    busy = {**big, "idle": 0, "idle_indices": []}
    env = write_env(tmp_path, host_env(small, busy))
    handoff = select(embed_routes(), "nvidia/nemotron-embed", env_file=env)["facts"]["handoff"]
    assert (handoff["gpu_name"], handoff["gpu_ids"]) == ("NVIDIA L40S", [4])


def test_no_idle_gpu_asks_the_user(tmp_path: Path) -> None:
    busy = {"idle": 0, "idle_indices": []}
    payload = select(embed_routes(), "nvidia/nemotron-embed", env_file=write_env(tmp_path, host_env(busy)))
    facts = payload["facts"]
    assert payload["next"] == "ask_user" and facts["verdict"] == "unknown"
    assert (facts["handoff"]["gpus"], facts["handoff"]["gpu_ids"]) == (None, None)
    assert any("ask the user which GPU" in w for w in facts["warnings"])


def test_no_profile_state_on_kubernetes_names_the_count(tmp_path: Path) -> None:
    group = copy.deepcopy(json.loads(ENV.read_text(encoding="utf-8"))["groups"][0])
    for key in ("idle", "idle_indices", "indices", "driver_version", "pci_source"):
        group.pop(key, None)
    env = {
        "schema": "nim-select/environment/v1", "target": "k8s", "context": "c", "namespace": "n",
        "arch": None, "gpus_known": True, "groups": [group], "conditions": [],
        "captured_at": "2026-10-23T00:00:00Z", "gpu_quota": None, "driver_version": None,
    }  # fmt: skip
    payload = select(embed_routes(), "nvidia/nemotron-embed", env_file=write_env(tmp_path, env))
    handoff = payload["facts"]["handoff"]
    assert payload["next"] == "confirm_with_user"
    assert (handoff["gpus"], handoff["gpu_ids"], handoff["gpu_count"]) == (1, None, 1)


# --- select: profiles are published ---------------------------------------------------------


def test_single_profile_bionemo_hands_off_automatic() -> None:
    payload = select(openfold2_routes(), "openfold/openfold2")
    facts = payload["facts"]
    handoff = facts["handoff"]
    assert (facts["verdict"], facts["family"]) == ("unknown", "bionemo")
    assert facts["recommended"] is None and facts["best_unconfirmed"]["profile_id"]
    assert handoff["profile_mode"] == "automatic" and handoff["model_profile"] is None
    assert (handoff["profile_scope"], handoff["tunable"], handoff["nim_name"]) == ("single", False, "openfold/openfold2")
    assert handoff["gpu_count"] == 1
    joined = " ".join(facts["notes"])
    assert "one build for every GPU" in joined and "not 'does not fit'" in joined
    assert "engine_model_name" not in handoff and "precision" not in handoff


def test_user_pinned_profile_makes_the_handoff_pinned() -> None:
    first = select(openfold2_routes(), "openfold/openfold2")["facts"]["best_unconfirmed"]["profile_id"]
    payload = select(openfold2_routes(), "openfold/openfold2", f"--profile={first}")
    handoff = payload["facts"]["handoff"]
    assert (handoff["profile_mode"], handoff["model_profile"]) == ("pinned", first)


def test_multi_profile_retriever_stays_pinned() -> None:
    payload = select(embed_1x_routes(), "nvidia/llama-nemotron-embed-300m-v2")
    facts = payload["facts"]
    handoff = facts["handoff"]
    assert handoff["profile_mode"] == "pinned" and handoff["model_profile"] == facts["best_unconfirmed"]["profile_id"]
    assert (handoff["profile_scope"], handoff["family"], handoff["tunable"]) == ("precision", "embedding", False)
    assert handoff["support_state"] == "end_of_support" and families.END_OF_SUPPORT_WARNING in facts["warnings"]
    assert any("precision build of one model" in n for n in facts["notes"])


def test_vlm_hand_off_is_not_tunable() -> None:
    payload = select(vlm_routes(), "nvidia/nemotron-nano-12b-v2-vl")
    handoff = payload["facts"]["handoff"]
    assert handoff["backend"] == "vllm" and handoff["tunable"] is False  # vLLM, but a VLM
    assert (handoff["family"], handoff["profile_mode"], handoff["profile_scope"]) == ("vlm", "pinned", None)
    assert handoff["pull"] == "needs_login"
    assert any("records no image, video or context limit" in n for n in payload["facts"]["notes"])
    assert payload["facts"]["support_page"].endswith("vision-language-models/latest/support-matrix.html")


def test_llm_hand_off_keeps_its_old_keys_and_gains_family_and_tunable() -> None:
    old = {"model", "image", "model_profile", "verdict", "backend", "gpus", "gpu_ids", "gpu_count", "gpu_name", "confirm_with"}
    payload = select(lightning_routes(), LIGHTNING_ID)
    facts = payload["facts"]
    handoff = facts["handoff"]
    assert old <= set(handoff)
    assert handoff["model_profile"] == (facts["recommended"] or facts["best_unconfirmed"])["profile_id"]
    assert (handoff["family"], handoff["family_source"], handoff["profile_mode"]) == ("llm", "default", "pinned")
    assert handoff["tunable"] is (handoff["backend"] == "vllm")
    assert (handoff["profile_scope"], handoff["pull"], handoff["support_state"]) == (None, "guest", "current")
    assert "support_page" not in facts and "engine_model_name" not in handoff


def test_user_family_wins_and_is_recorded() -> None:
    facts = select(vlm_routes(), "nvidia/nemotron-nano-12b-v2-vl", "--family", "llm")["facts"]
    assert (facts["family"], facts["family_source"]) == ("llm", "user")
    assert facts["handoff"]["tunable"] is True and facts["handoff"]["family_source"] == "user"


# --- the options ----------------------------------------------------------------------------


def test_engine_model_name_and_precision_options() -> None:
    plain = select(embed_routes(), "nvidia/nemotron-embed")["facts"]["handoff"]
    assert (plain["engine_model_name"], plain["precision"]) == (None, None)
    only = select(embed_routes(), "nvidia/nemotron-embed", "--precision", "bf16")["facts"]["handoff"]
    assert (only["engine_model_name"], only["precision"]) == (None, "bf16")


@pytest.mark.parametrize(
    "bad",
    [
        ["--engine-model-name", "no-slash"],
        ["--engine-model-name", "a b/c"],
        ["--engine-model-name", "org/name;rm"],
        ["--precision", "FP16 now"],
        ["--precision", "-x"],
    ],
)
def test_bad_engine_options_are_input_errors_before_any_request(bad: list[str]) -> None:
    code, payload, requests = run(embed_routes(), "select", "nvidia/nemotron-embed", *bad)
    assert (code, payload["errors"][0]["code"]) == (2, "bad_input") and requests == []


@pytest.mark.parametrize("command", ["select", "fit"])
def test_engine_options_refused_when_profiles_are_published(command: str) -> None:
    extra = ["--tag", "1.13.0"] if command == "fit" else []
    code, payload, _ = run(
        embed_1x_routes(), command, "nvidia/llama-nemotron-embed-300m-v2", *extra, "--precision", "fp16"
    )
    error = payload["errors"][0]
    assert (code, error["code"]) == (2, "bad_input")
    assert "--precision" in error["message"] and "NeMo Retriever NIM that publishes no profiles" in error["fix"]


def test_a_profile_with_no_profile_list_is_an_input_error() -> None:
    code, payload, _ = run(embed_routes(), "select", "nvidia/nemotron-embed", "--profile", "abc123")
    assert (code, payload["errors"][0]["code"]) == (2, "bad_input")


def test_no_metadata_error_unchanged_for_llm_and_vlm() -> None:
    routes = lightning_routes()
    del routes[f"/v2/nim/metadata?resourceId={LIGHTNING_ID}&tag=2.1.6"]
    code, payload, _ = run(routes, "select", LIGHTNING_ID)
    assert (code, payload["state"], payload["errors"][0]["code"]) == (3, "no_metadata", "no_metadata")
    # a vision-language NIM that publishes no metadata: the same error, never the no-profile state
    routes = vlm_routes()
    del routes["/v2/nim/metadata?resourceId=nim/nvidia/nemotron-nano-12b-v2-vl&tag=1.6.0"]
    code, payload, _ = run(routes, "select", "nvidia/nemotron-nano-12b-v2-vl")
    assert (code, payload["state"], payload["errors"][0]["code"]) == (3, "no_metadata", "no_metadata")
    # a retriever whose metadata could not be read is an error, not the no-profile state
    routes = embed_routes()
    routes["/v2/nim/metadata?resourceId=nim/nvidia/nemotron-embed&tag=2.5.0"] = (500, {})
    code, payload, _ = run(routes, "select", "nvidia/nemotron-embed", "--tag", "2.5.0")
    assert code == 4 and payload["errors"][0]["code"] == "metadata_service_error"


def test_the_boltz2_image_is_the_newest_not_an_older_per_gpu_one() -> None:
    """boltz2 1.10.0 publishes one GPU-agnostic profile (the H100 NVL is not on its tested list);
    1.8.0 publishes profiles named per GPU, one built for it. The newest image is the answer."""
    facts = select(boltz2_routes(), "mit/boltz2")["facts"]
    assert facts["image"] == "nvcr.io/nim/mit/boltz2:1.10.0"
    assert facts["image_choice"]["kind"] == "newest"
    assert facts["handoff"]["profile_mode"] == "automatic" and facts["handoff"]["profile_scope"] == "single"


# --- list -----------------------------------------------------------------------------------


def test_list_notes_the_skipped_families(tmp_path: Path) -> None:
    from test_listing import ngc_routes, run_list

    code, payload, _ = run_list(tmp_path, ngc_routes(), "--source", "ngc")
    assert code == 0 and payload["facts"]["skipped"]["non_llm"] == 1
    note = "Embedding, reranking and BioNeMo NIMs are not listed yet: run resolve and select"
    assert any(note in n for n in payload["facts"]["notes"])


# --- the contract with nim-deploy -------------------------------------------------------------


def golden(name: str) -> dict[str, Any]:
    return json.loads((GOLDEN_DIR / name).read_text(encoding="utf-8"))


def regenerate(
    name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> str:
    """The text of the select.json a golden's request writes, from the recorded NGC answers."""
    routes, argv = GOLDEN_RUNS[name]
    out = tmp_path / "select.json"
    with serve(routes()) as ngc:
        set_ngc_base(monkeypatch, ngc.base)
        with pytest.raises(SystemExit) as stop:
            nimselect.main([*argv, "--env", str(ENV), "--out", str(out)])
    assert stop.value.code == 0
    capsys.readouterr()
    return out.read_text(encoding="utf-8")


@pytest.mark.parametrize("name", sorted(GOLDEN_RUNS))
def test_select_goldens_are_regenerated_from_recorded_answers(
    name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The producer rebuilds every golden from the recorded NGC answers: a change of the hand-off
    shows here first, and the fixture is then copied to nim-deploy."""
    assert regenerate(name, tmp_path, monkeypatch, capsys) == (GOLDEN_DIR / name).read_text(encoding="utf-8")


@pytest.mark.parametrize("name", sorted(GOLDEN_RUNS))
def test_golden_matches_the_nim_deploy_copy(name: str) -> None:
    """The copy in nim-deploy is byte-equal; skipped when that skill, or the file, is absent
    (skills install alone)."""
    copy_path = DEPLOY_FIXTURES / name
    if not copy_path.exists():
        pytest.skip(f"nim-deploy has no {name}")
    assert copy_path.read_bytes() == (GOLDEN_DIR / name).read_bytes()


@pytest.mark.parametrize("name", sorted(GOLDEN_RUNS))
def test_handoff_has_no_schema_key(name: str) -> None:
    """nim-deploy refuses any `nim-select/` schema but the environment one: a select file has no
    top-level `schema`, and its hand-off carries the keys the contract names."""
    facts = golden(name)
    assert "schema" not in facts and "model_free" not in facts["handoff"]
    keys = {"family", "family_source", "tunable", "profile_mode", "profile_scope", "nim_name", "support_state", "pull"}
    assert keys <= set(facts["handoff"])
    assert facts["handoff"]["family"] == facts["family"]
    assert facts["handoff"]["image"].startswith("nvcr.io/nim/")


def test_the_goldens_say_what_the_design_says() -> None:
    native, one = golden("select-embedding-native.json"), golden("select-bionemo-openfold2.json")
    assert (native["metadata"], native["verdict"], native["handoff"]["profile_mode"]) == ("not_published", "unknown", "automatic")
    assert native["handoff"]["model_profile"] is None and native["handoff"]["engine_model_name"] == EMBED_MODEL
    assert (one["verdict"], one["handoff"]["profile_mode"], one["handoff"]["profile_scope"]) == ("unknown", "automatic", "single")
    assert golden("select-embedding-1x.json")["handoff"]["profile_mode"] == "pinned"
    assert golden("select-rerank-1x.json")["handoff"]["family"] == "reranking"
    vlm = golden("select-vlm.json")["handoff"]
    assert (vlm["family"], vlm["tunable"], vlm["backend"]) == ("vlm", False, "vllm")


def test_unknown_family_inputs_never_crash() -> None:
    """A user family outside the six is refused by the parser; an odd resource id and a record with
    odd values read as the defaults."""
    code, payload, _ = run(embed_routes(), "select", "nvidia/nemotron-embed", "--family", "speech")
    assert code == 2 and payload["errors"][0]["code"] == "bad_input"
    for repo in ({}, {"canGuestPull": "yes", "displayName": 3, "description": None}, None):
        info = families.family_info({"resource_id": None}, repo)
        assert info["family"] == "llm" and info["family_source"] == "default"
        assert info["support_state"] == "current" and info["nim_name"] is None
    assert families.nim_name("registry.example/ns/model") is None
    assert families.nim_name("nim/nvidia/x/y") is None
    assert families.profile_scope("llm", 3) is None and families.profile_scope("bionemo", 0) is None
    assert families.profile_mode_for("bionemo", False, 0) == "automatic"
    assert families.profile_mode_for("vlm", True, 1) == "pinned"
    assert families.profile_mode_for("embedding", True, 1) == "automatic"
    assert families.tunable("llm", "vllm") and not families.tunable("llm", "sglang")
    assert not families.tunable("vlm", "vllm")


def test_support_page_url_is_printed_for_the_live_nims_and_null_otherwise() -> None:
    """URLs only, read on 2026-12-07: a table of public pages, never a memory figure."""
    live = {
        "nvidia/nemotron-embed": "/nim/nemo-retriever/text-embedding/latest/support-matrix.html",
        "nvidia/nemotron-rerank": "/nim/nemo-retriever/text-reranking/latest/support-matrix.html",
        "openfold/openfold2": "/nim/bionemo/openfold2/latest/support-matrix.html",
        "mit/boltz2": "/nim/bionemo/boltz2/latest/support-matrix.html",
    }
    for name, path in live.items():
        assert families.support_page(name, "x") == f"https://docs.nvidia.com{path}"
    assert families.support_page("meta/llama-3.1-8b-instruct", "llm") is None
    assert families.support_page("ipd/proteinmpnn", "bionemo") is None  # not in the table
    assert families.support_page(None, "embedding").startswith("https://docs.nvidia.com/nim/")
    assert all(url.startswith("https://docs.nvidia.com/") for url in families.SUPPORT_PAGES.values())
    facts = select(openfold2_routes(), "openfold/openfold2")["facts"]
    assert facts["support_page"] == families.SUPPORT_PAGES["openfold/openfold2"]
    assert "support_page" not in select(lightning_routes(), LIGHTNING_ID)["facts"]


def test_the_reference_lists_the_support_pages_the_script_prints() -> None:
    text = (TESTS.parent / "references" / "families.md").read_text(encoding="utf-8")
    pages = [families.SUPPORT_PAGES[n] for n in (
        "nvidia/nemotron-embed", "nvidia/nemotron-rerank", "openfold/openfold2", "mit/boltz2"
    )]  # fmt: skip
    for url in [*pages, families.FAMILY_SUPPORT_PAGES["vlm"]]:
        assert url in text, url


def test_confirm_text_names_no_profile_for_the_no_profile_state() -> None:
    """The reference gives the exact question for a hand-off that pins nothing."""
    text = " ".join((TESTS.parent / "references" / "families.md").read_text(encoding="utf-8").split())
    assert "Use IMAGE, no pinned profile (the NIM chooses its build), on GPU N?" in text
    assert "No metadata was published, so nothing was screened." in text
    assert families.FROZEN_NOTE in text


def test_usable_group_prefers_idle_gpus_then_memory() -> None:
    env = host_env(
        {"name": "A", "memory_mib": 1000, "idle": 1, "idle_indices": [0]},
        {"name": "B", "memory_mib": 9000, "idle": 0, "idle_indices": []},
    )
    assert families.usable_group(env)["name"] == "A"
    env["groups"][1].update(idle=1, idle_indices=[1])
    assert families.usable_group(env)["name"] == "B"
    assert families.usable_group({"groups": []}) is None
    assert fit.gpus_available({"count": 3, "idle": 2}, {"target": "host"}, fit.FitOptions())[0] == 2


def test_the_listing_tuples_and_families_agree() -> None:
    assert listing.FAMILIES == ("llm", "vlm", "embedding", "reranking", "bionemo", "other")
    assert set(fixture_json("family-detection.json")["markers_order"]) <= set(listing.FAMILIES)
