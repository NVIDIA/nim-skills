# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The cross-skill contract of the non-LLM families, from nim-deploy's side: the golden files the
other skills hold byte-equal copies of, the endpoint keys of each family, the approval summary a
user reads before the token, and the guarantee that no unknown value crashes a reader."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import endpoint_extras
import families
import handoff
import nd_common as nd
import nd_contract
import nextstep
import pytest
from _testkit import TESTS, docs_cli, make_run, run_cli
from _testkit import runs_home as runs_home

pytestmark = pytest.mark.usefixtures("runs_home")

FIXTURES = TESTS / "fixtures"
SKILLS = TESTS.parents[1]
SELECT_FAMILY = (
    "select-embedding-native.json", "select-embedding-1x.json", "select-rerank-1x.json",
    "select-bionemo-openfold2.json", "select-vlm.json",
)  # fmt: skip


def sibling(*parts: str) -> Path:
    """A file of a sibling skill: skipped when that skill is not installed next to this one (a
    standalone install), a failure when the skill is there and the file is missing."""
    if not SKILLS.joinpath(parts[0]).is_dir():
        pytest.skip(f"{parts[0]} is not installed next to nim-deploy")
    path = SKILLS.joinpath(*parts)
    if not path.is_file():
        pytest.fail(f"{parts[0]} is installed but its copy {'/'.join(parts[1:])} is missing")
    return path


def test_a_missing_fixture_of_an_installed_sibling_fails_and_an_absent_sibling_skips(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(__import__("sys").modules[__name__], "SKILLS", tmp_path)
    with pytest.raises(pytest.skip.Exception):
        sibling("nim-select", "tests", "fixtures", "x.json")
    (tmp_path / "nim-select").mkdir()
    with pytest.raises(pytest.fail.Exception, match="missing"):
        sibling("nim-select", "tests", "fixtures", "x.json")
    (tmp_path / "nim-select" / "tests" / "fixtures").mkdir(parents=True)
    (tmp_path / "nim-select" / "tests" / "fixtures" / "x.json").write_text("{}")
    assert sibling("nim-select", "tests", "fixtures", "x.json").is_file()


@pytest.mark.parametrize("name", SELECT_FAMILY)
def test_select_family_goldens_equal_the_nim_select_copies(name: str) -> None:
    theirs = sibling("nim-select", "tests", "fixtures", "family", name)
    assert theirs.read_bytes() == (FIXTURES / name).read_bytes()


@pytest.mark.parametrize("skill", ["nim-select", "nim-smoke-check", "nim-benchmark"])
def test_family_detection_golden_equals_the_copies(skill: str) -> None:
    theirs = sibling(skill, "tests", "fixtures", "family-detection.json")
    assert theirs.read_bytes() == (FIXTURES / "family-detection.json").read_bytes()


@pytest.mark.parametrize("skill", ["nim-smoke-check", "nim-benchmark"])
def test_family_requests_golden_equals_the_smoke_check_copy(skill: str) -> None:
    theirs = sibling(skill, "tests", "fixtures", "family-requests.json")
    assert theirs.read_bytes() == (FIXTURES / "family-requests.json").read_bytes()


def test_the_lead_goldens_have_their_recorded_digests() -> None:
    import hashlib

    digests = {
        "family-detection.json": "43b5e1c042a746d3153b392920664fb8fc946f0680b8a82a7144103b7bdaec99",
        "family-requests.json": "f9ad57c4914515b05b7786f0ac546f14e409fcc971a639c341cc266ed417e937",
    }
    for name, digest in digests.items():
        assert hashlib.sha256((FIXTURES / name).read_bytes()).hexdigest() == digest, name


# --- the endpoint keys of each family --------------------------------------------------------------


@pytest.mark.parametrize("family", ["embedding", "reranking", "bionemo", "vlm"])
def test_endpoint_extras_match_the_family_goldens(family: str) -> None:
    state = json.loads((FIXTURES / f"run-state-{family}-verified.json").read_text())
    expected = json.loads((FIXTURES / f"endpoint-extras-{family}.json").read_text())
    assert endpoint_extras.fields_for(state) == expected
    assert expected["family"] == family and "model_free" not in expected
    # every value is plain data: no credential, no host path, no environment value but the five names
    flat = json.dumps(expected)
    assert "/home/" not in flat and "KEY" not in flat.replace("NIM_ENGINE_MODEL_NAME", "")
    assert set(expected["runtime_env"]) <= set(endpoint_extras.RUNTIME_ENV)


def test_the_embedding_extras_say_what_the_design_says() -> None:
    state = json.loads((FIXTURES / "run-state-embedding-verified.json").read_text())
    found = endpoint_extras.fields_for(state)
    assert found["dimension"] == 2048 and found["input_type_required"] is True and found["modalities"] == ["text"]
    assert found["runtime_env"] == {"NIM_ENGINE_MODEL_NAME": "nvidia/Nemotron-3.5-Embed-1B-BF16", "NIM_ENGINE_PRECISION": "fp16"}
    assert found["profile_mode"] == "automatic" and found["gpus"] == 1 and found["startup_seconds"] == 73
    reranking = endpoint_extras.fields_for(json.loads((FIXTURES / "run-state-reranking-verified.json").read_text()))
    assert "dimension" not in reranking and reranking["api"] == "ranking"
    bio = endpoint_extras.fields_for(json.loads((FIXTURES / "run-state-bionemo-verified.json").read_text()))
    assert bio["modalities"] is None and bio["nim_name"] == "openfold/openfold2" and bio["runtime_env"] == {}


def test_a_secret_looking_runtime_value_never_reaches_the_endpoint_file() -> None:
    state = json.loads((FIXTURES / "run-state-embedding-verified.json").read_text())
    state["inputs"]["env"] = {"value": {"NIM_MAX_CONCURRENT_REQUESTS": "8", "NIM_LOG_LEVEL": "DEBUG", "NGC_API_KEY": "x"}, "source": "user"}
    state["inputs"]["precision"] = {"value": "nvapi-" + "q" * 20 + " x", "source": "user"}
    found = endpoint_extras.fields_for(state)["runtime_env"]
    assert found == {"NIM_MAX_CONCURRENT_REQUESTS": "8", "NIM_ENGINE_MODEL_NAME": "nvidia/Nemotron-3.5-Embed-1B-BF16"}


def test_unknown_family_and_mode_values_never_crash() -> None:
    for family in ("quantum", "", None, 7, "LLM ", "Embedding"):
        assert nd_contract.family_of({"family": family}) in families.FAMILIES
        assert families.spec(families.normalize(family), {"family": family})["api"]
    for mode in ("telepathy", None, 3, ""):
        assert nd_contract.normalize_mode(mode) == "pinned"
    state = json.loads((FIXTURES / "run-state-embedding-verified.json").read_text())
    state["inputs"]["family"] = {"value": "quantum", "source": "select"}
    state["handoff"]["profile"]["mode"] = "telepathy"
    state["handoff"]["family_source"] = "telepathy"
    found = endpoint_extras.fields_for(state)
    assert found["family"] == "other" and found["profile_mode"] == "pinned" and found["api"] == "custom"
    assert nextstep.family_summary(state) == {"value": "other", "source": "select"}
    assert nextstep.family_spec(state)["family"] == "other"
    extended = json.loads((FIXTURES / "select-embedding-native.json").read_text())
    extended["handoff"].update(future_key=[1, 2], profile_mode="telepathy", tunable="maybe")
    extended["future_top_level"] = {"a": 1}
    # an unknown profile mode is normalised to `pinned`, which then asks for a profile: it never crashes
    import tempfile

    with tempfile.TemporaryDirectory() as folder:
        target = Path(folder) / "select.json"
        target.write_text(json.dumps(extended))
        with pytest.raises(handoff.HandoffError) as raised:
            handoff.build([str(target)], "docker", "docker", {})
        assert raised.value.code == "select_no_profile"


# --- the approval summary ---------------------------------------------------------------------------


def summary_for(inputs: dict[str, str]) -> dict[str, Any]:
    """Create a run, render the docker script, record a docs check, validate offline: the summary."""
    env = None  # the `runs_home` fixture already set NIM_DEPLOY_HOME in this process
    sets = [item for key, value in inputs.items() for item in ("--set", f"{key}={value}")]
    code, payload = run_cli("nimdeploy.py", "new", "--target", "docker", *sets, env=env)
    assert code == 0, payload["errors"]
    run = payload["facts"]["run_id"]
    assert payload["facts"]["missing"] == [], payload["facts"]["missing"]
    code, payload = run_cli("render_docker.py", "--run", run, env=env)
    assert code == 0, payload["errors"]
    docs_cli(run, env)  # type: ignore[arg-type]
    code, payload = run_cli("validate.py", "--run", run, "--offline", env=env)
    assert code == 0, payload["errors"]
    return payload["facts"]


def test_validate_reports_the_missing_weights_folder_with_its_code_and_a_question(tmp_path: Path) -> None:
    sets = ["--set", "image=nvcr.io/nim/nvidia/nemotron-embed:2.5", "--set", "gpus=device=3",
            "--set", f"weights_dir={tmp_path / 'not-there'}"]  # fmt: skip
    code, payload = run_cli("nimdeploy.py", "new", "--target", "docker", *sets)
    run = payload["facts"]["run_id"]
    assert code == 0 and run_cli("render_docker.py", "--run", run)[0] == 0  # render writes a guard line, not a check
    docs_cli(run, None)  # type: ignore[arg-type]
    code, payload = run_cli("validate.py", "--run", run, "--offline")
    assert code == 3 and payload["next"] == "ask_user" and payload["state"] == "render"
    assert [error["code"] for error in payload["errors"]] == ["retriever_weights_missing"]
    assert "DIR/embed" in payload["errors"][0]["fix"] and str(tmp_path) in payload["errors"][0]["message"]


def test_summary_shows_the_served_model_or_default(tmp_path: Path) -> None:
    weights = tmp_path / "w"
    (weights / "embed").mkdir(parents=True)
    (weights / "embed" / "config.json").write_text("{}")
    chosen = summary_for({"image": "nvcr.io/nim/nvidia/nemotron-embed:2.5", "gpus": "device=3", "weights_dir": str(weights),
                          "engine_model_name": "nvidia/Nemotron-3.5-Embed-1B-BF16", "precision": "fp16"})  # fmt: skip
    spec = chosen["family_spec"]
    assert spec["model"] == "nvidia/Nemotron-3.5-Embed-1B-BF16"
    assert spec["weights_source"] == f"folder {weights}, read-only"
    unchosen = summary_for({"image": "nvcr.io/nim/nvidia/nemotron-embed:2.5", "gpus": "device=3"})["family_spec"]
    assert unchosen["model"].startswith("NIM default (not pinned)") and "may download a larger model" in unchosen["model"]
    assert unchosen["weights_source"] == "download inside the container with HF_TOKEN or NGC_API_KEY (by name)"
    assert any("no model chosen" in line for line in unchosen["warnings"])


def test_summary_shows_shm_ulimits_restart_publish_and_weights_source() -> None:
    facts = summary_for({"image": "nvcr.io/nim/nvidia/genmol:2.0.0", "gpus": "device=2"})
    spec = facts["family_spec"]
    assert (spec["family"], spec["family_source"], spec["api"]) == ("bionemo", "name", "bionemo-rest")
    assert spec["shm"] == "2g" and spec["ulimits"] == ["memlock=-1", "stack=67108864"] and spec["restart"] == "on-failure:3"
    assert spec["publish"] == "127.0.0.1:8000 (this machine only)" and spec["user"] == "the image's own user (no -u)"
    assert spec["credentials"]["required"] == ["NGC_API_KEY"] and spec["target"] == "docker"
    assert spec["startup"] == {"timeout_min": 30, "source": "default", "text": "up to 30 minutes"}
    assert spec["smoke"]["level_expected"] == "request" and "/generate" in spec["smoke"]["request"]
    assert any("start flags and the request of this NIM are taken from the NIM's public page" in line for line in spec["warnings"])
    assert [m["role"] for m in facts["mounts"]] == ["cache"] and facts["mounts"][0]["container"] == "/opt/nim/.cache"
    assert "family_spec" in facts["instruction"] and "every warnings line" in facts["instruction"]


def test_summary_of_a_native_retriever_names_the_credential_the_script_passes() -> None:
    spec = summary_for({"image": "nvcr.io/nim/nvidia/nemotron-rerank:2.5", "gpus": "device=4"})["family_spec"]
    assert spec["credentials"]["any_of"] == [["HF_TOKEN", "NGC_API_KEY"]]
    assert spec["credentials"]["passed"] == "the first of HF_TOKEN, NGC_API_KEY that is set when the script runs"
    assert spec["profile"] == "none to pin: this NIM chooses its own build" and spec["protocol"] == "native-v1"
    assert spec["protocol_source"] == "name" and spec["user"].startswith("your user id only")
    assert spec["cache"].endswith("-> /opt/cache") and spec["ready"] == "GET /v1/health/ready (HTTP 200 decides), then /v1/models"
    assert spec["smoke"]["request"] == "POST /v1/ranking with a query and three passages"


def test_summary_of_a_bionemo_nim_with_no_request_says_it_is_not_tested() -> None:
    spec = summary_for({"image": "nvcr.io/nim/mit/diffdock:2.3", "gpus": "device=2"})["family_spec"]
    assert spec["smoke"]["level_expected"] == "health_only" and spec["smoke"]["request"].startswith("none: only the health route")
    assert "ready but not tested" in spec["smoke"]["request"] and "--request-file" in spec["smoke"]["request"]
    assert spec["startup"]["timeout_min"] == 60 and spec["ready"] == "GET /v1/health/ready (HTTP 200 decides)"
    assert any("start flags and the request of this NIM are taken from the NIM's public page" in line for line in spec["warnings"])


def test_the_openfold2_summary_marks_the_budget_provisional_and_the_cache_private() -> None:
    facts = summary_for({"image": "nvcr.io/nim/openfold/openfold2:2.7.0", "gpus": "device=5"})
    spec = facts["family_spec"]
    assert spec["startup"]["timeout_min"] == 45 and "not measured on an idle GPU" in spec["startup"]["note"]
    assert spec["credentials"] == {"required": [], "any_of": [], "optional": ["NGC_API_KEY"], "passed": "by name only"}
    assert facts["mounts"][0]["host"].startswith("~/.cache/nim/bionemo/") and "chmod" not in json.dumps(facts)
    assert not any("every local user" in line for line in spec["warnings"])
    assert spec["verified"] == "run"


def test_bind_all_and_world_writable_show_their_approval_lines() -> None:
    spec = summary_for({"image": "nvcr.io/nim/openfold/openfold2:2.7.0", "gpus": "device=5", "bind_address": "0.0.0.0",
                        "cache_mode": "world_writable"})["family_spec"]  # fmt: skip
    assert "published on every interface: this API has no authentication" in spec["warnings"]
    assert any("writable by every local user" in line for line in spec["warnings"])
    assert spec["publish"] == "every interface, port 8000"


def test_a_catalog_llm_summary_has_no_family_spec_and_a_default_note() -> None:
    facts = summary_for({"image": "nvcr.io/nim/meta/llama-3.1-8b-instruct:1.8", "gpus": "all"})
    assert "family_spec" not in facts and facts["family"]["source"] == "default"
    assert "Family not detected" in facts["family"]["note"]
    assert "family_spec" not in facts["instruction"]


def test_the_docs_warning_names_the_family_page_that_was_not_read() -> None:
    state = make_run({"image": "nvcr.io/nim/nvidia/nemotron-embed:2.5", "gpus": "1"}, target="docker", state="validate")
    state["docs_check"] = {"mode": "online", "urls": ["https://docs.nvidia.com/nim/large-language-models/latest/x.html"],
                           "doc_version": "2.5", "note": "port=8000", "reason": "", "fetched_at": nd.utc_now().isoformat()}  # fmt: skip
    assert "nemo-retriever/embedding page" in nextstep.docs_summary(state)["warning"]
    state["docs_check"]["urls"].append("https://docs.nvidia.com/nim/nemo-retriever/embedding/latest/getting-started.html")
    assert "nemo-retriever" not in nextstep.docs_summary(state)["warning"]


# --- the references ---------------------------------------------------------------------------------

DOCS = (SKILLS / "nim-deploy" / "references" / "docs-sources.md")
FAMILY_ENV = ("NIM_ENGINE_MODEL_NAME", "NIM_ENGINE_PRECISION", "NIM_ENGINE_MODEL_DOWNLOAD_PROVIDER",
              "NIM_ENGINE_COUNT", "NIM_ENGINE_DEVICES", "NIM_SERVER_SERVED_MODEL_NAME", "NIM_OUTPUT_PATH")  # fmt: skip


def docs_section(title: str) -> str:
    match = re.search(rf"^## {re.escape(title)}\n.*?(?=^## |\Z)", DOCS.read_text(), re.S | re.M)
    assert match, f"no '## {title}' section in docs-sources.md"
    return match.group(0)


def test_docs_sources_docker_llm_section_is_unchanged() -> None:
    """The `docker (NIM LLM)` section is pinned identical to a sibling skill's copy: the family
    environment rows go into the new retriever and BioNeMo sections only."""
    text = docs_section("docker (NIM LLM)")
    for name in FAMILY_ENV:
        assert name not in text, name
    assert "nemo-retriever" not in text and "bionemo" not in text
    retriever = docs_section("docker (NeMo Retriever embedding)") + docs_section("docker (NeMo Retriever reranking)")
    bio = docs_section("docker (BioNeMo)")
    for name in FAMILY_ENV[:6]:
        assert f"`{name}`" in retriever, name
    assert "`NIM_OUTPUT_PATH`" in bio


@pytest.mark.parametrize("title", ["docker (NeMo Retriever embedding)", "docker (NeMo Retriever reranking)",
                                   "docker (NeMo Retriever 1.x)", "docker (BioNeMo)", "docker (VLM)"])  # fmt: skip
def test_every_family_has_a_docs_section_with_parsable_urls(title: str) -> None:
    urls = re.findall(r"https://[^\s)>`]+", docs_section(title))
    assert urls, title
    from urllib.parse import urlsplit

    for url in urls:
        parts = urlsplit(url)
        assert parts.hostname and parts.hostname.endswith("nvidia.com") and parts.path, url


# --- SKILL.md ---------------------------------------------------------------------------------------


def test_the_description_says_nims_and_is_not_longer_than_before() -> None:
    text = (SKILLS / "nim-deploy" / "SKILL.md").read_text(encoding="utf-8")
    head = text.split("---")[1]
    block = re.search(r"^description: >-\n((?:  .*\n)+)", head, re.M)  # a folded description
    assert block is not None
    description = " ".join(line.strip() for line in block.group(1).splitlines())
    assert "NVIDIA NIMs on GPU hosts" in description and "NIM LLMs" not in description
    assert len(description) <= 1017  # the length it had before the families
    assert len(text) // 4 < 5000  # the quality gate's token count


def test_skill_md_points_to_the_families_reference_and_keeps_one_documented_request() -> None:
    text = (SKILLS / "nim-deploy" / "SKILL.md").read_text(encoding="utf-8")
    assert "references/families.md" in text and (SKILLS / "nim-deploy" / "references" / "families.md").is_file()
    # the verify step says it once; main cut the same sentence from "When not to use"
    assert "one chat request" not in text and text.count("one documented request") == 1
    assert "`family_spec` and every `warnings` line" in text
    for name in ("family", "engine_model_name"):
        assert f"| {name} |" in text
