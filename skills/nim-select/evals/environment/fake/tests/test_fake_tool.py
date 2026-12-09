# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Tests of the fake GPU host of the evals: fake_tool.py answers and nim_eval_fake_host patches.

Run from the repository root: pytest skills/nim-select/evals/environment/fake/tests
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

FAKE = Path(__file__).resolve().parents[1]
SKILL = Path(__file__).resolve().parents[4]
ENV_FIXTURES = SKILL / "tests" / "fixtures" / "env"
WORLD = FAKE / "world.json"
sys.path.insert(0, str(FAKE))

import fake_tool  # noqa: E402

# The exact query of scripts/env_inspect.py (SMI_FIELDS) and its format.
SKILL_QUERY = [
    "--query-gpu=index,pci.device_id,name,memory.total,memory.used,compute_cap,driver_version,"
    "mig.mode.current",
    "--format=csv,noheader,nounits",
]


@pytest.fixture
def world() -> dict:
    return fake_tool.load_world(str(WORLD))


def run(world: dict, tool: str, *args: str) -> tuple[int, str, str]:
    ruled = fake_tool.run_rules(world, tool, list(args))
    return ruled if ruled is not None else fake_tool.HANDLERS[tool](world, list(args))


def write_world(tmp_path: Path, world: dict) -> Path:
    shutil.copytree(FAKE / "fixtures", tmp_path / "fixtures")
    path = tmp_path / "world.json"
    path.write_text(json.dumps({k: v for k, v in world.items() if k != "_dir"}), encoding="utf-8")
    return path


# --- nvidia-smi --------------------------------------------------------------------------------


def test_the_skill_query_gives_the_skill_fixture_byte_for_byte(world):
    code, out, err = run(world, "nvidia-smi", *SKILL_QUERY)
    assert (code, err) == (0, "")
    assert out == (ENV_FIXTURES / "nvidia-smi-h100nvl-8.csv").read_text(encoding="utf-8")


def test_without_nounits_memory_has_units(world):
    _, out, _ = run(world, "nvidia-smi", SKILL_QUERY[0], "--format=csv,noheader")
    assert out == (ENV_FIXTURES / "nvidia-smi-h100nvl-8-units.csv").read_text(encoding="utf-8")


def test_only_the_requested_fields_in_the_requested_order(world):
    _, out, _ = run(world, "nvidia-smi", "--query-gpu=memory.free,gpu_name,uuid,index", "--format=csv")
    lines = out.splitlines()
    assert lines[0] == "memory.free [MiB], name, uuid, index"
    assert lines[1] == "95830 MiB, NVIDIA H100 NVL, GPU-00000000-0000-0000-0000-000000000000, 0"
    assert len(lines) == 9


def test_nounits_header_keeps_the_unit_but_values_lose_it(world):
    _, out, _ = run(world, "nvidia-smi", "--query-gpu=power.draw,utilization.gpu", "--format=csv,nounits")
    assert out.splitlines()[:2] == ["power.draw [W], utilization.gpu [%]", "61.53, 0"]


@pytest.mark.parametrize("ids, expected", [("0", ["0"]), ("3,1", ["3", "1"]),
                                           ("GPU-00000000-0000-0000-0000-000000000005", ["5"])])  # fmt: skip
def test_id_picks_gpus(world, ids, expected):
    for flag in (["-i", ids], [f"--id={ids}"], ["--id", ids]):
        _, out, _ = run(world, "nvidia-smi", "--query-gpu=index", "--format=csv,noheader", *flag)
        assert out.split() == expected


def test_an_unknown_id_finds_no_device(world):
    assert run(world, "nvidia-smi", "-L", "-i", "8") == (6, "No devices were found\n", "")


def test_an_unknown_field_is_an_error(world):
    code, out, err = run(world, "nvidia-smi", "--query-gpu=index,vram", "--format=csv")
    assert (code, out) == (2, "")
    assert err.startswith('Field "vram" is not a valid field to query.')


@pytest.mark.parametrize("args", [["--query-gpu=index"], ["--query-gpu=index", "--format=json"],
                                  ["-x"], ["--bogus"], ["topo", "-m"], ["-L", "-q"]])  # fmt: skip
def test_bad_arguments_fail(world, args):
    code, out, err = run(world, "nvidia-smi", *args)
    assert code == 2 and out == "" and err


def test_list_and_default_screen(world):
    _, out, _ = run(world, "nvidia-smi", "-L")
    assert out.splitlines()[7] == "GPU 7: NVIDIA H100 NVL (UUID: GPU-00000000-0000-0000-0000-000000000007)"
    _, screen, _ = run(world, "nvidia-smi")
    table = [line for line in screen.splitlines()[1:] if line]
    assert {len(line) for line in table} == {91}
    assert screen.count("NVIDIA H100 NVL") == 8 and "No running processes found" in screen


def test_compute_apps_of_an_idle_host_are_empty(world):
    args = ["--query-compute-apps=pid,used_memory", "--format=csv"]
    assert run(world, "nvidia-smi", *args)[1] == "pid, used_memory [MiB]\n"
    assert run(world, "nvidia-smi", args[0], "--format=csv,noheader")[1] == ""


def test_uuids_are_synthetic(world):
    for gpu in fake_tool.smi_gpus(world):
        assert gpu["uuid"].startswith("GPU-00000000-0000-0000-0000-")


# --- consistency -------------------------------------------------------------------------------


def test_cpu_memory_and_disk_agree_across_tools(world):
    info = json.loads(run(world, "docker", "info", "--format", "{{json .}}")[1])
    cpus = int(run(world, "nproc")[1])
    lscpu = dict(line.split(":", 1) for line in run(world, "lscpu")[1].splitlines())
    assert info["NCPU"] == cpus == int(lscpu["CPU(s)"]) == world["host"]["cpu"]["count"]
    mem_total = world["host"]["meminfo_kb"]["MemTotal"]
    free_b = run(world, "free", "-b")[1].splitlines()[1].split()
    assert info["MemTotal"] == int(free_b[1]) == mem_total * 1024
    assert int(run(world, "free", "-m")[1].splitlines()[1].split()[1]) == mem_total // 1024
    assert int(run(world, "free", "-g")[1].splitlines()[1].split()[1]) == mem_total // 1024**2
    assert run(world, "free", "-h")[1].splitlines()[1].split()[1] == "2.2Ti"
    avail = run(world, "df", "-B1", "--output=avail", "/")[1].split()[1]
    assert int(avail) == world["host"]["disk"]["free_bytes"]


def test_nodes_of_the_k8s_fixture_agree_with_the_host(world):
    node = json.loads(run(world, "kubectl", "get", "nodes", "-o", "json")[1])["items"][0]
    assert int(node["status"]["capacity"]["cpu"]) == world["host"]["cpu"]["count"]
    assert node["status"]["capacity"]["memory"] == f"{world['host']['meminfo_kb']['MemTotal']}Ki"


def test_docker_reports_the_nvidia_runtime_and_cdi_devices(world):
    info = json.loads(run(world, "docker", "info", "--format", "{{json .}}")[1])
    assert "nvidia" in info["Runtimes"]
    ids = [d["ID"] for d in info["DiscoveredDevices"] if d["Source"] == "cdi"]
    assert ids and all(i.startswith("nvidia.com/gpu=") for i in ids)
    host = run(world, "docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}")
    assert host == (0, "unix:///var/run/docker.sock\n", "")


# --- docker and kubectl ------------------------------------------------------------------------


@pytest.mark.parametrize("args, code, text", [
    (["pull", "nvcr.io/nim/meta/llama-3.1-8b-instruct:1.3.3"], 1, "unauthorized: authentication required"),
    (["run", "--rm", "--gpus", "all", "-e", "NGC_API_KEY", "-p", "8000:8000", "nvcr.io/nim/x:1"], 125,
     "Unable to find image 'nvcr.io/nim/x:1' locally"),
    (["run", "--pull=never", "nvcr.io/nim/x:1"], 125, "No such image: nvcr.io/nim/x:1"),
    (["login", "nvcr.io"], 1, "Cannot perform an interactive login from a non TTY device"),
    (["image", "inspect", "nvcr.io/nim/x:1"], 1, "No such image"),
    (["frobnicate"], 1, "unknown command: docker frobnicate"),
])  # fmt: skip
def test_docker_actions_fail_like_docker(world, args, code, text):
    got_code, _, err = run(world, "docker", *args)
    assert got_code == code and text in err and "not available" not in err


def test_kubectl_has_only_the_default_context(world):
    assert run(world, "kubectl", "config", "get-contexts", "-o", "name") == (0, "default\n", "")
    assert run(world, "kubectl", "config", "current-context") == (0, "default\n", "")
    for args in (["--context", "prod-gpu", "get", "nodes"], ["--context=prod-gpu", "get", "nodes", "-o", "json"]):
        assert run(world, "kubectl", *args) == (1, "", 'error: context "prod-gpu" does not exist\n')


def test_kubectl_nodes_and_quota_as_the_skill_asks(world):
    code, out, _ = run(world, "kubectl", "--context", "default", "get", "nodes", "-o", "json")
    fixture = json.loads((ENV_FIXTURES / "kubectl-nodes-h100nvl.json").read_text(encoding="utf-8"))
    assert code == 0 and json.loads(out)["items"] == fixture["items"]
    code, out, _ = run(world, "kubectl", "--context", "default", "-n", "nim", "get", "resourcequota", "-o", "json")
    assert code == 0 and json.loads(out)["items"] == []
    assert run(world, "kubectl", "get", "nodes", "-o", "name")[1] == "node/gpu-node-1\n"
    assert run(world, "kubectl", "apply", "-f", "x.yaml")[0] == 1


def test_a_world_rule_answers_before_the_handler(tmp_path, world):
    world["tools"] = {"docker": {"rules": [{"match": r"ps( -a)?", "stdout": "custom\n"}]}}
    custom = fake_tool.load_world(str(write_world(tmp_path, world)))
    assert run(custom, "docker", "ps") == (0, "custom\n", "")
    assert run(custom, "docker", "ps", "-q") == (0, "", "")  # no whole-string match: the handler answers


# --- loading and --check -----------------------------------------------------------------------


def shim(*args: str, world: str | None = None) -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if k != "NIMGYM_WORLD"}
    if world is not None:
        env["NIMGYM_WORLD"] = world
    return subprocess.run([sys.executable, "-I", str(FAKE / "fake_tool.py"), *args],
                          capture_output=True, text=True, env=env, check=False)  # fmt: skip


def test_a_missing_world_fails_loudly(tmp_path):
    result = shim("nvidia-smi", "-L", world=str(tmp_path / "absent.json"))
    assert result.returncode == 2 and result.stdout == ""
    assert "fake world not loaded" in result.stderr and "not available" not in result.stderr
    (tmp_path / "bad.json").write_text("{", encoding="utf-8")
    assert "fake world not loaded" in shim("docker", "info", world=str(tmp_path / "bad.json")).stderr


def test_the_world_next_to_the_script_is_the_default():
    assert shim("nproc").stdout == "256\n"


def test_check_accepts_the_shipped_world():
    result = shim("--check", str(WORLD))
    assert (result.returncode, result.stdout) == (0, "world ok\n")


@pytest.mark.parametrize("change, problem", [
    (lambda w: w.update(tools={"docker": {"rules": [{"match": "([", "stdout": ""}]}}), "tools.docker.rules[0].match"),
    (lambda w: w["kubectl"]["clusters"]["default"].update(nodes_file="fixtures/absent.json"), "fixtures/absent.json"),
    (lambda w: w.update(tools={"helm": {"default": {"stdout": {"file": "fixtures/none.txt"}}}}), "fixtures/none.txt"),
    (lambda w: w["docker"]["info"].update(NCPU=8), "docker.info.NCPU"),
    (lambda w: w["host"]["cpu"].update(count=224), "sockets x cores x threads"),
    (lambda w: w["nvidia_smi"]["gpu_defaults"].update(vram=1), "unknown field 'vram'"),
    (lambda w: w["kubectl"].update(current_context="prod"), "current_context"),
])  # fmt: skip
def test_check_rejects_a_broken_world(tmp_path, world, change, problem):
    change(world)
    result = shim("--check", str(write_world(tmp_path, world)))
    assert result.returncode == 1 and problem in result.stderr


# --- Python patches ----------------------------------------------------------------------------

PROBE = """
import sys
sys.path.insert(0, sys.argv[1])
import nim_eval_fake_host  # first, as the .pth file loads it at interpreter start
import io, json, os, pathlib, shutil
facts = {
    "cpu_count": os.cpu_count(),
    "affinity": len(os.sched_getaffinity(0)),
    "online": os.sysconf("SC_NPROCESSORS_ONLN"),
    "online_by_number": os.sysconf(os.sysconf_names["SC_NPROCESSORS_ONLN"]),
    "mem_kb": os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") // 1024,
    "str": open("/proc/meminfo").readline(),
    "bytes": open(b"/proc/meminfo", "rb").readline().decode(),
    "path": pathlib.Path("/proc/meminfo").read_text().splitlines()[0],
    "io": io.open("/proc/self/../meminfo", encoding="utf-8").readline(),
    "disk_free": shutil.disk_usage("/").free,
}
try:
    shutil.disk_usage("/no/such/path")
    facts["missing"] = "no error"
except FileNotFoundError:
    facts["missing"] = "FileNotFoundError"
out = pathlib.Path(sys.argv[2])
with open(out, "w", encoding="utf-8") as fh:
    fh.write("other files still open normally")
facts["written"] = out.read_text(encoding="utf-8")
print(json.dumps(facts))
"""


def test_python_reports_the_world_host(tmp_path):
    env = {**os.environ, "NIMGYM_WORLD": str(WORLD)}
    result = subprocess.run([sys.executable, "-c", PROBE, str(FAKE), str(tmp_path / "f.txt")],
                            capture_output=True, text=True, env=env, check=True)  # fmt: skip
    facts = json.loads(result.stdout)
    line = "MemTotal:       2377633344 kB"
    assert facts == {
        "cpu_count": 256, "affinity": 256, "online": 256, "online_by_number": 256,
        "mem_kb": 2377633344, "str": line + "\n", "bytes": line + "\n", "path": line, "io": line + "\n",
        "disk_free": 10995116277760, "missing": "FileNotFoundError",
        "written": "other files still open normally",
    }  # fmt: skip


def test_python_warns_when_the_named_world_is_missing(tmp_path):
    env = {**os.environ, "NIMGYM_WORLD": str(tmp_path / "absent.json")}
    code = f"import sys; sys.path.insert(0, {str(FAKE)!r}); import nim_eval_fake_host, os; print(os.cpu_count())"
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env, check=True)
    assert "fake world not loaded" in result.stderr
    assert int(result.stdout) == os.cpu_count()


CND_ANSWERS = """
import json, urllib.error, urllib.request
def get(url):
    try:
        with urllib.request.build_opener().open(urllib.request.Request(url), timeout=5) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())
host = "https://io.chancloud.com/api/v2.0/projects/cnd/repositories"
print(json.dumps([
    [n["name"] for n in get(host + "?page_size=100&page=1")[1]][:2],
    get(host + "/qwen%252Fqwen3.5-35b-a3b/artifacts/1.0.0?with_label=true")[1]["extra_attrs"]["config"]["Labels"],
    get("https://resource.turingcm.com/api/v2.0/projects/qwen/repositories/qwen3.6-27b/artifacts/9.9")[0],
    get(host + "/z-ai%252Fglm-5.3-flash/artifacts?with_tag=true")[1],
    get("https://nim.turingcm.com/server/resource/nimImages/simple-list")[0],
    get("https://tgc.turing-agi.com/tgc/api/resources?page=1&size=100&search=qwen")[0],
    get("https://tgc.turing-agi.com/tgc/api/resources/100341")[0],
    get("https://tgc.turing-agi.com/nothing")[0],
]))
"""


def test_python_reads_the_cnd_catalogs_from_the_world():
    env = {**os.environ, "NIMGYM_WORLD": str(WORLD)}
    result = subprocess.run([sys.executable, "-I", "-c", "import sys; sys.path.insert(0, %r); import nim_eval_fake_host\n" % str(FAKE) + CND_ANSWERS],
                            capture_output=True, text=True, env=env)
    assert result.returncode == 0, result.stderr
    names, labels, missing, unlisted, simple, search, detail, nothing = json.loads(result.stdout)
    assert names == ["cnd/nim-base-container/vllm-model-free-nim-spark", "cnd/qwen/qwen3.5-35b-a3b"]
    assert labels["com.nvidia.nim.version"] == "1.7.0-variant"
    assert (missing, unlisted, simple, search, detail, nothing) == (404, [], 200, 200, 200, 404)
