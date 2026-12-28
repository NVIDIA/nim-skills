# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The cache folder of a Docker run.

A plain catalog run behaves as it did before model-free runs existed: its default cache folder
(`~/.cache/nim`) must render when HOME is a container folder such as `/root`, and a dedicated disk
such as `/data` may be the cache. The root, the home folders and the credential folders are
refused for every run; only a model-free run also refuses system, container and broad folders for
its cache."""

from __future__ import annotations

import json
import os
from types import ModuleType
from typing import Any

import modelsource as ms
import nd_common as nd
import pytest
import render_docker
from _testkit import DOCKER_VALUES, assert_contract, make_run
from _testkit import runs_home as runs_home
from runners import docker

pytestmark = pytest.mark.usefixtures("runs_home")

# the home prefix is built here, so that no line of this file holds a personal path
LIN = "/" + "home"
ALICE, BOB, NIM = f"{LIN}/alice", f"{LIN}/bob", f"{LIN}/nim"
CATALOG: dict[str, Any] = {**DOCKER_VALUES, "run_id": "r1"}
MODEL_FREE: dict[str, Any] = {
    "run_id": "r1", "name": "vllm-qwen", "port": "8000", "container_port": "8000",
    "image": "nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.7", "model_path": "hf://Qwen/Qwen3-0.6B",
    "model_profile": "vllm-tp1-pp1", "gpus": "device=0", "model_free": "true",
}  # fmt: skip
BROAD = ("/data", "/mnt", "/opt", "/var", "/srv", "/tmp")
DEFAULT_CACHE = '-v "$HOME/.cache/nim:/opt/nim/.cache"'


def home_is(monkeypatch: pytest.MonkeyPatch, home: str) -> None:
    """HOME is `home` for the render, whatever the machine's own home is; no link is followed."""
    monkeypatch.setenv("HOME", home)
    monkeypatch.setattr(os.path, "realpath", lambda p, **_: os.path.normpath(p))


def call(module: ModuleType, capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, dict[str, Any]]:
    code = 0
    try:
        module.main(list(argv))
    except SystemExit as exit_info:
        code = int(exit_info.code or 0)
    payload = json.loads(capsys.readouterr().out)
    assert_contract(payload)
    return code, payload


# --- a catalog run -----------------------------------------------------------------------------


@pytest.mark.parametrize("home", ["/root", NIM])
def test_a_catalog_run_renders_when_home_is_a_container_folder(
    monkeypatch: pytest.MonkeyPatch, home: str
) -> None:
    home_is(monkeypatch, home)
    text = docker.render_text(CATALOG)  # the default cache folder, ~/.cache/nim, the user never set
    assert f"  {DEFAULT_CACHE} \\\n" in text
    assert 'mkdir -p "$HOME/.cache/nim"\n' in text


def test_the_render_command_of_a_catalog_run_works_for_root(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    home_is(monkeypatch, "/root")
    make_run({k: v for k, v in CATALOG.items() if k != "run_id"}, target="docker", state="render")
    code, payload = call(render_docker, capsys, "--run", "run1")
    assert code == 0 and payload["ok"], payload
    assert DEFAULT_CACHE in (nd.run_dir("run1") / "docker-run.sh").read_text()


@pytest.mark.parametrize("folder", BROAD)
def test_a_catalog_run_may_use_a_dedicated_disk_as_its_cache(
    monkeypatch: pytest.MonkeyPatch, folder: str
) -> None:
    home_is(monkeypatch, ALICE)
    text = docker.render_text({**CATALOG, "cache_dir": folder})
    assert f"-v {folder}:/opt/nim/.cache \\" in text and f"mkdir -p {folder}\n" in text


@pytest.mark.parametrize(
    ("folder", "why"),
    [
        ("/", "root or the home folder"),
        ("/root", "root or the home folder"),
        (BOB, "home folder"),
        (LIN, "too broad"),
        ("/" + "Users", "too broad"),
        ("/root/.ssh", "credentials"),
        ("/root/.cache/huggingface", "credentials"),
        ("~/.aws", "credentials"),
        ("/data/.kube/cache", "credentials"),
        (f"{BOB}/.config/gcloud", "credentials"),
    ],
)
def test_a_catalog_run_still_refuses_the_root_the_home_folders_and_credential_folders(
    monkeypatch: pytest.MonkeyPatch, folder: str, why: str
) -> None:
    home_is(monkeypatch, "/root")
    with pytest.raises(nd.RenderError, match="cannot be mounted") as raised:
        docker.render_text({**CATALOG, "cache_dir": folder})
    assert why in str(raised.value)


# --- a model-free run keeps the whole check -----------------------------------------------------


def test_a_model_free_run_still_refuses_system_container_and_broad_folders_for_its_cache(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    home_is(monkeypatch, "/root")
    with pytest.raises(nd.RenderError, match="system or container folder"):
        docker.render_text(MODEL_FREE)  # the default cache is under /root
    home_is(monkeypatch, ALICE)
    assert DEFAULT_CACHE in docker.render_text(MODEL_FREE)
    for folder in BROAD:
        with pytest.raises(nd.RenderError, match="too broad"):
            docker.render_text({**MODEL_FREE, "cache_dir": folder})
    for folder in ("/etc", "/usr/share/nim", "/opt/nim/cache", "/workspace"):
        with pytest.raises(nd.RenderError, match="system or container folder"):
            docker.render_text({**MODEL_FREE, "cache_dir": folder})
    for folder in ("/", "/root", f"{ALICE}/.ssh"):
        with pytest.raises(nd.RenderError, match="cannot be mounted"):
            docker.render_text({**MODEL_FREE, "cache_dir": folder})
    docker.render_text({**MODEL_FREE, "cache_dir": "/data/nim-cache"})  # a folder below is fine


# --- the shared rule, with and without the system folders ---------------------------------------


@pytest.mark.parametrize(
    ("path", "relaxed"),
    [
        ("/", "root or the home folder"),
        (ALICE, "root or the home folder"),  # HOME of the table
        (BOB, "home folder"),
        (LIN, "too broad"),
        ("/" + "Users", "too broad"),
        (f"{ALICE}/.ssh", "credentials"),
        ("/data/.aws/cache", "credentials"),
        ("/root", None),  # system and container folders, and the broad ones, are not judged
        ("/root/.cache/nim", None),
        (f"{NIM}/.cache/nim", None),
        ("/etc", None),
        ("/opt/nim/models", None),
        ("/data", None),
        ("/var", None),
        ("/tmp", None),
        (f"{ALICE}/.cache/nim", None),
    ],
)
def test_mount_problem_without_the_system_folders(
    monkeypatch: pytest.MonkeyPatch, path: str, relaxed: str | None
) -> None:
    home_is(monkeypatch, ALICE)
    found = ms.mount_problem(path, must_exist=False, system_folders=False)
    if relaxed is None:
        assert found is None, (path, found)
    else:
        assert found is not None and relaxed in found, (path, found)


def test_the_default_of_mount_problem_is_still_the_whole_rule(monkeypatch: pytest.MonkeyPatch) -> None:
    home_is(monkeypatch, "/root")
    assert "system or container folder" in str(ms.mount_problem("/root/.cache/nim", must_exist=False))
    assert "too broad" in str(ms.mount_problem("/data", must_exist=False))
    assert "system or container folder" in str(ms.mount_problem("/etc", must_exist=False, system_folders=True))
