# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The model source grammar, the anonymous Hugging Face reads and the folder reads of the
model-free command (scripts/mf_source.py). Every request goes to a local fake server; no folder
outside tmp_path is read."""

from __future__ import annotations

import os
import socket
import stat
import threading
from pathlib import Path
from typing import Any

import mf_source as mfs
import ns_common as ns
import pytest
from ns_testkit import fixture_json, hf_config_path, hf_root, hf_routes, serve

QWEN = "Qwen/Qwen3-0.6B"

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

# The one by-design difference: select also takes a bare ORG/NAME[:REVISION] as Hugging Face
# (the shared table refuses it with the reason `bare`); a relative path stays refused.
BARE_ACCEPTED = [
    ("Qwen/Qwen3-0.6B", "hf"),
    ("org/model:main", "hf"),
]

# nim-select's own detail cases: the canonical string, the repository and the revision of each
# accepted form, and more refused values.
ACCEPTED = [
    ("hf://Qwen/Qwen3-0.6B", "hf", "hf://Qwen/Qwen3-0.6B", "Qwen/Qwen3-0.6B", None),
    ("hf://Qwen/Qwen3-8B:main", "hf", "hf://Qwen/Qwen3-8B:main", "Qwen/Qwen3-8B", "main"),
    ("Qwen/Qwen3-8B", "hf", "hf://Qwen/Qwen3-8B", "Qwen/Qwen3-8B", None),
    ("Qwen/Qwen3-8B:abc.1", "hf", "hf://Qwen/Qwen3-8B:abc.1", "Qwen/Qwen3-8B", "abc.1"),
    ("hf://a/b:" + "0" * 40, "hf", "hf://a/b:" + "0" * 40, "a/b", "0" * 40),
    ("/data/models/acme-7b", "local", "/data/models/acme-7b", None, None),
    ("/data/m+x/m.1", "local", "/data/m+x/m.1", None, None),
    ("ngc://acme/team/llama-ft:v2", "ngc", "ngc://acme/team/llama-ft:v2", "acme/team/llama-ft", "v2"),
    ("ngc://acme/llama-ft:1.0", "ngc", "ngc://acme/llama-ft:1.0", "acme/llama-ft", "1.0"),
    ("s3://bucket/path/to/model", "s3", "s3://bucket/path/to/model", "bucket/path/to/model", None),
    ("gs://bucket/model", "gs", "gs://bucket/model", "bucket/model", None),
    ("modelscope://LLM/x-1:r1", "modelscope", "modelscope://LLM/x-1:r1", "LLM/x-1", "r1"),
]
REFUSED = [
    "",
    " hf://a/b",
    "hf://a/b ",
    "-x",
    "--model",
    "hf://a",
    "hf://a/b/c",
    "hf://a/b:",
    "hf://a/b:-x",
    "hf://a/b?file=x.bin",
    "hf://a/b?x=1",
    "hf://a/b#frag",
    "hf://a/b@main",
    "hf://a%2fb/c",
    "hf://a\\b/c",
    "hf://a b/c",
    "hf://a/b\n",
    "hf://../b",
    "hf://a/..",
    "hf://a/b.",
    "hf://.a/b",
    "hf://" + "a" * 97 + "/b",
    "file:///data/x",
    "local:///data/m",
    "http://huggingface.co/a/b",
    "https://huggingface.co/a/b",
    "ssh://host/path",
    "HF://a/b",
    "./x",
    "../x",
    "~/x",
    "x/y/z",
    "a/b/c:d",
    "ngc://acme/llama",
    "ngc://acme/llama:",
    "ngc://a/b/c/d:1",
    "s3://bucket",
    "s3://bucket/",
    "s3://bucket/../x",
    "gs://bucket//x",
    "/",
    "/data/../etc",
    "/data/models/",
    "/data//models",
    "/data/./m",
    "/data/mod els",
    "/data/mod:els",
    "/data/mod,els",
    "/data/mod=els",
    "/data/mod$els",
    "/data/mod'els",
    "/data/.hidden",
    "/data/modèle",
    "/data/m\u202eodel",
    "/data/\u200bm",
    "/opt/nim",
    "/opt/nim/models/m",
    "/workspace/m",
    "/usr/share/m",
    "/etc/m",
    "/home/nim/m",
    "/dev/shm/m",
    "/proc/1/m",
    "/root/m",
    "/data/" + "a" * 129,
    "/" + "/".join(["a"] * 300),
]


def test_parse_source_forms() -> None:
    """Every accepted form gives its kind, its canonical `NIM_MODEL_PATH` string, the repository
    (or None for a folder) and the revision named in the source."""
    for text, kind, uri, repo, revision in ACCEPTED:
        got = mfs.parse_source(text)
        assert (got.kind, got.uri, got.repo, got.revision) == (kind, uri, repo, revision), text
        assert got.raw == text


def test_source_grammar_table() -> None:
    """Shared table (a copy of the one in nim-tune): every row is accepted with its kind or
    refused, except the bare ORG/NAME rows, which select accepts (BARE_ACCEPTED)."""
    bare = {text for text, _ in BARE_ACCEPTED}
    for value, kind, reason in SOURCE_TABLE:
        if value in bare:
            assert reason == "bare", value
            continue
        if kind is None:
            with pytest.raises(ns.ScriptError) as info:
                mfs.parse_source(value)
            assert info.value.code == "model_source_invalid", value[:40]
        else:
            assert mfs.parse_source(value).kind == kind, value[:40]
    for value, kind in BARE_ACCEPTED:
        assert mfs.parse_source(value).kind == kind, value


@pytest.mark.parametrize("text", REFUSED)
def test_parse_source_refuses(text: str) -> None:
    with pytest.raises(ns.ScriptError) as info:
        mfs.parse_source(text)
    assert (info.value.code, info.value.exit_code) == ("model_source_invalid", ns.EXIT_INPUT)
    assert info.value.fix


def test_a_non_string_source_is_refused() -> None:
    with pytest.raises(ns.ScriptError) as info:
        mfs.parse_source(None)  # type: ignore[arg-type]
    assert info.value.code == "model_source_invalid"


def test_bare_value_that_exists_as_a_relative_path_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "acme" / "model").mkdir(parents=True)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ns.ScriptError) as info:
        mfs.parse_source("acme/model")
    assert (info.value.code, info.value.exit_code) == ("model_source_relative_path", 2)
    assert "absolute path" in info.value.fix
    # the explicit form is still a Hugging Face id, and a bare value that is no path is accepted
    assert mfs.parse_source("hf://acme/model").kind == "hf"
    assert mfs.parse_source("other/model").uri == "hf://other/model"


def test_derived_served_name_and_tokenizer_hint() -> None:
    cases = {
        "hf://Qwen/Qwen3-8B:main": ("Qwen/Qwen3-8B", "Qwen/Qwen3-8B"),
        "modelscope://LLM/x-1:r1": ("LLM/x-1", None),
        "ngc://acme/team/llama-ft:v2": ("acme/llama-ft", None),
        "s3://bucket/a/b/c": ("b/c", None),
        "gs://bucket/model": ("bucket/model", None),
        "/data/models/acme-7b": ("acme-7b", None),
        "/data/models/a+b": ("a-b", None),
    }
    for text, (served, hint) in cases.items():
        src = mfs.parse_source(text)
        assert mfs.served_name_default(src) == served, text
        assert mfs.tokenizer_hint(src) == hint, text
        assert ":" not in (mfs.served_name_default(src) or "")


def test_credentials_are_names_only() -> None:
    names = {
        "hf://a/b": [],
        "/data/m": [],
        "ngc://a/b:1": ["NGC_API_KEY"],
        "s3://b/k": ["AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"],
        "gs://b/k": ["GOOGLE_APPLICATION_CREDENTIALS"],
        "modelscope://a/b": ["MODELSCOPE_API_TOKEN"],
    }
    for text, expected in names.items():
        assert mfs.credentials_for(mfs.parse_source(text)) == expected


@pytest.mark.parametrize(
    ("name", "ok"),
    [("Qwen/Qwen3-8B", True), ("/models/x", True), ("a" * 128, True), ("a" * 129, False),
     ("a:b", False), (".x", False), ("-x", False), ("a b", False), ("", False)],
)  # fmt: skip
def test_served_name_override_grammar(name: str, ok: bool) -> None:
    if ok:
        assert mfs.check_served_name(name) == name
    else:
        with pytest.raises(ns.ScriptError) as info:
            mfs.check_served_name(name)
        assert info.value.code == "bad_input"


def test_clip_and_shown_never_pass_a_sentence() -> None:
    assert mfs.clip("a\x00b\x1b[31m\nc" + "x" * 300).count("\x1b") == 0
    assert len(mfs.clip("x" * 500)) <= 128
    assert mfs.shown("qwen3") == "qwen3"
    assert mfs.shown("a sentence with spaces") == "unrecognized"
    assert mfs.shown("a" * 65) == "unrecognized"
    assert mfs.shown(7) == "unrecognized"


# --- the Hub ----------------------------------------------------------------------------------


def hub(routes: dict[str, Any], monkeypatch: pytest.MonkeyPatch):  # type: ignore[no-untyped-def]
    return serve(routes)


def test_hub_urls_are_fixed_and_carry_no_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    """The two routes, `?blobs=true` on the first; fixed headers; never an Authorization header,
    even with a token in the environment."""
    monkeypatch.setenv("HF_TOKEN", "hf_FAKE_not_a_token")
    monkeypatch.setenv("HUGGING_FACE_HUB_TOKEN", "hf_FAKE_not_a_token")
    with serve(hf_routes(QWEN)) as fake:
        monkeypatch.setattr(mfs, "HF_BASE", hf_root(fake))
        model = mfs.HubClient().fetch(mfs.parse_source(f"hf://{QWEN}"))
        assert fake.requests == [f"/api/models/{QWEN}?blobs=true", hf_config_path(QWEN)]
        assert model.repo == QWEN and model.config is not None
        for headers in fake.headers:
            lowered = {k.lower(): v for k, v in headers.items()}
            assert "authorization" not in lowered and "cookie" not in lowered
            assert lowered["user-agent"] == "nim-select/0.1"
            assert lowered["accept"] == "application/json"
        revision = mfs.parse_source(f"hf://{QWEN}:abc123")
        fake.requests.clear()
        with pytest.raises(ns.ScriptError):  # the revision routes are not served here
            mfs.HubClient().fetch(revision)
        assert fake.requests == [f"/api/models/{QWEN}/revision/abc123?blobs=true"]


def test_the_model_record_is_checked_field_by_field(monkeypatch: pytest.MonkeyPatch) -> None:
    hostile = {
        "id": "x y",
        "sha": "not-a-sha",
        "gated": "manual",
        "siblings": [
            {"rfilename": "model.safetensors", "size": 12},
            {"rfilename": "a\x00b", "size": 1},
            {"rfilename": 7, "size": 1},
            "junk",
            {"rfilename": "big.bin", "size": "12"},
            {"rfilename": "x" * 300, "size": 1},
        ],
        "safetensors": {"parameters": {"BF16": 10, "F32": "x", "U8": True, "I8": -4}},
    }
    with serve({"/api/models/a/b": (200, hostile), "/a/b/raw/main/config.json": (200, {"x": 1})}) as fake:
        monkeypatch.setattr(mfs, "HF_BASE", hf_root(fake))
        model = mfs.HubClient().fetch(mfs.parse_source("hf://a/b"))
    assert model.repo == "a/b" and model.sha is None and model.gated is True
    assert [s["rfilename"] for s in model.siblings] == ["model.safetensors", "big.bin"]
    assert model.siblings[1]["size"] is None
    assert model.parameters == {"BF16": 10}


def test_hub_status_mapping(monkeypatch: pytest.MonkeyPatch) -> None:
    info = fixture_json("hf", "Qwen__Qwen3-0.6B.info.json")
    cases = [
        (401, {"error": "Invalid username or password."}, "hf_not_found_or_private", 3),
        (404, {"error": "Repository not found"}, "hf_not_found_or_private", 3),
        (403, {"error": "x"}, "hf_not_found_or_private", 3),
        (404, {"error": "Invalid rev id: nope"}, "hf_bad_revision", 3),
        (429, {"error": "slow down"}, "hf_rate_limited", 4),
        (500, {"error": "boom"}, "hf_http_error", 4),
        (503, "<html>", "hf_http_error", 4),
        (200, "<html>not json</html>", "hf_bad_response", 4),
        (200, "[1, 2]", "hf_bad_response", 4),
        (200, '{"siblings": [], "x": NaN}', "hf_bad_response", 4),
    ]
    for status, body, code, exit_code in cases:
        with serve({"*": (status, body)}) as fake:
            monkeypatch.setattr(mfs, "HF_BASE", hf_root(fake))
            with pytest.raises(ns.ScriptError) as raised:
                mfs.HubClient().fetch(mfs.parse_source(f"hf://{QWEN}"))
        assert (raised.value.code, raised.value.exit_code) == (code, exit_code), (status, body)
        assert raised.value.fix
    # a model record, then a config.json that is a 401 (gated), a 404, or not JSON
    non_finite = ((200, '{"x": NaN}'), "non_finite")
    for answer, problem in (((401, "x"), "gated"), ((404, "x"), "missing"), ((200, "<b>"), "not_json"), non_finite):
        routes = {f"/api/models/{QWEN}": (200, info), hf_config_path(QWEN): answer}
        with serve(routes) as fake:
            monkeypatch.setattr(mfs, "HF_BASE", hf_root(fake))
            model = mfs.HubClient().fetch(mfs.parse_source(f"hf://{QWEN}"))
        assert model.config is None and model.config_problem == problem


def test_hub_timeout_and_unreachable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(mfs, "TIMEOUT", 0.2)
    with serve({"*": (200, {})}, slow={f"/api/models/{QWEN}": 1.5}) as fake:
        monkeypatch.setattr(mfs, "HF_BASE", hf_root(fake))
        with pytest.raises(ns.ScriptError) as raised:
            mfs.HubClient().fetch(mfs.parse_source(f"hf://{QWEN}"))
    assert (raised.value.code, raised.value.exit_code) == ("hf_unreachable", 4)
    monkeypatch.setattr(mfs, "HF_BASE", "http://127.0.0.1:9")
    with pytest.raises(ns.ScriptError) as closed:
        mfs.HubClient().fetch(mfs.parse_source(f"hf://{QWEN}"))
    assert closed.value.code == "hf_unreachable"


def test_a_huge_answer_is_refused_not_read(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(mfs, "INFO_CAP", 100)
    with serve({"*": (200, {"id": "x" * 400})}) as fake:
        monkeypatch.setattr(mfs, "HF_BASE", hf_root(fake))
        with pytest.raises(ns.ScriptError) as raised:
            mfs.HubClient().fetch(mfs.parse_source(f"hf://{QWEN}"))
    assert raised.value.code == "hf_bad_response" and "larger than" in raised.value.message


def test_lowercase_id_is_canonicalized_in_one_hop(monkeypatch: pytest.MonkeyPatch) -> None:
    """A differently cased id answers a 307 to the canonical spelling on the same host: it is
    followed once, with the same fixed headers, and the model carries the canonical id."""
    canonical = hf_routes(QWEN)
    routes = {
        "/api/models/qwen/qwen3-0.6b?blobs=true": (307, f"/api/models/{QWEN}?blobs=true"),
        **canonical,
    }
    with serve(routes) as fake:
        monkeypatch.setattr(mfs, "HF_BASE", hf_root(fake))
        model = mfs.HubClient().fetch(mfs.parse_source("hf://qwen/qwen3-0.6b"))
        # an absolute Location on the same origin is accepted too
        routes["/api/models/qwen/qwen3-0.6b?blobs=true"] = (307, f"{hf_root(fake)}/api/models/{QWEN}?blobs=true")
        again = mfs.HubClient().fetch(mfs.parse_source("hf://qwen/qwen3-0.6b"))
    assert model.repo == QWEN and model.corrected_from == "qwen/qwen3-0.6b" and model.config
    assert again.repo == QWEN
    assert all("authorization" not in {k.lower() for k in h} for h in fake.headers)


def test_second_redirect_hop_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    routes = {
        "/api/models/qwen/qwen3-0.6b?blobs=true": (307, f"/api/models/{QWEN}?blobs=true"),
        f"/api/models/{QWEN}?blobs=true": (307, f"/api/models/{QWEN}?blobs=true"),
    }
    with serve(routes) as fake:
        monkeypatch.setattr(mfs, "HF_BASE", hf_root(fake))
        with pytest.raises(ns.ScriptError) as raised:
            mfs.HubClient().fetch(mfs.parse_source("hf://qwen/qwen3-0.6b"))
    assert raised.value.code == "hf_bad_response" and "second redirect" in raised.value.message
    assert len(fake.requests) == 2


@pytest.mark.parametrize(
    "location",
    [
        "/api/models/Qwen/Qwen3-0.6B/other?blobs=true",  # another path shape
        "/Qwen/Qwen3-0.6B/resolve/main/config.json",
        "/api/datasets/Qwen/Qwen3-0.6B",
        "//evil.example/api/models/Qwen/Qwen3-0.6B",
        "/api/models/Qwen/Qwen3-0.6B/revision/other",  # another revision
        "/api/models/../x/y",
        "/api/models/Qwen/Q%65n",
        "relative/path",
        "",
    ],
)
def test_a_redirect_to_another_route_is_refused(monkeypatch: pytest.MonkeyPatch, location: str) -> None:
    with serve({"*": (307, location)}) as fake:
        monkeypatch.setattr(mfs, "HF_BASE", hf_root(fake))
        with pytest.raises(ns.ScriptError) as raised:
            mfs.HubClient().fetch(mfs.parse_source("hf://qwen/qwen3-0.6b"))
    assert (raised.value.code, raised.value.exit_code) == ("hf_bad_response", 4)
    assert len(fake.requests) == 1  # no second request was made


def test_redirect_to_another_host_is_not_requested(monkeypatch: pytest.MonkeyPatch) -> None:
    with serve({}) as elsewhere:
        target = hf_root(elsewhere) + "/api/models/Qwen/Qwen3-0.6B"
        with serve({"*": (307, target)}) as first:
            monkeypatch.setattr(mfs, "HF_BASE", hf_root(first))
            with pytest.raises(ns.ScriptError) as raised:
                mfs.HubClient().fetch(mfs.parse_source("hf://qwen/qwen3-0.6b"))
    assert raised.value.code == "hf_bad_response"
    assert elsewhere.requests == []


# --- a folder on this machine -----------------------------------------------------------------


def make_model(folder: Path, files: dict[str, int], config: Any = None) -> Path:
    """A model folder with sparse files of the sizes given and a config.json."""
    folder.mkdir(parents=True, exist_ok=True)
    for name, size in files.items():
        with open(folder / name, "wb") as handle:
            handle.truncate(size)
    if config is not None:
        import json

        (folder / "config.json").write_text(json.dumps(config), encoding="utf-8")
    return folder


def test_read_local_sizes_and_config(tmp_path: Path) -> None:
    config = fixture_json("hf", "Qwen__Qwen3-0.6B.config.json")
    folder = make_model(
        tmp_path / "m", {"model-00001-of-00002.safetensors": 1000, "model-00002-of-00002.safetensors": 500, "tokenizer.json": 7}, config
    )
    (folder / "sub").mkdir()
    (folder / "sub" / "extra.bin").write_bytes(b"x" * 5)
    local = mfs.read_local(str(folder))
    sizes = {s["rfilename"]: s["size"] for s in local.siblings}
    assert sizes["model-00001-of-00002.safetensors"] == 1000 and "sub" not in sizes
    assert local.config == config and local.config_problem is None
    assert local.stats.files == 5 and local.index_total_size is None
    assert local.path == os.path.realpath(folder)


def test_read_local_missing_and_not_a_folder(tmp_path: Path) -> None:
    for path in (str(tmp_path / "nope"), str(make_model(tmp_path / "f", {}) / "config.json")):
        with pytest.raises(ns.ScriptError) as info:
            mfs.read_local(path)
        assert (info.value.code, info.value.exit_code) == ("local_path_not_found", 3)
    (tmp_path / "file").write_text("x")
    with pytest.raises(ns.ScriptError) as info:
        mfs.read_local(str(tmp_path / "file"))
    assert info.value.code == "local_path_not_found"


@pytest.mark.skipif(os.geteuid() == 0, reason="root reads any folder")
def test_read_local_unreadable(tmp_path: Path) -> None:
    folder = make_model(tmp_path / "m", {"model.safetensors": 1}, {"a": 1})
    folder.chmod(0)
    try:
        with pytest.raises(ns.ScriptError) as info:
            mfs.read_local(str(folder))
        assert (info.value.code, info.value.exit_code) == ("local_path_unreadable", 3)
    finally:
        folder.chmod(0o700)


def test_read_local_symlink_escape(tmp_path: Path) -> None:
    """A Hugging Face cache snapshot folder holds relative links into `../../blobs/`: a container
    that mounts only the folder cannot read them."""
    blobs = tmp_path / "blobs"
    blobs.mkdir()
    (blobs / "abc").write_text('{"num_hidden_layers": 2}')
    snapshot = tmp_path / "snapshots" / "rev"
    snapshot.mkdir(parents=True)
    (snapshot / "config.json").symlink_to("../../blobs/abc")
    with pytest.raises(ns.ScriptError) as info:
        mfs.read_local(str(snapshot))
    assert (info.value.code, info.value.exit_code) == ("local_path_symlink_escape", 3)
    assert "real files" in info.value.fix


def test_read_local_links_inside_the_folder_are_fine(tmp_path: Path) -> None:
    folder = make_model(tmp_path / "m", {"real.safetensors": 10}, {"a": 1})
    (folder / "link.safetensors").symlink_to("real.safetensors")
    (folder / "inner").mkdir()
    (folder / "dirlink").symlink_to("inner")  # a directory link is counted, never walked
    local = mfs.read_local(str(folder))
    assert {s["rfilename"] for s in local.siblings} >= {"real.safetensors", "link.safetensors"}


def test_a_link_loop_or_a_directory_link_out_is_not_followed(tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    (outside / "deep").mkdir(parents=True)
    folder = make_model(tmp_path / "m", {"w.safetensors": 1}, {"a": 1})
    (folder / "loop").symlink_to(".")  # points at the folder itself: inside
    assert mfs.read_local(str(folder)).stats.files == 2
    (folder / "out").symlink_to(outside)  # points out
    with pytest.raises(ns.ScriptError) as info:
        mfs.read_local(str(folder))
    assert info.value.code == "local_path_symlink_escape"


def test_a_string_prefix_is_not_the_folder(tmp_path: Path) -> None:
    """`/data/m` and `/data/m-evil` share a string prefix: a link to the second leaves the first."""
    folder = make_model(tmp_path / "m", {"w.safetensors": 1}, {"a": 1})
    sibling = make_model(tmp_path / "m-evil", {"x": 1})
    (folder / "x").symlink_to(sibling / "x")
    with pytest.raises(ns.ScriptError) as info:
        mfs.read_local(str(folder))
    assert info.value.code == "local_path_symlink_escape"


def test_read_local_config_cap(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    folder = make_model(tmp_path / "m", {"w.safetensors": 1})
    (folder / "config.json").write_text('{"x": "' + "a" * 200 + '"}')
    monkeypatch.setattr(mfs, "CONFIG_CAP", 100)
    with pytest.raises(ns.ScriptError) as info:
        mfs.read_local(str(folder))
    assert (info.value.code, info.value.exit_code) == ("local_path_too_large", 3)


def test_read_local_not_json(tmp_path: Path) -> None:
    """A config.json that is not JSON is not an error: the weights are sized alone, and the
    message names the file and the line, never the content."""
    folder = make_model(tmp_path / "m", {"w.safetensors": 1})
    (folder / "config.json").write_text('{"a": 1,\nSECRET-CONTENT')
    local = mfs.read_local(str(folder))
    assert local.config is None and local.config_problem == "not_json"
    assert local.config_detail == "config.json:2: not valid JSON"
    assert "SECRET" not in str(local.config_detail)
    (folder / "config.json").write_text("[1]")
    assert mfs.read_local(str(folder)).config_problem == "not_json"
    for text in ('{"x": NaN}', '{"x": -Infinity}', '{"x": 1e999999}'):
        (folder / "config.json").write_text(text)
        local = mfs.read_local(str(folder))
        assert local.config is None and local.config_problem == "non_finite", text
        assert local.config_detail == "config.json: has a number that is not finite"


def test_read_local_without_config(tmp_path: Path) -> None:
    folder = make_model(tmp_path / "m", {"w.safetensors": 1})
    local = mfs.read_local(str(folder))
    assert local.config is None and local.config_problem == "missing"


def test_read_local_index_total_size_fallback(tmp_path: Path) -> None:
    folder = make_model(tmp_path / "m", {}, {"a": 1})
    (folder / "model.safetensors.index.json").write_text('{"metadata": {"total_size": 123456}}')
    assert mfs.read_local(str(folder)).index_total_size == 123456
    (folder / "model.safetensors.index.json").write_text('{"metadata": {"total_size": "big"}}')
    assert mfs.read_local(str(folder)).index_total_size is None
    (folder / "model.safetensors.index.json").write_text("not json")
    assert mfs.read_local(str(folder)).index_total_size is None


def test_read_local_index_shard_names(tmp_path: Path) -> None:
    folder = make_model(tmp_path / "m", {}, {"a": 1})
    index = folder / "model.safetensors.index.json"
    index.write_text('{"weight_map": {"a": "s-1.safetensors", "b": "s-2.safetensors", "c": "s-1.safetensors"}}')
    assert mfs.read_local(str(folder)).index_shards == ["s-1.safetensors", "s-2.safetensors"]
    index.write_text('{"weight_map": {"a": "s-1.safetensors", "b": 7}}')  # a value that is no name is a missing shard
    assert mfs.read_local(str(folder)).index_shards == ["", "s-1.safetensors"]
    for text in ('{"weight_map": {}}', '{"weight_map": []}', '{"metadata": {}}', "not json"):
        index.write_text(text)
        assert mfs.read_local(str(folder)).index_shards is None
    index.unlink()
    assert mfs.read_local(str(folder)).index_shards is None


def test_read_local_counts_unfinished_downloads_at_any_depth(tmp_path: Path) -> None:
    """An interrupted `huggingface-cli download --local-dir` keeps a partial file as
    `.cache/huggingface/download/NAME.HASH.incomplete`, below the top level where the weights are
    counted. The walk counts such files by name wherever they are, and reads none of them."""
    folder = make_model(tmp_path / "m", {"model-00001-of-00002.safetensors": 1000}, {"a": 1})
    assert mfs.read_local(str(folder)).stats.incomplete == 0
    assert mfs.check_model_folder(str(folder))[1].incomplete == 0
    nested = folder / ".cache" / "huggingface" / "download"
    nested.mkdir(parents=True)
    (nested / "model-00002-of-00002.safetensors.0123abcd.incomplete").write_bytes(b"x")
    local = mfs.read_local(str(folder))
    assert local.stats.incomplete == 1 and local.stats.files == 3  # counted, and a file like any other
    (folder / "model.safetensors.incomplete").write_bytes(b"x")  # the top level too
    (folder / "folder.incomplete").mkdir()  # a folder is not a partial file
    (folder / "notes-incomplete.txt").write_bytes(b"x")  # nor is a name that only contains the word
    link = folder / "link.incomplete"
    link.symlink_to("model-00001-of-00002.safetensors")  # a link to a file inside the folder counts as one
    assert mfs.read_local(str(folder)).stats.incomplete == 3
    assert mfs.INCOMPLETE_SUFFIX == ".incomplete"


def test_read_local_bin_only(tmp_path: Path) -> None:
    folder = make_model(tmp_path / "m", {"pytorch_model.bin": 500}, {"a": 1})
    sizes = {s["rfilename"]: s["size"] for s in mfs.read_local(str(folder)).siblings}
    assert sizes["pytorch_model.bin"] == 500


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="needs mkfifo")
def test_config_json_fifo_is_refused(tmp_path: Path) -> None:
    """A FIFO named config.json would block a reader for ever: it is judged by lstat and never
    opened."""
    folder = make_model(tmp_path / "m", {"w.safetensors": 1})
    os.mkfifo(folder / "config.json")
    done: list[Any] = []

    def work() -> None:
        try:
            mfs.read_local(str(folder))
        except ns.ScriptError as exc:
            done.append(exc)

    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    thread.join(5)
    assert not thread.is_alive(), "read_local blocked on the FIFO"
    assert done and (done[0].code, done[0].exit_code) == ("local_path_not_regular", 3)


@pytest.mark.skipif(not hasattr(socket, "AF_UNIX"), reason="needs unix sockets")
def test_config_json_socket_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    folder = make_model(tmp_path / "m", {"w.safetensors": 1})
    server = socket.socket(socket.AF_UNIX)
    monkeypatch.chdir(folder)  # a socket path is short; bind it relative to the folder
    server.bind("config.json")
    try:
        assert stat.S_ISSOCK(os.lstat(folder / "config.json").st_mode)
        with pytest.raises(ns.ScriptError) as info:
            mfs.read_local(str(folder))
        assert info.value.code == "local_path_not_regular"
    finally:
        server.close()


def test_too_many_entries_or_too_deep(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    folder = make_model(tmp_path / "m", {f"f{i}": 1 for i in range(6)}, {"a": 1})
    monkeypatch.setattr(mfs, "MAX_ENTRIES", 5)
    with pytest.raises(ns.ScriptError) as info:
        mfs.read_local(str(folder))
    assert (info.value.code, info.value.exit_code) == ("local_path_too_large", 3)
    monkeypatch.setattr(mfs, "MAX_ENTRIES", 100)
    deep = folder
    for level in range(mfs.MAX_DEPTH + 1):
        deep = deep / f"d{level}"
    deep.mkdir(parents=True)
    with pytest.raises(ns.ScriptError) as too_deep:
        mfs.read_local(str(folder))
    assert too_deep.value.code == "local_path_too_large" and "levels deep" in too_deep.value.message


def test_a_weight_file_is_never_opened(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    folder = make_model(tmp_path / "m", {"w.safetensors": 1000}, {"a": 1})
    opened: list[str] = []
    real_open = os.open

    def spy(path: Any, *args: Any, **kwargs: Any) -> int:
        opened.append(os.path.basename(str(path)))
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr(os, "open", spy)
    mfs.read_local(str(folder))
    assert opened == ["config.json"]


def test_a_record_for_another_repository_is_refused_even_after_a_redirect(monkeypatch: pytest.MonkeyPatch) -> None:
    """The record must name the repository asked for, up to case: a direct answer for another
    repository, and a redirect to another repository (a renamed or an unrelated one), are both
    `hf_bad_response`, and the other repository's config.json is never requested."""
    info = {**fixture_json("hf", "Qwen__Qwen3-0.6B.info.json"), "id": "Evil/Other"}
    routes = {f"/api/models/{QWEN}": (200, info), "/Evil/Other/raw/main/config.json": (200, {"x": 1})}
    with serve(routes) as fake:
        monkeypatch.setattr(mfs, "HF_BASE", hf_root(fake))
        with pytest.raises(ns.ScriptError) as raised:
            mfs.HubClient().fetch(mfs.parse_source(f"hf://{QWEN}"))
    assert raised.value.code == "hf_bad_response" and fake.requests == [f"/api/models/{QWEN}?blobs=true"]
    # a redirect to another repository is not followed: no request goes to the target
    renamed = {
        f"/api/models/{QWEN}?blobs=true": (301, "/api/models/New/Name?blobs=true"),
        "/api/models/New/Name?blobs=true": (200, {**info, "id": "New/Name"}),
        "/New/Name/raw/main/config.json": (200, {"x": 1}),
    }
    with serve(renamed) as fake:
        monkeypatch.setattr(mfs, "HF_BASE", hf_root(fake))
        with pytest.raises(ns.ScriptError) as raised:
            mfs.HubClient().fetch(mfs.parse_source(f"hf://{QWEN}"))
    assert raised.value.code == "hf_bad_response" and fake.requests == [f"/api/models/{QWEN}?blobs=true"]
    # a redirect to the canonical spelling is followed, but its record must still name that
    # repository: a redirect that lands on a record for another repository is refused
    lying = {
        "/api/models/qwen/qwen3-0.6b?blobs=true": (307, f"/api/models/{QWEN}?blobs=true"),
        f"/api/models/{QWEN}?blobs=true": (200, {**info, "id": "Evil/Other"}),
    }
    with serve(lying) as fake:
        monkeypatch.setattr(mfs, "HF_BASE", hf_root(fake))
        with pytest.raises(ns.ScriptError) as raised:
            mfs.HubClient().fetch(mfs.parse_source("hf://qwen/qwen3-0.6b"))
    assert raised.value.code == "hf_bad_response" and len(fake.requests) == 2
    # a case-only difference in the record's own id is the canonical spelling
    with serve({**hf_routes(QWEN), "/api/models/qwen/qwen3-0.6b?blobs=true": (200, fixture_json("hf", "Qwen__Qwen3-0.6B.info.json"))}) as fake:
        monkeypatch.setattr(mfs, "HF_BASE", hf_root(fake))
        model = mfs.HubClient().fetch(mfs.parse_source("hf://qwen/qwen3-0.6b"))
    assert model.repo == QWEN and model.corrected_from == "qwen/qwen3-0.6b"


def test_a_redirect_to_another_repository_is_not_followed(monkeypatch: pytest.MonkeyPatch) -> None:
    """The one hop of a redirect names the same repository up to case, on both routes."""
    for shape_location in (
        "/api/models/Evil/Other?blobs=true",
        "/api/models/Evil/Other",
    ):
        with serve({"*": (307, shape_location)}) as fake:
            monkeypatch.setattr(mfs, "HF_BASE", hf_root(fake))
            with pytest.raises(ns.ScriptError) as raised:
                mfs.HubClient().fetch(mfs.parse_source("hf://qwen/qwen3-0.6b"))
        assert raised.value.code == "hf_bad_response" and len(fake.requests) == 1
    client = mfs.HubClient()
    sha = "0" * 40
    assert client._route(f"/qwen/qwen3-0.6b/raw/{sha}/config.json", "config", sha, "Qwen/Qwen3-0.6B") == f"/qwen/qwen3-0.6b/raw/{sha}/config.json"
    assert client._route(f"/Evil/Other/raw/{sha}/config.json", "config", sha, "Qwen/Qwen3-0.6B") is None
    assert client._route("/api/models/Evil/Other", "info", "main", "Qwen/Qwen3-0.6B") is None
    assert client._route("/api/models/QWEN/qwen3-0.6b", "info", "main", "Qwen/Qwen3-0.6B") == "/api/models/QWEN/qwen3-0.6b?blobs=true"


def test_config_is_read_at_the_commit_the_record_names(monkeypatch: pytest.MonkeyPatch) -> None:
    """If `main` moves between the two requests, the config must still be the one of the commit
    whose file sizes were read: it is requested by the record's validated sha, never by `main`."""
    info = fixture_json("hf", "Qwen__Qwen3-0.6B.info.json")
    sha = info["sha"]
    old = fixture_json("hf", "Qwen__Qwen3-0.6B.config.json")
    moved = {**old, "num_hidden_layers": 1}
    routes = {
        f"/api/models/{QWEN}?blobs=true": (200, info),
        f"/{QWEN}/raw/main/config.json": (200, moved),  # the branch moved
        f"/{QWEN}/raw/{sha}/config.json": (200, old),
    }
    with serve(routes) as fake:
        monkeypatch.setattr(mfs, "HF_BASE", hf_root(fake))
        model = mfs.HubClient().fetch(mfs.parse_source(f"hf://{QWEN}"))
    assert model.config == old and model.pinned is True
    assert fake.requests[1] == f"/{QWEN}/raw/{sha}/config.json"
    # a revision named in the source is replaced by the commit too (a branch or tag can move)
    revision = {
        f"/api/models/{QWEN}/revision/dev?blobs=true": (200, info),
        f"/{QWEN}/raw/dev/config.json": (200, moved),
        f"/{QWEN}/raw/{sha}/config.json": (200, old),
    }
    with serve(revision) as fake:
        monkeypatch.setattr(mfs, "HF_BASE", hf_root(fake))
        model = mfs.HubClient().fetch(mfs.parse_source(f"hf://{QWEN}:dev"))
    assert model.config == old and model.pinned


def test_without_a_commit_the_two_answers_are_not_one_snapshot(monkeypatch: pytest.MonkeyPatch) -> None:
    info = {k: v for k, v in fixture_json("hf", "Qwen__Qwen3-0.6B.info.json").items() if k != "sha"}
    config = fixture_json("hf", "Qwen__Qwen3-0.6B.config.json")
    with serve({f"/api/models/{QWEN}?blobs=true": (200, info), f"/{QWEN}/raw/main/config.json": (200, config)}) as fake:
        monkeypatch.setattr(mfs, "HF_BASE", hf_root(fake))
        model = mfs.HubClient().fetch(mfs.parse_source(f"hf://{QWEN}"))
    assert model.sha is None and model.pinned is False and model.config == config
    # a full commit hash in the source is an immutable revision even when the record has no sha
    pin = "a" * 40
    with serve({f"/api/models/{QWEN}/revision/{pin}?blobs=true": (200, info), f"/{QWEN}/raw/{pin}/config.json": (200, config)}) as fake:
        monkeypatch.setattr(mfs, "HF_BASE", hf_root(fake))
        model = mfs.HubClient().fetch(mfs.parse_source(f"hf://{QWEN}:{pin}"))
    assert model.pinned is True and model.config == config


def test_a_request_that_drips_is_stopped_at_the_deadline(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(mfs, "DEADLINE", 0.3)
    with serve({"*": (200, {})}, slow={f"/api/models/{QWEN}": 3.0}) as fake:
        monkeypatch.setattr(mfs, "HF_BASE", hf_root(fake))
        with pytest.raises(ns.ScriptError) as raised:
            mfs.HubClient().fetch(mfs.parse_source(f"hf://{QWEN}"))
    assert (raised.value.code, raised.value.exit_code) == ("hf_unreachable", 4)
    assert "did not answer within 0.3 s" in raised.value.message


@pytest.mark.parametrize(
    "secret_source",
    [
        "https://example.com/model?token=SECRETTOKEN123",
        "hf://org/model?access_token=SECRETTOKEN123",
        "hf://org/model@SECRETTOKEN123",
        "s3://SECRETTOKEN123:key@bucket/k",
        "SECRETTOKEN123://x/y",
        "ftp://SECRETTOKEN123.example.com/model",
        "ngc://org/SECRETTOKEN123",
        "hf://SECRETTOKEN123",
        "-SECRETTOKEN123",
        "x/y/SECRETTOKEN123",
    ],
)
def test_a_refused_source_is_never_echoed(secret_source: str) -> None:
    """A pasted URL may carry a credential: the error says the reason and the accepted forms,
    never the source (clipping is not redaction)."""
    with pytest.raises(ns.ScriptError) as info:
        mfs.parse_source(secret_source)
    error = info.value
    assert error.code == "model_source_invalid" and error.fix
    assert "SECRETTOKEN123" not in f"{error.message} {error.fix} {error}"


def test_a_relative_path_error_does_not_echo_the_source(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "SECRETDIR" / "model").mkdir(parents=True)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ns.ScriptError) as info:
        mfs.parse_source("SECRETDIR/model")
    assert "SECRETDIR" not in info.value.message and info.value.code == "model_source_relative_path"
