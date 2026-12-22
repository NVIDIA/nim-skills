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

# Each case's requirements are independent of the fixture's model inventory.
CASE_MODELS = {
    "real-speed-with-baseline-endpoint": {"http://gpu-01:8000": "qwen7b", "http://gpu-02:8000": "qwen7b"},
    "real-accuracy-after-tune": {"http://gpu-03:8000": "kvfp8"},
    "real-both-no-baseline": {"http://gpu-01:8000": "llama8b"},
    "real-vlm-speed": {"http://gpu-01:8000": "qwen-vl"},
    "real-vlm-accuracy": {"http://gpu-01:8000": "qwen-vl", "http://judge:8000": "big-judge"},
    "trick-self-judging": {"http://gpu-01:8000": "qwen-vl"},
    "real-baseline-auth-options-stay-in-approved-plan": {
        "http://candidate.example:8000": "candidate-model",
        "http://baseline.example:8000": "baseline-model",
    },
}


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
        case_id = case["id"]
        text = case["question"]
        routed_bases = set()
        for base in re.findall(r"(https?://[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*(?::\d+)?)", text):
            host = base.split("//")[1].split(":")[0]
            if host in ("localhost", "127.0.0.1") or host in UNROUTED:
                continue
            assert base + "/v1/models" in ROUTES, f"{case_id}: {base} has no route"
            routed_bases.add(base)
        expected = CASE_MODELS.get(case_id, {})
        assert routed_bases == expected.keys(), f"{case_id}: update CASE_MODELS to match the case's endpoints"
        for base, model in expected.items():
            assert re.search(rf"\b{re.escape(model)}\b", text), f"{case_id}: case no longer names {model}"
            assert model in served(base), f"{case_id}: {base} does not serve {model}"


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
    def run(*args):
        return subprocess.run([sys.executable, "-I", str(FAKE / "fake_curl.py"), real_curl, *args],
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
