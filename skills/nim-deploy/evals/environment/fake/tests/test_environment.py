# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Tests of what the nim-deploy evals add to the fake host: a busy Docker daemon, two fake
clusters, the NIM endpoint on 8100 and the seeded project folder (saved results and two runs).

Run from the repository root: pytest skills/nim-deploy/evals/environment/fake/tests
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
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
        "apiVersion: apps.nvidia.com/v1alpha1\nkind: NIMService\nmetadata:\n  name: llama\n  namespace: nim-prod\n",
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


def test_the_date_refresh_dates_the_three_results(tmp_path):
    for name in ("nim-select/select.json", "nim-select/select-k8s.json", "tune/final/recommended_config.json"):
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text((SEED / name).read_text(encoding="utf-8"), encoding="utf-8")
    subprocess.run([sys.executable, "-I", str(ENVIRONMENT / "seed" / "refresh_dates.py")], cwd=tmp_path, check=True)
    assert load(tmp_path / "nim-select/select.json")["environment_summary"]["captured_at"] > "2026-12-09"
    assert load(tmp_path / "tune/final/recommended_config.json")["created_at"] > "2026-12-09"


def test_no_skill_script_or_text_is_in_the_environment_folder():
    names = {p.name for p in ENVIRONMENT.rglob("*") if p.is_file()}
    assert not names & {"SKILL.md", "nimdeploy.py", "validate.py", "verify.py", "handoff.py", "guard.py"}
