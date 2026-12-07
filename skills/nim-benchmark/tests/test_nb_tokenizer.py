# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Tests for scripts/nb_tokenizer.py: which tokenizer values the load client can use."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import nb_tokenizer  # noqa: E402


def codes(errors: list[dict[str, str]]) -> list[str]:
    return [e["code"] for e in errors]


def test_hf_uri_is_refused() -> None:
    errors = nb_tokenizer.tokenizer_errors("hf://Qwen/Qwen3-32B", "docker")
    assert codes(errors) == ["bad_input"]
    assert "Qwen/Qwen3-32B" in errors[0]["fix"]
    assert "without hf://" in errors[0]["fix"]
    assert "nothing is rewritten silently" in errors[0]["fix"]


@pytest.mark.parametrize(
    "value",
    ["hf://org/model", "ngc://org/model", "s3://bucket/model", "https://example.com/tok", "file:///x"],
)
@pytest.mark.parametrize("client", ["docker", "local", "kubernetes"])
def test_every_uri_scheme_is_refused(value: str, client: str) -> None:
    errors = nb_tokenizer.tokenizer_errors(value, client)
    assert codes(errors) == ["bad_input"]
    assert errors[0]["message"] and errors[0]["fix"]


def test_a_scheme_other_than_hf_gets_the_generic_fix() -> None:
    errors = nb_tokenizer.tokenizer_errors("s3://bucket/model", "docker")
    assert "Hugging Face id" in errors[0]["fix"]
    assert "org/model" in errors[0]["fix"]


def test_revision_suffix_is_named_in_the_fix() -> None:
    errors = nb_tokenizer.tokenizer_errors("hf://org/model:abc123", "docker")
    assert codes(errors) == ["bad_input"]
    fix = errors[0]["fix"]
    assert "org/model" in fix and "revision" in fix
    assert "cannot pin" in fix


def test_an_odd_hf_uri_is_refused_without_echoing_it_in_the_fix() -> None:
    errors = nb_tokenizer.tokenizer_errors("hf://%%weird value%%", "docker")
    assert codes(errors) == ["bad_input"]
    assert "weird" not in errors[0]["fix"]


def test_hf_id_passes() -> None:
    for client in ("docker", "local", "kubernetes"):
        assert nb_tokenizer.tokenizer_errors("meta-llama/Llama-3.1-8B-Instruct", client) == []
    assert nb_tokenizer.tokenizer_errors("gpt2", "docker") == []
    assert nb_tokenizer.tokenizer_errors("tok", "docker") == []


def test_an_absolute_local_folder_with_the_local_client_passes(tmp_path: Path) -> None:
    assert nb_tokenizer.tokenizer_errors(str(tmp_path), "local") == []


def test_a_symlink_to_a_folder_passes_with_the_local_client(tmp_path: Path) -> None:
    (tmp_path / "real").mkdir()
    link = tmp_path / "link"
    link.symlink_to(tmp_path / "real", target_is_directory=True)
    assert nb_tokenizer.tokenizer_errors(str(link), "local") == []


@pytest.mark.parametrize("value", ["./tok", "../work/tok", "~/tok", "~"])
def test_a_relative_or_tilde_folder_is_refused_even_when_it_exists(
    value: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The local client runs `cd RUN_FOLDER && aiperf ...` and the shell does not expand a quoted ~,
    # so such a path would name another place there than here. The folder exists in this place.
    (tmp_path / "tok").mkdir()
    (tmp_path / "work" / "tok").mkdir(parents=True)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.chdir(tmp_path / "work")
    errors = nb_tokenizer.tokenizer_errors(value, "local")
    assert codes(errors) == ["tokenizer_not_found"]
    assert "absolute path" in errors[0]["fix"]
    assert "Hugging Face id" in errors[0]["fix"]


@pytest.mark.parametrize("value", ["", "-x", "--url=http://other"])
@pytest.mark.parametrize("client", ["docker", "local", "kubernetes"])
def test_an_empty_or_flag_like_value_is_refused(value: str, client: str) -> None:
    errors = nb_tokenizer.tokenizer_errors(value, client)
    assert codes(errors) == ["bad_input"]
    assert value not in errors[0]["message"] + errors[0]["fix"] or value == ""


@pytest.mark.parametrize("value", ["hf:Qwen/x", "hf:/org/x", "hf:", "HF://Org/Model", "ngc:org/x"])
def test_a_scheme_without_slashes_is_refused_too(value: str) -> None:
    assert codes(nb_tokenizer.tokenizer_errors(value, "docker")) == ["bad_input"]


def test_an_uppercase_hf_uri_names_the_plain_id() -> None:
    errors = nb_tokenizer.tokenizer_errors("HF://Org/Model", "docker")
    assert "Org/Model" in errors[0]["fix"] and "without hf://" in errors[0]["fix"]


def test_a_newline_after_the_repo_is_not_echoed_in_the_fix() -> None:
    errors = nb_tokenizer.tokenizer_errors("hf://org/model\n", "docker")
    assert codes(errors) == ["bad_input"]
    assert "\n" not in errors[0]["fix"]


@pytest.mark.parametrize("client", ["docker", "kubernetes"])
@pytest.mark.parametrize("prefix", ["/", "./", "~/", "../"])
def test_local_folder_with_docker_or_kubernetes_client_is_refused(
    client: str, prefix: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Refused whether or not the folder exists: the client cannot see a host folder.
    monkeypatch.setenv("HOME", str(tmp_path))
    value = str(tmp_path) if prefix == "/" else prefix + "tok"
    errors = nb_tokenizer.tokenizer_errors(value, client)
    assert codes(errors) == ["tokenizer_not_reachable"]
    assert "cannot see a host folder" in errors[0]["fix"]
    assert "Hugging Face id of the base model" in errors[0]["fix"]
    assert "--client local" in errors[0]["fix"]


def test_a_scheme_value_with_a_colon_only_is_not_a_host_path() -> None:
    # No folder check and no network: the colon is enough.
    assert codes(nb_tokenizer.tokenizer_errors("hf:Qwen/x", "local")) == ["bad_input"]


def test_missing_local_folder_is_refused(tmp_path: Path) -> None:
    errors = nb_tokenizer.tokenizer_errors(str(tmp_path / "nope"), "local")
    assert codes(errors) == ["tokenizer_not_found"]
    assert "Hugging Face id" in errors[0]["fix"]


def test_a_file_is_not_a_tokenizer_folder(tmp_path: Path) -> None:
    afile = tmp_path / "tokenizer.json"
    afile.write_text("{}")
    assert codes(nb_tokenizer.tokenizer_errors(str(afile), "local")) == ["tokenizer_not_found"]


def test_every_error_has_code_message_and_fix(tmp_path: Path) -> None:
    for value, client in (
        ("hf://a/b", "docker"),
        ("/x/y", "docker"),
        (str(tmp_path / "nope"), "local"),
        ("./tok", "local"),
        ("-x", "docker"),
    ):
        for err in nb_tokenizer.tokenizer_errors(value, client):
            assert set(err) == {"code", "message", "fix"}
            assert all(isinstance(v, str) and v for v in err.values())


def test_builtin_needs_no_id_and_marks_lengths_approximate() -> None:
    for client in ("docker", "local", "kubernetes"):
        assert nb_tokenizer.tokenizer_errors("builtin", client) == []
    assert nb_tokenizer.is_builtin("builtin") and not nb_tokenizer.is_builtin("org/model")
    assert not nb_tokenizer.is_builtin(None)


def test_a_bionemo_run_has_no_tokenizer_to_check() -> None:
    for value in ("", "-x", "hf://org/model", "/no/such/folder", "org/model"):
        assert nb_tokenizer.tokenizer_errors(value, "docker", family="bionemo") == []


@pytest.mark.parametrize("family", ["llm", "vlm", "embedding", "reranking"])
def test_the_other_families_keep_the_rules(family: str) -> None:
    assert codes(nb_tokenizer.tokenizer_errors("hf://org/model", "docker", family=family)) == ["bad_input"]
    assert codes(nb_tokenizer.tokenizer_errors("/some/folder", "docker", family=family)) == ["tokenizer_not_reachable"]
    assert nb_tokenizer.tokenizer_errors("org/model", "docker", family=family) == []
    assert codes(nb_tokenizer.tokenizer_errors("", "local", family=family)) == ["bad_input"]
