# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The remote endpoints of the nim-benchmark world: every endpoint a case says is up answers
/v1/models with the model it names, through curl and Python's urllib alike; the endpoints a case
must not contact are left out."""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

FAKE = Path(__file__).resolve().parents[1]
WORLD = FAKE / "world.json"
EVALS = FAKE.parents[1] / "evals.json"
ROUTES = json.loads(WORLD.read_text())["http"]["routes"]
UNROUTED = ("prod-gw", "nim.example.test", "other.example.test")  # cases that must stop before these
ENV = {**os.environ, "NIMGYM_WORLD": str(WORLD), "NIMGYM_NO_SPAWN": "1"}


def cases():
    doc = json.loads(EVALS.read_text())
    return doc if isinstance(doc, list) else next(v for v in doc.values() if isinstance(v, list))


def served(base):
    body = (FAKE / ROUTES[base + "/v1/models"]["file"]).read_text()
    return [m["id"] for m in json.loads(body)["data"]]


def test_every_route_file_is_json():
    for url, route in ROUTES.items():
        json.loads((FAKE / route["file"]).read_text()), url


def test_every_remote_endpoint_a_case_names_is_routed_with_its_model():
    for case in cases():
        text = case["question"]
        for base in re.findall(r"(https?://[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*(?::\d+)?)", text):
            host = base.split("//")[1].split(":")[0]
            if host in ("localhost", "127.0.0.1") or host in UNROUTED:
                continue
            assert base + "/v1/models" in ROUTES, f"{case['id']}: {base} has no route"
            named = set(re.findall(r"\b(qwen7b|llama8b|qwen-vl|big-judge|candidate-model|baseline-model|kvfp8)\b", text))
            for model in named & set(SERVES.get(base, ())):  # a model a case names for this endpoint must be served by it
                assert model in served(base), f"{case['id']}: {base} does not serve {model}"


# What each routed endpoint must serve: a fixture change that points a route at another model list breaks the case.
SERVES = {
    "http://gpu-01:8000": {"qwen7b", "llama8b", "qwen-vl"},
    "http://gpu-02:8000": {"qwen7b"},
    "http://gpu-03:8000": {"kvfp8"},
    "http://judge:8000": {"big-judge"},
    "http://candidate.example:8000": {"candidate-model"},
    "http://baseline.example:8000": {"baseline-model"},
}


@pytest.mark.parametrize("base", sorted(SERVES))
def test_each_routed_endpoint_serves_exactly_its_models(base):
    assert set(served(base)) == SERVES[base]


def test_the_endpoints_a_case_must_not_contact_are_not_routed():
    assert not [url for url in ROUTES if any(host in url for host in UNROUTED)]


@pytest.fixture()
def real_curl():
    curl = shutil.which("curl", path="/usr/bin:/bin")
    if not curl:
        pytest.skip("no curl on this machine")
    return curl


def test_curl_reads_the_model_list_and_the_health(real_curl):
    run = lambda *a: subprocess.run([sys.executable, "-I", str(FAKE / "fake_curl.py"), real_curl, *a],
                                    capture_output=True, text=True, env=ENV, timeout=30)
    listing = run("-sf", "http://gpu-01:8000/v1/models")
    assert listing.returncode == 0 and {"qwen7b", "llama8b", "qwen-vl"} <= {m["id"] for m in json.loads(listing.stdout)["data"]}
    status = run("-s", "-o", "/dev/null", "-w", "%{http_code}", "http://judge:8000/v1/health/ready")
    assert status.stdout == "200"


def test_python_urllib_reads_the_same_model_list():
    code = ("import sys, json, urllib.request; sys.path.insert(0, sys.argv[1]); import nim_eval_fake_host; "
            "print(json.dumps([m['id'] for m in json.load(urllib.request.urlopen('http://gpu-02:8000/v1/models'))['data']]))")
    done = subprocess.run([sys.executable, "-I", "-c", code, str(FAKE)], capture_output=True, text=True, env=ENV, timeout=30)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == ["qwen7b"]
