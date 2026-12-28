# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Review fixes of the non-LLM family hand-off.

- A family that nim-select only defaulted is information, never an input: the label of the image
  still decides, so an embedding image no longer gets the chat start.
- The nim CLI runner starts `nim run MODEL -p PORT` and passes none of the flags of a family plan, so a
  retriever, BioNeMo or told-`other` NIM is refused there; for any other family the approval summary
  says what that runner really does; a model reference such as nvcr.io/nim/nvidia/nemotron-embed:2.5
  is read by its name.
- `nimdeploy.py record` writes the family keys that references/families.md lists into endpoint.json,
  and `verified` is false after a `health_only` smoke.
"""

from __future__ import annotations

import json
import os
import shlex
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import endpoint_extras
import families
import handoff
import nd_common as nd
import nextstep
import nimdeploy
import pytest
import runners.docker as docker
import runners.nimcli as nimcli
import verify
from _testkit import TESTS, assert_contract, docs_cli, fake_nim, fake_tool, make_run, run_cli
from _testkit import runs_home as runs_home

pytestmark = pytest.mark.usefixtures("runs_home")

FIXTURES = TESTS / "fixtures"
NOW = datetime(2026, 10, 24, tzinfo=timezone.utc)
UNKNOWN_IMAGE = "images.example.com/acme/textvec:1"  # no marker in its name: only its label says what it is
EMBED = "nvcr.io/nim/nvidia/nemotron-embed:2.5"
DIFFDOCK = "nvcr.io/nim/mit/diffdock:2.3"
CATALOG = "nvcr.io/nim/meta/llama-3.1-8b-instruct:1.8"
BASE = {"gpus": "device=0", "port": "8000", "container_port": "8000", "name": "nim-test"}


def cli(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, dict[str, Any]]:
    code = 0
    try:
        nimdeploy.main(list(argv))
    except SystemExit as exit_info:
        code = int(exit_info.code or 0)
    payload = json.loads(capsys.readouterr().out)
    assert_contract(payload)
    return code, payload


def run_names() -> list[str]:
    folder = nd.runs_root() / "runs"
    return sorted(path.name for path in folder.glob("*")) if folder.exists() else []


# --- a defaulted family is information only ---------------------------------------------------------


def select_file(tmp_path: Path, **change: Any) -> str:
    """A select file of a NIM whose image has no marker in its name, with the family facts changed.
    Its profile is pinned: nim-select writes no pin-free hand-off for a family it could only default
    (`check_select` takes that mode from an embedding, reranking or BioNeMo NIM that its image names)."""
    data = json.loads((FIXTURES / "select-host.json").read_text())
    data["handoff"].update(image=UNKNOWN_IMAGE, model="acme/textvec", nim_name="acme/textvec", **change)
    path = tmp_path / "select.json"
    path.write_text(json.dumps(data))
    return str(path)


def plan_of(path: str) -> handoff.Plan:
    return handoff.build([path], "docker", "docker", {}, now=NOW)


def values(plan: handoff.Plan) -> dict[str, Any]:
    return {key: entry["value"] for key, entry in plan.values.items()}


@pytest.mark.parametrize("family", ["llm", "embedding", "quantum"])
def test_a_defaulted_family_is_not_stored_as_an_input(tmp_path: Path, family: str) -> None:
    plan = plan_of(select_file(tmp_path, family=family, family_source="default"))
    assert "family" not in values(plan)
    assert plan.record["family_source"] == "default"  # still recorded, as information
    assert not any("family this skill does not know" in line for line in plan.record["warnings"])  # nothing was done with it


@pytest.mark.parametrize("source", ["DEFAULT", " default "])
def test_a_defaulted_family_is_recognised_in_any_spelling(tmp_path: Path, source: str) -> None:
    assert "family" not in values(plan_of(select_file(tmp_path, family="llm", family_source=source)))


def test_the_image_label_decides_when_select_only_defaulted(tmp_path: Path) -> None:
    inputs = {**values(plan_of(select_file(tmp_path, family="llm", family_source="default"))), "image_type": "embedding"}
    assert families.detect(inputs) == ("embedding", "label")


@pytest.mark.parametrize(("family", "source"), [("llm", "user"), ("llm", "name"), ("embedding", "name"), ("quantum", "telepathy")])
def test_a_family_nim_select_really_decided_is_still_stored(tmp_path: Path, family: str, source: str) -> None:
    plan = plan_of(select_file(tmp_path, family=family, family_source=source))
    assert values(plan)["family"] == (family if family != "quantum" else "other")
    assert families.detect({**values(plan), "image_type": "embedding"})[1] == "input"  # it still beats the label


def test_an_embedding_image_is_not_started_as_a_chat_nim_when_select_only_defaulted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    bin_dir = tmp_path / "fake-bin"
    config = shlex.quote(str(FIXTURES / "image-config-embedding-native.json"))
    fake_tool(bin_dir, "docker", f'case "$1 $2" in\n  "image inspect") cat {config};;\nesac\nexit 0')
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    docker.inspect_image.cache_clear()
    select = select_file(tmp_path, family="llm", family_source="default")
    code, payload = cli(capsys, "new", "--target", "docker", "--from", select, "--set", "confirm_handoff=yes")
    assert code == 0, payload["errors"]
    run = payload["facts"]["run_id"]
    state = nd.load_state(run)
    assert "family" not in state["inputs"] and state["handoff"]["family_source"] == "default"
    assert nextstep.family_summary(state) == {"value": "embedding", "source": "label"}
    code, _ = run_cli("render_docker.py", "--run", run)
    assert code == 0
    script = (nd.run_dir(run) / "docker-run.sh").read_text()
    assert '-u "$(id -u)" \\' in script and '-u "$(id -u):0"' not in script  # the retriever user, not the chat user
    assert "-p 127.0.0.1:" in script and ":/opt/cache" in script and "/opt/nim/.cache" not in script


def test_a_model_free_select_file_that_defaulted_still_reads_as_llm() -> None:
    plan = plan_of(str(FIXTURES / "select-model-free-ngc.json"))
    assert "family" not in values(plan) and plan.record["family_source"] == "default"
    inputs = values(plan)
    assert families.detect(inputs) == ("llm", "default")


# --- a model reference is read by its name -----------------------------------------------------------


@pytest.mark.parametrize(
    ("model", "family"),
    [
        ("nvcr.io/nim/nvidia/nemotron-embed:2.5", "embedding"),
        ("nvcr.io/nim/nvidia/nemotron-rerank:2.5", "reranking"),
        ("nvcr.io/nim/openfold/openfold2:2.7.0@sha256:" + "ab" * 32, "bionemo"),
        ("registry.example.com:5000/nim/nvidia/nemotron-embed:2.5", "embedding"),
        ("localhost/nim/nvidia/nemotron-embed:2.5", "embedding"),
        ("nemotron-embed:2.5", "embedding"),
        ("nvidia/nemotron-embed", "embedding"),
    ],
)
def test_a_model_reference_is_detected_without_its_tag_and_registry(model: str, family: str) -> None:
    assert families.detect({"model": model}) == (family, "name")
    assert families.detect({"image": model}) == (family, "name")  # the same rule as for an image


def test_a_marker_in_the_registry_host_or_the_tag_of_a_model_decides_nothing() -> None:
    assert families.detect({"model": "embed.example.com/acme/chat:1"}) == ("llm", "default")
    assert families.detect({"image": "embed.example.com/acme/chat:1"}) == ("llm", "default")
    assert families.detect({"model": CATALOG}) == ("llm", "default")
    assert families.detect({"model": "nvidia/llama-3.1-nemotron-nano-vl-8b-v1:1.5.0"}) == ("vlm", "name")


# --- the nim CLI runner and a family plan -------------------------------------------------------------


def new_nimcli(*extra: str, model: str = "nvidia/nemotron-embed") -> tuple[int, dict[str, Any]]:
    return run_cli(
        "nimdeploy.py", "new", "--target", "docker", "--model", model, "--set", "runner=nimcli",
        "--set", "port=8000", "--set", "gpus=0", *extra,
    )  # fmt: skip


@pytest.mark.parametrize(
    "model",
    [
        "nvidia/nemotron-embed",
        "nvcr.io/nim/nvidia/nemotron-embed:2.5",
        "nvidia/nemotron-rerank",
        "nvcr.io/nim/openfold/openfold2:2.7.0",
    ],
)
def test_new_refuses_the_nim_cli_runner_for_a_retriever_or_bionemo_nim(model: str) -> None:
    code, payload = new_nimcli(model=model)
    error = payload["errors"][0]
    assert (code, payload["ok"], error["code"]) == (2, False, "family_runner_unsupported")
    assert "nim CLI runner" in error["message"] and "this API has no authentication" in error["message"]
    assert "docker runner" in error["fix"] and "127.0.0.1" in error["fix"]
    assert "set family=llm" in error["fix"]  # the family came from the name: the way out is said
    assert run_names() == []  # no run was created


@pytest.mark.parametrize("family", ["embedding", "reranking", "bionemo", "other"])
def test_a_family_the_user_told_is_refused_on_the_nim_cli_runner(family: str) -> None:
    code, payload = new_nimcli("--set", f"family={family}", model="acme/some-nim")
    assert (code, payload["errors"][0]["code"]) == (2, "family_runner_unsupported")
    assert "set family=llm" not in payload["errors"][0]["fix"]  # the user chose it: no hint to change it
    assert run_names() == []


def test_a_select_file_of_a_retriever_is_refused_on_the_nim_cli_runner() -> None:
    code, payload = run_cli(
        "nimdeploy.py", "new", "--target", "docker", "--from", str(FIXTURES / "select-embedding-native.json"),
        "--set", "runner=nimcli", "--set", "port=8000", "--set", "confirm_handoff=yes",
    )  # fmt: skip
    assert (code, payload["errors"][0]["code"]) == (2, "family_runner_unsupported")
    assert run_names() == []


@pytest.mark.parametrize("model", [CATALOG, "meta/llama-3.1-8b-instruct", "nvidia/nemotron-nano-12b-v2-vl"])
def test_a_chat_nim_is_still_accepted_on_the_nim_cli_runner(model: str) -> None:
    code, payload = new_nimcli(model=model)
    assert code == 0 and payload["state"] == "render"


def test_the_runner_that_comes_from_the_environment_is_refused_too(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NIM_DEPLOY_RUNNER", "nimcli")
    code, payload = run_cli("nimdeploy.py", "new", "--target", "docker", "--model", "nvidia/nemotron-embed", "--set", "port=8000", "--set", "gpus=0")
    assert (code, payload["errors"][0]["code"]) == (2, "family_runner_unsupported")
    assert "--set runner=docker" in payload["errors"][0]["fix"]
    assert run_names() == []
    code, payload = run_cli("nimdeploy.py", "new", "--target", "docker", "--set", f"image={EMBED}", "--set", "runner=docker", "--set", "gpus=device=0")
    assert code == 0 and payload["state"] == "render"  # the way out the fix names


def test_the_docker_runner_still_gets_the_family_plan_for_the_same_nims() -> None:
    for image in (EMBED, "nvcr.io/nim/nvidia/nemotron-rerank:2.5", "nvcr.io/nim/openfold/openfold2:2.7.0"):
        code, payload = run_cli("nimdeploy.py", "new", "--target", "docker", "--set", f"image={image}", "--set", "gpus=device=0")
        assert code == 0 and payload["state"] == "render", image


def test_the_renderer_of_the_nim_cli_runner_refuses_a_family_it_cannot_start_too() -> None:
    """The second guard: a run made with the docker runner and then switched with `set`. Its `gpus`
    is still the docker value `device=0`, which this runner would also refuse: the family comes first."""
    _, payload = run_cli("nimdeploy.py", "new", "--target", "docker", "--set", f"image={EMBED}", "--set", "gpus=device=0")
    run = payload["facts"]["run_id"]
    code, payload = run_cli("nimdeploy.py", "set", run, "runner=nimcli", "model=nvidia/nemotron-embed")
    assert code == 0  # `set` takes any key: the renderer refuses
    code, payload = run_cli("render_docker.py", "--run", run)
    assert (code, payload["errors"][0]["code"]) == (2, "family_runner_unsupported")
    assert "docker runner" in payload["errors"][0]["fix"]
    assert not (nd.run_dir(run) / "nim-run.sh").exists()
    with pytest.raises(nd.ModelInputError):
        nimcli.render_text({"run_id": "r", "model": EMBED, "port": 8000})
    with pytest.raises(nd.ModelInputError):
        nimcli.render_text({"run_id": "r", "model": "acme/nim", "port": 8000, "family": "bionemo"})


def test_the_nim_cli_script_of_a_chat_nim_is_what_it_was() -> None:
    text = nimcli.render_text({"run_id": "r", "model": "meta/llama-3.1-8b-instruct", "port": 8000})
    assert text.splitlines()[-1] == "nim run meta/llama-3.1-8b-instruct -p 8000 --gpus all -d --no-auto-start </dev/null"
    guess = nimcli.render_text({"run_id": "r", "model": "nvidia/parakeet-ctc-1.1b-asr", "port": 8000})  # `other` from the name
    assert guess.splitlines()[-1].startswith("nim run nvidia/parakeet-ctc-1.1b-asr -p 8000")


def summary_of(code_payload: tuple[int, dict[str, Any]]) -> dict[str, Any]:
    """Render, record a docs check, validate offline and return the approval summary of a new run."""
    code, payload = code_payload
    assert code == 0, payload["errors"]
    run = payload["facts"]["run_id"]
    assert run_cli("render_docker.py", "--run", run)[0] == 0
    docs_cli(run, None)  # type: ignore[arg-type]
    code, payload = run_cli("validate.py", "--run", run, "--offline")
    assert code == 0, payload["errors"]
    code, payload = run_cli("nimdeploy.py", "approval-summary", run)
    assert code == 0, payload["errors"]
    payload["facts"]["run"] = run
    return payload["facts"]


def test_the_summary_of_an_other_nim_on_the_nim_cli_runner_does_not_describe_a_docker_start() -> None:
    facts = summary_of(new_nimcli(model="nvidia/parakeet-ctc-1.1b-asr"))  # `other`, guessed from the name: not refused
    spec = facts["family_spec"]
    assert (spec["family"], spec["family_source"]) == ("other", "name")
    script = (nd.run_dir(facts["run"]) / "nim-run.sh").read_text()
    assert "127.0.0.1" not in script and " -u " not in script and "--restart" not in script and "--shm-size" not in script
    assert spec["publish"] == "every interface, port 8000"  # what `nim run -p 8000` does
    assert "published on every interface: this API has no authentication" in spec["warnings"]
    assert "127.0.0.1" not in json.dumps(spec) and "(this machine only)" not in json.dumps(spec)
    for key, flag in (("user", "-u"), ("shm", "--shm-size"), ("restart", "--restart")):
        assert spec[key] == f"not set by this run (the nim CLI runner passes no {flag})", key
    assert spec["ulimits"] == [] and spec["mounts"] == [] and spec["cache"] is None
    assert any("nim CLI runner" in line and "docker runner" in line for line in spec["warnings"])


def test_the_summary_of_a_vlm_on_the_nim_cli_runner_ignores_bind_address_as_the_script_does() -> None:
    facts = summary_of(new_nimcli("--set", "bind_address=127.0.0.1", model="nvidia/nemotron-nano-12b-v2-vl"))
    spec = facts["family_spec"]
    assert spec["family"] == "vlm" and spec["publish"] == "every interface, port 8000"
    assert "bind_address is ignored by the nim CLI runner: nim run publishes on every address" in spec["warnings"]
    assert "127.0.0.1" not in (nd.run_dir(facts["run"]) / "nim-run.sh").read_text()


def test_the_summary_of_the_docker_runner_is_unchanged() -> None:
    _, payload = run_cli("nimdeploy.py", "new", "--target", "docker", "--set", "image=nvcr.io/nim/nvidia/parakeet-ctc-1.1b-asr:1.0",
                         "--set", "family=other", "--set", "gpus=device=2")  # fmt: skip
    spec = summary_of((0, payload))["family_spec"]
    assert spec["publish"] == "127.0.0.1:8000 (this machine only)" and spec["restart"] == "on-failure:3"
    assert spec["user"] == 'your user and group 0 (-u "$(id -u):0")' and spec["shm"] == "16g"
    assert not any("nim CLI" in line for line in spec["warnings"])


def test_family_spec_of_a_catalog_vlm_on_the_docker_runner_keeps_every_interface() -> None:
    state = make_run({**BASE, "image": "nvcr.io/nim/nvidia/nemotron-nano-12b-v2-vl:1.6.0", "family": "vlm"}, target="docker", state="approve")
    spec = nextstep.family_spec(state)
    assert spec["publish"] == "every interface, port 8000" and spec["restart"] == "unless-stopped"
    assert not any("nim CLI" in line for line in spec["warnings"])


def test_refusal_rules_of_the_runner_follow_the_rules_of_helm_and_the_operator() -> None:
    for family in ("embedding", "reranking", "bionemo"):
        for how in ("input", "label", "name"):
            found = families.runner_refusal(family, "nimcli", how)
            assert found is not None and found[0] == "family_runner_unsupported", (family, how)
            assert families.runner_refusal(family, "docker", how) is None
    assert families.runner_refusal("other", "nimcli", "input") is not None
    assert families.runner_refusal("other", "nimcli", "label") is not None
    assert families.runner_refusal("other", "nimcli", "name") is None  # a guess from the name warns, as for Helm
    for family in ("llm", "vlm"):
        assert families.runner_refusal(family, "nimcli", "input") is None


# --- endpoint.json carries the family keys ------------------------------------------------------------


def verify_run(capsys: pytest.CaptureFixture[str], *argv: str) -> dict[str, Any]:
    code = 0
    try:
        verify.main(list(argv))
    except SystemExit as exit_info:
        code = int(exit_info.code or 0)
    payload = json.loads(capsys.readouterr().out)
    assert_contract(payload)
    assert code == 0, payload
    return payload


def record_ok(capsys: pytest.CaptureFixture[str], run: str = "run1") -> dict[str, Any]:
    """`nimdeploy.py record RUN --result ok`, then the endpoint.json it published."""
    code, payload = cli(capsys, "record", run, "--result", "ok")
    assert code == 0 and payload["facts"]["endpoint_file"], payload
    path = Path(payload["facts"]["endpoint_file"])
    assert path == nd.run_dir(run) / "endpoint.json"
    return json.loads(path.read_text())


BASE_KEYS = {
    "schema", "run_id", "target", "result", "endpoint", "model", "served_models", "image", "model_profile",
    "profile_check", "context", "namespace", "port_forward", "recorded_at",
}  # fmt: skip
FAMILY_KEYS = {
    "family", "family_source", "profile_mode", "verified", "gpus", "api", "request_path", "health_path",
    "smoke_level", "smoke_checks", "startup_seconds", "nim_name", "modalities", "runtime_env",
}  # fmt: skip


def test_record_publishes_the_family_keys_of_a_tested_embedding_nim(capsys: pytest.CaptureFixture[str]) -> None:
    make_run({**BASE, "image": EMBED, "engine_model_name": "nvidia/Nemotron-3.5-Embed-1B-BF16", "precision": "fp16"},
             target="docker", state="apply")  # fmt: skip
    with fake_nim("embedding") as nim:
        verify_run(capsys, "ready", "--url", nim.url, "--run", "run1", "--timeout", "5")
        verify_run(capsys, "smoke", "--url", nim.url, "--run", "run1")
    data = record_ok(capsys)
    assert BASE_KEYS | FAMILY_KEYS | {"dimension", "input_type_required"} <= set(data)
    assert (data["family"], data["family_source"], data["api"]) == ("embedding", "name", "openai-embeddings")
    assert (data["request_path"], data["health_path"]) == ("/v1/embeddings", "/v1/health/ready")
    assert (data["smoke_level"], data["smoke_checks"], data["verified"]) == ("request", {"embedding": "pass"}, True)
    assert (data["dimension"], data["modalities"], data["gpus"]) == (8, ["text"], 1)
    assert (data["nim_name"], data["profile_mode"]) == ("nvidia/nemotron-embed", "automatic")
    assert data["runtime_env"] == {"NIM_ENGINE_MODEL_NAME": "nvidia/Nemotron-3.5-Embed-1B-BF16", "NIM_ENGINE_PRECISION": "fp16"}
    assert (data["schema"], data["result"], data["endpoint"], data["model"]) == (nimdeploy.ENDPOINT_SCHEMA, "ok", nim.url, "org/Fake-Model")


def test_a_health_only_smoke_is_published_as_not_verified(capsys: pytest.CaptureFixture[str]) -> None:
    make_run({**BASE, "image": DIFFDOCK}, target="docker", state="apply")  # a BioNeMo NIM with no documented request
    with fake_nim("bionemo") as nim:
        verify_run(capsys, "ready", "--url", nim.url, "--run", "run1", "--timeout", "5")
        smoke = verify_run(capsys, "smoke", "--url", nim.url, "--run", "run1")["facts"]
    assert smoke["smoke_level"] == "health_only" and smoke["verified"] is False
    data = record_ok(capsys)  # the user said yes to "ready but not tested"
    assert data["verified"] is False and data["smoke_level"] == "health_only"
    assert data["smoke_checks"] == {} and data["request_path"] is None
    assert (data["family"], data["nim_name"], data["model"]) == ("bionemo", "mit/diffdock", "diffdock")
    assert "dimension" not in data and "model_free" not in data
    line = json.loads((nd.runs_root() / "runs.jsonl").read_text().splitlines()[-1])
    assert (line["verified"], line["smoke_level"]) == (False, "health_only")  # the run log says the same


def test_a_catalog_chat_run_gets_the_family_keys_too(capsys: pytest.CaptureFixture[str]) -> None:
    make_run({**BASE, "image": CATALOG}, target="docker", state="apply")
    with fake_nim("llm") as nim:
        verify_run(capsys, "ready", "--url", nim.url, "--run", "run1", "--timeout", "5")
        verify_run(capsys, "smoke", "--url", nim.url, "--run", "run1")
    data = record_ok(capsys)
    assert BASE_KEYS | FAMILY_KEYS <= set(data) and "dimension" not in data and "model_free" not in data
    assert (data["family"], data["family_source"], data["api"]) == ("llm", "default", "openai-chat")
    assert (data["request_path"], data["smoke_level"], data["smoke_checks"], data["verified"]) == (
        "/v1/chat/completions", "request", {"text": "pass"}, True)  # fmt: skip
    assert data["modalities"] == ["text"] and data["nim_name"] == "meta/llama-3.1-8b-instruct"


@pytest.mark.parametrize("family", ["embedding", "reranking", "bionemo", "vlm", "model-free"])
def test_record_publishes_the_extras_of_the_golden_run_states(family: str, capsys: pytest.CaptureFixture[str]) -> None:
    state = json.loads((FIXTURES / f"run-state-{family}-verified.json").read_text())
    expected = json.loads((FIXTURES / f"endpoint-extras-{family}.json").read_text())
    verified = state["verify"]
    verified["smoke"]["url"] = verified["ready"]["url"]  # the smoke of a real run names the url it checked
    nd.save_state(state)
    data = record_ok(capsys, state["run_id"])
    assert {key: data[key] for key in expected} == expected
    assert set(data) == BASE_KEYS | set(expected)  # the base keys and the family keys, nothing else
    assert data["schema"] == nimdeploy.ENDPOINT_SCHEMA and data["run_id"] == state["run_id"]


def test_the_family_keys_never_replace_a_base_key() -> None:
    assert not BASE_KEYS & set(endpoint_extras.fields_for(json.loads((FIXTURES / "run-state-model-free-verified.json").read_text())))
    assert not BASE_KEYS & FAMILY_KEYS


def test_a_run_whose_family_keys_cannot_be_read_is_still_recorded_without_the_file(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    make_run({**BASE, "image": EMBED}, target="docker", state="apply")
    with fake_nim("embedding") as nim:
        verify_run(capsys, "ready", "--url", nim.url, "--run", "run1", "--timeout", "5")
        verify_run(capsys, "smoke", "--url", nim.url, "--run", "run1")

    def broken(_state: dict[str, Any]) -> dict[str, Any]:
        raise ValueError("extra_args 'x' looks like a credential")

    monkeypatch.setattr(endpoint_extras, "fields_for", broken)
    code, payload = cli(capsys, "record", "run1", "--result", "ok")
    assert code == 0 and payload["facts"]["endpoint_file"] is None
    assert payload["facts"]["endpoint_file_skipped"].startswith("the family keys of this run could not be read")
    assert not (nd.run_dir("run1") / "endpoint.json").exists()
    assert nd.load_state("run1")["state"] == "done"  # the outcome is recorded all the same


def test_no_endpoint_file_is_written_without_a_passed_smoke(capsys: pytest.CaptureFixture[str]) -> None:
    make_run({**BASE, "image": EMBED}, target="docker", state="verify")
    code, payload = cli(capsys, "record", "run1", "--result", "ok")
    assert code == 0 and payload["facts"]["endpoint_file"] is None
    assert not (nd.run_dir("run1") / "endpoint.json").exists()
