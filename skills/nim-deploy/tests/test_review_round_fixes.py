# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Fixes from a second review of the non-LLM family support: an image that replaces the one
nim-select chose, a request file that hides a credential in its route or key, a number that is not
finite, a link swapped in after the check, the approval summary of a run that does not mount
its weights folder, the 51st served id, and the triage rules for a workspace error."""

from __future__ import annotations

import json
import math
import os
import re
from pathlib import Path
from typing import Any

import families
import nd_common as nd
import nextstep
import pytest
import render_k8s
import verify
from _testkit import TESTS, make_run
from _testkit import runs_home as runs_home
from test_family_handoff import cli

pytestmark = pytest.mark.usefixtures("runs_home")

FIXTURES = TESTS / "fixtures"
EMBED = "nvcr.io/nim/nvidia/nemotron-embed:2.5"
HELM = ("new", "--target", "helm", "--from", str(FIXTURES / "select-vlm.json"), "--set", "context=c", "--set",
        "namespace=n", "--set", "name=x", "--set", "ngc_secret=ngc", "--set", "placement=none",
        "--set", "confirm_handoff=yes")  # fmt: skip


def run_inputs(payload: dict[str, Any]) -> dict[str, Any]:
    return nd.run_inputs(nd.load_state(payload["facts"]["run_id"]))


# --- a changed image drops what nim-select said about the old one -------------------------------------


def test_an_embedding_image_over_a_vlm_select_file_is_refused_for_helm(capsys: pytest.CaptureFixture[str]) -> None:
    code, payload = cli(capsys, *HELM, "--set", f"image={EMBED}")
    assert code != 0 and [e["code"] for e in payload["errors"]] == ["helm_chart_not_supported"], payload


def test_set_image_later_drops_the_selected_family_but_not_the_users(capsys: pytest.CaptureFixture[str]) -> None:
    code, payload = cli(capsys, *HELM)
    run = payload["facts"]["run_id"]
    assert run_inputs(payload)["family"] == "vlm"
    cli(capsys, "set", run, f"image={EMBED}")
    inputs = nd.run_inputs(nd.load_state(run))
    assert families.detect(inputs) == ("embedding", "name") and "nim_name" not in inputs
    with pytest.raises(nd.ModelInputError):
        render_k8s.render_helm({**inputs, "run_id": "r"})
    assert nextstep.family_summary(nd.load_state(run)) == {"value": "embedding", "source": "name"}
    code, payload = cli(capsys, *HELM, "--set", "family=vlm", "--set", f"image={EMBED}")  # the user's word stays
    assert families.detect(run_inputs(payload)) == ("vlm", "input")


def test_a_new_tag_of_the_same_image_keeps_what_nim_select_said(capsys: pytest.CaptureFixture[str]) -> None:
    code, payload = cli(capsys, *HELM, "--set", "image=nvcr.io/nim/nvidia/nemotron-nano-12b-v2-vl:1.7.0")
    inputs = run_inputs(payload)
    assert inputs["family"] == "vlm" and inputs["nim_name"] == "nvidia/nemotron-nano-12b-v2-vl"


# --- the request file ------------------------------------------------------------------------------


def request(tmp_path: Path, text: Any, name: str = "r.json") -> str:
    path = tmp_path / name
    path.write_text(text if isinstance(text, str) else json.dumps(text))
    return str(path)


def refuse(path: str) -> str:
    with pytest.raises(families.ModelInputError) as raised:
        families.check_request_file(path)
    assert raised.value.code == "request_file_invalid"
    return str(raised.value)


TOKEN = "nvapi-" + "a" * 30


def test_a_credential_in_the_route_or_a_top_level_key_is_refused_and_never_printed(tmp_path: Path) -> None:
    for data in (
        {"path": f"/{TOKEN}", "body": {"a": 1}},
        {"path": "/predict", "body": {TOKEN: 1}},
        {"path": "/predict", "body": {"hf_" + "b" * 30: "x"}},
    ):
        message = refuse(request(tmp_path, data))
        assert "nvapi-" not in message and "hf_" not in message
    good = {"path": "/predict", "body": {"max_tokens": 4, "num_tokens": 2, "top_k": 1}}
    assert families.check_request_file(request(tmp_path, good))["body"] == good["body"]


@pytest.mark.parametrize("text", [
    '{"path": "/p", "body": {"x": NaN}}', '{"path": "/p", "body": {"x": [Infinity]}}',
    '{"path": "/p", "body": {"x": -Infinity}}', '{"path": "/p", "body": {"x": 1e999}}',
    '{"path": "/p", "body": {"x": {"y": [1, -1e999]}}}',
])  # fmt: skip
def test_a_number_that_is_not_finite_is_request_file_invalid(tmp_path: Path, text: str) -> None:
    refuse(request(tmp_path, text))


def test_ordinary_numbers_stay_valid(tmp_path: Path) -> None:
    body = {"x": [1, 2.5, -3e10, 10**400, 0.0]}
    assert families.check_request_file(request(tmp_path, {"path": "/p", "body": body}))["body"] == body


@pytest.mark.parametrize(("timeout", "ok"), [(0.5, False), (0.99, False), (0, False), (1, True), (1.5, True),
                                             (families.MAX_SMOKE_TIMEOUT_S, True),
                                             (families.MAX_SMOKE_TIMEOUT_S + 1, False)])  # fmt: skip
def test_the_timeout_is_from_one_second(tmp_path: Path, timeout: float, ok: bool) -> None:
    path = request(tmp_path, {"path": "/p", "body": {"a": 1}, "timeout_s": timeout})
    if ok:
        assert families.check_request_file(path)["timeout_s"] == timeout
    else:
        refuse(path)


@pytest.mark.skipif(not hasattr(os, "O_NOFOLLOW"), reason="needs O_NOFOLLOW")
def test_a_link_that_appears_after_the_check_is_not_followed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    real = request(tmp_path, {"path": "/p", "body": {"a": 1}}, "real.json")
    link = tmp_path / "link.json"
    link.symlink_to(real)
    monkeypatch.setattr(os, "lstat", lambda path: os.stat(real))  # the check saw a regular file
    refuse(str(link))
    assert families.check_request_file(real)["path"] == "/p"


def test_the_reader_stays_bounded(tmp_path: Path) -> None:
    refuse(request(tmp_path, '{"path": "/p", "body": {"a": "' + "x" * (families.MAX_REQUEST_FILE + 5) + '"}}'))


def test_a_huge_integer_in_an_embedding_answer_is_a_verdict_not_a_crash() -> None:
    step = {"step": "embedding", "body": {"input": ["a"]}}
    for vector in ([10**400, 1.0], [1.0, 10**400]):
        ok, _, reason = families._judge_embedding(step, {"data": [{"embedding": vector}]})
        assert (ok, reason) == (False, "empty_embedding")
    assert families._judge_embedding(step, {"data": [{"embedding": [1, 2.5, -3]}]})[0] is True
    assert not families._finite(math.inf) and not families._finite(10**400) and families._finite(7)


# --- the approval summary ---------------------------------------------------------------------------

KUBE_VLM = {
    "image": "nvcr.io/nim/nvidia/vllm-model-free:1.0", "family": "vlm", "model_path": "hf://org/m",
    "hf_token_secret": "hf-secret", "name": "x", "namespace": "n", "context": "c", "gpus": "1",
    "ngc_secret": "ngc",
}  # fmt: skip


def test_family_spec_credentials_are_the_ones_of_the_run() -> None:
    state = make_run(KUBE_VLM, target="nim-operator", state="approve")
    shown = nextstep.family_spec(state)["credentials"]
    assert shown["optional"] == ["HF_TOKEN"] == nextstep.credentials_summary(state)["optional"]
    assert shown["required"] == ["NGC_API_KEY"]


def test_weights_source_says_so_when_the_run_does_not_mount_the_folder() -> None:
    vlm = {"image": "nvcr.io/nim/nvidia/nemotron-nano-12b-v2-vl:1.6.0", "family": "vlm", "name": "x", "gpus": "all",
           "weights_dir": "/data/w", "port": 8000, "container_port": 8000}  # fmt: skip
    text = nextstep.family_spec(make_run(vlm, target="docker", state="approve"))["weights_source"]
    assert "ignored" in text and "read-only" not in text
    native = {**vlm, "image": EMBED, "family": "embedding"}
    spec = nextstep.family_spec(make_run(native, target="docker", state="approve", run_id="run2"))
    assert spec["weights_source"] == "folder /data/w, read-only"


# --- verify -----------------------------------------------------------------------------------------


def test_the_51st_served_id_can_be_chosen_and_the_report_stays_short(monkeypatch: pytest.MonkeyPatch,
                                                                     capsys: pytest.CaptureFixture[str]) -> None:
    served = [f"org/model-{i:02d}" for i in range(51)]
    monkeypatch.setattr(verify, "get_json", lambda url, body=None, timeout=10: (200, {"data": [{"id": i} for i in served]}, ""))
    assert verify.resolve_model(None, None, "http://127.0.0.1:9", served[50]) == served[50]  # type: ignore[arg-type]
    assert len(verify.served_ids("http://127.0.0.1:9")[1]) == 50
    long_id = "org/" + "m" * 300
    monkeypatch.setattr(verify, "get_json", lambda url, body=None, timeout=10: (200, {"data": [{"id": long_id}]}, ""))
    assert verify.resolve_model(None, None, "http://127.0.0.1:9", long_id) == long_id
    assert len(verify.shown_id(long_id) or "") == 128
    with pytest.raises(SystemExit):  # asking for a missing id with 51 served: the list shown is 50 long
        monkeypatch.setattr(verify, "get_json", lambda url, body=None, timeout=10: (200, {"data": [{"id": i} for i in served]}, ""))
        verify.resolve_model(None, None, "http://127.0.0.1:9", "org/nothing")  # type: ignore[arg-type]
    assert len(json.loads(capsys.readouterr().out)["facts"]["served_models"]) == 50


# --- triage and the texts -----------------------------------------------------------------------------


def hits(line: str) -> list[str]:
    rules = json.loads((Path(verify.__file__).parent / "log-triage.json").read_text())
    return [rule["id"] for rule in rules if re.search(rule["pattern"], line, re.I)]


def test_a_read_only_workspace_cache_is_still_a_cache_problem() -> None:
    assert hits("OSError: Read-only file system: '/opt/nim/workspace/.cache'") == ["cache-permission"]
    assert hits("PermissionError: [Errno 13] Permission denied: '/opt/nim/workspace/x'") == ["bio-workspace-permission"]
    assert hits("PermissionError: [Errno 13] Permission denied: '/opt/nim/.cache/x'") == ["cache-permission"]


def test_the_other_family_is_told_to_set_the_host_user_off() -> None:
    rules = {rule["id"]: rule for rule in json.loads((Path(verify.__file__).parent / "log-triage.json").read_text())}
    fix = rules["bio-workspace-permission"]["fix"]
    assert "run_as_host_user=false" in fix and "keep run_as_host_user=true" in fix
    page = (TESTS.parent / "references" / "troubleshooting.md").read_text()
    assert "other, set `run_as_host_user=false`" in page


def test_the_waiting_rules_agree_that_polling_is_not_a_retry() -> None:
    root = TESTS.parent
    skill = (root / "SKILL.md").read_text()
    assert "model-free or BioNeMo first start" in skill and "native embedding or reranking 2.x image" in skill
    assert "polling is not a failure retry" in (root / "references" / "families.md").read_text()
    assert "Readiness polling is not a retry" in (root / "references" / "troubleshooting.md").read_text()
    assert len(skill) // 4 < 5000
