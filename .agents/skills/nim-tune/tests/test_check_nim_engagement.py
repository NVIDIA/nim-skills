# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Contract test for scripts/check_nim_engagement.py: one JSON object and a documented exit."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_nim_engagement.py"
# launch line as logged by vllm-model-free-nim 2.1.4 on the NIM Operator (2026-10-25)
LAUNCH = json.dumps(
    {
        "level": "INFO",
        "file_name": "lifecycle.py",
        "message": "Launching vLLM: vllm serve /opt/nim/.cache/tmp/nim_x   "
        "--tensor-parallel-size 2 --pipeline-parallel-size 1 --gpu-memory-utilization 0.92 "
        "--port 8001 --served-model-name qwen7b",
    }
)


def pod(args: list[str], env: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "metadata": {"uid": "u1"},
        "spec": {
            "containers": [
                {"image": "nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.4", "args": args, "env": env}
            ]
        },
        "status": {
            "phase": "Running",
            "containerStatuses": [{"imageID": "sha256:abc", "restartCount": 0}],
        },
    }


def check(
    tmp_path: Path, spec: dict[str, Any], log: str, *flags: str
) -> tuple[int, dict[str, Any]]:
    spec_file, log_file = tmp_path / "pod.json", tmp_path / "startup.log"
    spec_file.write_text(json.dumps(spec))
    log_file.write_text(log)
    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "k8s",
            "p1",
            "--spec-file",
            str(spec_file),
            "--log-file",
            str(log_file),
            *flags,
        ],
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        timeout=60,
        check=False,
    )
    out = json.loads(proc.stdout)
    assert set(out) == {"ok", "state", "next", "facts", "errors"}
    return proc.returncode, out


def test_arg_in_launch_line_is_engaged(tmp_path: Path) -> None:
    code, out = check(
        tmp_path,
        pod(["--tensor-parallel-size", "2"], []),
        "boot\n" + LAUNCH + "\n",
        "--arg",
        "--tensor-parallel-size 2",
    )
    assert code == 0 and out["state"] == "engaged" and out["next"] == "smoke_test"


def test_a_later_message_naming_vllm_serve_is_not_the_launch(tmp_path: Path) -> None:
    # NIM 2.1.6 prints this after startup; read as the launch line, every argument looked unused
    later = json.dumps(
        {
            "level": "INFO",
            "message": "Scale-out endpoints are disabled. Restart vllm serve with "
            "--enable-scale-out to enable them.",
        }
    )
    code, out = check(
        tmp_path,
        pod(["--tensor-parallel-size", "2"], []),
        "boot\n" + LAUNCH + "\n" + later + "\n",
        "--arg",
        "--tensor-parallel-size 2",
    )
    assert code == 0 and out["state"] == "engaged"
    assert out["facts"]["launch_line"].startswith("Launching vLLM")


SCALE_OUT = (
    "INFO 11-01 12:00:05 [api.py:10] Scale-out endpoints are disabled. Restart vllm serve with "
    "--enable-scale-out to enable them."
)


def test_a_prefix_before_the_launch_marker_is_still_the_launch(tmp_path: Path) -> None:
    # a text-format log: the marker is not at the start of the message
    log = (
        "[2026-11-01 12:00:00] INFO lifecycle.py: Launching vLLM: vllm serve /m "
        "--tensor-parallel-size 2\n" + SCALE_OUT + "\n"
    )
    code, out = check(
        tmp_path, pod(["--tensor-parallel-size", "2"], []), log, "--arg=--tensor-parallel-size 2"
    )
    assert code == 0 and out["state"] == "engaged"
    assert out["facts"]["launch_line"].startswith("Launching vLLM: vllm serve /m")


def test_a_sentence_naming_the_command_never_confirms_a_flag(tmp_path: Path) -> None:
    # no launch line at all: the words of the scale-out sentence must not be read as arguments
    code, out = check(
        tmp_path, pod(["--enable-scale-out"], []), "boot\n" + SCALE_OUT + "\n",
        "--arg=--enable-scale-out",
    )  # fmt: skip
    assert code == 3 and out["facts"]["launch_line"] is None
    assert "no_launch_line" in {e["code"] for e in out["errors"]}


def test_a_bare_command_after_a_restart_is_the_last_launch(tmp_path: Path) -> None:
    # docker logs keep every restart; the live engine runs the last command, marker or not
    first = json.dumps({"message": "Launching vLLM: vllm serve /m --max-num-seqs 64"})
    code, out = check(
        tmp_path, pod(["--max-num-seqs", "64"], []),
        first + "\nvllm serve /m --max-num-seqs 256\n", "--arg=--max-num-seqs 64",
    )  # fmt: skip
    assert code == 3 and out["state"] == "mismatch"


def test_any_entrypoint_after_the_launch_marker_is_the_launch(tmp_path: Path) -> None:
    # the marker says it is a launch, whatever command follows it
    for command in (
        "python3 -m vllm.entrypoints.openai.api_server --model /m",
        "sglang serve --model-path /m",
    ):
        line = json.dumps({"message": f"Launching vLLM: {command} --tensor-parallel-size 2"})
        code, out = check(
            tmp_path, pod(["--tensor-parallel-size", "2"], []), line + "\n" + SCALE_OUT,
            "--arg=--tensor-parallel-size 2",
        )  # fmt: skip
        assert code == 0 and out["state"] == "engaged", command


def test_require_launch_needs_a_real_launch_line(tmp_path: Path) -> None:
    # the check of a case with no settings, such as the untuned NIM
    code, out = check(tmp_path, pod([], []), LAUNCH + "\n" + SCALE_OUT, "--require-launch")
    assert code == 0 and out["state"] == "engaged"
    code, out = check(tmp_path, pod([], []), "boot\n" + SCALE_OUT, "--require-launch")
    assert code == 3 and out["state"] == "unconfirmed"
    assert "no_launch_line" in {e["code"] for e in out["errors"]}


def test_wrong_value_is_mismatch(tmp_path: Path) -> None:
    code, out = check(
        tmp_path,
        pod(["--tensor-parallel-size", "2"], []),
        LAUNCH,
        "--arg",
        "--tensor-parallel-size=4",
    )
    assert code == 3 and out["state"] == "mismatch"
    assert out["errors"][0]["code"] == "setting_mismatch"


def test_json_value_is_compared_by_content(tmp_path: Path) -> None:
    want = '{"method": "ngram", "num_speculative_tokens": 3}'
    for shown in (want, "'" + want + "'", "{'method': 'ngram', 'num_speculative_tokens': 3}"):
        line = json.dumps(
            {"message": f"Launching vLLM: vllm serve /m --speculative-config {shown}"}
        )
        code, out = check(
            tmp_path,
            pod(["--speculative-config", want], []),
            line,
            f"--arg=--speculative-config {want}",
        )
        assert code == 0 and out["state"] == "engaged", shown
    line = json.dumps(
        {
            "message": "Launching vLLM: vllm serve /m --speculative-config "
            '{"method": "ngram", "num_speculative_tokens": 5}'
        }
    )
    code, out = check(
        tmp_path,
        pod(["--speculative-config", want], []),
        line,
        f"--arg=--speculative-config {want}",
    )
    assert code == 3 and out["state"] == "mismatch"


def test_the_last_copy_of_a_repeated_flag_wins(tmp_path: Path) -> None:
    # the NIM appended its own value after the user's: the engine runs the last one
    line = json.dumps(
        {"message": "Launching vLLM: vllm serve /m --max-num-seqs 64 --max-num-seqs 256"}
    )
    code, out = check(tmp_path, pod(["--max-num-seqs", "64"], []), line, "--arg=--max-num-seqs 64")
    assert code == 3 and out["state"] == "mismatch"


def test_mapped_env_is_checked_in_launch_line(tmp_path: Path) -> None:
    env: list[dict[str, Any]] = [
        {"name": "NIM_KVCACHE_PERCENT", "value": "0.92"},
        {"name": "HF_TOKEN", "valueFrom": {"secretKeyRef": {}}},
    ]
    code, out = check(tmp_path, pod([], env), LAUNCH, "--env", "NIM_KVCACHE_PERCENT=0.92")
    assert code == 0, out
    assert out["facts"]["checks"][0]["engine"] == "--gpu-memory-utilization 0.92"


def test_clamped_env_is_mismatch(tmp_path: Path) -> None:
    env = [{"name": "NIM_KVCACHE_PERCENT", "value": "0.95"}]
    code, out = check(tmp_path, pod([], env), LAUNCH, "--env", "NIM_KVCACHE_PERCENT=0.95")
    assert code == 3 and out["state"] == "mismatch"


def test_unmapped_env_needs_engine_evidence(tmp_path: Path) -> None:
    env = [{"name": "NIM_ENABLE_KV_CACHE_REUSE", "value": "1"}]
    code, out = check(tmp_path, pod([], env), LAUNCH, "--env", "NIM_ENABLE_KV_CACHE_REUSE=1")
    assert code == 3 and out["state"] == "unconfirmed" and out["next"] == "find_engine_evidence"
    code, out = check(
        tmp_path,
        pod([], env),
        LAUNCH + "\nprefix caching enabled\n",
        "--env",
        "NIM_ENABLE_KV_CACHE_REUSE=1",
        "--log-pattern",
        "prefix caching enabled",
    )
    assert code == 0, out


def test_no_launch_line_is_unconfirmed(tmp_path: Path) -> None:
    code, out = check(
        tmp_path,
        pod(["--tensor-parallel-size", "2"], []),
        "still downloading\n",
        "--arg",
        "--tensor-parallel-size 2",
    )
    assert code == 3 and "no_launch_line" in {e["code"] for e in out["errors"]}


def test_secret_values_are_redacted(tmp_path: Path) -> None:
    env = [{"name": "NGC_API_KEY", "value": "nvapi-secret"}]
    code, out = check(tmp_path, pod([], env), LAUNCH, "--env", "NGC_API_KEY=nvapi-secret")
    assert code == 3
    assert "nvapi-secret" not in json.dumps(out)


def test_k8s_without_context_is_bad_input() -> None:
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "k8s", "p1", "--arg", "--tensor-parallel-size 2"],
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        timeout=60,
        check=False,
    )
    assert proc.returncode == 2
    assert json.loads(proc.stdout)["errors"][0]["code"] == "unpinned_kubectl"


def test_usage_error_is_contract_json() -> None:
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "podman", "p1"],
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        timeout=60,
        check=False,
    )
    assert proc.returncode == 2
    assert json.loads(proc.stdout)["errors"][0]["code"] == "bad_usage"


def test_only_the_selected_container_is_read(tmp_path: Path) -> None:
    spec = pod(["--max-num-seqs", "64"], [])
    side = {"name": "sidecar", "image": "busybox", "args": ["--max-num-seqs", "256"], "env": []}
    spec["spec"]["containers"][0]["name"] = "nim"
    spec["spec"]["containers"].insert(0, side)
    line = json.dumps({"message": "Launching vLLM: vllm serve /m --max-num-seqs 64"})
    code, out = check(tmp_path, spec, line, "--container", "nim", "--arg=--max-num-seqs 64")
    assert code == 0 and out["facts"]["identity"]["image"].startswith("nvcr.io/nim")


def test_the_last_launch_wins(tmp_path: Path) -> None:
    first = json.dumps({"message": "Launching vLLM: vllm serve /m --max-num-seqs 64"})
    later = json.dumps({"message": "Launching vLLM: vllm serve /m --max-num-seqs 256"})
    code, out = check(
        tmp_path, pod(["--max-num-seqs", "64"], []), first + "\n" + later, "--arg=--max-num-seqs 64"
    )
    assert code == 3 and out["state"] == "mismatch"  # the engine now runs the later value


def test_engine_fallbacks_are_reported(tmp_path: Path) -> None:
    line = json.dumps({"message": "Launching vLLM: vllm serve /m --max-num-seqs 64"})
    warn = (
        "(APIServer pid=1) WARNING 10-26 19:22:30 [vllm.py:716] Model Runner V2 does not yet "
        "support speculative method 'ngram'; using the V1 model runner instead."
    )
    code, out = check(
        tmp_path, pod(["--max-num-seqs", "64"], []), line + "\n" + warn, "--arg=--max-num-seqs 64"
    )
    assert code == 0
    assert out["facts"]["engine_fallbacks"] == [warn.split("] ", 1)[1]]


def test_mask_uses_the_shared_secret_name_pattern() -> None:
    import importlib.util

    spec = importlib.util.spec_from_file_location("check_nim_engagement", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert not hasattr(mod, "SECRET_HINTS")  # one definition of "secret name", in targets.py
    for key in ("HF_TOKEN", "NGC_API_KEY", "DB_PASSWORD", "NIM_API_AUTH", "MY_PASSWD"):
        assert mod.mask(key, "value") == "<redacted>", key
    for key in ("NIM_MAX_NUM_BATCHED_TOKENS", "NIM_TOKENIZER", "NIM_AUTHOR"):
        assert mod.mask(key, "value") == "value", key
    assert mod.mask("HF_TOKEN", None) is None
