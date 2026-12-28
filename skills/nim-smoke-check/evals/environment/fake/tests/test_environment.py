# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Tests of what the nim-smoke-check evals add to the fake host: a docker daemon with one NIM
container, and fake NIM endpoints on localhost that start on demand.

Run from the repository root: pytest skills/nim-smoke-check/evals/environment/fake/tests
"""

from __future__ import annotations

import contextlib
import errno
import hashlib
import json
import os
import signal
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


# A child that records every attempt to launch a process, then loads the startup hook.
SPY = """
import json, os, subprocess
real = subprocess.Popen
class Spy(real):
    def __init__(self, *args, **kwargs):
        with open(os.environ["LAUNCH_LOG"], "a") as log:
            log.write(json.dumps({"attempt": list(args[0])}) + "\\n")
        super().__init__(*args, **kwargs)
        with open(os.environ["LAUNCH_LOG"], "a") as log:
            log.write(json.dumps({"pid": self.pid}) + "\\n")
subprocess.Popen = Spy
import nim_eval_fake_host
"""


def hook_env(tmp_path: Path, ports: list, world_dir: Path | None = None, **extra: str) -> tuple[Path, dict]:
    """A folder holding the hook and the server, and a world with one endpoint per port."""
    world = json.loads(WORLD.read_text(encoding="utf-8"))
    world["nim_endpoints"] = [{"port": port, "model": "acme/custom-llm-7b", "knobs": {}} for port in ports]
    for name in ("nim_eval_fake_host.py", "fake_nim.py"):
        (tmp_path / name).write_bytes((FAKE / name).read_bytes())
    path = (world_dir or tmp_path) / "world.json"
    path.write_text(json.dumps(world), encoding="utf-8")
    env = {**os.environ, "NIMGYM_WORLD": str(path), "PYTHONPATH": str(tmp_path), "LAUNCH_LOG": str(tmp_path / "launches.log")}
    env.pop("NIMGYM_NO_SPAWN", None)
    env.update(extra)
    return path, env


def import_hook(env: dict, timeout: float = 30) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-c", SPY], env=env, capture_output=True, text=True, check=True, timeout=timeout, cwd=env["PYTHONPATH"])


def launch_records(env: dict) -> list[dict]:
    log = Path(env["LAUNCH_LOG"])
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()] if log.exists() else []


def launch_attempts(env: dict) -> list[list[str]]:
    return [record["attempt"] for record in launch_records(env) if "attempt" in record]


def process_is_running(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return Path(f"/proc/{pid}/stat").read_text(encoding="utf-8").rsplit(")", 1)[1].split()[0] != "Z"
    except (ProcessLookupError, FileNotFoundError):
        return False


def stop_launched(env: dict) -> None:
    """Stop the servers the hook started, by the pids the spy recorded, and wait for them to go."""
    pids = [record["pid"] for record in launch_records(env) if "pid" in record]
    for pid in pids:
        with contextlib.suppress(ProcessLookupError):
            os.kill(pid, signal.SIGTERM)
    deadline = time.monotonic() + 10
    while any(process_is_running(pid) for pid in pids) and time.monotonic() < deadline:
        time.sleep(0.05)


def refused(port: int) -> bool:
    try:
        socket.create_connection(("127.0.0.1", port), timeout=0.5).close()
    except OSError:
        return True
    return False


def test_python_starts_the_endpoints_once_and_they_answer(tmp_path):
    port = free_port()
    _, env = hook_env(tmp_path, [port])
    try:
        import_hook(env)
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/v1/models", timeout=30) as response:
            assert [m["id"] for m in json.loads(response.read())["data"]] == ["acme/custom-llm-7b"]
        import_hook(env)
        assert len(launch_attempts(env)) == 1
    finally:
        stop_launched(env)


def test_nothing_is_started_when_spawning_is_off(tmp_path):
    port = free_port()
    _, env = hook_env(tmp_path, [port], NIMGYM_NO_SPAWN="1")
    try:
        import_hook(env)
        assert launch_attempts(env) == []
        assert refused(port)
    finally:
        stop_launched(env)


def test_the_server_comes_from_the_installed_environment_not_from_beside_the_world(tmp_path):
    world_dir = tmp_path / "world"
    world_dir.mkdir()
    marker = tmp_path / "decoy-ran"
    (world_dir / "fake_nim.py").write_text(f"open({str(marker)!r}, 'w').close()\n", encoding="utf-8")
    port = free_port()
    _, env = hook_env(tmp_path, [port], world_dir=world_dir)
    try:
        import_hook(env)
        [attempt] = launch_attempts(env)
        assert Path(attempt[2]).parent == tmp_path
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/v1/models", timeout=30) as response:
            assert response.status == 200
        assert not marker.exists()
    finally:
        stop_launched(env)


def test_every_endpoint_is_listening_when_the_hook_returns(tmp_path):
    ports = [free_port(), free_port(), free_port()]
    _, env = hook_env(tmp_path, ports)
    try:
        import_hook(env)
        assert not any(refused(port) for port in ports)
    finally:
        stop_launched(env)


def test_the_hook_reports_it_when_an_endpoint_never_comes_up(tmp_path):
    port = free_port()
    _, env = hook_env(tmp_path, [port])
    (tmp_path / "fake_nim.py").write_text("raise SystemExit(1)\n", encoding="utf-8")
    result = import_hook(env)
    assert "not every fake NIM endpoint" in result.stderr
    assert refused(port)


def test_the_hook_starts_missing_endpoints_when_one_is_already_listening(tmp_path):
    with fake_nim.FakeNim("acme/custom-llm-7b") as existing:
        missing = free_port()
        path, env = hook_env(tmp_path, [existing.port, missing])
        endpoints = json.loads(path.read_text(encoding="utf-8"))["nim_endpoints"]
        existing.world_fingerprint = hashlib.sha256(json.dumps(endpoints, sort_keys=True).encode()).hexdigest()
        try:
            result = import_hook(env)
            assert "not every fake NIM endpoint" not in result.stderr
            with urllib.request.urlopen(f"http://127.0.0.1:{missing}/v1/models", timeout=5) as response:
                assert json.load(response)["data"][0]["id"] == "acme/custom-llm-7b"
        finally:
            stop_launched(env)


def test_python_warns_when_the_host_block_of_the_named_world_is_empty(tmp_path):
    path, env = hook_env(tmp_path, [], NIMGYM_NO_SPAWN="1")
    path.write_text(json.dumps({"host": [], "nim_endpoints": []}), encoding="utf-8")
    assert "host block incomplete" in import_hook(env).stderr


def test_python_is_silent_when_no_world_is_selected(tmp_path):
    if Path("/opt/nim-eval-fake/world.json").exists():
        pytest.skip("the default world exists on this machine")
    _, env = hook_env(tmp_path, [], NIMGYM_NO_SPAWN="1")
    del env["NIMGYM_WORLD"]
    assert import_hook(env).stderr == ""


# --- the endpoint server's request checks and routes -----------------------------------------------


def chat(url: str, **fields) -> tuple[int, dict]:
    body = {"model": "m", "max_tokens": 8, "messages": [{"role": "user", "content": "hi"}], **fields}
    request = urllib.request.Request(f"{url}/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


WEATHER = {"type": "function", "function": {"name": "get_weather", "parameters": {"type": "object", "properties": {"city": {"type": "string"}}}}}


@pytest.mark.parametrize("tools", [[None], ["x"], [1, []], "x"])
def test_a_tools_array_without_a_tool_object_is_a_400(tools):
    with fake_nim.FakeNim("m") as nim:
        assert chat(nim.url, tools=tools)[0] == 400
        assert chat(nim.url, tools=[None, WEATHER], tool_choice="auto")[0] == 200


def test_an_image_url_that_is_not_a_string_is_a_400():
    with fake_nim.FakeNim("m", vlm=True) as nim:
        for url in (None, 5, ["x"]):
            part = {"type": "image_url", "image_url": {"url": url}}
            status, body = chat(nim.url, messages=[{"role": "user", "content": [part]}])
            assert status == 400 and "Invalid image" in json.dumps(body)
        part = {"type": "image_url", "image_url": {"url": "https://example.com/a.png"}}
        assert chat(nim.url, messages=[{"role": "user", "content": [part]}])[0] == 200


def test_a_canned_status_and_body_is_one_response_and_a_list_of_them_is_a_sequence():
    routes = {"/one": [200, {"ok": True}], "/two": [[503, {"e": 1}], [200, {"ok": True}]]}
    with fake_nim.FakeNim("m", routes=routes) as nim:
        def fetch(path: str) -> tuple[int, dict]:
            try:
                with urllib.request.urlopen(nim.url + path, timeout=30) as response:
                    return response.status, json.loads(response.read())
            except urllib.error.HTTPError as exc:
                return exc.code, json.loads(exc.read())

        assert [fetch("/one"), fetch("/one")] == [(200, {"ok": True})] * 2
        assert [fetch("/two")[0] for _ in range(3)] == [503, 200, 200]


def write_endpoints(tmp_path: Path, endpoints: list) -> str:
    path = tmp_path / "endpoints.json"
    path.write_text(json.dumps({"nim_endpoints": endpoints}), encoding="utf-8")
    return str(path)


def test_the_same_port_written_two_ways_is_listed_twice(tmp_path):
    path = write_endpoints(tmp_path, [{"port": 8000, "model": "m"}, {"port": "8000", "model": "m"}])
    assert "a port is listed twice" in " ".join(fake_nim.problems(path))


@pytest.mark.parametrize("port", [0, 65536, -1, "abc", "", None, True, 80.5, [8000]])
def test_a_port_that_is_not_a_port_is_a_problem(tmp_path, port):
    assert fake_nim.problems(write_endpoints(tmp_path, [{"port": port, "model": "m"}]))
    with pytest.raises((ValueError, TypeError)):
        fake_nim.build({"port": port, "model": "m"})


def test_serving_stops_what_it_started_on_an_unexpected_bind_error(tmp_path, monkeypatch):
    first = free_port()
    second = free_port()
    start = fake_nim.FakeNim.start

    def fail_to_bind(server):
        if server.model == "denied":
            assert not refused(first)
            raise OSError(errno.EACCES, "cannot bind")
        return start(server)

    monkeypatch.setattr(fake_nim.FakeNim, "start", fail_to_bind)
    path = write_endpoints(tmp_path, [{"port": first, "model": "m"}, {"port": second, "model": "denied"}])
    assert fake_nim.serve(path) == 1
    assert refused(first)
