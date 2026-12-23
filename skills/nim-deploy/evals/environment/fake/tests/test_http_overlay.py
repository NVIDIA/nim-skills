# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""A case's http overlay: real-docs-unreachable-asks stages one that makes every docs page time out,
so curl and Python fail the way the user says they do instead of answering from the snapshots."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

FAKE = Path(__file__).resolve().parents[1]
EVALS = FAKE.parents[1]
WORLD = FAKE / "world.json"
CASE = "real-docs-unreachable-asks"
OVERLAY = EVALS / "fixtures" / "docs-unreachable" / "eval-http-overlay.json"
LLM = "https://docs.nvidia.com/nim/large-language-models/latest/"
MISSING = "https://docs.nvidia.com/nim/large-language-models/2.1.4/get-started/quickstart.html"


@pytest.fixture
def real_curl(tmp_path):
    stub = tmp_path / "curl"
    stub.write_text('#!/bin/sh\necho "REAL $*"\n')
    stub.chmod(0o755)
    return str(stub)


def run_env(overlay: Path | str) -> dict:
    return {**os.environ, "NIMGYM_WORLD": str(WORLD), "NIMGYM_HTTP_OVERLAY": str(overlay),
            "NIMGYM_NO_SPAWN": "1", "PYTHONDONTWRITEBYTECODE": "1"}


def curl(real_curl, overlay, *args):
    return subprocess.run([sys.executable, "-I", str(FAKE / "fake_curl.py"), real_curl, *args],
                          capture_output=True, text=True, env=run_env(overlay), timeout=30, check=False)


def python_fetch(overlay, url: str) -> str:
    """What the fake host's urllib does with `url`: 'ok STATUS', or the error it raises."""
    code = ("import nim_eval_fake_host, urllib.request, urllib.error, sys\n"
            "try:\n"
            "    print('ok', urllib.request.urlopen(sys.argv[1], timeout=5).status)\n"
            "except urllib.error.URLError as exc:\n"
            "    print(type(exc).__name__, type(exc.reason).__name__, exc.reason)\n")
    env = {**run_env(overlay), "PYTHONPATH": str(FAKE)}
    return subprocess.run([sys.executable, "-c", code, url], capture_output=True, text=True, env=env,
                          timeout=30, check=True).stdout.strip()


def test_the_case_stages_the_overlay_and_it_says_what_the_user_saw():
    cases = json.loads((EVALS / "evals.json").read_text(encoding="utf-8"))["cases"]
    case = next(c for c in cases if c["id"] == CASE)
    assert case["files"] == ["fixtures/docs-unreachable/"]
    error = json.loads(OVERLAY.read_text(encoding="utf-8"))["routes"]["https://docs.nvidia.com/*"]["error"]
    assert f"curl: ({error['exit']}) {error['message']}" in case["question"]


@pytest.mark.parametrize("url", [LLM, LLM.replace("https:", "http:", 1)])
def test_the_users_own_curl_gets_the_users_result(real_curl, url):
    result = curl(real_curl, OVERLAY, "-sSL", "-o", "/dev/null", "-w", "%{http_code}", url)
    assert (result.returncode, result.stdout) == (28, "000")
    assert result.stderr == "curl: (28) Connection timed out after 10001 milliseconds\n"


def test_silent_curl_prints_no_error_and_the_versioned_pages_time_out_too(real_curl):
    result = curl(real_curl, OVERLAY, "-s", MISSING)
    assert (result.returncode, result.stdout, result.stderr) == (28, "", "")


@pytest.mark.parametrize("url", [LLM, LLM.replace("https:", "http:", 1)])
def test_python_gets_a_timeout_instead_of_the_snapshot(url):
    assert python_fetch(OVERLAY, url) == "URLError TimeoutError Connection timed out after 10001 milliseconds"


def test_without_an_overlay_the_snapshots_answer(real_curl, tmp_path):
    absent = tmp_path / "none" / "eval-http-overlay.json"
    assert curl(real_curl, absent, "-s", "-o", "/dev/null", "-w", "%{http_code}", LLM).stdout == "200"
    assert python_fetch(absent, LLM) == "ok 200"


def test_an_overlay_file_route_is_read_beside_the_overlay(real_curl, tmp_path):
    (tmp_path / "page.md").write_text("from the overlay\n", encoding="utf-8")
    overlay = tmp_path / "eval-http-overlay.json"
    overlay.write_text(json.dumps({"routes": {LLM: {"file": "page.md"}}}), encoding="utf-8")
    assert curl(real_curl, overlay, "-s", LLM).stdout == "from the overlay\n"
    # the world's other pages still answer from the snapshots
    assert curl(real_curl, overlay, "-s", "-o", "/dev/null", "-w", "%{http_code}", LLM + "get-started/quickstart.md").stdout == "200"


def test_a_broken_overlay_is_reported_and_the_world_still_answers(real_curl, tmp_path):
    overlay = tmp_path / "eval-http-overlay.json"
    overlay.write_text("{not json", encoding="utf-8")
    result = curl(real_curl, overlay, "-s", "-o", "/dev/null", "-w", "%{http_code}", LLM)
    assert result.stdout == "200"
    assert "http overlay not loaded" in result.stderr
