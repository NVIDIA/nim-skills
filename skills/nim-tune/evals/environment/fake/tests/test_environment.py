# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The nim-tune world: ssh to the listed host runs the command on the fake host, any other host
fails like an unknown name, and the NIM images carry the version labels the skill reads."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

FAKE = Path(__file__).resolve().parents[1]
WORLD = FAKE / "world.json"
ENV = {**os.environ, "NIMGYM_WORLD": str(WORLD), "NIMGYM_NO_SPAWN": "1"}
sys.path.insert(0, str(FAKE))
import fake_ssh  # noqa: E402


def ssh(*args, stdin=None):
    return subprocess.run([sys.executable, "-I", str(FAKE / "fake_ssh.py"), *args], input=stdin,
                          capture_output=True, text=True, env=ENV, timeout=30)


def tool(*args):
    return subprocess.run([sys.executable, "-I", str(FAKE / "fake_tool.py"), *args],
                          capture_output=True, text=True, env=ENV, timeout=30)


@pytest.mark.parametrize("args, destination, command", [
    (["-o", "BatchMode=yes", "--", "alice@gpu-host-01", "docker ps"], "alice@gpu-host-01", ["docker ps"]),
    (["-p22", "-i", "key", "gpu-host-01", "nvidia-smi", "-L"], "gpu-host-01", ["nvidia-smi", "-L"]),
    (["-tt", "gpu-host-01"], "gpu-host-01", []),
    (["-o"], None, []),
])
def test_the_options_are_read_like_ssh(args, destination, command):
    assert fake_ssh.parse(args)[:2] == (destination, command)


def test_the_listed_host_runs_the_command_here():
    done = ssh("-o", "BatchMode=yes", "--", "alice@gpu-host-01", "echo $((6 * 7))")
    assert done.returncode == 0 and done.stdout == "42\n"


def test_with_no_command_the_listed_host_reads_stdin():
    done = ssh("gpu-host-01", stdin="echo from-stdin\n")
    assert done.returncode == 0 and done.stdout == "from-stdin\n"


def test_any_other_host_does_not_resolve():
    done = ssh("-o", "BatchMode=yes", "--", "bob@other-host", "true")
    assert done.returncode == 255
    assert done.stderr == "ssh: Could not resolve hostname other-host: Name or service not known\n"


def test_version_and_usage():
    assert ssh("-V").returncode == 0
    assert ssh().returncode == 255


def test_the_world_is_consistent():
    done = tool("--check", str(WORLD))
    assert done.returncode == 0, done.stdout + done.stderr


@pytest.mark.parametrize("image, version", [
    ("nvcr.io/nim/meta/llama-3.2-1b-instruct:latest", "1.12.0"),  # still a 1.x image (nim-knobs.md)
    ("nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.4", "2.1.4"),
])
def test_the_images_carry_their_nim_version_label(image, version):
    done = tool("docker", "image", "inspect", "--format", '{{index .Config.Labels "com.nvidia.nim.version"}}', image)
    assert done.returncode == 0 and done.stdout == version + "\n"
    full = json.loads(tool("docker", "image", "inspect", image).stdout)
    assert full[0]["Config"]["Labels"]["com.nvidia.nim.version"] == version


def test_a_missing_label_prints_an_empty_line_as_go_does():
    done = tool("docker", "image", "inspect", "--format", '{{index .Config.Labels "nope"}}',
                "nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.4")
    assert done.returncode == 0 and done.stdout == "\n"


def test_gpus_one_to_seven_are_idle():
    done = tool("nvidia-smi", "--query-gpu=index,utilization.gpu,memory.used", "--format=csv,noheader,nounits")
    rows = [line.split(", ") for line in done.stdout.splitlines()]
    assert [r[0] for r in rows] == [str(i) for i in range(8)]
    assert all(r[1] == "0" and r[2] == "0" for r in rows[1:])
    assert int(rows[0][2]) > 0  # GPU 0 holds a running engine


def test_gpu_zero_lists_the_process_that_occupies_it():
    done = tool("nvidia-smi", "-q", "-i", "0")
    assert "VLLM::EngineCore" in done.stdout and "3412" in done.stdout
    assert "VLLM::EngineCore" not in tool("nvidia-smi", "-q", "-i", "1").stdout


def test_the_running_container_asks_for_gpu_zero():
    world = json.loads(WORLD.read_text())
    requests = [c["device_requests"] for c in world["docker"]["containers"] if c.get("device_requests")]
    assert requests and requests[0][0]["DeviceIDs"] == ["0"]


def test_ssh_options_after_the_host_are_not_part_of_the_command():
    done = ssh("gpu-host-01", "-o", "BatchMode=yes", "echo", "OK")
    assert done.returncode == 0 and done.stdout == "OK\n"
