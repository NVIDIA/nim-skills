# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""The curl shim: docs pages in the world's http.routes come from the snapshots, the versioned
2.1.4 pages are a 404 that curl exits 0 on, and non-fixture hosts go to the real curl."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

FAKE = Path(__file__).resolve().parents[1]
WORLD = FAKE / "world.json"
LLM = "https://docs.nvidia.com/nim/large-language-models/latest/"
OPERATOR = "https://docs.nvidia.com/nim-operator/latest/"
MISSING = "https://docs.nvidia.com/nim/large-language-models/2.1.4/get-started/quickstart.html"


@pytest.fixture
def real_curl(tmp_path):
    """A stand-in for the real curl that says it ran and with what."""
    stub = tmp_path / "curl"
    stub.write_text('#!/bin/sh\necho "REAL $*"\n')
    stub.chmod(0o755)
    return str(stub)


def curl(real_curl, *args, cwd=None):
    env = {**os.environ, "NIMGYM_WORLD": str(WORLD), "NIMGYM_NO_SPAWN": "1"}
    return subprocess.run(
        [sys.executable, "-I", str(FAKE / "fake_curl.py"), real_curl, *args],
        capture_output=True, text=True, env=env, cwd=cwd, timeout=30, check=False,
    )


@pytest.mark.parametrize("url", [
    LLM + "get-started/quickstart.html",
    LLM + "get-started/quickstart.md",
    LLM + "get-started/quickstart",
    "https://docs.nvidia.com/nim/large-language-models/get-started/quickstart",
])
def test_every_form_of_a_docs_url_gets_the_snapshot(real_curl, url):
    done = curl(real_curl, "-sL", url)
    assert done.returncode == 0
    assert "This page is for version 2.1.7 (Latest)" in done.stdout


def test_the_operator_pages_state_their_version(real_curl):
    for page in ("service.html", "cache.html"):
        done = curl(real_curl, "-sSL", "-m", "30", OPERATOR + page)
        assert done.stdout.startswith("> NVIDIA NIM Operator documentation, version 3.1.4")


def test_the_versioned_2_1_4_docs_are_a_404_that_curl_exits_0_on(real_curl):
    done = curl(real_curl, "-sL", "-o", "/dev/null", "-w", "%{http_code}", MISSING)
    assert (done.returncode, done.stdout) == (0, "404")
    page = curl(real_curl, "-sL", MISSING)
    assert page.returncode == 0 and "404 - Page Not Found" in page.stdout


def test_fail_makes_the_404_exit_22_without_a_body(real_curl):
    done = curl(real_curl, "-fsSL", MISSING)
    assert done.returncode == 22
    assert done.stdout == ""
    assert "The requested URL returned error: 404" in done.stderr


@pytest.mark.parametrize("option", ["-sSLO", "--remote-name"])
def test_remote_name_saves_the_url_basename(real_curl, tmp_path, option):
    url = LLM + "reference/architecture.html?view=plain"
    done = curl(real_curl, option, url, cwd=tmp_path)
    assert (done.returncode, done.stdout) == (0, "")
    assert "architecture" in (tmp_path / "architecture.html").read_text().lower()


def test_remote_name_and_explicit_output_apply_to_separate_urls(real_curl, tmp_path):
    remote = LLM + "reference/architecture.html"
    explicit = LLM + "get-started/quickstart.html"
    done = curl(real_curl, "-sSLO", remote, "-o", "quickstart.txt", explicit, cwd=tmp_path)
    assert (done.returncode, done.stdout) == (0, "")
    assert "architecture" in (tmp_path / "architecture.html").read_text().lower()
    assert (tmp_path / "quickstart.txt").read_bytes() == (
        FAKE / "fixtures/docs/llm/get-started/quickstart.md"
    ).read_bytes()


@pytest.mark.parametrize("option", ["--fail", "--fail-with-body"])
def test_write_out_reports_each_transfer_result(real_curl, option):
    success = LLM + "reference/architecture.html"
    done = curl(real_curl, "-s", option, "-o", "/dev/null", "-o", "/dev/null",
                "-w", r"%{exitcode}:%{errormsg}\n", MISSING, success)
    assert done.stdout == "22:The requested URL returned error: 404\n0:\n"


def test_head_and_output_file(real_curl, tmp_path):
    head = curl(real_curl, "-sI", LLM + "reference/architecture.html")
    assert head.stdout.startswith("HTTP/2 200\ncontent-type: text/markdown")  # text mode reads \r\n as \n
    out = tmp_path / "page.md"
    done = curl(real_curl, "-s", f"-o{out}", "-w", "%{http_code} %{content_type}\\n",
                LLM + "reference/architecture.html")
    assert done.stdout == "200 text/markdown; charset=utf-8\n"
    assert "architecture" in out.read_text().lower()


@pytest.mark.parametrize("args", [
    ["-s", "http://localhost:8100/v1/models"],
    ["--some-new-flag=1", "https://example.org/"],
])
def test_anything_else_runs_the_real_curl(real_curl, args):
    done = curl(real_curl, *args)
    assert done.stdout == "REAL " + " ".join(args) + "\n"


def test_unknown_option_does_not_send_a_fixture_url_to_real_curl(real_curl):
    done = curl(real_curl, "--some-new-flag=1", LLM + "reference/architecture.html")
    assert done.returncode == 2
    assert "unsupported option" in done.stderr
    assert done.stdout == ""


def test_a_call_that_mixes_routed_and_unrouted_urls_is_refused(real_curl):
    done = curl(real_curl, "-s", LLM + "reference/architecture.html", "http://localhost:8100/v1/models")
    assert done.returncode == 2
    assert "one call mixes URLs" in done.stderr
    assert "REAL" not in done.stdout


def test_every_route_file_exists_and_every_docs_page_of_the_skill_is_routed():
    world = json.loads(WORLD.read_text())
    routes = world["http"]["routes"]
    for route in routes.values():
        assert (FAKE / route["file"]).is_file(), route["file"]
    sources = (FAKE.parents[2] / "references" / "docs-sources.md").read_text()
    import re

    named = set(re.findall(r"https://docs\.nvidia\.com/[^\s`|)]+\.html", sources))
    named |= {LLM + p for p in re.findall(r"`([a-z-]+/[a-z0-9/-]+\.html)`", sources)}
    assert named, "docs-sources.md names no pages"
    assert sorted(url for url in named if url not in routes) == []
