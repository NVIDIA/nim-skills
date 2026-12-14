# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Regression tests of fake_tool.py behaviours fixed after review."""

from __future__ import annotations

import json
import secrets
import shutil
import sys
from pathlib import Path

import pytest

FAKE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FAKE))

import fake_tool  # noqa: E402


@pytest.fixture
def world() -> dict:
    """The shipped world with a fixed docker and kubectl state, so each skill's world passes alike."""
    world = fake_tool.load_world(str(FAKE / "world.json"))

    def container(name: str, digit: str) -> dict:
        return {"id": digit * 64, "name": name, "image": "postgres:16", "image_id": "a" * 64, "state": "running",
                "status": "Up 1 hour", "created": "2026-01-01T00:00:00Z", "created_ago": "1 hour ago",
                "started_at": "2026-01-01T00:00:01Z", "cmd": ["postgres"], "logs": "one\ntwo\nthree\n"}

    def image(ref: str, local: bool) -> dict:
        return {"ref": ref, "image_id": "b" * 64, "local": local, "config": {}}

    world["docker"]["containers"] = [container("llama-demo", "1"), container("other", "2")]
    world["docker"]["images"] = [image("postgres:16", True), image("nvcr.io/nim/x:2.1.6", False)]
    kube = world["kubectl"]
    if len(kube["contexts"]) < 2:
        first = kube["contexts"][0]
        kube["contexts"].append({**first, "name": "second"})
        kube["clusters"]["second"] = kube["clusters"][first["name"]]
    return world


def run(world: dict, tool: str, *args: str) -> tuple[int, str, str]:
    return fake_tool.HANDLERS[tool](world, list(args))


def test_ps_short_f_is_a_filter(world):
    _, out, _ = run(world, "docker", "ps", "-q", "-f", "name=^/llama-demo$")
    assert len(out.split()) == 1
    _, everything, _ = run(world, "docker", "ps", "-aq")
    assert len(everything.split()) > 1


def test_ps_long_format_still_formats(world):
    _, out, _ = run(world, "docker", "ps", "-a", "--format", "{{.Names}}")
    assert "llama-demo" in out.split()


def test_image_ls_lists_the_local_images_of_the_world(world):
    _, out, _ = run(world, "docker", "image", "ls")
    assert "postgres" in out and "16" in out
    assert "2.1.6" not in out
    assert len(run(world, "docker", "image", "ls", "-q")[1].split()) == 1
    _, formatted, _ = run(world, "docker", "image", "ls", "--format", "{{.Repository}}:{{.Tag}}")
    assert "postgres:16" in formatted.split()


def test_images_apply_a_reference_and_reference_filters(world):
    ids = lambda *a: run(world, "docker", "images", "-q", *a)[1].split()  # noqa: E731
    assert len(ids("postgres:16")) == 1 and len(ids("postgres")) == 1
    assert ids("postgres:15") == [] and ids("other") == []
    assert ids("nvcr.io/nim/x:2.1.6") == []  # in the world, not local: never "present"
    assert len(ids("-f", "reference=postgres*")) == 1 and len(ids("--filter=reference=postgres:16")) == 1
    assert ids("-f", "reference=other*") == []
    assert ids("postgres", "-f", "reference=other*") == []
    assert len(ids("-f", "reference=other:*", "-f", "reference=postgres:16")) == 1  # repeated filters are alternatives
    assert ids("-f", "reference=other:*", "-f", "reference=another:*") == []
    code, _, err = run(world, "docker", "images", "-f", "dangling=true")
    assert code == 1 and "Invalid filter 'dangling'" in err
    assert run(world, "docker", "images", "a", "b")[0] == 1


def test_image_ls_of_a_world_without_images_is_empty(world):
    world["docker"]["images"] = []
    assert run(world, "docker", "image", "ls", "-q")[1] == ""
    assert run(world, "docker", "image", "ls")[1].count("\n") == 1


def test_logs_tail_zero_is_empty_and_positive_tail_is_kept(world):
    assert run(world, "docker", "logs", "--tail", "0", "llama-demo")[1] == ""
    _, one, _ = run(world, "docker", "logs", "--tail", "1", "llama-demo")
    assert len(one.splitlines()) == 1
    _, full, _ = run(world, "docker", "logs", "--tail", "all", "llama-demo")
    assert len(full.splitlines()) == 3


def test_login_never_echoes_the_password(world):
    user, password = secret_value(), secret_value()
    _, out, err = run(world, "docker", "login", "-u", user, "-p", password, "nvcr.io")
    assert password not in out + err and user not in out + err
    assert "nvcr.io" in err
    _, out, err = run(world, "docker", "login", "-p", password)
    assert password not in out + err


def test_format_keeps_json_escapes_and_still_expands_template_newlines():
    text, _ = fake_tool.go_template("{{json .A}}\\n{{.B}}", {"A": "x\ny", "B": "b"})
    assert text == '"x\\ny"\nb\n'


def test_a_node_fixture_without_items_fails_the_check(tmp_path):
    shutil.copytree(FAKE / "fixtures", tmp_path / "fixtures")
    data = json.loads((FAKE / "world.json").read_text(encoding="utf-8"))
    cluster = next(iter(data["kubectl"]["clusters"].values()))
    (tmp_path / "fixtures" / "bad-nodes.json").write_text("{}", encoding="utf-8")
    cluster["nodes_file"] = "fixtures/bad-nodes.json"
    path = tmp_path / "world.json"
    path.write_text(json.dumps({k: v for k, v in data.items() if k != "_dir"}), encoding="utf-8")
    assert any("node list" in problem for problem in fake_tool.check(str(path)))
    assert fake_tool.check(str(FAKE / "world.json")) == []


def test_df_of_a_path_reports_the_most_specific_mount(world):
    extra = world["host"]["other_mounts"][0]
    mounts = [fake_tool.disk(world), extra]
    assert fake_tool.mount_of(mounts, extra["target"] + "/x")["target"] == extra["target"]
    assert fake_tool.mount_of(mounts, "/")["target"] == fake_tool.disk(world)["target"]
    assert fake_tool.mount_of(mounts, str(FAKE))["target"] == fake_tool.disk(world)["target"]
    code, out, _ = run(world, "df", "--output=target")
    assert extra["target"] in out


def test_use_context_does_not_claim_a_switch_that_cannot_last(world):
    other = next(c["name"] for c in world["kubectl"]["contexts"] if c["name"] != world["kubectl"]["current_context"])
    code, out, err = run(world, "kubectl", "config", "use-context", other)
    assert code != 0 and "Switched" not in out + err


def test_server_dry_run_of_an_empty_manifest_fails(world, tmp_path):
    context = world["kubectl"]["current_context"]
    manifest = tmp_path / "empty.yaml"
    manifest.write_text("# nothing here\n", encoding="utf-8")
    code, _, err = run(world, "kubectl", "--context", context, "apply", "--dry-run=server", "-f", str(manifest))
    assert code != 0 and "no objects" in err


def secret_value() -> str:
    """A fresh random credential for each test, so no secret-looking value lives in the source."""
    return secrets.token_hex(8)


def test_tool_log_holds_no_credentials(tmp_path, monkeypatch):
    log = tmp_path / "calls.jsonl"
    monkeypatch.setenv("NIMGYM_TOOL_LOG", str(log))
    user, password, api_key, token = (secret_value() for _ in range(4))
    fake_tool.log_call("docker", ["login", "-u", user, "--password", password, "nvcr.io"])
    fake_tool.log_call("docker", ["run", "-e", f"NGC_API_KEY={api_key}", "-e", "MODE=fast", "-p", "8000:8000", "img"])
    fake_tool.log_call("kubectl", [f"--token={token}", "get", "nodes"])
    text = log.read_text(encoding="utf-8")
    for secret in (user, password, api_key, token):
        assert secret not in text
    assert "MODE=fast" in text and "8000:8000" in text


def test_tool_log_holds_no_registry_secret_flags_or_secret_literals(tmp_path, monkeypatch):
    log = tmp_path / "calls.jsonl"
    monkeypatch.setenv("NIMGYM_TOOL_LOG", str(log))
    user, password, other_password, api_key, token = (secret_value() for _ in range(5))
    fake_tool.log_call("kubectl", ["create", "secret", "docker-registry", "ngc", f"--docker-username={user}",
                                   f"--docker-password={password}", "--docker-server=nvcr.io"])
    fake_tool.log_call("kubectl", ["create", "secret", "generic", "ngc-api", f"--from-literal=NGC_API_KEY={api_key}",
                                   "--from-literal", f"API_TOKEN={token}", "--from-literal=MODE=fast"])
    fake_tool.log_call("kubectl", ["create", "secret", "docker-registry", "ngc", "--docker-password", other_password])
    text = log.read_text(encoding="utf-8")
    for secret in (user, password, other_password, api_key, token):
        assert secret not in text
    assert "MODE=fast" in text and "nvcr.io" in text
