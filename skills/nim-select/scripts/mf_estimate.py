#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""mf_estimate: a labeled GPU-memory estimate for a model a model-free NIM would serve, made
before anything is pulled from the model's own published files.

Pure functions, no I/O: file sizes, a parsed `config.json` and the GPU's memory go in, an estimate
per tensor-parallel size comes out. The estimate is never a confirmation; the NIM's own
`list-model-profiles`, run after the pull, is the authority.

It was written from public documentation (vLLM's memory settings), the file sizes of public
repositories and the `min_vram_per_device_gb` figures of public NIM metadata. Its constants are
round bounds, not measurements of a started engine; the activation constant (`ACT_TOKENS` batched
tokens times the vocabulary times 4 bytes) is the one calibration knob, and `references/model-free.md`
states the limits. `config.json` is hostile input: every number is range-checked (a value out of
range makes the model `unknown`), no list as long as a count is allocated, and no string from the
repository is repeated in a result except a plain name. Stdlib only. Run directly, it prints a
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
import ns_common as ns

GIB = 1024**3
LABEL = "ESTIMATE from the model's published files; not confirmed by the NIM"
DEFAULT_GMU = 0.9  # vLLM's documented gpu-memory-utilization
MIN_USEFUL_CONTEXT = 8192  # tokens a profile must still serve to count as "low memory"
TP_CANDIDATES = (1, 2, 4, 8)
ACT_TOKENS = 2048  # batched tokens of one sampling pass: the calibration knob of the logits buffer
STATE_MIB = 4  # MiB of recurrent state per state-space layer and sequence (rough)
INDEX_TOLERANCE = 0.03  # share the weight files may be off the index total_size (their headers add under 0.1 percent)
POINTER_BYTES = 1024  # a weight file this small is a git-lfs pointer file or empty (git-lfs reads up to 1 KiB as a pointer)
INCOMPLETE_SUFFIX = ".incomplete"  # what an interrupted Hugging Face download leaves behind
# rope scaling types whose factor is not multiplied into max_position_embeddings (yarn has its own rule)
ROPE_NOT_MULTIPLIED = ("su", "longrope", "llama3", "yarn")

# Bytes per element of a safetensors dtype name, as the Hub reports parameter counts.
DTYPE_BYTES = {
    "F64": 8, "F32": 4, "BF16": 2, "F16": 2, "F8_E4M3": 1, "F8_E5M2": 1, "I8": 1, "U8": 1,
    "I16": 2, "I32": 4, "I64": 8, "BOOL": 1,
}  # fmt: skip

# Upper bounds of the numbers read from config.json: a larger value is out of range.
LIMIT_LAYERS = 4096
LIMIT_HIDDEN = 2**20
LIMIT_HEADS = 2**14
LIMIT_VOCAB = 2**22
LIMIT_CONTEXT = 2**26
LIMIT_EXPERTS = 2**14
LIMIT_INTERMEDIATE = 2**24
LIMIT_SMALL = 2**16  # head dimension, group size, window, latent rank, layer period
OUT_OF_RANGE = "a number in config.json is missing, not a whole number or out of range"

# model_type values the estimator never sizes, each with the one fixed reason it gives.
UNSUPPORTED_MODEL_TYPES = {
    "mamba": "pure state-space model (no attention cache the estimator can size)",
    "mamba2": "pure state-space model",
    "falcon_mamba": "pure state-space model",
    "rwkv": "recurrent model",
    "rwkv5": "recurrent model",
    "rwkv6": "recurrent model",
    "xlstm": "recurrent model",
    "t5": "encoder-decoder model",
    "mt5": "encoder-decoder model",
    "bart": "encoder-decoder model",
    "whisper": "speech encoder-decoder model",
    "mllama": "cross-attention multimodal model",
    "deepseek_v32": "sparse-attention indexer cache",
    "glm_moe_dsa": "sparse-attention indexer cache",
    "deepseek_v4": "compressed attention cache",
    "dream": "diffusion language model",
    "llada": "diffusion language model",
}
QUANT_METHODS = {
    "awq", "gptq", "fp8", "mxfp4", "modelopt", "nvfp4", "compressed-tensors", "bitsandbytes",
    "gguf", "aqlm", "quark", "torchao", "marlin",
}  # fmt: skip
FOUR_BIT = ("nvfp4", "mxfp4", "int4_awq", "int4_gptq", "int4")
VISION_KEYS = ("vision_config", "visual", "vision_tower", "vision_encoder")
AUDIO_KEYS = ("audio_config", "audio_encoder", "speech_config")


class OutOfRange(ValueError):
    """A number of config.json that is not a whole number within its limit."""


def whole(value: Any, limit: int, *, minimum: int = 0) -> int:
    """`value` as an int when it is one (never a bool or a float) from `minimum` to `limit`, else
    OutOfRange."""
    if isinstance(value, int) and not isinstance(value, bool) and minimum <= value <= limit:
        return value
    raise OutOfRange(OUT_OF_RANGE)


def first_whole(cfg: dict[str, Any], names: tuple[str, ...], limit: int) -> int:
    """The first of `names` that `cfg` holds with a value other than None, 0 or false, as a
    checked whole number; 0 when none is set."""
    for name in names:
        value = cfg.get(name)
        if value is None or value is False or value == 0:
            continue
        return whole(value, limit, minimum=1)
    return 0


# --- weights ------------------------------------------------------------------------------------


def pick_weight_files(siblings: list[dict[str, Any]]) -> dict[str, Any]:
    """The files an engine loads, by their real sizes. Only the top level of the repository
    counts: a repository may hold the same weights again in a folder (`original/`, `metal/`), and
    `consolidated.*` files next to Hugging Face shards are a second copy. Result: `format`
    (`safetensors`, `pytorch_bin`, `gguf`, `none`), `bytes` (None when a size is unknown),
    `files`, `sizes` (the known sizes of the files counted), `notes`."""
    root = [
        s
        for s in siblings
        if isinstance(s.get("rfilename"), str) and "/" not in s["rfilename"]
    ]
    notes: list[str] = []
    shards = [s for s in root if s["rfilename"].endswith(".safetensors")]
    plain = [s for s in shards if not s["rfilename"].startswith("consolidated")]
    if plain and len(plain) != len(shards):
        notes.append("consolidated.* files ignored: Hugging Face shards are present")
        shards = plain
    if shards:
        sizes = [s.get("size") for s in shards]
        total = None if any(n is None for n in sizes) else sum(sizes)  # type: ignore[arg-type]
        known = [n for n in sizes if n is not None]
        return {"format": "safetensors", "bytes": total, "files": len(shards), "sizes": known, "notes": notes}
    binaries = [s for s in root if re.fullmatch(r"(pytorch_model|model).*\.bin", s["rfilename"])]
    if binaries:
        total = sum(s.get("size") or 0 for s in binaries)
        known = [s["size"] for s in binaries if s.get("size") is not None]
        return {"format": "pytorch_bin", "bytes": total or None, "files": len(binaries), "sizes": known, "notes": notes}
    if any(s["rfilename"].endswith(".gguf") for s in root):
        return {"format": "gguf", "bytes": None, "files": 0, "sizes": [], "notes": notes}
    return {"format": "none", "bytes": None, "files": 0, "sizes": [], "notes": notes}


def params_by_dtype_bytes(params: dict[str, int] | None) -> int | None:
    """Bytes the parameter counts of a record add up to (count times dtype width). Only a
    fallback: the count of a packed format is not its size, so file sizes always win."""
    if not params:
        return None
    return int(sum(n * DTYPE_BYTES.get(k, 2) for k, n in params.items()))


def dominant_dtype(params: dict[str, int] | None) -> str | None:
    """The dtype name that holds the most parameters, or None."""
    if not params:
        return None
    return max(params.items(), key=lambda item: item[1])[0]


# --- config.json -> facts -----------------------------------------------------------------------


@dataclasses.dataclass
class Facts:
    """What the estimator reads of a model: sizes, the layer plan as counts (never a list as long
    as the layer count), the precision and what is not known. `unknown` holds the reasons the
    model is not sized; `caps` the reasons confidence stops at medium."""

    model_type: str = ""
    layers: int = 0
    hidden: int = 0
    heads: int = 0
    kv_heads: int = 0
    head_dim: int = 0
    vocab: int = 0
    inter_sizes: list[int] = dataclasses.field(default_factory=list)
    max_pos: int = 0
    default_len: int = 0
    attn_kind: str = "gqa"  # gqa | mla
    kv_lora_rank: int = 0
    rope_dim: int = 0
    n_full: int = 0
    n_swa: int = 0
    n_state: int = 0
    window: int = 0
    moe: bool = False
    vlm: bool = False
    audio: bool = False
    precision: str = "bf16"
    kv_scheme_fp8: bool = False
    group_size: int = 0
    block_size: int = 0
    complete: bool = True
    unknown: list[str] = dataclasses.field(default_factory=list)
    notes: list[str] = dataclasses.field(default_factory=list)
    caps: list[str] = dataclasses.field(default_factory=list)

    @property
    def block_quant(self) -> bool:
        return self.block_size > 0

    @property
    def inter(self) -> int:
        return self.inter_sizes[0] if self.inter_sizes else 0


def text_config(cfg: dict[str, Any]) -> dict[str, Any]:
    """`cfg` with the keys of its nested text model (`text_config`, `llm_config` or
    `language_config`) laid over it, as multimodal checkpoints keep their language model there."""
    for key in ("text_config", "llm_config", "language_config"):
        if isinstance(cfg.get(key), dict):
            return {**cfg, **cfg[key]}
    return cfg


def rope_scales_context(kind: object, *configs: dict[str, Any]) -> bool:
    """Whether the engine multiplies the model's default context by the factor of rope scaling of
    this `kind`: every type but those of ROPE_NOT_MULTIPLIED and the `deepseek_*` types, so linear
    and dynamic scaling too. Gemma 3 is skipped by model type (in any of `configs`): its
    max_position_embeddings is already the scaled length."""
    if not isinstance(kind, str) or kind in ROPE_NOT_MULTIPLIED or kind.startswith("deepseek"):
        return False
    return not any(isinstance(c.get("model_type"), str) and "gemma3" in c["model_type"] for c in configs)


def detect_quant(cfg: dict[str, Any], weight_dtype: str | None) -> tuple[str, int, int, bool]:
    """(precision label, group size, block size, kv cache scheme is 8-bit) of a config. Labels
    follow the NIM precision names: bf16 fp16 fp32 fp8 int8 nvfp4 mxfp4 int4_awq int4_gptq int4
    unknown_quant. A block size above 0 means block-wise quantization. The quantization config is
    the outer config's when it has one (it describes the whole checkpoint), else the one of the
    nested text model as `text_config` normalises it (`text_config`, `llm_config` or
    `language_config`)."""
    q = cfg.get("quantization_config") or text_config(cfg).get("quantization_config")
    if q and not isinstance(q, dict):
        return "unknown_quant", 0, 0, False  # a quantization config of an odd shape is not read as plain bf16
    if not isinstance(q, dict):
        dtype = str(cfg.get("torch_dtype") or cfg.get("dtype") or "").lower()
        label = {"float16": "fp16", "half": "fp16", "float32": "fp32"}.get(dtype, "bf16")
        return ("fp8" if weight_dtype in ("F8_E4M3", "F8_E5M2") else label), 0, 0, False
    method = str(q.get("quant_method") or "").lower()
    algo = str(q.get("quant_algo") or "").upper()
    scheme = q.get("kv_cache_scheme")
    kv8 = isinstance(scheme, dict) and scheme.get("num_bits") == 8
    group = 0 if q.get("group_size") == -1 else whole(q.get("group_size") or 0, LIMIT_SMALL)
    sizes = q.get("weight_block_size")
    block = 0
    if sizes:
        first = sizes[0] if isinstance(sizes, list) and sizes else None
        block = whole(first, LIMIT_SMALL, minimum=1) if first is not None else 128
    if method == "mxfp4":
        return "mxfp4", 32, 0, kv8
    if method == "awq":
        return "int4_awq", group or 128, 0, kv8
    if method == "gptq":
        bits = whole(q.get("bits") or 4, 32)
        return ("int4_gptq" if bits == 4 else "int8"), group or 128, 0, kv8
    if method == "fp8":
        return "fp8", 0, block, kv8
    if method in ("modelopt", "nvfp4"):
        if "FP4" in algo:
            return "nvfp4", 16, 0, kv8
        if "FP8" in algo:
            return "fp8", 0, block, kv8
        return "unknown_quant", 0, 0, kv8
    if method == "compressed-tensors":
        groups = q.get("config_groups")
        weights: dict[str, Any] = {}
        if isinstance(groups, dict):
            for item in list(groups.values())[:16]:
                w = item.get("weights") if isinstance(item, dict) else None
                if isinstance(w, dict) and w:
                    weights = w
                    break
        bits = whole(weights.get("num_bits") or 0, 64)
        kind = str(weights.get("type"))
        g = whole(weights.get("group_size") or 0, LIMIT_SMALL)
        if bits == 4 and kind == "float":
            return "nvfp4", g or 16, 0, kv8
        if bits == 4:
            return "int4", g or 128, 0, kv8
        if bits == 8 and kind == "float":
            return "fp8", 0, 128 if weights.get("block_structure") else 0, kv8
        if bits == 8:
            return "int8", 0, 0, kv8
    return "unknown_quant", 0, 0, kv8


def layer_plan(c: dict[str, Any], n: int) -> tuple[dict[str, int] | None, int, str]:
    """(layers per kind, sliding window, how it was read) for `n` layers, or None for the counts
    when the pattern cannot be read. Kinds: full, swa (sliding window), mamba, linear, none (no
    attention). Counts come from the pattern or arithmetic, never from a list of n items."""
    window = whole(c.get("sliding_window") or 0, LIMIT_CONTEXT)
    if c.get("use_sliding_window") is False:
        window = 0  # some checkpoints ship a window and switch it off
    pattern = c.get("hybrid_override_pattern")
    kinds = {"*": "full", "M": "mamba", "E": "none", "-": "none"}
    if isinstance(pattern, str):
        if len(pattern) != n or any(ch not in kinds for ch in pattern):
            return None, window, "hybrid_override_pattern is not understood"
        counts: dict[str, int] = {}
        for ch in pattern:
            counts[kinds[ch]] = counts.get(kinds[ch], 0) + 1
        return counts, window, "hybrid_override_pattern"
    types = c.get("layer_types") or c.get("layers_block_type")
    names = {
        "full_attention": "full", "attention": "full", "sliding_attention": "swa",
        "mamba": "mamba", "linear_attention": "linear", "mamba2": "mamba", "hybrid": "full",
    }  # fmt: skip
    if isinstance(types, list):
        if len(types) != n or any(not isinstance(t, str) or t not in names for t in types):
            return None, window, "layer_types has a kind the estimator does not know"
        counts = {}
        for t in types:
            counts[names[t]] = counts.get(names[t], 0) + 1
        return counts, window, "layer_types"
    interval = whole(c.get("full_attention_interval") or 0, LIMIT_LAYERS)
    if interval:
        full = n // interval
        return {"full": full, "linear": n - full}, window, "full_attention_interval"
    period = whole(c.get("attn_layer_period") or 0, LIMIT_LAYERS)
    if period:
        offset = whole(c.get("attn_layer_offset") or 0, LIMIT_LAYERS)
        full = (n - offset + period - 1) // period if offset < min(period, n) else 0
        return {"full": full, "mamba": n - full}, window, "attn_layer_period"
    cycle = whole(c.get("sliding_window_pattern") or 0, LIMIT_LAYERS)
    if cycle and window:
        full = n // cycle
        return {"full": full, "swa": n - full}, window, "sliding_window_pattern"
    if window:
        return {"swa": n}, window, "uniform sliding_window"
    return {"full": n}, 0, "all layers full attention"


def facts_from_config(cfg: dict[str, Any], weight_dtype: str | None = None) -> Facts:
    """The Facts of a parsed config.json. A number out of range, or a layer pattern the estimator
    does not understand, leaves a reason in `unknown` (the model is then not sized), never an
    exception."""
    try:
        return _facts(cfg, weight_dtype)
    except (OutOfRange, TypeError, ValueError, AttributeError, OverflowError):
        f = Facts(complete=False)
        f.unknown.append("config_value_out_of_range")
        return f


def _facts(cfg: dict[str, Any], weight_dtype: str | None) -> Facts:
    f = Facts()
    c = text_config(cfg)
    mtype = cfg.get("model_type") or c.get("model_type")
    f.model_type = mtype if isinstance(mtype, str) else ""
    f.layers = first_whole(c, ("num_hidden_layers", "n_layer", "num_layers"), LIMIT_LAYERS)
    f.hidden = first_whole(c, ("hidden_size", "n_embd", "d_model"), LIMIT_HIDDEN)
    f.heads = first_whole(c, ("num_attention_heads", "n_head"), LIMIT_HEADS)
    f.kv_heads = (
        first_whole(c, ("num_key_value_heads", "num_kv_heads", "multi_query_group_num"), LIMIT_HEADS)
        or f.heads
    )
    f.head_dim = first_whole(c, ("head_dim",), LIMIT_SMALL) or (f.hidden // f.heads if f.heads else 0)
    f.vocab = first_whole(c, ("vocab_size",), LIMIT_VOCAB)
    for name in (
        "intermediate_size", "moe_intermediate_size", "intermediate_size_mlp",
        "shared_expert_intermediate_size",
    ):  # fmt: skip
        size = first_whole(c, (name,), LIMIT_INTERMEDIATE)
        if size:
            f.inter_sizes.append(size)
    f.max_pos = first_whole(c, ("max_position_embeddings", "max_sequence_length", "seq_length", "n_positions"), LIMIT_CONTEXT)
    f.default_len = f.max_pos
    scaling = c.get("rope_scaling") or c.get("rope_parameters")
    if isinstance(scaling, dict):
        kind = scaling.get("rope_type") or scaling.get("type")
        factor = scaling.get("factor")
        number = isinstance(factor, (int, float)) and not isinstance(factor, bool)
        if number and not (math.isfinite(factor) and 0 < factor <= 1024):
            raise OutOfRange(OUT_OF_RANGE)
        if kind == "yarn" and number and factor > 1:
            base = whole(scaling.get("original_max_position_embeddings") or f.max_pos, LIMIT_CONTEXT)
            f.default_len = whole(int(base * factor), LIMIT_CONTEXT)
            f.notes.append(f"yarn rope scaling x{factor:g}: default context {f.default_len}")
        elif number and factor > 1 and f.max_pos and rope_scales_context(kind, cfg, c):
            # linear, dynamic and any type the engine does not exempt: the default context is
            # max_position_embeddings times the factor, with the range check of the yarn length
            f.default_len = whole(int(f.max_pos * factor), LIMIT_CONTEXT)
            f.notes.append(f"{shown_name(kind)} rope scaling x{factor:g}: default context {f.default_len}")
        elif kind in ("linear", "dynamic"):
            f.notes.append(f"{kind} rope scaling: default context taken as max_position_embeddings")
    experts = 0
    for name in ("num_local_experts", "num_experts", "n_routed_experts", "moe_num_experts"):
        value = c.get(name)
        if value is not None:
            experts = max(experts, whole(value, LIMIT_EXPERTS))
    f.moe = experts > 1
    f.vlm = any(k in cfg for k in VISION_KEYS)
    f.audio = any(k in cfg for k in AUDIO_KEYS)
    f.precision, f.group_size, f.block_size, f.kv_scheme_fp8 = detect_quant(cfg, weight_dtype)

    if f.model_type in UNSUPPORTED_MODEL_TYPES:
        f.unknown.append(f"{f.model_type}: {UNSUPPORTED_MODEL_TYPES[f.model_type]}")
    if cfg.get("is_encoder_decoder"):
        f.unknown.append("encoder-decoder model")
    if f.audio:
        f.unknown.append("audio tower: its activation memory is not modeled")
    if c.get("index_topk") or c.get("sparse_attention") or c.get("dsa"):
        f.unknown.append("sparse attention with an extra indexer cache")
    if f.precision == "unknown_quant":
        f.unknown.append("quantization method the estimator does not know")
    if not (f.layers and f.hidden and f.heads):
        f.complete = False
        f.unknown.append("config.json lacks layers, hidden size or head count")

    rank = whole(c.get("kv_lora_rank") or 0, LIMIT_SMALL)
    if rank:
        f.attn_kind, f.kv_lora_rank = "mla", rank
        f.rope_dim = whole(c.get("qk_rope_head_dim") or 0, LIMIT_SMALL)
        f.caps.append("MLA cache layout (replicated across tensor-parallel ranks)")
    counts, window, how = layer_plan(c, f.layers) if f.layers else ({}, 0, "")
    if counts is None:
        f.unknown.append(how)
        counts = {"full": f.layers}
    f.window = window
    f.n_full, f.n_swa = counts.get("full", 0), counts.get("swa", 0)
    f.n_state = counts.get("mamba", 0) + counts.get("linear", 0)
    if f.n_swa:
        f.caps.append("sliding-window layers (cache size depends on the engine's hybrid cache manager)")
    if f.n_state:
        f.caps.append("state-space or linear-attention layers (state size is approximated)")
    if f.vlm:
        f.caps.append("vision tower (encoder profiling memory approximated)")
    if f.precision in FOUR_BIT:
        f.caps.append(f"{f.precision} scale tensors (file size used, 5 percent allowance)")
    if f.kv_scheme_fp8:
        f.caps.append("config has an 8-bit kv_cache_scheme; the default cache dtype is assumed to stay 16-bit")
    if f.layers and not (f.n_full or f.n_swa or f.n_state):
        f.unknown.append("no attention layers found")
    return f


# --- the estimate -------------------------------------------------------------------------------


def tp_ok(f: Facts, tp: int) -> list[str]:
    """Reasons `tp` cannot split this model (empty: it can). The attention heads must divide by
    tp and the KV heads by tp or tp by them (replication); block-quantized fp8 and group-quantized
    int4 weights need every feed-forward width (dense, expert, shared expert) to split into whole
    blocks or groups."""
    why = []
    if f.heads % tp:
        why.append(f"{f.heads} attention heads are not divisible by {tp}")
    if f.attn_kind == "gqa" and f.kv_heads and f.kv_heads % tp and tp % f.kv_heads:
        why.append(f"{f.kv_heads} KV heads do not divide by {tp} (nor {tp} by them)")
    if f.block_quant and any(size % tp or (size // tp) % f.block_size for size in f.inter_sizes):
        why.append(f"fp8 block quantization needs each feed-forward width / tp divisible by {f.block_size}")
    grouped = f.precision in ("int4_awq", "int4_gptq", "int4") and f.group_size
    if grouped and any(size % tp or (size // tp) % f.group_size for size in f.inter_sizes):
        why.append(f"{f.precision} group size {f.group_size} does not divide a feed-forward width / {tp}")
    return why


def weights_gpu_bytes(f: Facts, file_bytes: int, param_dtype: str | None, tp: int) -> tuple[float, float, float]:
    """(low, estimate, high) weight bytes per GPU. The files are the truth, plus a slack for
    replicated tensors and scales; a float32 checkpoint is cast to 16 bit by the default dtype,
    so it counts as half of its files. The cast is applied to every figure when the Hub's
    parameter counts say float32. When only `config.json` declares float32 (a local folder has no
    counts), the files may or may not be float32: the low figure, which the rejection rests on,
    counts half and the estimate and high figures keep the whole files, so the stored precision
    is never a reason to reject nor to claim a fit."""
    total = float(file_bytes)
    cast = 1.0
    low_cast = 1.0
    quantized = f.precision in ("fp8", "nvfp4", "mxfp4")
    if param_dtype == "F32" and not quantized:
        cast = low_cast = 0.5
        note = "float32 checkpoint: cast to 16 bit by the default dtype; weights counted at half the files"
        if note not in f.notes:
            f.notes.append(note)
    elif param_dtype is None and f.precision == "fp32":
        low_cast = 0.5
        note = (
            "config.json declares float32 but the stored precision of the files is not established: "
            "a float32 checkpoint is cast to 16 bit, so the lower bound counts half of the files"
        )
        if note not in f.notes:
            f.notes.append(note)
    slack = 0.05 if f.precision in FOUR_BIT else 0.02
    if f.vlm:
        slack += 0.03  # the vision tower is replicated, not sharded
    return total * low_cast * 0.97 / tp, total * cast * (1 + slack) / tp, total * cast * (1.05 + slack) / tp


def kv_per_token(f: Facts, tp: int, kv_bytes: float) -> tuple[float, int, int]:
    """(cache bytes per token on one GPU for one full-attention layer, number of full-attention
    layers, number of sliding-window layers)."""
    if f.attn_kind == "mla":
        per = (f.kv_lora_rank + f.rope_dim) * kv_bytes  # the latent cache is not split by tp
    else:
        per = 2 * max(math.ceil(f.kv_heads / tp), 1) * f.head_dim * kv_bytes
    return per, f.n_full, f.n_swa


def kv_seq_bytes(f: Facts, tp: int, length: int, kv_bytes: float = 2.0) -> dict[str, float]:
    """Cache bytes per GPU for ONE sequence of `length` tokens (the unit an engine needs to start):
    `upper` ignores sliding windows, `est` honors them, `low` is the optimistic bound."""
    per, n_full, n_swa = kv_per_token(f, tp, kv_bytes)
    state = f.n_state * STATE_MIB * 1024 * 1024 / tp
    reach = min(length, f.window or length)
    upper = per * (n_full + n_swa) * length + state
    est = per * (n_full * length + n_swa * reach) + state
    low = per * (n_full * length + n_swa * reach) * (0.9 if f.attn_kind == "mla" else 1.0) + state
    return {"per_token_layer": per, "upper": upper, "est": est, "low": low}


def activations_gib(f: Facts) -> tuple[float, float, float]:
    """(low, estimate, high) GiB of activation memory: the sampling buffer of ACT_TOKENS batched
    tokens over the vocabulary is the largest piece for large vocabularies; a vision tower adds
    its profiling pass."""
    logits = f.vocab * ACT_TOKENS * 4 / GIB
    est = max(1.0, logits)
    extra = 3.0 if f.vlm else 0.0
    return 0.5 * est, est + extra, 1.5 * est + extra


def overhead_gib(tp: int) -> tuple[float, float, float]:
    """(low, estimate, high) GiB of CUDA context and communication buffers inside the budget."""
    return (0.5, 1.5, 2.5) if tp == 1 else (1.0, 3.0, 4.0)


def estimate_tp(
    f: Facts, file_bytes: int, param_dtype: str | None, tp: int, gpu_gib: float, length: int,
    gmu: float = DEFAULT_GMU, kv_bytes: float = 2.0,
) -> dict[str, Any]:  # fmt: skip
    """The memory per GPU at tensor-parallel size `tp` for one sequence of `length` tokens, in
    GiB, as a row of figures (private keys start with `_` and are for classify_tp)."""
    wl, we, wh = (x / GIB for x in weights_gpu_bytes(f, file_bytes, param_dtype, tp))
    al, ae, ah = activations_gib(f)
    ol, oe, oh = overhead_gib(tp)
    kv = {k: v / GIB for k, v in kv_seq_bytes(f, tp, length, kv_bytes).items()}
    kv_min = {k: v / GIB for k, v in kv_seq_bytes(f, tp, min(length, MIN_USEFUL_CONTEXT), kv_bytes).items()}
    budget = gpu_gib * gmu
    fixed_est = we + ae + oe
    room_est = budget - fixed_est
    per_token = kv_seq_bytes(f, tp, 1, kv_bytes)["upper"] / GIB
    return {
        "tp": tp,
        "pp": 1,
        "length": length,
        "weights_gib": round(we, 2),
        "kv_gib": round(kv["est"], 2),
        "kv_upper_gib": round(kv["upper"], 2),
        "activations_gib": round(ae, 2),
        "overhead_gib": round(oe, 2),
        "required_gib": round(fixed_est + kv["est"], 2),  # comparable with a NIM's min_vram_per_device_gb
        "budget_gib": round(budget, 2),
        "unreserved_gib": round(gpu_gib * (1 - gmu), 2),
        "headroom_gib": round(room_est - kv["upper"], 2),
        "_fixed_low": wl + al + ol,
        "_kv_min_low": kv_min["low"],
        "_room_est": room_est,
        "_per_tok": per_token,
        "_kv_upper": kv["upper"],
        "_kv_min_est": kv_min["est"],
    }


def confidence(f: Facts, weights_from: str, has_config: bool) -> str:
    """`none` when something is not known or there is no config; `low` when the weights are not
    from file sizes; `medium` when any cap applies; else `high`."""
    if f.unknown or not has_config:
        return "none"
    if weights_from not in ("files", "index"):
        return "low"
    return "medium" if f.caps else "high"


def classify_tp(row: dict[str, Any], conf: str, gpu_gib: float, length: int) -> tuple[str, list[str]]:
    """`fits`, `low_memory`, `unknown` or `does_not_fit` for one tp, with reasons.

    `does_not_fit` uses the OPTIMISTIC figures (weights times 0.97, least activations and overhead,
    only MIN_USEFUL_CONTEXT tokens of cache) against 95 percent of the card. `fits` needs the
    PESSIMISTIC cache (windows ignored), the estimated fixed costs and a margin of
    max(2 GiB, 10 percent of the budget) at confidence high, max(3 GiB, 15 percent) at medium,
    and 2 GiB left unreserved for CUDA graphs."""
    why: list[str] = []
    optimistic = row["_fixed_low"] + row["_kv_min_low"]
    if optimistic > gpu_gib * 0.95:
        why.append(f"even optimistic numbers need {optimistic:.1f} GiB per GPU; each GPU has {gpu_gib:.1f} GiB")
        return "does_not_fit", why
    budget = row["budget_gib"]
    margin = max(2.0, 0.10 * budget) if conf == "high" else max(3.0, 0.15 * budget)
    spare = row["_room_est"] - row["_kv_upper"]
    if row["unreserved_gib"] < 2.0:
        why.append(f"only {row['unreserved_gib']:.1f} GiB stays unreserved for CUDA graphs (needs about 2)")
    elif conf in ("high", "medium") and spare >= margin:
        why.append(f"{spare:.1f} GiB of headroom after one full-length sequence (margin required {margin:.1f})")
        return "fits", why
    if row["_room_est"] - row["_kv_min_est"] >= 1.0:
        per_token = row["_per_tok"]
        usable = row["_room_est"] - 1.0
        suggested = min(int(usable / per_token) // 1024 * 1024 if per_token else 0, length)
        row["suggested_max_model_len"] = suggested if suggested >= MIN_USEFUL_CONTEXT else None
        why.append(
            "fixed costs fit; the cache for the full context does not leave the margin"
            + (f" (about {suggested} tokens would)" if suggested >= MIN_USEFUL_CONTEXT else "")
        )
        return "low_memory", why
    why.append("estimates sit between the optimistic and the pessimistic bounds")
    return "unknown", why


def above_limit_note(asked: int, limit: int) -> str:
    """The note for a `--max-model-len` above the model's own context length."""
    return f"--max-model-len {asked} is above the model's {limit}; the engine rejects it"


def context_limit(f: Facts | None, max_model_len: int | None) -> int | None:
    """The model's own context length (`default_len`: `max_position_embeddings` with the rope
    scaling the engine applies) when `max_model_len` is above it, else None; also None when no
    length is asked or none could be read (`f` is None without a readable config.json, and a
    length of 0 is no limit). The engine rejects a length above it at start whatever the weights
    are, so it is judged from config.json alone: a model that is not sized has the limit too."""
    if f is None or not max_model_len:
        return None
    return f.default_len if max_model_len > f.default_len > 0 else None


def state_context_limit(result: dict[str, Any], f: Facts | None, max_model_len: int | None) -> dict[str, Any]:
    """`result` with `max_model_len_limit` and its note (`above_limit_note`) when `max_model_len`
    is above the model's own context length (`context_limit`), so that no hand-off is made for a
    length the engine rejects. It holds for a result that sizes nothing (an incomplete folder, a
    model the estimator does not know) as for one `decide` sizes, which has both already. Left as
    it is when no limit is read."""
    limit = context_limit(f, max_model_len)
    if max_model_len and limit and "max_model_len_limit" not in result:
        result["max_model_len_limit"] = limit
        result["notes"] = [*result.get("notes", []), above_limit_note(max_model_len, limit)]
    return result


def decide(
    f: Facts, file_bytes: int | None, param_dtype: str | None, weights_from: str, has_config: bool,
    gpus: int, gpu_gib: float, max_model_len: int | None = None, gmu: float = DEFAULT_GMU,
    kv_bytes: float = 2.0, tps: tuple[int, ...] | None = None, extra_caps: tuple[str, ...] = (),
) -> dict[str, Any]:  # fmt: skip
    """The verdict over the tensor-parallel sizes `tps` (default: 1, 2, 4, 8 up to `gpus`).
    Overall `fits` when any size fits (fewest GPUs first), else `unknown` when any is `unknown` or
    `low_memory`, else `does_not_fit`; no valid size is `unknown` with the reasons. `extra_caps`
    are reasons, from the caller, that stop confidence at medium (a LoRA request)."""
    out: dict[str, Any] = {"basis": "estimate", "label": LABEL, "confirmed": False}
    if f.unknown:
        reasons = [u if u == "config_value_out_of_range" else f"not sized: {u}" for u in f.unknown]
        out.update(verdict="unknown", confidence="none", reasons=reasons, candidates=[], best_tp=None)
        return out
    if file_bytes is None:
        out.update(verdict="unknown", confidence="none", reasons=["no weight file sizes"], candidates=[], best_tp=None)
        return out
    length = max_model_len or f.default_len or 4096
    too_long = ""
    limit = context_limit(f, max_model_len)
    if max_model_len and limit:
        too_long = above_limit_note(max_model_len, limit)
        f.notes.append(too_long)
        out["max_model_len_limit"] = limit
    assumed = not max_model_len and not f.default_len
    if assumed:
        f.caps.append("config.json names no context length; 4096 tokens are assumed")
    f.caps.extend(extra_caps)
    conf = confidence(f, weights_from, has_config)
    rows: list[dict[str, Any]] = []
    verdicts: list[str] = []
    for tp in tps if tps is not None else [t for t in TP_CANDIDATES if t <= gpus]:
        bad = tp_ok(f, tp)
        if bad:
            rows.append({"tp": tp, "verdict": "invalid", "why": bad})
            continue
        row = estimate_tp(f, file_bytes, param_dtype, tp, gpu_gib, length, gmu, kv_bytes)
        row["verdict"], row["why"] = classify_tp(row, conf, gpu_gib, length)
        if too_long and row["verdict"] == "fits":
            row["verdict"], row["why"] = "unknown", [too_long + "; fits is not claimed"]
        rows.append(row)
        verdicts.append(row["verdict"])
    clean = [{k: v for k, v in r.items() if not k.startswith("_")} for r in rows]
    if "fits" in verdicts:
        overall = "fits"
    elif any(v in ("unknown", "low_memory") for v in verdicts):
        overall = "unknown"
    elif verdicts:
        overall = "does_not_fit"
    else:
        overall = "unknown"
    order = {"fits": 0, "low_memory": 1, "unknown": 2}
    ranked = [r for r in clean if r["verdict"] in order and (overall != "does_not_fit")]
    best = min(ranked, key=lambda r: (order[r["verdict"]], r["tp"]), default=None)
    out.update(
        verdict=overall,
        confidence=conf,
        candidates=clean,
        max_model_len=length,
        max_model_len_source="user" if max_model_len else ("assumed" if assumed else "model default"),
        gpu_memory_utilization=gmu,
        best_tp=best["tp"] if best else None,
        notes=f.notes,
        caps=f.caps,
    )
    if best:
        out["reasons"] = list(best["why"])
    else:
        sized = [r for r in rows if r["verdict"] == "does_not_fit"]
        if sized:  # valid sizes exist and are too big: say how big, for the size that needs least
            least = min(sized, key=lambda r: r["_fixed_low"] + r["_kv_min_low"])
            sizes = ", ".join(str(r["tp"]) for r in sized)
            out["reasons"] = [
                f"does not fit at any valid tensor-parallel size ({sizes}); the least needed, at {least['tp']}: "
                + "; ".join(least["why"])
            ]
        else:
            why = "; ".join(w for r in rows for w in r.get("why", []))
            out["reasons"] = ["no tensor-parallel size up to the GPU count is valid for this model: " + why]
    out["reasons"] += [f"confidence capped at medium: {c}" for c in f.caps]
    return out


def estimate_from_weights_only(
    file_bytes: int, gpus: int, gpu_gib: float, reason: str = "", tps: tuple[int, ...] | None = None,
    param_dtype: str | None = None,
) -> dict[str, Any]:  # fmt: skip
    """The result when config.json cannot be read (a gated repository, no config, a config that
    is not JSON): the weights alone can still prove `does_not_fit` (the largest tp's share of the
    optimistic weights is above 95 percent of the card); otherwise `unknown`, confidence none.
    Without the config the stored precision is not known unless the Hub's parameter counts
    (`param_dtype`) say it: a float32 checkpoint is cast to 16 bit, so unless the counts say a
    narrower type the optimistic weights count half of the files, and a model is rejected only when
    even that does not fit."""
    sizes = list(tps) if tps else [t for t in TP_CANDIDATES if t <= gpus]
    biggest = max(sizes) if sizes else 1
    cast = 1.0 if param_dtype is not None and param_dtype != "F32" else 0.5
    needs = file_bytes * cast * 0.97 / biggest / GIB
    base: dict[str, Any] = {"basis": "estimate", "label": LABEL, "confirmed": False, "best_tp": None, "candidates": []}
    if needs > gpu_gib * 0.95:
        return {
            **base,
            "verdict": "does_not_fit",
            "confidence": "medium",
            "reasons": [
                f"weights alone need {needs:.1f} GiB per GPU at tp={biggest}"
                + ("" if cast == 1.0 else " (a float32 checkpoint counted at half, as it is cast to 16 bit)")
                + f"; each GPU has {gpu_gib:.1f} GiB"
            ],
        }
    why = {
        "gated": "config.json is not readable without access (gated), so the cache cannot be sized",
        "not_json": "config.json is not valid JSON, so the cache cannot be sized",
        "non_finite": "config_value_out_of_range: config.json has a number that is not finite (NaN or Infinity), so the cache cannot be sized",
    }.get(reason, "config.json is missing or unreadable, so the cache cannot be sized")
    return {**base, "verdict": "unknown", "confidence": "none", "reasons": [why]}


# --- one model ----------------------------------------------------------------------------------


@dataclasses.dataclass
class ModelData:
    """What was read of one model, in the shape the estimate takes: the repository's or folder's
    files (`rfilename`, `size`), the Hub's parameter counts, a local folder's index `total_size`,
    and `config.json` (None with `config_problem`: `gated`, `missing`, `not_json`, `non_finite`, `unreadable`)."""

    siblings: list[dict[str, Any]]
    parameters: dict[str, int] | None = None
    index_total_size: int | None = None
    config: dict[str, Any] | None = None
    config_problem: str | None = None
    local: bool = False
    index_shards: list[str] | None = None  # the shard names a local index lists
    incomplete_files: int = 0  # files named `*.incomplete` anywhere in a local folder (an unfinished download)


def missing_shards(data: ModelData) -> tuple[int, int] | None:
    """(shards missing, shards the index lists) of a local checkpoint whose index names shards
    that are not all in the folder (a name is checked at the top level, where the weights are
    counted), else None: no index, or every listed shard is present. A partly copied checkpoint
    cannot be loaded, so the sum of the shards that are there is not its size."""
    if not data.local or not data.index_shards:
        return None
    present = {s.get("rfilename") for s in data.siblings}
    gone = [n for n in data.index_shards if n not in present]
    return (len(gone), len(data.index_shards)) if gone else None


def incomplete_checkpoint(data: ModelData) -> dict[str, Any] | None:
    """The `unknown` result for a local folder that is not one whole checkpoint, else None. The
    weight files that are there are then not the model's size, so nothing is sized from them. Only
    names and sizes are read, no weight file is opened. A folder is not whole when: the index lists
    shards that are not in it (`missing_shards`); it holds `*.incomplete` files, a download that
    did not finish (the walk of the folder counts them at any depth); a weight file is at most
    POINTER_BYTES, a git-lfs pointer file where a clone made without git-lfs never fetched the
    weights; or the weight files add up to more than INDEX_TOLERANCE away from the index
    `total_size` (a truncated or partly copied download, or weights the index does not list). An
    unsharded file that was cut short has no index to be compared with and is not found."""
    if not data.local:
        return None
    picked = pick_weight_files(data.siblings)
    gap = missing_shards(data)
    unfinished = data.incomplete_files or sum(
        str(s.get("rfilename")).endswith(INCOMPLETE_SUFFIX) for s in data.siblings
    )
    tiny = sum(1 for size in picked["sizes"] if size <= POINTER_BYTES)
    nbytes, total = picked["bytes"], data.index_total_size
    reason = None
    if gap:
        reason = f"{gap[0]} of the {gap[1]} weight files the index lists are not in the folder"
    elif unfinished:
        reason = (
            f"the folder holds {unfinished} {'file' if unfinished == 1 else 'files'} named *{INCOMPLETE_SUFFIX}, "
            "a download that did not finish"
        )
    elif tiny:
        reason = (
            f"{tiny} weight {'file is' if tiny == 1 else 'files are'} 1 KiB or smaller, a git-lfs pointer file "
            "or an empty file, not weights (a clone made without git-lfs leaves pointer files)"
        )
    elif total and nbytes and picked["format"] == "safetensors" and abs(nbytes - total) > INDEX_TOLERANCE * total:
        sums = f"the weight files add up to {nbytes / GIB:.2f} GiB but the index says {total / GIB:.2f} GiB"
        percent = round(INDEX_TOLERANCE * 100)
        if nbytes < total:
            reason = f"{sums} (more than {percent} percent less): a truncated or partly copied download"
        else:
            reason = (
                f"{sums} (more than {percent} percent more): the folder holds weight files the index "
                "does not list, or the index is out of date"
            )
    if reason is None:
        return None
    return {
        "weights": {"format": picked["format"], "bytes": None, "from": None, "notes": []},
        "basis": "estimate", "label": LABEL, "confirmed": False, "verdict": "unknown",
        "confidence": "none", "candidates": [], "best_tp": None,
        "reasons": [f"incomplete checkpoint: {reason}"],
    }  # fmt: skip


def weight_size(data: ModelData) -> tuple[dict[str, Any], int | None, str]:
    """(file picks, weight bytes, where the bytes came from: `files`, `index`, `params` or `bin`)
    for a model. A local index `total_size` is used when no shard sizes add up, the parameter
    counts only as the last resort."""
    picked = pick_weight_files(data.siblings)
    nbytes, origin = picked["bytes"], "files"
    if nbytes is None and data.local and data.index_total_size:
        nbytes, origin = data.index_total_size, "index"
    if nbytes is None:
        nbytes, origin = params_by_dtype_bytes(data.parameters), "params"
    if picked["format"] == "pytorch_bin" and origin == "files":
        origin = "bin"
    return picked, nbytes, origin


def config_facts(data: ModelData) -> Facts | None:
    """The Facts of the model's config.json, None when it could not be read."""
    if data.config is None:
        return None
    return facts_from_config(data.config, dominant_dtype(data.parameters))


def split_problems(data: ModelData, tp: int) -> list[str]:
    """Why the model's layers and heads cannot be split `tp` ways, from its config.json alone (the
    reasons of `tp_ok`); empty when it can, and also when the config is missing or does not size
    the model, so nothing is claimed about a source that cannot be read. For a caller that cannot
    estimate memory (a GPU of unknown memory) and still must refuse a size that cannot work."""
    f = config_facts(data)
    if f is None:
        return []
    return [] if f.unknown else tp_ok(f, tp)


def estimate_model(
    data: ModelData, gpus: int, gpu_gib: float, max_model_len: int | None = None,
    gmu: float = DEFAULT_GMU, kv_bytes: float = 2.0, tps: tuple[int, ...] | None = None,
    extra_caps: tuple[str, ...] = (),
) -> dict[str, Any]:  # fmt: skip
    """The estimate of one model on `gpus` GPUs of `gpu_gib` GiB: `decide` over the tensor-parallel
    sizes, with the weights read as `weight_size` says. The result carries `weights` (format,
    bytes, origin, notes), `confidence` capped at `low` when the weights are not from file sizes
    (and never `fits` then), and `facts` (a few checked figures of the model). A local folder that
    is not one whole checkpoint is `unknown` and sized from nothing (`incomplete_checkpoint`). A
    `max_model_len` above the model's own context length is stated as `max_model_len_limit` (with a
    note) in every result for a model whose config.json is read and names one, also when the model
    is not sized (`state_context_limit`). An exception inside is the caller's `estimator_failed`."""
    f = config_facts(data)  # None when config.json could not be read: no context length to state
    stopped = incomplete_checkpoint(data)
    if stopped:
        return state_context_limit(stopped, f, max_model_len)
    picked, nbytes, origin = weight_size(data)
    result: dict[str, Any] = {
        "weights": {"format": picked["format"], "bytes": nbytes, "from": origin if nbytes else None, "notes": list(picked["notes"])}
    }
    if picked["format"] == "gguf":
        result.update(basis="estimate", label=LABEL, confirmed=False, verdict="unknown", confidence="none",
                      reasons=["gguf checkpoint: not sized by this estimator"], candidates=[], best_tp=None)  # fmt: skip
        return state_context_limit(result, f, max_model_len)
    if picked["format"] == "pytorch_bin":
        result["weights"]["notes"].append("pytorch .bin only: the precision of the stored tensors is unknown")
    if nbytes is None:
        result.update(basis="estimate", label=LABEL, confirmed=False, verdict="unknown", confidence="none",
                      reasons=["no weight file sizes"], candidates=[], best_tp=None)  # fmt: skip
        return state_context_limit(result, f, max_model_len)
    names = {str(s.get("rfilename")) for s in data.siblings}
    if f is None and "adapter_config.json" in names and "config.json" not in names:
        result.update(basis="estimate", label=LABEL, confirmed=False, verdict="unknown", confidence="none",
                      reasons=["adapter-only repository: it holds no base model config"], candidates=[], best_tp=None)  # fmt: skip
        return result
    if f is None:
        result.update(estimate_from_weights_only(nbytes, gpus, gpu_gib, data.config_problem or "", tps, dominant_dtype(data.parameters)))
        return result
    result.update(decide(f, nbytes, dominant_dtype(data.parameters), origin, True, gpus, gpu_gib, max_model_len, gmu, kv_bytes, tps, extra_caps))
    state_context_limit(result, f, max_model_len)  # `decide` states it for a model it sizes, not for one it does not know
    result["facts"] = {
        "model_type": shown_name(f.model_type),
        "layers": f.layers,
        "hidden": f.hidden,
        "heads": f.heads,
        "kv_heads": f.kv_heads,
        "head_dim": f.head_dim,
        "attention": f.attn_kind,
        "window": f.window,
        "moe": f.moe,
        "vlm": f.vlm,
        "precision": f.precision,
        "max_position_embeddings": f.max_pos,
        "default_context": f.default_len,
    }
    if origin in ("bin", "params") and result.get("confidence") != "none":
        result["confidence"] = "low"
        if result["verdict"] == "fits":
            result["verdict"] = "unknown"
            result["reasons"] = ["weights are not from safetensors file sizes; fits is not claimed"]
    return result


def shown_name(value: object) -> str:
    """A name from a model's own files, as the result may show it: a plain name of at most 64
    characters of `[A-Za-z0-9._-]`, else `unrecognized`."""
    if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9._-]{1,64}", value):
        return value
    return "unrecognized"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="The GPU-memory estimate of the model-free command of nim-select; import it, "
        "do not run it.",
        epilog='Example: python3 -I "<SKILL_DIR>/scripts/mf_estimate.py" --help',
    )
    parser.parse_args(argv)
    ns.emit(True, "library", "done", {"note": "import this module; it has no command of its own"})


if __name__ == "__main__":
    main()
