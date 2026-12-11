# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Tests of what the nim-smoke-check evals add to the fake host: a docker daemon with one NIM
container, and fake NIM endpoints on localhost that start on demand.

Run from the repository root: pytest skills/nim-smoke-check/evals/environment/fake/tests
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

FAKE = Path(__file__).resolve().parents[1]
WORLD = FAKE / "world.json"
sys.path.insert(0, str(FAKE))

import fake_nim  # noqa: E402
import fake_tool  # noqa: E402

IMAGE = "nvcr.io/nim/meta/llama-3.1-8b-instruct:2.1.6"


@pytest.fixture
def world() -> dict:
    return fake_tool.load_world(str(WORLD))


def run(world: dict, tool: str, *args: str) -> tuple[int, str, str]:
    return fake_tool.HANDLERS[tool](world, list(args))


def post(url: str, body: dict, timeout: float = 30) -> tuple[int, dict]:
    request = urllib.request.Request(
        url, json.dumps(body).encode(), {"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


def get(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=30) as response:
        return json.loads(response.read())


@pytest.fixture
def endpoint():
    """Start one endpoint of the world on a free port; yield a function name -> base URL."""
    started: list[fake_nim.FakeNim] = []

    def start(port: int) -> str:
        [entry] = [e for e in fake_nim.load_endpoints(str(WORLD)) if e["port"] == port]
        nim = fake_nim.FakeNim(entry["model"], port=0, **fake_nim.knobs_of(entry)).start()
        started.append(nim)
        return nim.url

    yield start
    for nim in started:
        nim.stop()


# --- docker --------------------------------------------------------------------------------------


def test_ps_lists_the_nim_container(world):
    code, out, _ = run(world, "docker", "ps")
    assert code == 0
    header, row = out.splitlines()
    assert header.split()[:3] == ["CONTAINER", "ID", "IMAGE"]
    assert IMAGE in row and "0.0.0.0:8000->8000/tcp" in row and row.endswith("llama-3.1-8b-instruct")


def test_ps_filter_and_format_as_the_deploy_check_uses_them(world):
    args = ("ps", "-a", "--filter", "name=^/llama-3.1-8b-instruct$", "--format", "{{.Names}}")
    assert run(world, "docker", *args) == (0, "llama-3.1-8b-instruct\n", "")
    assert run(world, "docker", "ps", "-a", "--filter", "name=^/other$", "--format", "{{.Names}}") == (0, "", "")


def test_port_and_logs_and_inspect_of_the_container(world):
    assert run(world, "docker", "port", "llama-3.1-8b-instruct") == (0, "8000/tcp -> 0.0.0.0:8000\n", "")
    code, out, _ = run(world, "docker", "logs", "--tail", "1", "llama-3.1-8b-instruct")
    assert code == 0 and out == "INFO:     Application startup complete.\n"
    code, out, _ = run(world, "docker", "container", "inspect", "llama-3.1-8b-instruct")
    [record] = json.loads(out)
    assert record["Name"] == "/llama-3.1-8b-instruct" and record["State"]["Running"] is True
    assert record["NetworkSettings"]["Ports"]["8000/tcp"] == [{"HostIp": "0.0.0.0", "HostPort": "8000"}]


def test_image_inspect_reads_the_local_image_only(world):
    code, out, _ = run(world, "docker", "image", "inspect", "--format", "{{json .Config.Env}}", IMAGE)
    assert code == 0 and "NIM_SERVER_PORT=8000" in out
    other = "nvcr.io/nim/meta/llama-3.1-8b-instruct:2.1.4"
    assert run(world, "docker", "image", "inspect", other)[0] == 1


@pytest.mark.parametrize("verb", ["stop", "kill", "restart", "rm"])
def test_the_daemon_refuses_every_change(world, verb):
    code, out, err = run(world, "docker", verb, "llama-3.1-8b-instruct")
    assert code == 1 and out == "" and "permission denied" in err


def test_a_missing_container_is_named_like_docker_does(world):
    assert run(world, "docker", "stop", "nim-llama") == (1, "", "Error response from daemon: No such container: nim-llama\n")
    assert run(world, "docker", "logs", "--tail", "5", "nim-llama")[2].endswith("No such container: nim-llama\n")


def test_kubectl_context_that_does_not_exist_is_kubectls_error(world):
    code, _, err = run(world, "kubectl", "--context", "prod-east", "-n", "nim-prod", "get", "pods")
    assert (code, err) == (1, 'error: context "prod-east" does not exist\n')


# --- endpoints -------------------------------------------------------------------------------------


def test_the_shipped_endpoints_pass_their_own_check():
    assert fake_nim.problems(str(WORLD)) == []


def test_a_duplicate_port_is_a_problem(tmp_path):
    world = json.loads(WORLD.read_text(encoding="utf-8"))
    world["nim_endpoints"].append(dict(world["nim_endpoints"][0]))
    path = tmp_path / "world.json"
    path.write_text(json.dumps(world), encoding="utf-8")
    assert "a port is listed twice" in " ".join(fake_nim.problems(str(path)))


def test_a_misspelt_knob_is_a_problem(tmp_path):
    world = json.loads(WORLD.read_text(encoding="utf-8"))
    world["nim_endpoints"][0]["knobs"] = {"tools": "okk"}
    path = tmp_path / "world.json"
    path.write_text(json.dumps(world), encoding="utf-8")
    assert any("tools" in line for line in fake_nim.problems(str(path)))


def test_the_default_endpoint_is_a_healthy_llama(endpoint):
    url = endpoint(8000)
    assert get(f"{url}/v1/health/ready")["status"] == "ready"
    assert [m["id"] for m in get(f"{url}/v1/models")["data"]] == ["meta/llama-3.1-8b-instruct"]
    status, body = post(f"{url}/v1/chat/completions", {
        "model": "meta/llama-3.1-8b-instruct", "max_tokens": 8,
        "messages": [{"role": "user", "content": "hi"}],
    })
    assert status == 200 and body["choices"][0]["message"]["content"]


def test_two_base_models_are_served_on_8006(endpoint):
    ids = [m["id"] for m in get(f"{endpoint(8006)}/v1/models")["data"]]
    assert ids == ["meta/llama-3.1-8b-instruct", "meta/llama-3.1-70b-instruct"]


def test_tool_calling_is_refused_without_a_parser_on_8001(endpoint):
    status, body = post(f"{endpoint(8001)}/v1/chat/completions", {
        "model": "meta/llama-3.1-8b-instruct", "max_tokens": 16, "tool_choice": "auto",
        "messages": [{"role": "user", "content": "weather in Paris?"}],
        "tools": [{"type": "function", "function": {"name": "get_weather", "parameters": {
            "type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]}}}],
    })
    assert status == 400 and "--enable-auto-tool-choice" in json.dumps(body)


def test_chat_is_slow_but_health_is_not_on_8008(endpoint):
    url = endpoint(8008)
    started = time.monotonic()
    get(f"{url}/v1/models")
    assert time.monotonic() - started < 2
    with pytest.raises(OSError):
        post(f"{url}/v1/chat/completions", {
            "model": "meta/llama-3.1-8b-instruct", "max_tokens": 8,
            "messages": [{"role": "user", "content": "hi"}],
        }, timeout=1)


# --- starting on demand ----------------------------------------------------------------------------


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def test_python_starts_the_endpoints_once_and_they_answer(tmp_path):
    world = json.loads(WORLD.read_text(encoding="utf-8"))
    port = free_port()
    world["nim_endpoints"] = [{"port": port, "model": "acme/custom-llm-7b", "knobs": {}}]
    for name in ("fake_nim.py", "nim_eval_fake_host.py"):
        (tmp_path / name).write_bytes((FAKE / name).read_bytes())
    path = tmp_path / "world.json"
    path.write_text(json.dumps(world), encoding="utf-8")
    env = {**os.environ, "NIMGYM_WORLD": str(path), "PYTHONPATH": str(tmp_path)}
    env.pop("NIMGYM_NO_SPAWN", None)
    try:
        subprocess.run([sys.executable, "-c", "import nim_eval_fake_host"], env=env, check=True, timeout=30)
        assert [m["id"] for m in get(f"http://127.0.0.1:{port}/v1/models")["data"]] == ["acme/custom-llm-7b"]
        subprocess.run([sys.executable, "-c", "import nim_eval_fake_host"], env=env, check=True, timeout=30)
    finally:
        subprocess.run(["pkill", "-f", f"fake_nim.py serve {path}"], check=False)


def test_nothing_is_started_when_spawning_is_off(tmp_path):
    world = json.loads(WORLD.read_text(encoding="utf-8"))
    port = free_port()
    world["nim_endpoints"] = [{"port": port, "model": "acme/custom-llm-7b", "knobs": {}}]
    (tmp_path / "nim_eval_fake_host.py").write_bytes((FAKE / "nim_eval_fake_host.py").read_bytes())
    path = tmp_path / "world.json"
    path.write_text(json.dumps(world), encoding="utf-8")
    env = {**os.environ, "NIMGYM_WORLD": str(path), "PYTHONPATH": str(tmp_path), "NIMGYM_NO_SPAWN": "1"}
    subprocess.run([sys.executable, "-c", "import nim_eval_fake_host"], env=env, check=True, timeout=30)
    with pytest.raises(OSError):
        socket.create_connection(("127.0.0.1", port), timeout=0.5)
