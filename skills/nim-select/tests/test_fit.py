# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Tests for scripts/fit.py: the fit evaluation and ranking on real Metadata API documents."""

from __future__ import annotations

import subprocess
import sys
from typing import Any

import fit
import ns_common as ns
import pytest
from ns_testkit import SCRIPTS, fixture_json, run_cli

H100_NVL = "2321:10de"
LLAMA_8B = "metadata-llama-3.1-8b-instruct-2.1.4.json"
LLAMA_8B_OLD = "metadata-llama-3.1-8b-instruct-1.15.5.json"
LLAMA_70B = "metadata-llama-3.3-70b-instruct-latest.json"
NEMOTRON = "metadata-llama-3.3-nemotron-super-49b-v1-1.10.1.json"


def group(**overrides: Any) -> dict[str, Any]:
    """One GPU group in the Environment shape: 8 idle H100 NVL by default."""
    base: dict[str, Any] = {
        "name": "NVIDIA H100 NVL",
        "pci_device_id": H100_NVL,
        "pci_device_ids": [H100_NVL],
        "pci_source": "nvidia-smi",
        "memory_mib": 95830,
        "memory_gb": 100.48,
        "unified_memory": False,
        "compute_capability": "9.0",
        "count": 8,
        "idle": 8,
        "indices": list(range(8)),
        "node_count": 1,
        "driver_version": "580.126.09",
    }
    base.update(overrides)
    return base


def environment(*groups: dict[str, Any], **overrides: Any) -> dict[str, Any]:
    """An Environment object (section 4.3 shape) for a host."""
    env: dict[str, Any] = {
        "schema": "nim-select/environment/v1",
        "target": "host",
        "captured_at": "2026-10-23T00:00:00Z",
        "context": None,
        "namespace": None,
        "groups": list(groups) or [group()],
        "gpus_known": True,
        "driver_version": "580.126.09",
        "cpu_count": 64,
        "memory_gb": 1081.0,
        "arch": "amd64",
        "disk_free_gb": 500.0,
        "gpu_quota": None,
        "docker": {"present": True, "nvidia_runtime": True, "cdi": False},
        "conditions": [],
    }
    env.update(overrides)
    return env


def metadata(name: str) -> dict[str, Any]:
    data: dict[str, Any] = fixture_json("ngc", name)
    return data


def profile(profile_id: str = "p1", **fields: Any) -> dict[str, Any]:
    """A synthetic profile that fits an H100 NVL unless fields say otherwise."""
    base: dict[str, Any] = {
        "profile_id": profile_id,
        "precision": "bf16",
        "inference_backend": "vllm",
        "tensor_parallel_size": 1,
        "pipeline_parallel_size": 1,
        "min_vram_per_device_gb": 20.0,
        "feat_lora": False,
        "tested_gpu_devices": [H100_NVL],
    }
    base.update(fields)
    return {key: value for key, value in base.items() if value is not None}


def run(meta: dict[str, Any], env: dict[str, Any] | None = None, **options: Any) -> dict[str, Any]:
    return fit.evaluate(meta, env or environment(), fit.FitOptions(**options))


def by_id(result: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Every profile record in a result (shortlist, unconfirmed, rejected examples)."""
    records = result["shortlist"] + result["unconfirmed"] + result["rejected"]["examples"]
    return {record["profile_id"]: record for record in records}


def all_records(meta: dict[str, Any], env: dict[str, Any], **options: Any) -> dict[str, Any]:
    """All records, with top and the example cap lifted."""
    result = run(meta, env, top=1000, **options)
    records = {r["profile_id"]: r for r in result["shortlist"] + result["unconfirmed"]}
    # Rejected examples are capped at five; evaluate each rejected profile alone to see it.
    for prof in meta["profiles"]:
        if prof["profile_id"] not in records:
            single = run({"profiles": [prof]}, env, **options)
            records[prof["profile_id"]] = single["rejected"]["examples"][0]
    return records


# --- the real documents -------------------------------------------------------------------------


def test_llama_8b_on_h100_nvl_recommends_tested_fp8() -> None:
    result = run(metadata(LLAMA_8B))
    assert result["verdict"] == "fits"
    rec = result["recommended"]
    assert rec["profile_id"].startswith("c4789f7a")
    assert (rec["precision"], rec["tier"], rec["feat_lora"], rec["gpus_required"]) == (
        "fp8",
        "tested",
        False,
        1,
    )
    assert "Tested on this GPU (2321:10de)" in rec["why"]
    assert "Needs 27 GB per GPU; each GPU has 100.48 GB" in rec["why"]
    assert "Needs 1 GPU; 8 are available" in rec["why"]
    assert [r["profile_id"][:8] for r in result["shortlist"]] == [
        "c4789f7a",
        "4d9fed9c",
        "092ed421",
        "82b90feb",
    ]
    assert result["rejected"]["counts"] == {"gpu_name_only": 2, "precision_unsupported": 2}
    assert result["profiles_total"] == 8
    assert "min_driver_version" in result["not_recorded"]
    assert "min_vram_per_device_gb" not in result["not_recorded"]
    assert result["group"]["available_gpus"] == 8
    assert result["groups"] == [
        {
            "name": "NVIDIA H100 NVL",
            "pci_device_id": H100_NVL,
            "count": 8,
            "available_gpus": 8,
            "fits": 4,
            "unknown": 0,
        }
    ]
    assert result["best_unconfirmed"] is None


def test_nvfp4_agnostic_rejected_on_hopper_kept_on_blackwell() -> None:
    meta = metadata(LLAMA_8B)
    hopper = all_records(meta, environment())
    nvfp4 = [r for r in hopper.values() if r["precision"] == "nvfp4" and r["gpu"] is None]
    assert len(nvfp4) == 2
    for record in nvfp4:
        assert record["tier"] == "agnostic"
        assert record["reasons"] == ["precision_unsupported", "gpu_not_tested"]
        assert any("NVFP4 needs compute capability 10.0" in why for why in record["why"])
    assert any("NVFP4" in note for note in run(meta)["notes"])

    # A cc 10.0 GPU that is not in any tested list: the agnostic NVFP4 profiles stay, unconfirmed.
    blackwell = environment(group(pci_device_id="ffff:10de", pci_device_ids=["ffff:10de"],
                                  compute_capability="10.0", memory_gb=191.5))  # fmt: skip
    result = run(meta, blackwell)
    assert result["verdict"] == "unknown"
    assert result["recommended"] is None
    best = result["best_unconfirmed"]
    assert (best["precision"], best["tier"], best["reasons"]) == (
        "nvfp4",
        "agnostic",
        ["gpu_not_tested"],
    )
    assert "precision_unsupported" not in result["rejected"]["counts"]
    assert fit.UNTESTED_NOTE in result["notes"]


def test_h200_only_profile_rejected_on_h100() -> None:
    records = all_records(metadata(LLAMA_8B), environment())
    h200 = next(r for r in records.values() if r["gpu"] == "NVIDIA-H200")
    assert h200["verdict"] == "rejected"
    assert h200["reasons"] == ["gpu_name_only"]


def test_llama_70b_two_gpus() -> None:
    meta = metadata(LLAMA_70B)
    records = all_records(meta, environment(), max_gpus=2)
    result = run(meta, max_gpus=2)
    rec = result["recommended"]
    assert (rec["precision"], rec["tp"], rec["tier"]) == ("fp8", 2, "tested")
    assert rec["profile_id"].startswith("74dc099a")
    assert result["group"]["available_gpus"] == 2
    for record in records.values():
        if record["precision"] == "fp8" and record["tp"] in (4, 8):
            assert record["reasons"] == ["not_enough_gpus"]
            assert any("only 2 are available" in why for why in record["why"])
        if record["precision"] == "fp8" and record["tp"] == 1:
            # these two were tested on H200 and newer GPUs only
            assert record["reasons"] == ["vram_too_small", "gpu_not_tested"]
            assert "Needs 111 GB per GPU; each GPU has only 100.48 GB" in record["why"]


def test_llama_70b_eight_gpus() -> None:
    result = run(metadata(LLAMA_70B), max_gpus=8)
    rec = result["recommended"]
    assert (rec["precision"], rec["tp"], rec["tier"], rec["feat_lora"]) == (
        "fp8",
        8,
        "tested",
        False,
    )
    assert rec["profile_id"].startswith("a8ef77d8")
    assert [r["tp"] for r in result["shortlist"][:3]] == [8, 4, 2]


def test_nemotron_direct_match_without_vram_is_unconfirmed() -> None:
    result = run(metadata(NEMOTRON))
    assert result["verdict"] == "unknown"
    assert result["recommended"] is None
    best = result["best_unconfirmed"]
    assert best["tier"] == "direct"
    assert best["gpu"] == "h100_nvl"
    assert best["precision"] == "fp8"
    assert best["profile_id"].startswith("a00ce1e7")  # fp8, tp2 before tp1
    assert "vram_not_recorded" in best["reasons"]
    assert "Built for this GPU (2321:10de)" in best["why"]
    assert "min_vram_per_device_gb" in result["not_recorded"]


def test_gpu_device_style_document_on_l40s() -> None:
    l40s = group(name="NVIDIA L40S", pci_device_id="26b9:10de", pci_device_ids=["26b9:10de"],
                 memory_mib=46068, memory_gb=48.3, compute_capability="8.9", count=4, idle=4,
                 indices=[0, 1, 2, 3])  # fmt: skip
    result = run(metadata(LLAMA_8B_OLD), environment(l40s))
    assert result["verdict"] == "unknown"
    best = result["best_unconfirmed"]
    assert (best["tier"], best["gpu"], best["precision"], best["backend"]) == (
        "direct",
        "l40s",
        "fp8",
        "tensorrt_llm",
    )
    assert best["profile_id"].startswith("a4783dad")
    assert all(r["tier"] == "direct" for r in result["unconfirmed"][:4])
    assert result["rejected"]["counts"]["gpu_mismatch"] > 0


# --- targeting --------------------------------------------------------------------------------


def test_gpu_device_and_gpu_as_lists() -> None:
    meta = {
        "profiles": [
            profile("direct", gpu=["h100", "h100_nvl"], gpu_device=["2330:10de", "2321:10DE"],
                    tested_gpu_devices=[]),
            profile("by-name", gpu=["H100 NVL", "H100"], tested_gpu_devices=[]),
            profile("other", gpu="h200", gpu_device=["2335:10de"], tested_gpu_devices=[]),
        ]
    }  # fmt: skip
    records = all_records(meta, environment())
    assert records["direct"]["tier"] == "direct"
    assert records["direct"]["verdict"] == "fits"
    assert records["direct"]["gpu"] == ["h100", "h100_nvl"]
    assert records["by-name"]["reasons"] == ["gpu_name_only"]
    assert records["other"]["reasons"] == ["gpu_mismatch"]


def test_tested_string_and_agnostic_tiers() -> None:
    meta = {
        "profiles": [
            profile("tested", tested_gpu_devices=H100_NVL),
            profile("agnostic", tested_gpu_devices=[]),
            profile("elsewhere", tested_gpu_devices=["2901:10de"]),
        ]
    }
    records = all_records(meta, environment())
    assert records["tested"]["tier"] == "tested"
    assert records["agnostic"]["tier"] == "agnostic"
    assert records["elsewhere"]["tier"] == "agnostic"
    assert run(meta)["recommended"]["profile_id"] == "tested"


def test_profile_not_built_for_or_tested_on_the_gpu_is_unknown() -> None:
    meta = {
        "profiles": [
            profile("agnostic", tested_gpu_devices=[]),
            profile("elsewhere", tested_gpu_devices=["2901:10de", "2330:10de"]),
        ]
    }
    result = run(meta)
    assert (result["verdict"], result["recommended"]) == ("unknown", None)
    records = by_id(result)
    for pid in ("agnostic", "elsewhere"):
        assert (records[pid]["verdict"], records[pid]["reasons"]) == ("unknown", ["gpu_not_tested"])
    assert records["agnostic"]["why"][0] == (
        "GPU-agnostic profile not tested on this GPU (2321:10de); no tested GPU is recorded"
    )
    assert records["elsewhere"]["why"][0] == (
        "GPU-agnostic profile not tested on this GPU (2321:10de); tested on 2901:10de, 2330:10de"
    )
    assert fit.UNTESTED_NOTE in result["notes"]
    # The note explains an unknown verdict only: with a tested profile that fits, it is left out.
    tested = run({"profiles": [*meta["profiles"], profile("tested")]})
    assert tested["recommended"]["profile_id"] == "tested"
    assert fit.UNTESTED_NOTE not in tested["notes"]


def test_product_table_match_adds_note_on_kubernetes() -> None:
    node = group(name="NVIDIA-H100-NVL", pci_source="product-table", idle=None, indices=[])
    env = environment(node, target="k8s", context="default", namespace="nim")
    result = run(metadata(LLAMA_8B), env)
    assert result["recommended"]["tier"] == "tested"
    assert any("inferred from the product name" in why for why in result["recommended"]["why"])
    assert "pci_inferred" in result["recommended"]["reasons"]
    assert any("inferred from the product name" in note for note in result["notes"])
    assert any("Kubernetes" in note for note in result["notes"])
    assert result["group"]["available_gpus"] == 8


def test_unknown_pci_id_on_kubernetes() -> None:
    node = group(name="NVIDIA-FUTURE-GPU", pci_device_id=None, pci_device_ids=[],
                 pci_source=None, idle=None)  # fmt: skip
    env = environment(node, target="k8s", context="default", namespace="nim")
    meta = {
        "profiles": [
            profile("named", gpu="h100_nvl", gpu_device=H100_NVL, tested_gpu_devices=[]),
            profile("agnostic", tested_gpu_devices=[H100_NVL]),
        ]
    }
    records = all_records(meta, env)
    assert records["named"]["verdict"] == "unknown"
    assert records["named"]["reasons"] == ["pci_unknown"]
    # Without a PCI id, the tested list cannot be checked either.
    assert records["agnostic"]["verdict"] == "unknown"
    assert records["agnostic"]["tier"] == "agnostic"
    assert records["agnostic"]["reasons"] == ["pci_unknown"]


# --- precision ---------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("precision", "cc", "passes"),
    [
        ("fp8", "8.0", False),
        ("fp8", "8.9", True),
        ("nvfp4", "9.0", False),
        ("nvfp4", "10.0", True),
        ("int4_awq", "10.0", False),
        ("int4_awq", "12.0", True),
        ("int4_awq", "9.0", True),
        ("bf16", "7.0", True),
    ],
)
def test_precision_rules_for_agnostic_profiles(precision: str, cc: str, passes: bool) -> None:
    meta = {"profiles": [profile(precision=precision, tested_gpu_devices=[])]}
    record = all_records(meta, environment(group(compute_capability=cc)))["p1"]
    # Untested on this GPU, an agnostic profile is unknown at best; the precision rule rejects.
    if passes:
        assert (record["verdict"], record["reasons"]) == ("unknown", ["gpu_not_tested"])
    else:
        assert record["verdict"] == "rejected"
        assert record["reasons"] == ["precision_unsupported", "gpu_not_tested"]


def test_precision_not_gated_for_tested_profile_and_unknown_capability_is_unknown() -> None:
    tested = {"profiles": [profile(precision="fp8")]}
    assert run(tested, environment(group(compute_capability="8.0")))["verdict"] == "fits"
    agnostic = {"profiles": [profile(precision="fp8", tested_gpu_devices=[])]}
    result = run(agnostic, environment(group(compute_capability=None)))
    assert (result["verdict"], result["recommended"]) == ("unknown", None)
    assert result["best_unconfirmed"]["reasons"] == ["gpu_not_tested", "capability_unknown"]
    assert any("Compute capability is unknown" in note for note in result["notes"])


# --- requirements ------------------------------------------------------------------------------


def test_absent_fields_never_pass() -> None:
    bare = {"profiles": [{"profile_id": "bare", "tested_gpu_devices": []}]}
    result = run(bare, need_lora=True, backend="vllm")
    assert result["verdict"] == "unknown"
    assert result["recommended"] is None
    reasons = result["best_unconfirmed"]["reasons"]
    assert {"vram_not_recorded", "lora_not_recorded", "backend_not_recorded"} <= set(reasons)
    assert result["not_recorded"] == sorted(fit.REQUIREMENT_FIELDS)

    unknown_env = environment(group(memory_gb=None), driver_version=None, cpu_count=None,
                              memory_gb=None, disk_free_gb=None, arch=None)  # fmt: skip
    meta = {
        "profiles": [
            profile(min_driver_version="550.0", min_cpu_count=8, system_memory_per_device_gb=16,
                    disk_space_per_device_gb=40, release_details={"architecture": ["AMD 64"]})
        ]
    }  # fmt: skip
    record = run(meta, unknown_env)["best_unconfirmed"]
    assert record["verdict"] == "unknown"
    assert set(record["reasons"]) == {
        "vram_unknown",
        "driver_unknown",
        "cpu_unknown",
        "memory_unknown",
        "disk_unknown",
        "arch_unknown",
    }


def test_driver_too_old_and_new_enough() -> None:
    old = {"profiles": [profile(min_driver_version="590.10")]}
    record = run(old)["rejected"]["examples"][0]
    assert record["reasons"] == ["driver_too_old"]
    assert "Needs driver 590.10 or newer; this host has 580.126.09" in record["why"]
    ok = {"profiles": [profile(min_driver_version="580.65.06")]}
    assert run(ok)["verdict"] == "fits"
    assert "min_driver_version" not in run(ok)["not_recorded"]


def test_max_gpu_count() -> None:
    meta = {"profiles": [profile(tensor_parallel_size=4, max_gpu_count=2)]}
    record = run(meta)["rejected"]["examples"][0]
    assert record["reasons"] == ["max_gpu_count"]
    allowed = {"profiles": [profile(tensor_parallel_size=4, max_gpu_count=8)]}
    assert run(allowed)["verdict"] == "fits"


def test_pipeline_parallel_multiplies_gpus() -> None:
    meta = {"profiles": [profile(tensor_parallel_size=4, pipeline_parallel_size=2)]}
    assert run(meta)["recommended"]["gpus_required"] == 8
    assert run(meta, max_gpus=4)["rejected"]["counts"] == {"not_enough_gpus": 1}


def test_busy_gpus_and_quota_limit_available() -> None:
    meta = {"profiles": [profile(tensor_parallel_size=4)]}
    assert run(meta, environment(group(idle=3)))["verdict"] == "does_not_fit"
    quota = environment(gpu_quota={"hard": 4, "used": 2})
    result = run(meta, quota)
    assert result["group"]["available_gpus"] == 2
    assert result["rejected"]["counts"] == {"not_enough_gpus": 1}


def test_a_profile_that_needs_gpus_of_unknown_use_is_unknown() -> None:
    """6 GPUs are idle and the memory use of 2 is unknown: a profile that needs 8 is unknown, not
    rejected. One that needs more than that, or more than --max-gpus allows, is rejected."""
    eight = {"profiles": [profile(tensor_parallel_size=8)]}
    some_unknown = environment(group(idle=6, unknown_use=2))
    result = run(eight, some_unknown)
    assert (result["verdict"], result["group"]["available_gpus"]) == ("unknown", 6)
    assert result["best_unconfirmed"]["reasons"] == ["gpu_use_unknown"]
    assert run(eight, environment(group(idle=5, unknown_use=2)))["verdict"] == "does_not_fit"
    assert run(eight, some_unknown, max_gpus=6)["rejected"]["counts"] == {"not_enough_gpus": 1}
    # The list counts every GPU idle (listing.all_gpus): those of unknown use are not added again.
    nine = {"profiles": [profile(tensor_parallel_size=9)]}
    all_idle = environment(group(idle=8, unknown_use=2))
    assert run(nine, all_idle)["rejected"]["counts"] == {"not_enough_gpus": 1}


@pytest.mark.parametrize(
    ("fields", "env_overrides", "reason"),
    [
        ({"min_cpu_count": 128}, {}, "cpu_count_too_low"),
        ({"system_memory_per_device_gb": 200}, {"memory_gb": 300.0}, "memory_too_small"),
        ({"disk_space_per_device_gb": 60}, {"disk_free_gb": 100.0}, "disk_too_small"),
    ],
)
def test_host_requirements(
    fields: dict[str, Any], env_overrides: dict[str, Any], reason: str
) -> None:
    meta = {"profiles": [profile(tensor_parallel_size=2, **fields)]}
    record = run(meta, environment(**env_overrides))["rejected"]["examples"][0]
    assert record["reasons"] == [reason]
    fits = {"profiles": [profile(tensor_parallel_size=1, **fields)]}
    if reason != "cpu_count_too_low":  # per-device amounts scale with the GPU count
        assert run(fits, environment(**env_overrides))["verdict"] == "fits"


def test_release_architecture_and_image_architectures() -> None:
    meta = {
        "release_details": {"architecture": ["AMD 64", "ARM 64"]},
        "profiles": [profile()],
    }
    assert run(meta)["verdict"] == "fits"
    assert "release_details.architecture" not in run(meta)["not_recorded"]
    arm_only = {"release_details": {"architecture": ["ARM 64"]}, "profiles": [profile()]}
    record = run(arm_only)["rejected"]["examples"][0]
    assert record["reasons"] == ["cpu_arch_unsupported"]
    on_arm = environment(arch="aarch64")
    assert run(arm_only, on_arm)["verdict"] == "fits"
    image = run({"profiles": [profile()]}, image_architectures=["arm64"])
    assert image["rejected"]["counts"] == {"cpu_arch_unsupported": 1}
    assert run({"profiles": [profile()]}, image_architectures=["amd64"])["verdict"] == "fits"


def k8s_environment(*groups: dict[str, Any], **overrides: Any) -> dict[str, Any]:
    """A Kubernetes Environment whose GPU nodes mix CPU architectures: no cluster-wide arch."""
    fields: dict[str, Any] = {"target": "k8s", "context": "ctx", "namespace": "ns1", "arch": None,
                              "disk_free_gb": None, "docker": None}  # fmt: skip
    return environment(*groups, **{**fields, **overrides})


def test_on_kubernetes_each_gpu_group_has_its_own_cpu_architecture() -> None:
    """A cluster of x86 and Grace GPU nodes has no single CPU architecture; each GPU group is
    judged with its own nodes' architecture, so a group whose nodes are all arm64 can fit."""
    both = {"release_details": {"architecture": ["AMD 64", "ARM 64"]}, "profiles": [profile()]}
    grace = group(name="NVIDIA-GB300", arch="arm64")
    assert run(both, k8s_environment(grace), image_architectures=["amd64", "arm64"])["verdict"] == (
        "fits"
    )
    # only a group whose own nodes mix architectures (or carry no label) is unknown
    mixed = run(both, k8s_environment(group(name="NVIDIA-L40S", arch=None)))["best_unconfirmed"]
    assert mixed["reasons"] == ["arch_unknown"]
    assert (
        "The profile supports amd64, arm64; the CPU architecture of the NVIDIA-L40S nodes is "
        "unknown (more than one, or not labelled)"
    ) in mixed["why"]
    arm_only = {"release_details": {"architecture": ["ARM 64"]}, "profiles": [profile()]}
    x86 = run(arm_only, k8s_environment(group(name="NVIDIA-H100-NVL", arch="amd64")))
    record = x86["rejected"]["examples"][0]
    assert record["reasons"] == ["cpu_arch_unsupported"]
    assert "The profile supports arm64; the NVIDIA-H100-NVL nodes are amd64" in record["why"]
    # an environment file from before groups had an arch: the cluster-wide value, as before
    older = k8s_environment(group(name="NVIDIA-H100-NVL"), arch="amd64")
    assert run(arm_only, older)["rejected"]["counts"] == {"cpu_arch_unsupported": 1}


def test_on_kubernetes_each_gpu_group_has_its_own_driver_cpus_and_memory() -> None:
    """The cluster-wide driver, CPU count and memory are the smallest over every GPU node; each
    group is judged with its own nodes' values instead."""
    needs = {"profiles": [profile(min_driver_version="575.0", min_cpu_count=100,
                                  system_memory_per_device_gb=100)]}  # fmt: skip
    newer = group(name="NVIDIA-GB300", arch="arm64", driver_version="580.126.09", cpu_count=144,
                  host_memory_gb=900.0)  # fmt: skip
    cluster = k8s_environment(newer, driver_version="570.10", cpu_count=64, memory_gb=50.0)
    assert run(needs, cluster)["verdict"] == "fits"
    # on a host the machine's own values apply to every group, as before
    host = environment(newer, driver_version="570.10", cpu_count=64, memory_gb=50.0)
    assert set(run(needs, host)["rejected"]["counts"]) == {
        "driver_too_old",
        "cpu_count_too_low",
        "memory_too_small",
    }


def test_unified_memory_group_uses_its_memory_gb() -> None:
    gb10 = group(name="NVIDIA GB10", pci_device_id="2e12:10de", pci_device_ids=["2e12:10de"],
                 memory_mib=None, memory_gb=128.5, unified_memory=True,
                 compute_capability="12.1", count=1, idle=1, indices=[0])  # fmt: skip
    result = run(metadata(LLAMA_8B), environment(gb10))
    assert result["verdict"] == "fits"
    assert result["recommended"]["precision"] == "nvfp4"
    assert result["recommended"]["tier"] == "tested"


# --- capabilities ------------------------------------------------------------------------------


def test_lora_filter() -> None:
    result = run(metadata(LLAMA_8B), need_lora=True)
    assert result["recommended"]["profile_id"].startswith("4d9fed9c")
    assert result["recommended"]["feat_lora"] is True
    assert result["rejected"]["counts"]["lora_unsupported"] >= 2


def test_backend_filter() -> None:
    meta = metadata(LLAMA_8B)
    assert run(meta, backend="VLLM")["verdict"] == "fits"
    result = run(meta, backend="sglang")
    assert result["verdict"] == "does_not_fit"
    assert result["recommended"] is None
    assert result["rejected"]["counts"]["backend_mismatch"] == 8
    mixed = {
        "profiles": [
            profile("a-vllm", inference_backend="vllm"),
            profile("b-trt", inference_backend="tensorrt_llm"),
        ]
    }
    assert run(mixed)["recommended"]["profile_id"] == "b-trt"
    assert run(mixed, backend="vllm")["recommended"]["profile_id"] == "a-vllm"


# --- ranking -----------------------------------------------------------------------------------


def test_prefer_accuracy_ordering() -> None:
    result = run(metadata(LLAMA_8B), prefer="accuracy")
    assert result["recommended"]["profile_id"].startswith("092ed421")
    assert [r["precision"] for r in result["shortlist"]] == ["bf16", "bf16", "fp8", "fp8"]
    meta = {
        "profiles": [
            profile(f"p-{precision}", precision=precision, tested_gpu_devices=[H100_NVL])
            for precision in ("fp8", "fp32", "int4_awq", "custom", "fp16")
        ]
    }
    accuracy = [r["precision"] for r in run(meta, prefer="accuracy")["shortlist"]]
    assert accuracy == ["fp32", "fp16", "fp8", "int4_awq", "custom"]
    throughput = [r["precision"] for r in run(meta)["shortlist"]]
    assert throughput == ["int4_awq", "fp8", "fp16", "fp32", "custom"]


def test_ties_broken_by_profile_id_and_top() -> None:
    meta = {"profiles": [profile(pid) for pid in ("ccc", "aaa", "bbb")]}
    result = run(meta, top=2)
    assert [r["profile_id"] for r in result["shortlist"]] == ["aaa", "bbb"]
    assert result["recommended"]["profile_id"] == "aaa"


def test_tier_beats_precision_and_lora_last() -> None:
    meta = {
        "profiles": [
            profile("tested-fp8", precision="fp8"),
            profile("direct-bf16-lora", gpu_device=H100_NVL, tested_gpu_devices=[], feat_lora=True),
            profile("direct-bf16", gpu_device=H100_NVL, tested_gpu_devices=[], feat_lora=False),
        ]
    }
    order = [r["profile_id"] for r in run(meta)["shortlist"]]
    assert order == ["direct-bf16", "direct-bf16-lora", "tested-fp8"]
    # Among unknown profiles too: tested on this GPU before not tested on it.
    unknown = {
        "profiles": [
            profile("agnostic-fp8", precision="fp8", tested_gpu_devices=[]),
            profile("tested-bf16-no-vram", min_vram_per_device_gb=None),
        ]
    }
    order = [r["profile_id"] for r in run(unknown)["unconfirmed"]]
    assert order == ["tested-bf16-no-vram", "agnostic-fp8"]


def test_best_group_among_mixed_gpus() -> None:
    small = group(name="NVIDIA L4", pci_device_id="27b8:10de", pci_device_ids=["27b8:10de"],
                  memory_gb=24.15, compute_capability="8.9", count=2, idle=2)  # fmt: skip
    result = run(metadata(LLAMA_8B), environment(small, group()))
    assert result["group"]["name"] == "NVIDIA H100 NVL"
    assert [g["name"] for g in result["groups"]] == ["NVIDIA L4", "NVIDIA H100 NVL"]
    assert result["groups"][0]["fits"] == 0
    assert any("GPU types" in note for note in result["notes"])


def test_usable_profiles_drops_anything_that_is_not_a_profile() -> None:
    assert fit.usable_profiles({"profiles": [profile(), "x", None, 1]}) == [profile()]
    assert fit.usable_profiles({"profiles": None}) == []
    assert fit.usable_profiles({}) == []


# --- errors and CLI ----------------------------------------------------------------------------


def test_gpus_unknown_raises() -> None:
    env = environment(gpus_known=False)
    with pytest.raises(ns.ScriptError) as info:
        run(metadata(LLAMA_8B), env)
    assert info.value.code == "gpus_unknown"
    assert info.value.exit_code == ns.EXIT_PRECONDITION


def test_no_groups_raises() -> None:
    env = environment()
    env["groups"] = []
    with pytest.raises(ns.ScriptError) as info:
        run(metadata(LLAMA_8B), env)
    assert info.value.code == "no_gpus"


def test_does_not_fit_when_everything_rejected() -> None:
    result = run(metadata(LLAMA_70B), max_gpus=1)
    assert result["verdict"] == "does_not_fit"
    assert result["recommended"] is None
    assert result["best_unconfirmed"] is None
    assert len(result["rejected"]["examples"]) == 5
    assert sum(result["rejected"]["counts"].values()) >= result["profiles_total"]


def test_cli_library_notice_and_help() -> None:
    code, payload = run_cli("fit.py")
    assert code == 0
    assert payload["state"] == "library"
    proc = subprocess.run(
        [sys.executable, str(SCRIPTS / "fit.py"), "--help"],
        capture_output=True,
        text=True,
        check=False,
        stdin=subprocess.DEVNULL,
    )
    assert proc.returncode == 0
    assert "Example:" in proc.stdout
