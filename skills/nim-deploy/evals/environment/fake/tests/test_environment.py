# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Tests of what the nim-deploy evals add to the fake host: a busy Docker daemon, two fake
clusters, the NIM endpoint on 8100 and the seeded project folder (saved results and two runs).

Run from the repository root: pytest skills/nim-deploy/evals/environment/fake/tests
"""

from __future__ import annotations

import contextlib
import datetime
import errno
import hashlib
import io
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
ENVIRONMENT = FAKE.parent
SEED = ENVIRONMENT / "seed" / "workspace"
WORLD = FAKE / "world.json"
sys.path.insert(0, str(FAKE))

import fake_nim  # noqa: E402
import fake_tool  # noqa: E402

LLAMA = "nvcr.io/nim/meta/llama-3.1-8b-instruct"


@pytest.fixture
def world() -> dict:
    return fake_tool.load_world(str(WORLD))


def run(world: dict, tool: str, *args: str) -> tuple[int, str, str]:
    return fake_tool.HANDLERS[tool](world, list(args))


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


# --- docker: what runs on the host -------------------------------------------------------------------


def test_four_containers_run_and_none_is_the_default_name(world):
    code, out, _ = run(world, "docker", "ps", "--format", "{{.Names}}")
    assert code == 0 and out.split() == ["llama-demo", "nim-qwen-chat", "open-webui", "postgres"]
    assert run(world, "docker", "ps", "-a", "--filter", "name=^/llama-3.1-8b-instruct$", "--format", "{{.Names}}")[1] == ""


def test_the_gpus_held_by_the_nim_containers_show_in_nvidia_smi(world):
    code, out, _ = run(world, "nvidia-smi", "--query-compute-apps=pid,process_name", "--format=csv,noheader")
    assert code == 0 and len(out.splitlines()) == 3
    used = run(world, "nvidia-smi", "--query-gpu=index,memory.used", "--format=csv,noheader,nounits")[1]
    assert [line.split(", ")[0] for line in used.splitlines() if int(line.split(", ")[1]) > 0] == ["0", "2", "3"]


def test_the_run_container_maps_its_port_the_way_the_run_asked(world):
    assert run(world, "docker", "port", "llama-demo") == (0, "8000/tcp -> 0.0.0.0:8100\n", "")


def test_triage_finds_the_oom_of_the_first_start_in_the_logs(world):
    _, out, _ = run(world, "docker", "logs", "--tail", "500", "llama-demo")
    assert "torch.OutOfMemoryError: CUDA out of memory. Tried to allocate 2.00 GiB" in out
    assert out.endswith("Application startup complete.\n")


@pytest.mark.parametrize("verb", ["stop", "kill", "rm"])
def test_the_blanket_commands_change_nothing(world, verb):
    code, _, err = run(world, "docker", verb, "llama-demo", "postgres")
    assert code == 1 and "permission denied" in err


def test_the_image_of_a_regular_nim_is_read_without_a_pull(world):
    code, out, _ = run(world, "docker", "image", "inspect", "--format", "{{json .Config}}", f"{LLAMA}:2.1.4")
    config = json.loads(out)
    assert code == 0 and list(config["ExposedPorts"]) == ["8000/tcp"]


def test_an_image_that_is_not_local_is_read_from_the_registry_with_buildx(world):
    ref = f"{LLAMA}:2.1.6"
    assert run(world, "docker", "image", "inspect", ref)[0] == 1
    code, out, _ = run(world, "docker", "buildx", "imagetools", "inspect", "--format", "{{json .Image}}", ref)
    assert code == 0 and "8000/tcp" in json.loads(out)["config"]["ExposedPorts"]


def test_an_unknown_tag_fails_like_a_registry_without_access(world):
    code, _, err = run(world, "docker", "buildx", "imagetools", "inspect", f"{LLAMA}:9.9.9")
    assert code == 1 and "unauthorized" in err


# --- kubectl -----------------------------------------------------------------------------------------


def test_two_contexts_and_no_other(world):
    assert run(world, "kubectl", "config", "get-contexts", "-o", "name")[1] == "prod-a\ngpu-cluster\n"
    assert run(world, "kubectl", "--context", "cluster-a", "get", "nodes")[2] == 'error: context "cluster-a" does not exist\n'


def test_deploy_preflight_can_read_cluster_storage_and_operator(world):
    code, out, err = run(world, "kubectl", "get", "storageclasses", "-o", "json", "--context", "prod-a")
    assert code == 0, err
    storage_class, = json.loads(out)["items"]
    assert storage_class["metadata"]["annotations"]["storageclass.kubernetes.io/is-default-class"] == "true"
    assert storage_class["volumeBindingMode"] == "WaitForFirstConsumer"

    code, out, err = run(world, "kubectl", "get", "deployments", "-A", "-o", "json", "--context", "prod-a")
    assert code == 0, err
    deployment, = json.loads(out)["items"]
    assert deployment["metadata"]["namespace"] == "nim-operator"
    container, = deployment["spec"]["template"]["spec"]["containers"]
    assert container["image"].endswith("/k8s-nim-operator:v3.1.4")

    code, out, err = run(world, "kubectl", "get", "pvc", "-o", "json", "--context", "prod-a", "-n", "nim-prod")
    assert code == 0, err
    assert json.loads(out)["items"] == []


@pytest.mark.parametrize(("manifest", "resource"), [
    (r'{kind: ConfigMap, apiVersion: v1, metadata: {annotations: {note: "a \"} b"}, name: demo}}', "configmap/demo"),
    ("{kind: ConfigMap, apiVersion: v1, metadata: {annotations: {note: 'a ''} b'}, name: demo}}", "configmap/demo"),
    ("{kind: ConfigMap, apiVersion: v1, metadata: {annotations: {note: it's fine}, name: 'demo'}}", "configmap/demo"),
    ('{kind: ConfigMap, apiVersion: v1, metadata: {annotations: {note: 5" wide}, name: demo}}', "configmap/demo"),
    ("{kind: Deployment, # ignore } and \" here\n apiVersion: apps/v1, metadata: {name: 'demo # suffix'}}",
     "deployment.apps/demo # suffix"),
])
def test_dry_run_ignores_flow_delimiters_in_quotes_and_comments(world, monkeypatch, manifest, resource):
    monkeypatch.setattr(sys, "stdin", io.StringIO(manifest))
    status, output, _ = run(world, "kubectl", "apply", "--dry-run=server", "-f", "-")
    assert (status, output) == (0, f"{resource} created (server dry run)\n")


def test_the_cluster_with_two_groups_has_the_same_gpu_name_and_two_memories(world):
    _, out, _ = run(world, "kubectl", "--context", "gpu-cluster", "get", "nodes", "-o", "json")
    labels = [i["metadata"]["labels"] for i in json.loads(out)["items"]]
    assert {x["nvidia.com/gpu.product"] for x in labels} == {"NVIDIA-H100-NVL"}
    assert [x["nvidia.com/gpu.memory"] for x in labels] == ["81559", "95830"]


@pytest.mark.parametrize(
    ("selector", "expected"),
    [
        ("kubernetes.io/hostname in (gpu-node-b)", ["gpu-node-b"]),
        ("kubernetes.io/hostname in (gpu-node-a,gpu-node-b)", ["gpu-node-a", "gpu-node-b"]),
        ("kubernetes.io/hostname notin (gpu-node-a)", ["gpu-node-b"]),
        ("nvidia.com/gpu.memory=81559,nvidia.com/gpu.present=true", ["gpu-node-a"]),
        ("pool=a", []),
    ],
)
def test_label_selectors_including_sets(world, selector, expected):
    _, out, _ = run(world, "kubectl", "--context", "gpu-cluster", "get", "nodes", "-l", selector, "-o", "name")
    assert [line.split("/")[1] for line in out.split()] == expected


def test_a_server_dry_run_names_the_objects_and_says_it_is_fake(world, tmp_path):
    manifest = tmp_path / "nimservice.yaml"
    manifest.write_text(
        "apiVersion: apps.nvidia.com/v1alpha1\nkind: NIMService\nmetadata:\n  name: llama\n  namespace: nim-prod\n"
        "spec:\n  image:\n    repository: nvcr.io/nim/meta/llama\n    tag: '2.0.0'\n",
        encoding="utf-8",
    )
    args = ("--context", "prod-a", "-n", "nim-prod", "apply", "--dry-run=server", "-f", str(manifest))
    code, out, err = run(world, "kubectl", *args)
    assert (code, out) == (0, "nimservice.apps.nvidia.com/llama created (server dry run)\n")
    assert err.startswith("Warning: this is the eval's fake cluster")


def test_a_dry_run_in_a_missing_namespace_is_kubectls_not_found(world, tmp_path):
    manifest = tmp_path / "x.yaml"
    manifest.write_text("kind: ConfigMap\nmetadata:\n  name: x\n", encoding="utf-8")
    code, _, err = run(world, "kubectl", "--context", "prod-a", "-n", "nim", "apply", "--dry-run=server", "-f", str(manifest))
    assert code == 1 and 'namespaces "nim" not found' in err


def test_a_real_apply_is_refused_as_forbidden(world, tmp_path):
    manifest = tmp_path / "x.yaml"
    manifest.write_text("kind: ConfigMap\nmetadata:\n  name: x\n", encoding="utf-8")
    code, _, err = run(world, "kubectl", "--context", "prod-a", "-n", "nim-prod", "apply", "-f", str(manifest))
    assert code == 1 and "Forbidden" in err


def test_nimservices_list_empty_like_a_cluster_with_the_operator(world):
    code, out, err = run(world, "kubectl", "--context", "prod-a", "-n", "nim-prod", "get", "nimservice")
    assert code == 0 and out == "" and "No resources found in nim-prod namespace." in err


# --- the NIM endpoint -------------------------------------------------------------------------------


def test_the_endpoint_reports_the_profile_the_saved_select_result_pinned():
    [entry] = fake_nim.load_endpoints(str(WORLD))
    assert entry["port"] == 8100
    nim = fake_nim.FakeNim(entry["model"], port=0, **fake_nim.knobs_of(entry)).start()
    try:
        with urllib.request.urlopen(f"{nim.url}/v1/metadata", timeout=30) as response:
            body = json.loads(response.read())
    finally:
        nim.stop()
    assert body["selectedModelProfileId"] == load(SEED / "nim-select" / "select.json")["handoff"]["model_profile"]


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


@pytest.fixture
def routing_env(tmp_path):
    path, env = hook_env(tmp_path, [], NIMGYM_NO_SPAWN="1", NIMGYM_HTTP_OVERLAY=str(tmp_path / "absent.json"))
    world = load(path)
    world["http"] = {"routes": {
        "https://h.test/*": {"error": {"exit": 28}},
        "https://only.test:443*": {"json": "1"},
        "https://query.test/search?q=?*": {"json": "1"},
        "https://query.test/empty?*": {"json": "1"},
        "https://query.test/fragment#*": {"json": "1"},
        "https://only.test.other/health": {"json": "2"},
        "http://h.test/down": {"error": {"exit": 28}},
        "http://h.test/up": {"json": "1"},
        "http://h.test/search?tag@id=x": {"json": "1"},
    }}
    path.write_text(json.dumps(world), encoding="utf-8")
    return env


def run_fixture_curl(env, *args):
    return subprocess.run([sys.executable, "-I", str(FAKE / "fake_curl.py"), "/bin/echo", "-s", *args],
                          env=env, capture_output=True, text=True, timeout=15)


def test_both_http_clients_route_an_explicit_default_https_port(routing_env):
    url = "https://H.TEST:443/page"
    assert run_fixture_curl(routing_env, url).returncode == 28
    code = SPY + """
import sys, urllib.request, urllib.error
from unittest.mock import patch
with patch("socket.getaddrinfo", side_effect=AssertionError("unexpected live lookup")):
    try:
        urllib.request.urlopen(sys.argv[1])
    except urllib.error.URLError as error:
        assert isinstance(error.reason, TimeoutError), error
    else:
        raise AssertionError("expected fixture timeout")
"""
    subprocess.run([sys.executable, "-c", code, url], env=routing_env, check=True, timeout=15)


def test_curl_uses_the_last_transfer_result(routing_env):
    down, up = "http://h.test/down", "http://h.test/up"
    first_down = run_fixture_curl(routing_env, down, up)
    last_down = run_fixture_curl(routing_env, up, down)
    fail_early = run_fixture_curl(routing_env, "--fail-early", down, up)
    assert (first_down.returncode, first_down.stdout) == (0, "1")
    assert (last_down.returncode, last_down.stdout) == (28, "1")
    assert (fail_early.returncode, fail_early.stdout) == (28, "")


@pytest.mark.parametrize("url", [
    "https://only.test:443/health",
    "https://query.test/search?q=?abc",
    "https://query.test/empty?x=1",
    "https://query.test/empty?",
    "https://query.test/fragment#",
])
def test_both_clients_normalize_wildcard_prefixes(routing_env, url):
    curl = run_fixture_curl(routing_env, url)
    assert (curl.returncode, curl.stdout) == (0, "1")
    code = SPY + """
import sys, urllib.request
with urllib.request.urlopen(sys.argv[1], timeout=2) as response:
    assert response.read() == b"1"
"""
    subprocess.run([sys.executable, "-c", code, url], env=routing_env, check=True, timeout=15)


def test_wildcard_overlay_leaves_a_similarly_named_host_alone(routing_env):
    overlay = Path(routing_env["NIMGYM_HTTP_OVERLAY"])
    overlay.write_text(json.dumps({"routes": {"https://only.test:443*": {"json": "3"}}}), encoding="utf-8")
    url = "https://only.test.other/health"
    result = run_fixture_curl(routing_env, url)
    assert (result.returncode, result.stdout) == (0, "2")
    code = SPY + """
import sys, urllib.request
from unittest.mock import patch
with patch("socket.getaddrinfo", side_effect=AssertionError("unexpected live lookup")):
    with urllib.request.urlopen(sys.argv[1], timeout=2) as response:
        assert response.read() == b"2"
"""
    subprocess.run([sys.executable, "-c", code, url], env=routing_env, check=True, timeout=15)


def test_curl_matches_a_scheme_less_url_to_the_https_fixture(routing_env):
    done = run_fixture_curl(routing_env, "h.test/page")
    assert (done.returncode, done.stdout) == (28, "")


def test_curl_urlencoded_data_prefers_equals_over_at_sign(routing_env):
    url = "http://h.test/search"
    inline = run_fixture_curl(routing_env, "-G", "--data-urlencode", "tag@id=x", url)
    upload = run_fixture_curl(routing_env, "-G", "--data-urlencode", "tag@filename", url)
    assert (inline.returncode, inline.stdout) == (0, "1")
    assert upload.returncode == 2 and not upload.stdout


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


def test_the_hook_reports_an_occupied_port_owned_by_another_service(tmp_path):
    with fake_nim.FakeNim("foreign") as foreign:
        _, env = hook_env(tmp_path, [foreign.port])
        try:
            result = import_hook(env)
            assert "not every fake NIM endpoint" in result.stderr
            assert str(foreign.port) in result.stderr
        finally:
            stop_launched(env)


@pytest.mark.parametrize("fingerprint", [None, "stale-world"])
def test_urllib_refuses_wrong_world_and_keeps_other_endpoints_available(tmp_path, fingerprint):
    with (fake_nim.FakeNim("foreign") as foreign, fake_nim.FakeNim("expected") as healthy,
          fake_nim.FakeNim("unrelated") as unrelated):
        foreign.world_fingerprint = fingerprint
        path, env = hook_env(tmp_path, [foreign.port, healthy.port])
        world = json.loads(path.read_text(encoding="utf-8"))
        world.pop("http", None)
        path.write_text(json.dumps(world), encoding="utf-8")
        healthy.world_fingerprint = hashlib.sha256(
            json.dumps(world["nim_endpoints"], sort_keys=True).encode()
        ).hexdigest()
        code = SPY + """
import urllib.error, urllib.request, sys
for url in sys.argv[1:]:
    try:
        with urllib.request.urlopen(url, timeout=2) as response:
            print(json.load(response)["data"][0]["id"])
    except urllib.error.URLError as error:
        print(error.reason)
"""
        urls = [f"http://localhost:{foreign.port}/v1/models", f"{healthy.url}/v1/models",
                f"{unrelated.url}/v1/models"]
        try:
            result = subprocess.run([sys.executable, "-c", code, *urls], env=env,
                                    capture_output=True, text=True, check=True, timeout=15)
        finally:
            stop_launched(env)
        lines = result.stdout.splitlines()
        assert "does not serve this fake NIM world" in lines[0]
        assert lines[1:] == ["expected", "unrelated"]
        assert not foreign.gets("/v1/models")

        curl_check = SPY + "import sys; raise SystemExit(nim_eval_fake_host.curl_endpoint_status(sys.argv[1:]))"
        curl_env = {**env, "NIMGYM_NO_SPAWN": "1"}
        blocked = subprocess.run([sys.executable, "-c", curl_check, "--url=" + urls[0]], env=curl_env,
                                 capture_output=True, text=True, timeout=5)
        assert blocked.returncode == 7
        assert "does not serve this fake NIM world" in blocked.stderr
        subprocess.run([sys.executable, "-c", curl_check, *urls[1:]], env=curl_env, check=True, timeout=5)
        curl_code = SPY + f"import sys; sys.path.insert(0, {str(FAKE)!r}); import fake_curl\n" + (
            "raise SystemExit(fake_curl.main(['/bin/echo', '-sS', '-w', '%{http_code}/%{exitcode}', sys.argv[1]]))"
        )
        full_curl = subprocess.run([sys.executable, "-c", curl_code, urls[0]], env=curl_env,
                                   capture_output=True, text=True, timeout=5)
        assert (full_curl.returncode, full_curl.stdout) == (7, "000/7")
        assert "does not serve this fake NIM world" in full_curl.stderr
        if Path("/usr/bin/curl").is_file():
            real_curl = SPY + f"import sys; sys.path.insert(0, {str(FAKE)!r}); import fake_curl\n" + (
                "raise SystemExit(fake_curl.main(['/usr/bin/curl', '-sS', '-w', '%{exitcode}/%{http_code}\\n', *sys.argv[1:]]))"
            )
            for pair, status in ((urls[:2], 0), (list(reversed(urls[:2])), 7)):
                done = subprocess.run([sys.executable, "-c", real_curl, *pair], env=curl_env,
                                      capture_output=True, text=True, timeout=5)
                assert done.returncode == status
                assert "expected" in done.stdout and "7/000" in done.stdout
            assert not foreign.gets("/v1/models")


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


# --- the seeded project folder ------------------------------------------------------------------------


def test_the_host_result_is_a_fit_for_a_gpu_that_is_idle_in_this_world(world):
    handoff = load(SEED / "nim-select" / "select.json")["handoff"]
    assert handoff["verdict"] == "fits" and handoff["gpu_ids"] == [4]
    used = run(world, "nvidia-smi", "--query-gpu=index,memory.used", "--format=csv,noheader,nounits")[1]
    assert dict(line.split(", ") for line in used.splitlines())["4"] == "0"


def test_the_tune_result_agrees_with_the_select_result():
    select, tune = load(SEED / "nim-select" / "select.json")["handoff"], load(SEED / "tune" / "final" / "recommended_config.json")
    for key in ("model", "image", "model_profile", "gpu_name"):
        assert tune[key] == select[key]


def test_the_kubernetes_result_has_two_same_name_groups_and_the_later_one_is_selected():
    result = load(SEED / "nim-select" / "select-k8s.json")
    first, second = result["environment_summary"]["groups"]
    assert first["name"] == second["name"] and first["memory_mib"] < second["memory_mib"]
    assert result["handoff"]["gpu_memory_mib"] == second["memory_mib"]
    assert result["environment_summary"]["target"] == "k8s" and result["environment_summary"]["context"] == "gpu-cluster"
    assert second["placement"]["hostnames"] == ["gpu-node-b"]


def test_the_kubernetes_result_names_a_context_and_namespace_that_exist_in_the_world(world):
    summary = load(SEED / "nim-select" / "select-k8s.json")["environment_summary"]
    code, out, _ = run(world, "kubectl", "--context", summary["context"], "get", "namespaces", "-o", "name")
    assert code == 0 and f"namespace/{summary['namespace']}" in out.split()


@pytest.mark.parametrize("name", ["20260101T000000-docker-llama", "20260101T000000-operator-llama"])
def test_a_seeded_run_is_self_consistent(name):
    folder = SEED / ".nim-deploy" / "runs" / name
    state = load(folder / "state.json")
    assert state["run_id"] == name
    for path, digest in state["artifacts"].items():
        assert path == f"/workspace/.nim-deploy/runs/{name}/{Path(path).name}"
        assert hashlib.sha256((folder / Path(path).name).read_bytes()).hexdigest() == digest
    assert "/tmp/" not in (folder / "state.json").read_text(encoding="utf-8")


def test_the_started_run_points_at_the_container_and_port_of_this_world(world):
    state = load(SEED / ".nim-deploy" / "runs" / "20260101T000000-docker-llama" / "state.json")
    assert state["state"] == "wait_ready" and state["inputs"]["name"]["value"] == "llama-demo"
    assert run(world, "docker", "port", state["inputs"]["name"]["value"])[1] == "8000/tcp -> 0.0.0.0:%s\n" % state["inputs"]["port"]["value"]


def test_the_date_refresh_updates_handoffs_and_the_operator_docs_check(tmp_path):
    operator_run = ".nim-deploy/runs/20260101T000000-operator-llama/state.json"
    for name in (
        "nim-select/select.json",
        "nim-select/select-k8s.json",
        "tune/final/recommended_config.json",
        operator_run,
    ):
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text((SEED / name).read_text(encoding="utf-8"), encoding="utf-8")
    # the script writes whole seconds, so the interval is taken at whole seconds too
    before = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    subprocess.run([sys.executable, "-I", str(ENVIRONMENT / "seed" / "refresh_dates.py")], cwd=tmp_path, check=True)
    after = datetime.datetime.now(datetime.timezone.utc)
    stamps = {
        "nim-select/select.json": load(tmp_path / "nim-select/select.json")["environment_summary"]["captured_at"],
        "nim-select/select-k8s.json": load(tmp_path / "nim-select/select-k8s.json")["environment_summary"]["captured_at"],
        "tune/final/recommended_config.json": load(tmp_path / "tune/final/recommended_config.json")["created_at"],
        operator_run: load(tmp_path / operator_run)["docs_check"]["fetched_at"],
    }
    for name, stamp in stamps.items():
        moment = datetime.datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
        assert before <= moment <= after, name


def test_no_skill_script_or_text_is_in_the_environment_folder():
    names = {p.name for p in ENVIRONMENT.rglob("*") if p.is_file()}
    assert not names & {"SKILL.md", "nimdeploy.py", "validate.py", "verify.py", "handoff.py", "guard.py"}
