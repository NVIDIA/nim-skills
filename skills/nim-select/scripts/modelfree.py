#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""modelfree: choose the model-free NIM image, judge the fit of a model it would serve, and build
the hand-off, for `nimselect.py model-free`.

A model-free NIM is a generic LLM container (vLLM or SGLang) that serves a Hugging Face model or a
local folder named at start. It publishes no NIM Metadata, so the check is an estimate from the
model's own files (mf_estimate), never a confirmation: the NIM's own `list-model-profiles`, run
after the pull by nim-deploy, is the authority. This module does no I/O and no network: nimselect.py
reads NGC, the Hub and the folder and passes the answers in. Stdlib only. Run directly, it prints a
notice: it has no command of its own.
"""

from __future__ import annotations

import argparse
import dataclasses
import math
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fit
import mf_estimate as est
import mf_source as src_mod
import ngc_api
import ns_common as ns

MODEL_FREE_REPOS = {
    "vllm": "nim/nvidia/vllm-model-free-nim",
    "sglang": "nim/nvidia/sglang-model-free-nim",
}
# One rule for "is this a model-free image", on the last path segment of the repository.
MODEL_FREE_LEAF = re.compile(r"(?:vllm-|sglang-)?model-free-nim(?:-pb\d+|-experimental)?")
TP_SIZES = (1, 2, 4, 8)
MAX_GPU_MIB = 4 * 1024 * 1024  # 4 TiB: a larger memory figure in an environment file is not believed
VERIFIED_TAG = "2.1.7"  # the image tag the generated profile names were observed on
PROFILE_PP = 1  # nim-select writes pipeline parallel size 1 only
VERDICT_RANK = {"fits": 0, "unknown": 1, "does_not_fit": 2}
NOT_SELECTED_NOTE = (
    "Not selected by this skill: vllm-model-free-nim-experimental and "
    "sglang-model-free-nim-experimental (demonstration images), model-free-nim-pb6 and -pb7 "
    "(NVIDIA AI Enterprise production branch), and model-free-nim (End of Support, stopped at "
    "2.0.13; the old path does not redirect)."
)
ESTIMATE_NOTE = (
    "The memory figures are an ESTIMATE from the model's own files, not confirmed by the NIM: "
    "nim-deploy runs the image's own list-model-profiles after the pull, which is the real answer."
)
MAIN_NOTE = (
    "The NIM downloads the `main` branch of a Hugging Face repository at its first start, and "
    "`main` can move after this check; name a revision (hf://ORG/NAME:REVISION) or give a local "
    "folder to pin the files."
)
LOCAL_NOTE = (
    "The folder was read on this machine; it must exist at the same path on the GPU host, and "
    "nim-deploy mounts it read-only."
)
SGLANG_WARNING = "SGLang start not verified"
SGLANG_NOTE = (
    "SGLang: never fits; a model that would fit is unknown with confidence low (its memory use is "
    "not calibrated here), and only --tensor-parallel-size is handed off."
)
CONTEXT_NOTE = (
    "The estimate uses a context of {length} tokens, the length the user asked for. The image's "
    "own list-model-profiles takes no --max-model-len: it sizes the model's own default context, "
    "so its figure can be higher than this estimate."
)
LORA_NOTE = "LoRA requested: adapter memory is not included in the estimate."
PASS_THROUGH_NOTE = (
    "The {kind}:// source cannot be read before the pull: the NIM can only tell after the pull, "
    "by its own list-model-profiles with this source (nim-deploy runs it)."
)
PROFILE_NAME_NOTE = (
    "The generated profile names (vllm-tpN-pp1) were observed on the {verified} image only; on "
    "this tag the profile list that nim-deploy prints after the pull is the check."
)
GPU_USE_NOTE = (
    "The tensor parallel size this model needs includes GPUs whose use is not known (only the "
    "idle ones are known free), so nothing is handed off: ask the user whether those GPUs are "
    "free, or free them, then run inspect and model-free again."
)
LENGTH_NOTE = (
    "--max-model-len {asked} is above the {limit} tokens this model allows, which the engine "
    "rejects, so nothing is handed off: ask the user for a length of {limit} or less (or none), "
    "then run model-free again."
)
ASK_TP_NOTE = (
    "No tensor parallel size was chosen, because the model could not be sized: ask the user "
    "how many GPUs to use (--tensor-parallel-size 1, 2, 4 or 8), then run model-free again."
)


@dataclasses.dataclass
class Options:
    """What the user asked for. `gpu_memory_utilization` and `kv_cache_dtype` are None unless
    passed: the estimate then uses vLLM's defaults and nothing is handed off for them."""

    engine: str = "vllm"
    tensor_parallel_size: int | None = None
    max_model_len: int | None = None
    gpu_memory_utilization: float | None = None
    kv_cache_dtype: str | None = None
    need_lora: bool = False
    served_model_name: str | None = None


def is_model_free_image(image: object) -> bool:
    """Whether an image reference is a model-free NIM, by the name of its repository only (the
    image labels do not say): `@digest` and `:tag` stripped, the last path segment matches
    `[vllm-|sglang-]model-free-nim[-pbN|-experimental]`. None and anything else is False; a
    mirror host and a path without `nim/` count the same."""
    if not isinstance(image, str):
        return False
    leaf = image.split("@", 1)[0].rsplit("/", 1)[-1].split(":", 1)[0]
    return MODEL_FREE_LEAF.fullmatch(leaf) is not None


def model_free_error(resource_id: str) -> ns.ScriptError:
    """`model_free_image` (exit 3): select or fit on a model-free repository."""
    return ns.ScriptError(
        "model_free_image",
        f"{resource_id} is a model-free NIM: it publishes no profiles, because it serves a "
        "model you supply",
        "A model-free NIM has no published profiles by design. Run nimselect.py model-free "
        "SOURCE --env FILE with the user's Hugging Face id or folder",
        ns.EXIT_PRECONDITION,
    )


def profile_name(engine: str, tp: int, pp: int = PROFILE_PP, lora: bool = False) -> str | None:
    """The profile NAME a model-free vLLM NIM generates for a start (`vllm-tp1-pp1`,
    `vllm-tp2-pp1-feat_lora`); None for SGLang, whose names are not known."""
    if engine != "vllm":
        return None
    return f"vllm-tp{tp}-pp{pp}" + ("-feat_lora" if lora else "")


def family_of_config(config: dict[str, Any] | None) -> tuple[str, str]:
    """(family, source) read from a checkpoint's config.json: `vlm` when it has a vision tower
    key, else `llm`, source `checkpoint`; with no config, `llm` and source `default`."""
    if not isinstance(config, dict):
        return "llm", "default"
    vision = any(key in config for key in est.VISION_KEYS)
    return ("vlm" if vision else "llm"), "checkpoint"


# --- the image ----------------------------------------------------------------------------------


def image_facts(resolved: dict[str, Any], repo: dict[str, Any]) -> dict[str, Any]:
    """The image's facts for the hand-off: CPU architectures, size, whether NGC lists it as
    guest-pullable (`pull`: guest, needs_login, unknown), and the support state."""
    name = f"{repo.get('displayName') or ''} {repo.get('name') or ''}".lower()
    if "end of support" in name:
        support = "end_of_support"
    elif resolved.get("experimental") or "experimental" in name:
        support = "experimental"
    else:
        support = "current"
    guest = repo.get("canGuestPull")
    return {
        "architectures": resolved.get("architectures"),
        "size_gb": resolved.get("image_size_gb"),
        "can_guest_pull": guest,
        "pull": "guest" if guest is True else "needs_login",
        "support_state": support,
        "nvaie_supported": resolved.get("nvaie_supported"),
        "display_name": repo.get("displayName") or repo.get("name"),
    }


def specific_tags(repo: dict[str, Any]) -> list[str]:
    """Tags of the repository that name a model (`2.1.6-qwen3.8-2.4t`): a suffix that is neither
    a prerelease nor hardware. Information only: the script never picks one."""
    found = []
    for tag in ngc_api.version_tags([t for t in repo.get("tags") or [] if isinstance(t, str)]):
        parsed = ngc_api.parse_tag(tag)
        if parsed and parsed[1] and not ngc_api.is_prerelease(tag) and not ngc_api.is_hardware_suffix(parsed[1]):
            found.append(tag)
    return found


def choose_image(
    engine: str, resolved: dict[str, Any], repo: dict[str, Any], env: dict[str, Any]
) -> dict[str, Any]:
    """The image the model-free command names, from the resolve facts of the engine's repository:
    `image`, `tag`, `image_choice` (`newest` for the newest plain version tag, or `requested` for
    a --tag the user named, which must exist), `image_facts`, `model_specific_tags`, `notes` and
    `images_considered`. Never `latest`: a repository with no version tag is `tag_not_found`.
    `image_arch_mismatch` (exit 3) when the environment's CPU architecture is not in the image's
    list."""
    tag = str(resolved["tag"])
    if tag == "latest" or ngc_api.parse_tag(tag) is None:
        raise ns.ScriptError(
            "tag_not_found",
            f"{resolved['resource_id']} lists no version tag to pin (only {tag})",
            "Name a version tag with --tag, or check the repository on the NGC catalog",
            ns.EXIT_PRECONDITION,
        )
    archs = resolved.get("architectures")
    have = env.get("arch")
    if archs and isinstance(have, str) and fit.normalise_arch(have) not in {
        fit.normalise_arch(a) for a in archs
    }:
        raise ns.ScriptError(
            "image_arch_mismatch",
            f"{resolved['image']} lists {', '.join(archs)}, not this environment's {have}",
            "Use a tag that lists this CPU architecture (2.1.4 or later are multi-arch), or "
            "inspect the right host",
            ns.EXIT_PRECONDITION,
        )
    asked = resolved.get("tag_source") in ("requested", "alias_replaced")
    kind = "requested" if asked else "newest"
    reason = (
        f"the tag the user named ({tag}); only that image was checked"
        if asked
        else f"the newest plain version tag of the {engine} model-free repository; no hardware or model variant is chosen by this skill"
    )
    facts = image_facts(resolved, repo)
    notes = [NOT_SELECTED_NOTE, *[n for n in resolved.get("notes") or [] if isinstance(n, str)]]
    return {
        "resource_id": resolved["resource_id"],
        "tag": tag,
        "image": resolved["image"],
        "image_choice": {"image": resolved["image"], "kind": kind, "reason": reason},
        "image_facts": facts,
        "model_specific_tags": specific_tags(repo),
        "notes": notes,
        "images_considered": [
            {
                "image": resolved["image"],
                "kind": kind,
                "resource_id": resolved["resource_id"],
                "metadata": "not_applicable",
            }
        ],
    }


# --- the fit ------------------------------------------------------------------------------------


def usable_groups(env: dict[str, Any], options: fit.FitOptions) -> list[dict[str, Any]]:
    """Every GPU group of the environment with the GPUs a start may use: `free` (known idle) and
    `maybe` (idle or of unknown use), within --max-gpus and the quota, as a profile check counts."""
    found = []
    for index, group in enumerate(g for g in env.get("groups") or [] if isinstance(g, dict)):
        free, maybe = fit.gpus_available(group, env, options)
        found.append({"index": index, "group": group, "free": free, "maybe": maybe})
    return found


def finite(value: Any) -> Any:
    """`value` with every number that is not finite (NaN, Infinity: JSON that Python reads from a
    hand-made environment file) replaced by None, so what is printed stays strict JSON."""
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {k: finite(v) for k, v in value.items()}
    if isinstance(value, list):
        return [finite(v) for v in value]
    return value


def group_gib(group: dict[str, Any]) -> float | None:
    """The memory of one GPU of the group in GiB (memory_mib / 1024), None when not known or when
    the memory is unified with the host's (no calibration exists for it)."""
    mib = group.get("memory_mib")
    if group.get("unified_memory") or not isinstance(mib, (int, float)) or isinstance(mib, bool):
        return None
    if not math.isfinite(mib) or not 0 < mib <= MAX_GPU_MIB:
        return None
    return float(mib) / 1024


def not_sized(verdict: str, reason: str, confidence: str = "none") -> dict[str, Any]:
    """The estimate of a model that cannot be sized, with the one reason."""
    return {
        "basis": "estimate",
        "label": est.LABEL,
        "confirmed": False,
        "verdict": verdict,
        "confidence": confidence,
        "reasons": [reason],
        "candidates": [],
        "best_tp": None,
    }


def evaluate_group(
    slot: dict[str, Any], data: est.ModelData | None, src: src_mod.Source, opts: Options
) -> dict[str, Any]:
    """The estimate of one GPU group (alone: a NIM uses GPUs of one type), with `group`, `free`
    and the chosen `tp`. The GPU counts come first, for every source: no usable GPU, or a tensor
    parallel size above what can be used, is `does_not_fit` even when the model cannot be sized.
    A source that cannot be sized, or a group whose memory is not known, is `unknown` with no
    figures. Sizes are judged up to `maybe` (idle GPUs plus those of unknown use), but a size that
    needs more GPUs than `free` (the known idle ones) is capped at `unknown` and never chosen:
    nothing is handed off for GPUs that are not known to be idle (`gpu_use_unknown` is True)."""
    group, free, maybe = slot["group"], slot["free"], slot["maybe"]
    gib = group_gib(group)
    wanted = opts.tensor_parallel_size
    result: dict[str, Any]
    if free == 0 and maybe == 0:
        result = not_sized("does_not_fit", "no idle GPU of this group is free")
    elif wanted is not None and wanted > maybe:
        result = not_sized(
            "does_not_fit", f"tensor parallel {wanted} needs {wanted} GPUs; only {maybe} can be used"
        )
    elif data is None:
        result = not_sized("unknown", PASS_THROUGH_NOTE.format(kind=src.kind))
    elif gib is None:
        why = "unified_memory_not_calibrated" if group.get("unified_memory") else "gpu_memory_unknown"
        result = not_sized("unknown", why)
        bad = est.split_problems(data, wanted) if wanted is not None else []
        if bad:  # the memory is not known, the split still is: the same refusal as with known memory
            result["candidates"] = [{"tp": wanted, "verdict": "invalid", "why": bad}]
            result["reasons"] = [
                f"tensor parallel {wanted} cannot split this model: " + "; ".join(bad),
                *result["reasons"],
            ]
        # the context limit is the model's, not the GPU's: a length above it is refused here too
        est.state_context_limit(result, est.config_facts(data), opts.max_model_len)
    else:
        kv_bytes = 1.0 if opts.kv_cache_dtype == "fp8" else 2.0
        tps = (wanted,) if wanted is not None else None
        caps = (LORA_NOTE,) if opts.need_lora else ()
        result = est.estimate_model(
            data, maybe, gib, opts.max_model_len, opts.gpu_memory_utilization or est.DEFAULT_GMU,
            kv_bytes, tps, caps,
        )  # fmt: skip
        if opts.engine == "sglang" and result["verdict"] == "fits":
            result["verdict"], result["confidence"] = "unknown", "low"
            result["reasons"] = ["SGLang memory use is not calibrated; the estimate is not a fit"]
    chosen = result.get("best_tp")
    refused = any(r.get("tp") == wanted and r.get("verdict") == "invalid" for r in result.get("candidates", []))
    if chosen is None and wanted is not None and result["verdict"] != "does_not_fit" and not refused:
        chosen = wanted  # the user chose; nothing was sized, so nothing is guessed
    # a size the estimate itself says cannot split the model (`invalid`) is never handed off
    if chosen is not None and chosen > free and result["verdict"] != "does_not_fit":
        needs = chosen - free
        result["verdict"] = "unknown"
        result["gpu_use_unknown"] = True
        result["best_tp"] = None
        result["reasons"] = [
            f"gpus_use_unknown: tensor parallel {chosen} needs {chosen} GPUs; {free} are known "
            f"idle and the use of {needs} more is not known",
            *[r for r in result.get("reasons", []) if not r.startswith("gpus_use_unknown")],
        ]
        chosen = None
    return {**slot, "result": result, "tp": chosen}


def group_key(item: dict[str, Any]) -> tuple[Any, ...]:
    """Order of GPU groups: the better verdict, then more usable GPUs, then larger memory, then
    the environment's own order."""
    group = item["group"]
    mib = group.get("memory_mib")
    memory = mib if isinstance(mib, (int, float)) and not isinstance(mib, bool) else 0
    return (VERDICT_RANK[item["result"]["verdict"]], -item["free"], -memory, item["index"])


def group_arch(group: dict[str, Any], env: dict[str, Any]) -> str | None:
    """The CPU architecture of the nodes of one GPU group, normalised, when the environment
    records it per group (Kubernetes: a cluster can mix amd64 and arm64 GPU nodes, and then the
    environment's own `arch` is None); None when it is not recorded or not known."""
    value = group.get("arch") if env.get("target") == "k8s" else None
    return fit.normalise_arch(value) if isinstance(value, str) and value else None


def evaluate(
    data: est.ModelData | None, src: src_mod.Source, env: dict[str, Any],
    fit_options: fit.FitOptions, opts: Options, image_archs: list[str] | None = None,
) -> dict[str, Any]:  # fmt: skip
    """Judge the model on every GPU group of the environment, alone, and pick the best group.
    Returns `verdict` (fits, unknown or does_not_fit: never `low_memory` at the top), `group`,
    `groups`, `estimate` (the best group's full result), `tp` (the chosen tensor parallel size or
    None), `free` and `gib`. `data` is None for a source that cannot be read before the pull."""
    slots = usable_groups(env, fit_options)
    judged = [evaluate_group(slot, data, src, opts) for slot in slots]
    if not judged:
        raise ns.ScriptError(
            "no_gpus",
            "the environment lists no GPU group",
            "Run nimselect.py inspect on a machine or cluster with NVIDIA GPUs",
            ns.EXIT_PRECONDITION,
        )
    # A group whose nodes the image does not support is never ranked: its GPUs would be chosen
    # for a hand-off that cannot start. A group of unknown architecture is not filtered (as an
    # environment of unknown architecture is not).
    supported = {fit.normalise_arch(a) for a in image_archs or [] if isinstance(a, str)}
    mismatched = [
        item for item in judged
        if supported and (arch := group_arch(item["group"], env)) is not None and arch not in supported
    ]  # fmt: skip
    eligible = [item for item in judged if not any(item is bad for bad in mismatched)]
    if not eligible:
        names = ", ".join(sorted({str(group_arch(i["group"], env)) for i in mismatched}))
        raise ns.ScriptError(
            "image_arch_mismatch",
            f"the image lists {', '.join(sorted(supported))}, not the {names} of every GPU group in this environment",
            "Use a tag that lists this CPU architecture (2.1.4 or later are multi-arch), or "
            "inspect the right cluster",
            ns.EXIT_PRECONDITION,
        )
    best = min(eligible, key=group_key)
    result = best["result"]
    groups = []
    for item in judged:
        row = next((r for r in item["result"].get("candidates", []) if r.get("tp") == item["tp"]), {})
        entry = {
            "name": item["group"].get("name"),
            "pci_device_id": item["group"].get("pci_device_id"),
            "count": item["group"].get("count"),
            "available_gpus": item["free"],
            "verdict": item["result"]["verdict"],
            "best_tp": item["tp"],
            "required_gib": row.get("required_gib"),
        }
        if any(item is bad for bad in mismatched):
            entry.update(
                verdict="does_not_fit", best_tp=None, required_gib=None,
                reason=f"image_arch_mismatch: the image lists {', '.join(sorted(supported))}, "
                f"these nodes are {group_arch(item['group'], env)}",
            )  # fmt: skip
        groups.append(entry)
    return {
        "verdict": result["verdict"],
        "group": {**best["group"], "available_gpus": best["free"]},
        "groups": groups,
        "estimate": result,
        "tp": best["tp"],
        "free": best["free"],
        "gib": group_gib(best["group"]),
    }


# --- the hand-off -------------------------------------------------------------------------------


def engine_args(engine: str, tp: int, opts: Options, lora: bool) -> list[str]:
    """The engine arguments of the hand-off, one option or value per item. vLLM: the profile NAME
    is the pin, so never a tensor or pipeline parallel size; in order `--max-model-len N`,
    `--enable-lora`, `--gpu-memory-utilization X` and `--kv-cache-dtype fp8`, each only when set,
    so the deployment uses what the estimate used. SGLang: only `--tensor-parallel-size N` (its
    other option names are not verified)."""
    if engine == "sglang":
        return ["--tensor-parallel-size", str(tp)]
    args: list[str] = []
    if opts.max_model_len is not None:
        args += ["--max-model-len", str(opts.max_model_len)]
    if lora:
        args.append("--enable-lora")
    if opts.gpu_memory_utilization is not None:
        args += ["--gpu-memory-utilization", f"{opts.gpu_memory_utilization:g}"]
    if opts.kv_cache_dtype == "fp8":
        args += ["--kv-cache-dtype", "fp8"]
    return args


def risks(data: est.ModelData | None) -> list[str]:
    """Names (never text from the repository) of what the model's own files risk: `needs_remote_code`
    (`auto_map` in config.json, or Python files among the repository's files) and `pickle_weights`
    (`.bin` or `.pt` weights and no safetensors). The agent says them before it ever suggests
    --trust-remote-code."""
    if data is None:
        return []
    found = []
    names = [str(s.get("rfilename")) for s in data.siblings]
    if (isinstance(data.config, dict) and "auto_map" in data.config) or any(n.endswith(".py") for n in names):
        found.append("needs_remote_code")
    top = [n for n in names if "/" not in n]
    if not any(n.endswith(".safetensors") for n in top) and any(n.endswith((".bin", ".pt", ".pth")) for n in top):
        found.append("pickle_weights")
    return found


def handoff_estimate(evaluation: dict[str, Any]) -> dict[str, Any]:
    """The subset of the estimate the hand-off carries, for the chosen size."""
    result, tp = evaluation["estimate"], evaluation["tp"]
    row = next((r for r in result.get("candidates", []) if r.get("tp") == tp), {})
    gib = evaluation["gib"]
    return {
        "basis": "estimate",
        "confirmed": False,
        "confidence": result.get("confidence"),
        "required_gib": row.get("required_gib"),
        "weights_gib": row.get("weights_gib"),
        "gpu_memory_gib": round(gib, 2) if gib is not None else None,
        "gpu_memory_utilization": result.get("gpu_memory_utilization", est.DEFAULT_GMU),
        "max_model_len": result.get("max_model_len"),
        "max_model_len_source": result.get("max_model_len_source"),
        "suggested_max_model_len": row.get("suggested_max_model_len"),
        "caps": list(result.get("caps") or []),
    }


def build_handoff(
    *, src: src_mod.Source, image: dict[str, Any], engine: str, evaluation: dict[str, Any],
    opts: Options, gpu_part: dict[str, Any], resources: dict[str, Any], model_facts: dict[str, Any],
) -> dict[str, Any] | None:  # fmt: skip
    """`facts.handoff` for the model-free image, or None when nothing can be handed off: the
    verdict is does_not_fit, or no tensor parallel size was chosen (a model that could not be
    sized, with no --tensor-parallel-size from the user). The tensor parallel size is the chosen
    candidate's: fits first, then low memory, then unknown, fewest GPUs first. `model_free` is
    true; a vLLM hand-off is `pinned` by the generated profile NAME; SGLang is `args` with a null
    profile; `tunable` is true only for a vLLM LLM."""
    tp, verdict = evaluation["tp"], evaluation["verdict"]
    if tp is None or verdict == "does_not_fit":
        return None
    lora = opts.need_lora and engine == "vllm"
    name = profile_name(engine, tp, PROFILE_PP, lora)
    served = opts.served_model_name or src_mod.served_name_default(src)
    group = evaluation["group"]
    family, family_source = model_facts["family"], model_facts["family_source"]
    facts = image["image_facts"]
    return {
        "model_free": True,
        "model": src.uri,
        "image": image["image"],
        "model_profile": name,
        "profile_name": name,
        "profile_mode": "pinned" if name else "args",
        "family": family,
        "family_source": family_source,
        "tunable": family == "llm" and engine == "vllm",
        "support_state": facts["support_state"],
        "pull": facts["pull"],
        "verdict": verdict,
        "backend": engine,
        **gpu_part,
        "gpu_name": group.get("name"),
        **resources,
        "confirm_with": "list-model-profiles",
        "model_source": src.uri,
        "model_source_kind": src.kind,
        "engine_args": engine_args(engine, tp, opts, lora),
        "tensor_parallel_size": tp,
        "pipeline_parallel_size": PROFILE_PP,
        "enable_lora": opts.need_lora,
        "max_model_len": opts.max_model_len if engine == "vllm" else None,
        "gpu_memory_utilization": opts.gpu_memory_utilization if engine == "vllm" else None,
        "kv_cache_dtype": opts.kv_cache_dtype if engine == "vllm" else None,
        "served_model_name": served,
        "tokenizer_hint": src_mod.tokenizer_hint(src),
        "credentials": model_facts["credentials"],
        "risks": model_facts["risks"],
        "model_sha": model_facts["sha"],
        "estimate": handoff_estimate(evaluation),
        "unconfirmed": True,
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Image choice, fit and hand-off of the model-free command of nim-select; "
        "import it, do not run it.",
        epilog='Example: python3 -I "<SKILL_DIR>/scripts/modelfree.py" --help',
    )
    parser.parse_args(argv)
    ns.emit(True, "library", "done", {"note": "import this module; it has no command of its own"})


if __name__ == "__main__":
    main()
