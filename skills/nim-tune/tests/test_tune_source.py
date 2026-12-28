# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""scripts/tune_source.py: the model-source grammar, the image class, the mount and folder rules,
the refusal tables and the profile-name layout. Each table is this skill's own copy of a table the
other skills hold too (same rows, never imported across skills)."""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import tune_source as ts  # noqa: E402

# --- the source grammar: (value, kind, reason); a copy of the shared table -----------------

SOURCE_TABLE: list[tuple[str, str | None, str]] = [
    ("hf://Qwen/Qwen3-0.6B", "hf", ""),
    ("hf://Qwen/Qwen3-0.6B:main", "hf", ""),
    ("hf://org/model:0123456789abcdef0123456789abcdef01234567", "hf", ""),
    ("hf://a/b", "hf", ""),
    ("hf://org/model.v2_x-1", "hf", ""),
    ("modelscope://Qwen/Qwen3-0.6B", "modelscope", ""),
    ("modelscope://Qwen/Qwen3-0.6B:v1.0", "modelscope", ""),
    ("ngc://org/name:1.0", "ngc", ""),
    ("ngc://org/team/name:hf-0722", "ngc", ""),
    ("s3://bucket/models/llama-3", "s3", ""),
    ("gs://bucket/a/b-1.2/c", "gs", ""),
    ("/data/models/acme-7b", "local", ""),
    ("/mnt/models/a+b.c_d", "local", ""),
    ("", None, "empty"),
    ("x" * 513, None, "too_long"),
    ("hf://org", None, "grammar"),
    ("hf://org/model/extra", None, "grammar"),
    ("hf://org/model:", None, "grammar"),
    ("hf://org/m..x", None, "grammar"),
    ("hf://org/m.", None, "grammar"),
    ("hf://-org/model", None, "grammar"),
    ("hf://org/model:a/b", None, "grammar"),
    ("hf://org/mo del", None, "characters"),
    ("hf://org/model?file=x.bin", None, "characters"),
    ("hf://org/model#frag", None, "characters"),
    ("hf://user@org/model", None, "characters"),
    ("hf://org/%41", None, "characters"),
    ("hf://org/m\\x", None, "characters"),
    ("hf://org/m\n", None, "characters"),
    (" /data/models/x", None, "characters"),
    ("ngc://org/name", None, "grammar"),
    ("ngc://a/b/c/d:1", None, "grammar"),
    ("ngc://org:1.0", None, "grammar"),
    ("modelscope://org", None, "grammar"),
    ("s3://bucket", None, "grammar"),
    ("s3://bucket/../x", None, "grammar"),
    ("gs://bucket//x", None, "grammar"),
    ("HF://org/model", None, "scheme"),
    ("file:///data/x", None, "scheme"),
    ("file:///data/models/x", None, "scheme"),
    ("local:///data/x", None, "scheme"),
    ("http://host/model", None, "scheme"),
    ("https://huggingface.co/org/model", None, "scheme"),
    ("ssh://host/path", None, "scheme"),
    ("Qwen/Qwen3-0.6B", None, "bare"),
    ("org/model:main", None, "bare"),
    ("./models/x", None, "relative"),
    ("../x", None, "relative"),
    ("~/models/x", None, "relative"),
    ("models/x/y", None, "relative"),
    ("-rf", None, "leading_dash"),
    ("--model", None, "leading_dash"),
    ("/", None, "grammar"),
    ("/data/models/", None, "grammar"),
    ("/data//models", None, "grammar"),
    ("/data/./models", None, "grammar"),
    ("/data/../etc", None, "grammar"),
    ("/data/.hidden", None, "grammar"),
    ("/data/a:b", None, "grammar"),
    ("/data/modéls", None, "grammar"),
    ("/data/mo del", None, "characters"),
    ("/opt/nim/models", None, "reserved_path"),
    ("/workspace", None, "reserved_path"),
    ("/usr/share/models", None, "reserved_path"),
    ("/etc", None, "reserved_path"),
    ("/home/nim/x", None, "reserved_path"),
    ("/proc/1", None, "reserved_path"),
    ("/optional/models", "local", ""),  # a component test, never a string prefix
    # the dot rule belongs to repository, bucket and team names; a revision and a local folder
    # name have none of their own (the same rows are in the tables of nim-select and nim-deploy)
    ("/data/a..b", "local", ""),
    ("/data/model.", "local", ""),
    ("hf://org/m:1.", "hf", ""),
    ("hf://org/m:a..b", "hf", ""),
    ("ngc://o/n:1.", "ngc", ""),
    ("s3://b/./k", None, "grammar"),
    ("s3://b/k/.", None, "grammar"),
    ("gs://b/k/", None, "grammar"),
]


def test_source_grammar_table() -> None:
    """Shared table (a copy): the grammar of a model source, row by row."""
    for value, kind, reason in SOURCE_TABLE:
        assert ts.classify_source(value) == (kind, reason), value[:40]
    assert ts.classify_source(None) == (None, "empty")
    assert ts.classify_source(7) == (None, "empty")


def test_a_revision_is_pinned_only_by_a_40_hex_commit() -> None:
    sha = "0123456789abcdef0123456789abcdef01234567"
    assert ts.pinned_revision(f"hf://org/model:{sha}")
    for value in ("hf://org/model", "hf://org/model:main", f"hf://org/model:{sha[:-1]}", "/data/m"):
        assert not ts.pinned_revision(value)
    assert not ts.pinned_revision(None)


def test_a_local_path_is_under_a_folder_by_component() -> None:
    assert ts.source_under("/data/models", "/data/models")
    assert ts.source_under("/data/models/acme", "/data/models")
    assert not ts.source_under("/data/models-extra/acme", "/data/models")
    assert not ts.source_under("/data/other", "/data/models")


# --- the image class: the repository name decides (a copy of the shared table) --------------

IMAGE_TABLE: list[tuple[str | None, bool]] = [
    ("nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.7", True),
    ("nvcr.io/nim/nvidia/sglang-model-free-nim:2.1.7", True),
    ("nvcr.io/nim/nvidia/vllm-model-free-nim-experimental:2.1.7", True),
    ("nvcr.io/nim/nvidia/model-free-nim-pb6:2.1.4", True),
    ("nvcr.io/nim/nvidia/model-free-nim:2.0.13", True),
    ("registry.example/mirror/nim/nvidia/vllm-model-free-nim:2.1.7", True),
    ("registry.example/vllm-model-free-nim:2.1.7", True),
    ("registry.example:5000/nim/vllm-model-free-nim", True),
    ("registry.example/nim/nvidia/vllm-model-free-nim@sha256:" + "ab" * 32, True),
    ("nvcr.io/nim/nvidia/llm-nim:1.0", False),
    ("nvcr.io/nim/meta/llama-3.1-8b-instruct:1.8", False),
    ("nvcr.io/nim/nvidia/nemotron-embed:2.5", False),
    ("vllm/vllm-openai:v0.9", False),
    ("nvcr.io/nim/nvidia/vllm-model-free-nim-other:1", False),
    ("", False),
    (None, False),
]


def test_model_free_image_table() -> None:
    """Shared table (a copy): which repositories are a model-free NIM."""
    for image, expected in IMAGE_TABLE:
        assert ts.is_model_free_image(image) is expected, image
    assert ts.is_model_free_image(7) is False


def test_the_image_backend_and_the_end_of_support_repository() -> None:
    assert ts.image_backend("nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.7") == "vllm"
    assert ts.image_backend("nvcr.io/nim/nvidia/vllm-model-free-nim-experimental:2.1.7") == "vllm"
    assert ts.image_backend("nvcr.io/nim/nvidia/sglang-model-free-nim:2.1.7") == "sglang"
    assert ts.image_backend("nvcr.io/nim/nvidia/sglang-model-free-nim-experimental:1") == "sglang"
    assert ts.image_backend("nvcr.io/nim/meta/llama-3.1-8b-instruct:1.8") is None
    assert ts.is_end_of_support("nvcr.io/nim/nvidia/model-free-nim:2.0.13")
    assert not ts.is_end_of_support("nvcr.io/nim/nvidia/model-free-nim-pb6:2.1.4")
    assert not ts.is_end_of_support("nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.7")


# --- the generated profile names (a copy of the shared table) ---------------------------------

PROFILE_TABLE: list[tuple[str, int, int, bool, str]] = [
    ("vllm", 1, 1, False, "vllm-tp1-pp1"),
    ("vllm", 1, 1, True, "vllm-tp1-pp1-feat_lora"),
    ("vllm", 2, 1, False, "vllm-tp2-pp1"),
    ("vllm", 8, 1, True, "vllm-tp8-pp1-feat_lora"),
    ("vllm", 4, 2, False, "vllm-tp4-pp2"),
]


def test_profile_name_table() -> None:
    """Shared table (a copy): a name parses to its tensor and pipeline parallel size and LoRA."""
    for _, tp, pp, lora, name in PROFILE_TABLE:
        assert ts.profile_layout(name) == (tp, pp, lora), name
    # only the full generated vLLM name parses (with the optional -feat_lora suffix): another
    # shape is opaque, so no layout is enforced for a name the helper does not understand
    for name in (
        "custom-tp8-pp1", "vllm-bf16-tp2-pp1", "vllm-tp2-pp1-0123abcd", "sglang-tp2-pp1",
        "xvllm-tp2-pp1", "vllm-tp2-pp1-feat_lora-x", "vllm-tp2-pp1-lora", "VLLM-TP2-PP1",
        "vllm-tp-pp1", "vllm-tp2-pp", " vllm-tp2-pp1", "vllm-tp2-pp1\n",
    ):
        assert ts.profile_layout(name) is None, name
    assert ts.profile_layout("d655bc3a" + "0" * 56) is None
    assert ts.profile_layout("default") is None
    assert ts.profile_layout(None) is None


# --- the refusal tables (a copy of the shared table of the contract) --------------------------

REFUSED_ARGS = [
    "--model", "--host", "--port", "--served-model-name", "--api-key", "--hf-token",
    "--middleware", "--logits-processors", "--worker-cls", "--allowed-local-media-path",
    "--code-revision", "--hf-overrides", "--hf-config-path", "--load-format", "--config",
    "--chat-template", "--tokenizer", "--tokenizer-mode", "--lora-modules",
    "--speculative-config", "--otlp-traces-endpoint", "--kv-transfer-config",
    "--kv-events-config", "--data-parallel-address", "--master-addr", "--headless",
    "--distributed-executor-backend", "--root-path",
]  # fmt: skip
REFUSED_ENV = [
    "NIM_PASSTHROUGH_ARGS", "HF_ENDPOINT", "HF_HUB_ENDPOINT", "AWS_ENDPOINT_URL",
    "AWS_ENDPOINT_URL_S3", "MODELSCOPE_ENDPOINT", "REQUESTS_CA_BUNDLE", "SSL_CERT_FILE",
    "SSL_CERT_DIR", "CURL_CA_BUNDLE", "PYTHONPATH", "PYTHONSTARTUP", "PYTHONHOME", "LD_PRELOAD",
    "LD_LIBRARY_PATH", "VLLM_PLUGINS", "VLLM_ALLOW_RUNTIME_LORA_UPDATING", "VLLM_USE_MODELSCOPE",
    "HF_HOME", "HF_HUB_CACHE", "TRANSFORMERS_CACHE", "NIM_CACHE_PATH", "NIM_REPOSITORY_OVERRIDE",
]  # fmt: skip
DOCUMENTED_ARGS = [
    "--tensor-parallel-size", "--pipeline-parallel-size", "--max-model-len", "--enable-lora",
    "--gpu-memory-utilization", "--kv-cache-dtype", "--max-num-seqs", "--max-num-batched-tokens",
    "--enable-prefix-caching", "--enable-chunked-prefill", "--dtype", "--quantization",
    "--enable-auto-tool-choice", "--tool-call-parser", "--reasoning-parser",
]  # fmt: skip


def test_refusal_table() -> None:
    """Shared table (a copy): every refused argument in the three spellings, the prefix row,
    the accepted rows and every refused variable name."""
    for name in REFUSED_ARGS:
        underscored = "--" + name[2:].replace("-", "_")
        for token in (name, f"{name}=v", underscored, underscored.upper()):
            hit = ts.arg_refusal(token)
            assert hit is not None and hit[0] == "refused", token
    # the table in the module is the table here: nothing refused silently, nothing missing
    assert set(ts._REFUSED_ARGS) == set(REFUSED_ARGS)
    assert ts.REFUSED_ENV == frozenset(REFUSED_ENV)
    for token in ("--ssl-keyfile", "--ssl-certfile=x", "--my-plugin-dir", "--plugins=a"):
        assert ts.arg_refusal(token) == ("refused", ts.normalise_flag(token)), token
    # the prefix rule: 3 characters after the dashes, so `--trust-remote` and `--serv` are
    # refused and `--hf` (2) is not
    assert ts.arg_refusal("--trust-remote") == ("remote_code", "--trust-remote")
    assert ts.arg_refusal("--trust_remote_code=1") == ("remote_code", "--trust-remote-code")
    assert ts.arg_refusal("--serv") == ("refused", "--serv")
    assert ts.arg_refusal("--mod") == ("refused", "--mod")
    assert ts.arg_refusal("--hf") is None
    # accepted rows: the opposite of remote code, every documented flag, and values
    assert ts.arg_refusal("--no-trust-remote-code") is None
    for token in (*DOCUMENTED_ARGS, "-tp", "-pp", "64", "auto", "-1", "--seed"):
        assert ts.arg_refusal(token) is None, token
    for name in REFUSED_ENV:
        assert ts.env_refusal(name) == "refused" and ts.env_refusal(name.lower()) == "refused"
    for name in ("http_proxy", "HTTPS_PROXY", "No_Proxy", "ALL_PROXY"):
        assert ts.env_refusal(name) == "proxy"
    assert ts.env_refusal("NIM_TRUST_CUSTOM_CODE") == "remote_code"
    for name in ("NIM_MODEL_PATH", "NIM_SERVED_MODEL_NAME", "NIM_MAX_MODEL_LEN", "HF_TOKEN"):
        assert ts.env_refusal(name) is None, name


# the spelling rule, shared with nim-deploy: a long option equals its lower-case hyphen spelling
# exactly; the NIM's parser is case sensitive and takes hyphens only. (token, problem)
SPELLING_TABLE: list[tuple[str, str | None]] = [
    ("--max-model-len", None),
    ("--max-model-len=4096", None),
    ("--max_model_len", "underscores"),
    ("--max_model_len=4096", "underscores"),
    ("--Max-Model-Len", "capital letters"),
    ("--MAX-MODEL-LEN=4096", "capital letters"),
    ("--max-model-len=ABC", None),  # a capital in the value is no problem
    ("--trust-remote-code", None),
    ("--TRUST-REMOTE-CODE", "capital letters"),
    ("--trust_remote_code", "underscores"),
    ("-tp", None),
    ("-TP", None),  # short flags are left alone
    ("64", None),
    ("Auto", None),
]


def test_spelling_table() -> None:
    """Shared rule (a copy): a long option must equal its lower-case hyphen spelling."""
    for token, problem in SPELLING_TABLE:
        assert ts.spelling_problem(token) == problem, token
    assert ts.spelling_problem(None) is None


def test_remote_code_abbreviations_and_spellings_stay_visible_to_the_refusal_rule() -> None:
    """The refusal rule names an abbreviation, so the campaign can refuse it even when confirmed."""
    assert ts.arg_refusal("--trust-remote") == ("remote_code", "--trust-remote")
    assert ts.arg_refusal("--TRUST-REMOTE-CODE") == ("remote_code", "--trust-remote-code")
    assert ts.arg_refusal("--trust-remote-code") == ("remote_code", ts.REMOTE_CODE_ARG)
    assert ts.spelling_problem("--TRUST-REMOTE-CODE") == "capital letters"


def test_every_proxy_name_is_accepted_and_listed() -> None:
    """The contract: proxy variables are not refused, and an unreviewed name is never silent."""
    for name in sorted(ts.PROXY_ENV):
        for spelled in (name, name.lower()):
            assert ts.env_refusal(spelled) == "proxy", spelled
            assert ts.unreviewed_env([spelled]) == [spelled], spelled


def test_normalise_flag_table() -> None:
    table = {
        "--Max_Model_Len=4096": "--max-model-len",
        "--max-model-len": "--max-model-len",
        "-TP": "-tp",
        "--a=b=c": "--a",
        "4096": None,
        "": None,
    }
    for token, expected in table.items():
        assert ts.normalise_flag(token) == expected, token
    assert ts.normalise_flag(None) is None


def test_the_pin_flags_are_read_in_every_spelling() -> None:
    for token in ("--tensor-parallel-size", "--tensor_parallel_size=2", "-tp", "-pp",
                  "--pipeline-parallel-size", "--pipeline_parallel_size=1", "--enable-lora",
                  "--tensor-parallel"):  # fmt: skip
        assert ts.pins_profile(token), token
    for token in ("--max-num-seqs", "--enable-prefix-caching", "--dtype", "2", "--tp"):
        assert not ts.pins_profile(token), token


def test_leading_values_and_the_review_lists() -> None:
    assert ts.leading_values(["hf://o/m", "x", "--a", "1", "y"]) == ["hf://o/m", "x"]
    assert ts.leading_values(["--a", "hf://o/m"]) == []
    assert ts.looks_like_source("hf://o/m") and ts.looks_like_source("/data/m")
    assert not ts.looks_like_source("64") and not ts.looks_like_source("o/m")
    assert ts.unreviewed_args(
        ["--max-num-seqs", "64", "--swap-space", "4", "--swap_space=2", "-1", "--no-trust-remote-code"]
    ) == ["--swap-space"]
    assert ts.unreviewed_env(["NIM_MODEL_PATH", "MY_FLAG", "HTTPS_PROXY", "PYTHONPATH", "MY_FLAG"]) == [
        "MY_FLAG",
        "HTTPS_PROXY",
    ]
    assert ts.truthy("TRUE") and ts.truthy(" 1 ") and not ts.truthy("false") and not ts.truthy("0")


# --- host folders -------------------------------------------------------------------------------

# a macOS home prefix, built here so no line of the file holds a personal path
MAC = "/" + "Users"
HOME = f"{MAC}/alice"
MOUNT_TABLE: list[tuple[str, str | None]] = [
    ("/", "root"),
    ("/etc", "system"),
    ("/etc/ssl/certs", "system"),
    ("/usr/local/models", "system"),
    ("/proc", "system"),
    ("/dev/shm", "system"),
    ("/var/run/docker", "system"),
    ("/root/models", "system"),
    ("/opt/nim", "system"),
    ("/opt/nim/models", "system"),
    ("/workspace/x", "system"),
    ("/var", "broad"),
    ("/data", "broad"),
    ("/opt", "broad"),
    ("/mnt", "broad"),
    ("/srv", "broad"),
    ("/media", "broad"),
    ("/home", "broad"),
    (HOME, "home"),
    (f"{MAC}/bob", "home"),
    (HOME + "/.ssh", "credentials"),
    (HOME + "/.ssh/keys", "credentials"),
    (HOME + "/.aws", "credentials"),
    (HOME + "/.gnupg", "credentials"),
    (HOME + "/.kube", "credentials"),
    (HOME + "/.docker", "credentials"),
    (HOME + "/.azure", "credentials"),
    (HOME + "/.config/gcloud", "credentials"),
    (HOME + "/.netrc", "credentials"),
    (HOME + "/.npmrc", "credentials"),
    (HOME + "/.pypirc", "credentials"),
    (HOME + "/.cache/huggingface/hub", "credentials"),
    (HOME + "/.huggingface", "credentials"),
    ("/data/.aws/cache", "credentials"),
    ("relative/models", "absolute"),
    ("", "absolute"),
    ("/data/models/acme-7b", None),
    ("/var/lib/models", None),
    ("/opt/models", None),
    ("/mnt/disk1/models", None),
    (HOME + "/models", None),
    (HOME + "/.config/other", None),
    (HOME + "/.cache/pip", None),
    (HOME + "/.cache/nim", None),
    ("/optional", None),
]
MOUNT_WORDS = {
    "root": "root folder",
    "system": "system folder",
    "broad": "other people's data",
    "home": "home folder",
    "credentials": "credentials",
    "absolute": "not an absolute path",
}


def test_mount_problem_table() -> None:
    """Shared table (a copy): the host folders a candidate may and may not read."""
    for path, why in MOUNT_TABLE:
        got = ts.mount_problem(path, local=False, must_exist=False)
        if why is None:
            assert got is None, path
        else:
            assert got is not None and MOUNT_WORDS[why] in got, (path, got)
    assert ts.mount_problem(None) == "it is not an absolute path"  # type: ignore[arg-type]


def test_mount_problem_on_this_machine(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    folder = tmp_path / "models"
    folder.mkdir()
    assert ts.mount_problem(str(folder)) is None
    assert "does not exist" in (ts.mount_problem(str(tmp_path / "none")) or "")
    plain = tmp_path / "file"
    plain.write_text("x")
    assert "not a folder" in (ts.mount_problem(str(plain)) or "")
    assert ts.mount_problem(str(plain), must_exist=False) is None
    # a link into a credential folder is judged by where it leads
    secret = tmp_path / "home" / ".ssh"
    secret.mkdir(parents=True)
    (tmp_path / "innocent").symlink_to(secret)
    assert "credentials" in (ts.mount_problem(str(tmp_path / "innocent")) or "")
    # the home folder itself, as this machine spells it
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    assert "home folder" in (ts.mount_problem(str(tmp_path / "home")) or "")
    (tmp_path / "home" / "models").mkdir()
    assert ts.mount_problem(str(tmp_path / "home" / "models")) is None


def make_model(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "config.json").write_text("{}")
    (root / "model.safetensors").write_bytes(b"\0" * 8)
    return root


def test_check_model_folder_table(tmp_path: Path) -> None:
    """Shared table (a copy): a folder the container reads, and what is wrong with one that fails."""
    good = make_model(tmp_path / "good")
    assert ts.check_model_folder(str(good)) is None
    assert ts.check_model_folder(str(tmp_path / "none"))[0] == "local_model_missing"  # type: ignore[index]
    empty = tmp_path / "empty"
    empty.mkdir()
    assert ts.check_model_folder(str(empty))[0] == "local_model_no_config"  # type: ignore[index]
    # a link inside the folder is fine, also an absolute one that stays inside, and a loop
    (good / "alias.bin").symlink_to("model.safetensors")
    (good / "abs.bin").symlink_to(good / "model.safetensors")
    (good / "loop-a").symlink_to("loop-b")
    (good / "loop-b").symlink_to("loop-a")
    (good / "sub").mkdir()
    (good / "sublink").symlink_to("sub")
    assert ts.check_model_folder(str(good)) is None
    # a link that leaves the folder: a file, a folder, an absolute one, a Hugging Face snapshot
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "w.bin").write_text("x")
    for name, target in (
        ("rel.bin", "../outside/w.bin"),
        ("dir-link", "../outside"),
        ("abs.cfg", str(outside / "w.bin")),
    ):
        folder = make_model(tmp_path / f"esc-{name}")
        (folder / name).symlink_to(target)
        code, message = ts.check_model_folder(str(folder))  # type: ignore[misc]
        assert code == "local_model_symlink_escape" and name in message, name
    blobs = tmp_path / "hub" / "blobs"
    blobs.mkdir(parents=True)
    (blobs / "abc").write_text("{}")
    snap = tmp_path / "hub" / "snapshots" / "rev"
    snap.mkdir(parents=True)
    (snap / "config.json").symlink_to("../../blobs/abc")
    assert ts.check_model_folder(str(snap))[0] == "local_model_symlink_escape"  # type: ignore[index]
    # a string prefix is not a containment test: a sibling that starts with the same name
    sibling = tmp_path / "good-extra"
    sibling.mkdir()
    (sibling / "x").write_text("x")
    folder = make_model(tmp_path / "prefix")
    (folder / "x").symlink_to(tmp_path / "prefix-extra")
    (tmp_path / "prefix-extra").mkdir()
    assert ts.check_model_folder(str(folder))[0] == "local_model_symlink_escape"  # type: ignore[index]


def test_a_link_is_judged_by_the_path_the_container_sees(tmp_path: Path) -> None:
    """The mount path is the written one: an absolute link on the host's real path dangles there."""
    real = make_model(tmp_path / "srv" / "checkpoints" / "m")
    (tmp_path / "data").mkdir()
    mount = tmp_path / "data" / "models"
    mount.symlink_to(real)  # the written path is a link to the real folder
    assert ts.check_model_folder(str(mount)) is None
    # config.json links to the real path: inside on the host, dangling in the container
    (real / "config.json").unlink()
    (real / "config.json").symlink_to(real / "model.safetensors")
    code, message = ts.check_model_folder(str(mount))  # type: ignore[misc]
    assert code == "local_model_symlink_escape" and "config.json" in message
    assert "host path" in message
    # an absolute link under the mount path, and relative links that stay inside, are fine
    (real / "config.json").unlink()
    (real / "config.json").symlink_to(mount / "model.safetensors")
    assert ts.check_model_folder(str(mount)) is None
    (real / "config.json").unlink()
    (real / "config.json").symlink_to("model.safetensors")
    (real / "sub").mkdir()
    (real / "sub" / "up").symlink_to("../model.safetensors")
    assert ts.check_model_folder(str(mount)) is None
    # a relative link that climbs out of the mount and back in resolves on the host only
    (real / "sub" / "up").unlink()
    (real / "sub" / "up").symlink_to("../../m/model.safetensors")
    assert ts.check_model_folder(str(mount))[0] == "local_model_symlink_escape"  # type: ignore[index]
    # the same absolute link into the real path is fine when the folder is mounted by its real path
    (real / "sub" / "up").unlink()
    (real / "sub" / "up").symlink_to(real / "model.safetensors")
    assert ts.check_model_folder(str(real)) is None
    assert ts.check_model_folder(str(mount))[0] == "local_model_symlink_escape"  # type: ignore[index]


def test_a_model_folder_without_a_regular_config_is_refused_and_never_opened(tmp_path: Path) -> None:
    folder = make_model(tmp_path / "m")
    (folder / "config.json").unlink()
    (folder / "config.json").mkdir()
    assert ts.check_model_folder(str(folder))[0] == "local_model_not_regular"  # type: ignore[index]
    (folder / "config.json").rmdir()
    os.mkfifo(folder / "config.json")  # opening it would block this test for ever
    start = time.monotonic()
    got = ts.check_model_folder(str(folder))
    assert got is not None and got[0] == "local_model_not_regular"
    assert time.monotonic() - start < 5
    (folder / "config.json").unlink()
    (folder / "config.json").symlink_to("nothing")  # a dangling link is not a config either
    assert ts.check_model_folder(str(folder))[0] == "local_model_no_config"  # type: ignore[index]


def test_a_model_folder_inside_the_mounted_one_holds_the_config(tmp_path: Path) -> None:
    root = tmp_path / "models"
    make_model(root / "acme")
    (root / "config.json").unlink(missing_ok=True)
    assert ts.check_model_folder(str(root))[0] == "local_model_no_config"  # type: ignore[index]
    assert ts.check_model_folder(str(root), str(root / "acme")) is None
    assert ts.check_model_folder(str(root), str(root / "other"))[0] == "local_model_no_config"  # type: ignore[index]


def test_a_huge_or_deep_folder_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert (ts.MAX_ENTRIES, ts.MAX_DEPTH) == (20000, 12)
    folder = make_model(tmp_path / "m")
    for i in range(6):
        (folder / f"shard-{i}.bin").write_bytes(b"")
    monkeypatch.setattr(ts, "MAX_ENTRIES", 5)
    assert ts.check_model_folder(str(folder))[0] == "local_model_too_large"  # type: ignore[index]
    monkeypatch.setattr(ts, "MAX_ENTRIES", 20000)
    monkeypatch.setattr(ts, "MAX_DEPTH", 2)
    deep = make_model(tmp_path / "deep")
    (deep / "a" / "b").mkdir(parents=True)
    (deep / "a" / "b" / "w.bin").write_bytes(b"")
    assert ts.check_model_folder(str(deep))[0] == "local_model_too_large"  # type: ignore[index]


def test_a_name_read_from_disk_is_clipped_in_a_message(tmp_path: Path) -> None:
    clipped = ts.clip("a\x1b[31mb\nc" + "x" * 300)
    assert clipped.startswith("a[31mbcxx") and len(clipped) == 128
    folder = make_model(tmp_path / "m")
    (folder / ("evil\x1b[2J" + "n" * 200)).symlink_to("../elsewhere")
    code, message = ts.check_model_folder(str(folder))  # type: ignore[misc]
    assert code == "local_model_symlink_escape" and "\x1b" not in message
