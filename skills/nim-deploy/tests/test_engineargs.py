# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""scripts/engineargs.py: the refusal tables for engine arguments and env, the pin and the checks
that tie a profile NAME, the arguments and the GPUs together. The refusal table is this skill's
own copy of the table nim-tune holds too (same rows, never imported across skills)."""

from __future__ import annotations

import engineargs as ea
import modelsource as ms
import pytest
from nd_render import ModelInputError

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
SHA = "0123456789abcdef0123456789abcdef01234567"
PINNED = ms.parse_source(f"hf://org/model:{SHA}")
FREE = ms.parse_source("hf://org/model")


def refused(args: list[str], confirm: bool = False, source: object = FREE) -> ModelInputError:
    with pytest.raises(ModelInputError) as raised:
        ea.check_engine_args(args, "vllm", confirm, source)
    return raised.value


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
        assert ea.normalise_flag(token) == expected, token


def test_refusal_table_arguments() -> None:
    """Shared table (a copy): every refused argument in the three spellings, the prefix row, the
    accepted rows and the credential row."""
    for name in REFUSED_ARGS:
        underscored = "--" + name[2:].replace("-", "_")
        for tokens in ([name, "v"], [f"{name}=v"], [underscored, "v"], [underscored.upper(), "v"]):
            assert refused(tokens).code == "engine_arg_refused", tokens
    assert set(ea.REFUSED_ARGS) - {"--ssl-", "--trust-remote-code"} == set(REFUSED_ARGS)
    for token in ("--ssl-keyfile", "--ssl-certfile=x", "--my-plugin-dir", "--plugins=a"):
        assert refused([token]).code == "engine_arg_refused", token
    assert refused(["--trust-remote"]).code == "engine_arg_refused"  # the prefix row
    assert refused(["--serv", "x"]).code == "engine_arg_refused"
    # a long option must equal its lower-case hyphen spelling (the NIM's parser is case sensitive)
    for token in ("--Max-Model-Len", "--MAX-MODEL-LEN=8192", "--Seed", "--max_model_len", "--Dtype=auto"):
        assert refused([token, "1"]).code == "engine_arg_refused", token
    # an abbreviation of --trust-remote-code is refused even with the yes and a pinned source
    for token in ("--trust-remote", "--trust-remote-co", "--tru", "--TRUST-REMOTE", "--Trust-Remote-Code"):
        assert refused([token], confirm=True, source=PINNED).code == "engine_arg_refused", token
    assert refused(["--hf-token=hf_" + "x" * 20]).code == "engine_arg_refused"  # the credential row
    for accepted in (["--no-trust-remote-code"], ["--hf", "x"], ["--seed", "3"]):
        ea.check_engine_args(accepted, "vllm", False, FREE)
    for flag in DOCUMENTED_ARGS:
        ea.check_engine_args([flag, "1"], "vllm", False, FREE)
    ea.check_engine_args(["-tp", "2", "-pp", "1"], "vllm", False, FREE)
    ea.check_engine_args([], "vllm", False, FREE)


def test_a_first_token_that_is_not_an_option_is_refused() -> None:
    error = refused(["org/model", "--max-model-len", "8192"])
    assert error.code == "engine_arg_refused" and "model_path" in str(error)


def test_the_underscore_spelling_of_an_option_is_refused() -> None:
    """Observed on a real start: the NIM's own parser rejects `--max_model_len` (unrecognized arguments, exit 2)."""
    error = refused(["--max_model_len", "8192"])
    assert error.code == "engine_arg_refused"
    assert "--max-model-len" in error.fix and "underscore" in str(error)
    assert refused(["--gpu_memory_utilization=0.5"]).code == "engine_arg_refused"
    ea.check_engine_args(["--max-model-len", "8192"], "vllm", False, FREE)


def test_capital_letters_in_a_long_option_are_refused_like_underscores() -> None:
    """The NIM's parser is case sensitive; a short flag is not touched."""
    for token in ("--Max-Model-Len", "--MAX-MODEL-LEN=8192"):
        error = refused([token, "8192"])
        assert error.code == "engine_arg_refused" and "capital" in str(error) and "--max-model-len" in error.fix
    ea.check_engine_args(["-tp", "2"], "vllm", False, FREE)


def test_the_code_loading_flag_gets_the_spelling_check_too() -> None:
    for token in ("--trust_remote_code", "--Trust-Remote-Code", "--TRUST-REMOTE-CODE"):
        assert refused([token], confirm=True, source=PINNED).code == "engine_arg_refused"
    ea.check_engine_args(["--trust-remote-code=true"], "vllm", True, PINNED)


def test_the_error_names_the_flag_but_never_a_value() -> None:
    error = refused(["--api-key=sk-secret-value-123456"])
    assert "sk-secret-value-123456" not in str(error) and "--api-key" in str(error)


def test_remote_code_needs_the_yes_and_a_pinned_commit() -> None:
    assert refused(["--trust-remote-code"]).code == "engine_arg_refused"
    assert refused(["--trust-remote-code"], confirm=True).code == "engine_arg_refused"  # no commit
    assert refused(["--trust-remote-code"], confirm=False, source=PINNED).code == "engine_arg_refused"
    ea.check_engine_args(["--trust-remote-code"], "vllm", True, PINNED)
    assert refused(["--trust-remote-code"], confirm=True, source=None).code == "engine_arg_refused"
    local = ms.parse_source("/data/models/m")
    assert refused(["--trust-remote-code"], confirm=True, source=local).code == "engine_arg_refused"


def test_refusal_table_env() -> None:
    for name in REFUSED_ENV:
        for spelled in (name, name.lower()):
            with pytest.raises(ModelInputError) as raised:
                ea.check_env({spelled: "x"}, "vllm", False, FREE)
            assert raised.value.code == "env_refused", spelled
    assert ea.REFUSED_ENV == frozenset(REFUSED_ENV)
    for name in ("NIM_MODEL_PATH", "NIM_SERVED_MODEL_NAME", "NIM_MAX_MODEL_LEN", "NIM_LOG_LEVEL"):
        ea.check_env({name: "x"}, "vllm", False, FREE)
    for name in ("HTTP_PROXY", "https_proxy", "No_Proxy", "ALL_PROXY"):
        ea.check_env({name: "http://proxy.example.com:3128"}, "vllm", False, FREE)  # a summary warning
    ea.check_env({}, "vllm", False, FREE)
    ea.check_env(None, "vllm", False, FREE)


def test_the_remote_code_variable_follows_the_code_loading_rule() -> None:
    with pytest.raises(ModelInputError) as raised:
        ea.check_env({"NIM_TRUST_CUSTOM_CODE": "true"}, "vllm", False, PINNED)
    assert raised.value.code == "env_refused"
    with pytest.raises(ModelInputError):
        ea.check_env({"NIM_TRUST_CUSTOM_CODE": "1"}, "vllm", True, FREE)  # no commit
    ea.check_env({"NIM_TRUST_CUSTOM_CODE": "true"}, "vllm", True, PINNED)
    ea.check_env({"NIM_TRUST_CUSTOM_CODE": "false"}, "vllm", False, FREE)


def test_the_review_lists_never_stay_silent() -> None:
    assert ea.unreviewed_args(
        ["--max-num-seqs", "64", "--swap-space", "4", "--swap_space=2", "-1", "--no-trust-remote-code"]
    ) == ["--swap-space", "--no-trust-remote-code"]
    assert ea.unreviewed_args(["--tensor-parallel-size=2", "-tp", "2"]) == []
    assert ea.env_unreviewed(
        {"NIM_MODEL_PATH": "x", "MY_FLAG": "1", "HTTPS_PROXY": "p", "NIM_LOG_LEVEL": "INFO"}
    ) == ["MY_FLAG"]
    assert ea.proxy_names({"https_proxy": "p", "A": "b", "NO_PROXY": "x"}) == ["NO_PROXY", "https_proxy"]


# --- the generated profile names (a copy of the shared table) ---------------------------------

PROFILE_TABLE: list[tuple[str, int, int, bool, str]] = [
    ("vllm", 1, 1, False, "vllm-tp1-pp1"),
    ("vllm", 1, 1, True, "vllm-tp1-pp1-feat_lora"),
    ("vllm", 2, 1, False, "vllm-tp2-pp1"),
    ("vllm", 8, 1, True, "vllm-tp8-pp1-feat_lora"),
    ("vllm", 4, 2, False, "vllm-tp4-pp2"),
]


def test_profile_name_layout() -> None:
    """A generated name parses to its tensor and pipeline parallel size and LoRA flag."""
    for _, tp, pp, lora, name in PROFILE_TABLE:
        assert ea.parse_profile_name(name) == (tp, pp, lora), name
    # a hash-suffixed public shape and a model-specific name parse too; an id or null does not
    assert ea.parse_profile_name("vllm-bf16-tp2-pp1") == (2, 1, False)
    assert ea.parse_profile_name("vllm-tp2-pp1-0123abcd") == (2, 1, False)
    assert ea.parse_profile_name("d655bc3a" + "0" * 56) is None
    assert ea.parse_profile_name(None) is None


# --- the pin -----------------------------------------------------------------------------------


def issues(inputs: dict, gpus: int | None, mode: str | None = None) -> list[str]:
    return [code for code, _, _ in ea.pin_issues(inputs, gpus, mode)]


def test_pin_flags_are_read_in_every_spelling_and_the_last_wins() -> None:
    assert ea.pin_from_args(["--tensor-parallel-size", "2"]) == {"tp": 2}
    assert ea.pin_from_args(["--tensor-parallel-size=4", "-pp", "1"]) == {"tp": 4, "pp": 1}
    assert ea.pin_from_args(["-tp", "2", "--tensor-parallel-size", "4"]) == {"tp": 4}
    assert ea.pin_from_args(["--tensor-parallel-size", "x"]) == {"tp": 0}
    assert ea.pin_from_args(["--max-num-seqs", "2"]) == {}
    assert ea.pin_from_env({"NIM_TENSOR_PARALLEL_SIZE": "2"}) == {"tp": 2}
    assert ea.strip_pin_args(["--tensor-parallel-size", "2", "--max-num-seqs", "8", "-pp=1"]) == [
        "--max-num-seqs",
        "8",
    ]
    assert ea.strip_flag(["--max-model-len=4096", "--dtype", "auto"], "--max-model-len") == (
        ["--dtype", "auto"],
        "4096",
    )


def test_the_effective_pin_first_match() -> None:
    pin = ea.engine_pin({"model_profile": "vllm-tp2-pp1-feat_lora"})
    assert (pin.mode, pin.via, pin.tp, pin.pp, pin.lora) == (
        "pinned", "env NIM_MODEL_PROFILE", 2, 1, True,
    )  # fmt: skip
    pin = ea.engine_pin({"extra_args": "--tensor-parallel-size 4"})
    assert (pin.mode, pin.via, pin.tp, pin.pp) == ("args", "engine_args", 4, 1)
    pin = ea.engine_pin({"env": {"NIM_TENSOR_PARALLEL_SIZE": "2"}})
    assert (pin.mode, pin.via, pin.tp) == ("args", "env", 2)
    pin = ea.engine_pin({"extra_args": "--tensor-parallel-size 4", "env": {"NIM_TENSOR_PARALLEL_SIZE": "2"}})
    assert pin.tp == 4  # arguments win over env
    assert ea.engine_pin({}).mode == "automatic"


@pytest.mark.parametrize(
    ("inputs", "gpus", "mode", "expected"),
    [
        # a NAME and the GPUs named
        ({"model_profile": "vllm-tp1-pp1"}, 1, "pinned", []),
        ({"model_profile": "vllm-tp2-pp1"}, 2, "pinned", []),
        ({"model_profile": "vllm-tp2-pp1"}, 1, "pinned", ["parallel_size_mismatch"]),
        ({"model_profile": "vllm-tp1-pp1"}, 2, None, ["parallel_size_mismatch"]),
        ({"model_profile": "vllm-tp2-pp1"}, None, "pinned", []),  # gpus=all is a summary warning
        # a NAME and an explicit argument must agree
        ({"model_profile": "vllm-tp1-pp1", "extra_args": "--tensor-parallel-size 2"}, 2, None,
         ["parallel_size_mismatch"]),
        ({"model_profile": "vllm-tp2-pp1", "extra_args": "--tensor-parallel-size=2"}, 2, None, []),
        ({"model_profile": "vllm-tp2-pp1", "extra_args": "-tp 1"}, 2, None, ["parallel_size_mismatch"]),
        # not generated: tp 3, pp 2
        ({"model_profile": "vllm-tp3-pp1"}, 3, "pinned", ["parallel_size_unsupported"]),
        ({"model_profile": "vllm-tp4-pp2"}, 8, "pinned", ["parallel_size_unsupported"]),
        # an id or a name of another shape skips the size checks
        ({"model_profile": "d655bc3a" + "0" * 56}, 4, "pinned", []),
        ({"model_profile": "custom"}, 4, "pinned", []),
        # mode args: the arguments are the pin
        ({"extra_args": "--tensor-parallel-size 2"}, 2, "args", []),
        ({"extra_args": "--tensor-parallel-size 2"}, 1, "args", ["parallel_size_mismatch"]),
        ({"env": {"NIM_TENSOR_PARALLEL_SIZE": "4"}}, 4, "args", []),
        ({"extra_args": "--tensor-parallel-size 3"}, 3, "args", ["parallel_size_unsupported"]),
        ({}, 1, "args", []),  # exactly one GPU implies TP 1
        ({}, 2, "args", ["engine_not_pinned"]),
        ({}, None, "args", ["engine_not_pinned"]),
        ({}, 2, None, ["engine_not_pinned"]),  # no hand-off: the same rules
        ({}, 1, None, []),
        ({}, 4, "automatic", []),
    ],
)
def test_pin_truth_table(inputs: dict, gpus: int | None, mode: str | None, expected: list[str]) -> None:
    assert issues(inputs, gpus, mode) == expected


def test_a_problem_carries_a_message_and_a_fix() -> None:
    for inputs, gpus in (({"model_profile": "vllm-tp2-pp1"}, 1), ({}, 4)):
        (code, message, fix), = ea.pin_issues(inputs, gpus, None)
        assert message and fix and code in ("parallel_size_mismatch", "engine_not_pinned")
    (_, _, fix), = ea.pin_issues({}, 4, None)
    assert "model_profile" in fix and "--tensor-parallel-size" in fix
    (_, _, fix), = ea.pin_issues({"model_profile": "vllm-tp2-pp1"}, 1, None)
    assert "the argument would win" in fix
