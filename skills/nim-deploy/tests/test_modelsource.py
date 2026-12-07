# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""scripts/modelsource.py: the model-free image class, the source grammar, the served name, the
mount safety rules and the walk of a local model folder. Each shared table is this skill's own
copy of a table the other skills hold too (same rows, never imported across skills)."""

from __future__ import annotations

import os
from pathlib import Path

import modelsource as ms
import pytest
from _testkit import runs_home as runs_home
from nd_render import ModelInputError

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


def test_the_image_class_of_every_row() -> None:
    """The repository leaf decides; this table has every row of the contract and more."""
    for image, expected in IMAGE_TABLE:
        assert ms.model_free_image(image) is expected, image
        assert ms.is_model_free(image) is expected, image


def test_the_model_free_input_wins_over_the_image_and_a_bad_value_does_not() -> None:
    plain = "nvcr.io/nim/meta/llama-3.1-8b-instruct:1.8"
    free = "nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.7"
    assert ms.is_model_free(plain, {"model_free": "true"})
    assert not ms.is_model_free(free, {"model_free": "no"})
    assert ms.is_model_free(free, {"model_free": "maybe"})  # not a boolean: the image decides
    assert ms.is_model_free(free, {"model_free": ""})


def test_the_engine_the_end_of_support_repository_and_the_registry() -> None:
    assert ms.engine_of("nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.7") == "vllm"
    assert ms.engine_of("nvcr.io/nim/nvidia/sglang-model-free-nim:2.1.7") == "sglang"
    assert ms.engine_of("nvcr.io/nim/nvidia/model-free-nim-pb6:2.1.4") == "vllm"
    assert ms.engine_of("nvcr.io/nim/meta/llama-3.1-8b-instruct:1.8") is None
    assert ms.is_end_of_support("nvcr.io/nim/nvidia/model-free-nim:2.0.13")
    assert not ms.is_end_of_support("nvcr.io/nim/nvidia/model-free-nim-pb6:2.1.4")
    assert not ms.is_end_of_support("nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.7")
    assert ms.registry_host("nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.7") == "nvcr.io"
    assert ms.registry_host("registry.example:5000/x/y:1") == "registry.example:5000"
    assert ms.registry_host("vllm/vllm-openai:v0.9") is None


def test_the_select_image_pattern_is_anchored() -> None:
    good = "nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.7"
    assert ms.SELECT_IMAGE.fullmatch(good)
    assert ms.SELECT_IMAGE.fullmatch("nvcr.io/nim/nvidia/sglang-model-free-nim:2.1.7")
    for bad in (
        "registry.example/nim/nvidia/vllm-model-free-nim:2.1.7",
        good + "\n",
        good + "@sha256:" + "ab" * 32,
        "nvcr.io/nim/nvidia/vllm-model-free-nim:latest",
        "nvcr.io/nim/nvidia/model-free-nim:2.0.13",
    ):
        assert not ms.SELECT_IMAGE.fullmatch(bad), bad


# --- the source grammar: (value, kind, reason); a copy of the shared table ------------------

# This table is a copy of nim-tune's SOURCE_TABLE (tests/test_tune_source.py) plus one row of its own.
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
    ("file:///data/models/x", None, "scheme"),  # the one row only this skill holds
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


@pytest.mark.parametrize(("value", "kind", "reason"), SOURCE_TABLE)
def test_source_grammar_table(value: str, kind: str | None, reason: str) -> None:
    """Shared table (a copy): the grammar of a model source, row by row."""
    if kind is None:
        with pytest.raises(ModelInputError) as raised:
            ms.parse_source(value)
        assert raised.value.code == "model_source_invalid"
        assert raised.value.fix
        if reason == "bare":
            assert "hf://" in str(raised.value)  # the fix names the scheme to use
    else:
        source = ms.parse_source(value)
        assert (source.kind, source.canonical) == (kind, value)


def test_a_source_that_is_not_text_is_refused() -> None:
    for value in (None, 7, ["hf://a/b"]):
        with pytest.raises(ModelInputError):
            ms.parse_source(value)


def test_the_parts_of_a_source_and_its_derived_values() -> None:
    hf = ms.parse_source("hf://Qwen/Qwen3-0.6B:main")
    assert (hf.repo, hf.revision) == ("Qwen/Qwen3-0.6B", "main")
    assert ms.served_name_default(hf) == "Qwen/Qwen3-0.6B"
    assert ms.tokenizer_hint(hf) == "Qwen/Qwen3-0.6B"
    ngc = ms.parse_source("ngc://org/team/name:1.0")
    assert ms.served_name_default(ngc) == "org/name"
    assert ms.tokenizer_hint(ngc) is None
    s3 = ms.parse_source("s3://bucket/a/b/c-1")
    assert ms.served_name_default(s3) == "b/c-1"
    local = ms.parse_source("/data/models/acme+7b")
    assert ms.served_name_default(local) == "acme-7b"
    assert ms.mount_for(local) == {
        "host": "/data/models/acme+7b",
        "container": "/data/models/acme+7b",
        "mode": "ro",
        "role": "model",
    }
    assert ms.mount_for(hf) is None
    sha = "0123456789abcdef0123456789abcdef01234567"
    assert ms.has_pinned_revision(ms.parse_source(f"hf://o/m:{sha}"))
    assert not ms.has_pinned_revision(hf)
    assert not ms.has_pinned_revision(local)


def test_credentials_by_source_are_names_only() -> None:
    names = {
        "hf://o/m": [],
        "/data/m": [],
        "ngc://o/m:1": ["NGC_API_KEY"],
        "s3://b/k": ["AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"],
        "gs://b/k": ["GOOGLE_APPLICATION_CREDENTIALS"],
        "modelscope://o/m": ["MODELSCOPE_API_TOKEN"],
    }
    for value, expected in names.items():
        assert ms.credentials_for(ms.parse_source(value)) == expected


def test_a_local_folder_is_a_docker_feature(runs_home: Path) -> None:
    for target in ("helm", "nim-operator"):
        with pytest.raises(ModelInputError) as raised:
            ms.check_source("/data/models/acme-7b", target)
        assert raised.value.code == "local_model_unsupported_on_kubernetes"
        assert ms.check_source("hf://o/m", target).kind == "hf"
    assert ms.check_source("/data/models/acme-7b", "docker").kind == "local"


def test_a_credential_shaped_source_is_refused(runs_home: Path) -> None:
    fake = "nvapi" + "-" + "x" * 30  # built at run time: no secret-looking literal in the repo
    for value in (f"hf://org/{fake}", f"/data/{fake}"):
        with pytest.raises(ModelInputError):
            ms.check_source(value, "docker")


@pytest.mark.parametrize(
    "name", ["Qwen/Qwen3-0.6B", "acme-7b", "/models/m", "a" * 128, "a.b_c-d/e"]
)
def test_served_name_grammar_accepts(name: str) -> None:
    assert ms.check_served_name(name) == name


@pytest.mark.parametrize(
    "name", ["", "-x", ".x", "a b", "a:b", "a" * 129, "a$b", "a;b", "a\nb", "é", None, 7]
)
def test_served_name_grammar_refuses(name: object) -> None:
    with pytest.raises(ModelInputError) as raised:
        ms.check_served_name(name)
    assert raised.value.code == "model_source_invalid"


# --- host folders: mount safety (a copy of the shared table) -----------------------------------

HOME = "/users/alice"
# a macOS home prefix, built here so no line of the file holds a personal path
MAC = "/" + "Users"
LIN = "/" + "home"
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
    (HOME, "home"),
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
    # another user's home folder and credential folders, whatever HOME is (the same rule as nim-tune)
    (f"{LIN}/bob", "home"),
    (f"{MAC}/bob", "home"),
    (f"{LIN}/bob/.ssh", "credentials"),
    (f"{LIN}/bob/.aws", "credentials"),
    (f"{LIN}/bob/.netrc", "credentials"),
    (f"{LIN}/bob/.kube", "credentials"),
    (f"{LIN}/bob/.gnupg", "credentials"),
    (f"{MAC}/bob/.ssh/keys", "credentials"),
    (f"{MAC}/bob/.config/gcloud", "credentials"),
    ("/data/.aws/cache", "credentials"),
    (MAC, "broad"),
    ("relative/models", "absolute"),
    ("", "absolute"),
    (f"{LIN}/bob/models", None),
    (f"{MAC}/bob/.cache/pip", None),
    ("/data/models/acme-7b", None),
    ("/var/lib/models", None),
    ("/opt/models", None),
    ("/mnt/disk1/models", None),
    (HOME + "/models", None),
    (HOME + "/.config/other", None),
    (HOME + "/.cache/nim", None),
    ("/optional", None),
]
MOUNT_WORDS = {
    "root": "root",
    "system": "system or container folder",
    "broad": "too broad",
    "home": "home folder",
    "credentials": "credentials",
    "absolute": "absolute",
}


@pytest.fixture
def alice(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """HOME is /users/alice for the table, whatever the machine's own home is."""
    monkeypatch.setenv("HOME", HOME)
    monkeypatch.setattr(os.path, "realpath", lambda p, **_: os.path.normpath(p))


@pytest.mark.parametrize(("path", "why"), MOUNT_TABLE)
def test_mount_problem_table(alice: None, path: str, why: str | None) -> None:
    """Shared table (a copy): a host folder that must not be mounted, and why."""
    found = ms.mount_problem(path, must_exist=False)
    if why is None:
        assert found is None, path
    else:
        assert found is not None and MOUNT_WORDS[why] in found, (path, found)


def test_mount_problem_works_on_the_real_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = tmp_path / "home" / "alice"
    (home / ".ssh").mkdir(parents=True)
    (home / "models").mkdir()
    monkeypatch.setenv("HOME", str(home))
    # a harmless-looking link to a credential folder is refused by where it leads
    link = tmp_path / "innocent"
    link.symlink_to(home / ".ssh")
    assert "credentials" in str(ms.mount_problem(str(link)))
    assert ms.mount_problem(str(home / "models")) is None
    assert "does not exist" in str(ms.mount_problem(str(home / "missing")))
    assert ms.mount_problem(str(home / "missing"), must_exist=False) is None
    assert "home folder" in str(ms.mount_problem(str(home)))
    file = home / "models" / "f"
    file.write_text("x")
    assert "not a directory" in str(ms.mount_problem(str(file)))


def test_mount_problem_expands_a_tilde(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = tmp_path / "h"
    (home / ".cache" / "nim").mkdir(parents=True)
    monkeypatch.setenv("HOME", str(home))
    assert ms.mount_problem("~/.cache/nim") is None
    assert "home folder" in str(ms.mount_problem("~"))
    assert "credentials" in str(ms.mount_problem("~/.aws", must_exist=False))


# --- a local model folder: the walk (a copy of the shared table) -------------------------------


def make_model(root: Path) -> Path:
    root.mkdir(parents=True)
    (root / "config.json").write_text("{}")
    (root / "model.safetensors").write_bytes(b"0" * 100)
    return root


def test_a_folder_of_real_files_passes_and_is_counted(tmp_path: Path) -> None:
    folder = make_model(tmp_path / "m")
    (folder / "sub").mkdir()
    (folder / "sub" / "tok.json").write_text("{}")
    problem, files, size = ms.check_model_folder(str(folder))
    assert problem is None and files == 3 and size == 100 + 2 + 2
    assert "3 files" in ms.folder_note(str(folder))
    assert "the container can read everything under" in ms.folder_note(str(folder))


def test_check_model_folder_table(tmp_path: Path) -> None:
    """Shared table (a copy): the rows the folder walk judges."""
    missing = tmp_path / "missing"
    assert ms.check_model_folder(str(missing))[0][0] == "local_model_missing"
    empty = tmp_path / "empty"
    empty.mkdir()
    assert ms.check_model_folder(str(empty))[0][0] == "local_model_no_config"

    # a Hugging Face cache snapshot: relative links into ../../blobs leave the folder
    snap = tmp_path / "hub" / "snapshots" / "abc"
    blobs = tmp_path / "hub" / "blobs"
    snap.mkdir(parents=True)
    blobs.mkdir()
    (blobs / "b1").write_text("{}")
    (snap / "config.json").symlink_to("../../blobs/b1")
    found = ms.check_model_folder(str(snap))[0]
    assert found is not None and found[0] == "local_model_symlink_escape"
    assert "config.json" in found[1]

    # a link to a credential-style file outside the folder
    secret = tmp_path / "id_rsa"
    secret.write_text("not a key")
    leak = make_model(tmp_path / "leak")
    (leak / "weights.bin").symlink_to(secret)
    assert ms.check_model_folder(str(leak))[0][0] == "local_model_symlink_escape"

    # a link that stays inside the folder is fine; so is a directory link inside it
    inside = make_model(tmp_path / "inside")
    (inside / "alias.json").symlink_to("config.json")
    (inside / "sub").mkdir()
    (inside / "dirlink").symlink_to("sub")
    assert ms.check_model_folder(str(inside))[0] is None

    # a directory link that leaves the folder is judged by where it leads, and is not walked
    away = make_model(tmp_path / "away")
    (tmp_path / "elsewhere").mkdir()
    (away / "dirlink").symlink_to(tmp_path / "elsewhere")
    assert ms.check_model_folder(str(away))[0][0] == "local_model_symlink_escape"

    # a sibling folder with the same string prefix is outside (commonpath, not startswith)
    near = make_model(tmp_path / "near")
    twin = make_model(tmp_path / "near-twin")
    (near / "x.bin").symlink_to(twin / "model.safetensors")
    assert ms.check_model_folder(str(near))[0][0] == "local_model_symlink_escape"

    # a loop inside the folder ends (links are not followed)
    loop = make_model(tmp_path / "loop")
    (loop / "a").symlink_to("b")
    (loop / "b").symlink_to("a")
    assert ms.check_model_folder(str(loop))[0] is None

    # a FIFO is not a regular file and is never opened (opening it would block)
    fifo = make_model(tmp_path / "fifo")
    os.mkfifo(fifo / "pipe")
    assert ms.check_model_folder(str(fifo))[0][0] == "local_model_not_regular"
    config_fifo = tmp_path / "cfifo"
    config_fifo.mkdir()
    os.mkfifo(config_fifo / "config.json")
    assert ms.check_model_folder(str(config_fifo))[0][0] == "local_model_not_regular"


def test_a_link_is_judged_by_the_path_the_container_sees(tmp_path: Path) -> None:
    # the folder is mounted at the path it was written with, not at its real host path
    real = make_model(tmp_path / "srv" / "checkpoints" / "m")
    (real / "weights.bin").write_text("x")
    (real / "sub").mkdir()
    written = tmp_path / "data" / "models"
    written.parent.mkdir()
    written.symlink_to(real)

    # an absolute link to the REAL host path passes a host check but dangles in the container
    (real / "alias.bin").symlink_to(real / "weights.bin")
    found = ms.check_model_folder(str(written))[0]
    assert found is not None and found[0] == "local_model_symlink_escape"
    assert "alias.bin" in found[1] and "host path" in found[1]
    (real / "alias.bin").unlink()

    # the same absolute link written with the mount path resolves in the container
    (real / "alias.bin").symlink_to(written / "weights.bin")
    assert ms.check_model_folder(str(written))[0] is None
    (real / "alias.bin").unlink()

    # an absolute config.json link into the real path breaks the mount the same way
    (real / "config.json").unlink()
    (real / "config.json").symlink_to(real / "sub" / "c.json")
    (real / "sub" / "c.json").write_text("{}")
    assert ms.check_model_folder(str(written))[0][0] == "local_model_symlink_escape"
    (real / "config.json").unlink()
    (real / "config.json").symlink_to("sub/c.json")  # relative and inside: valid
    assert ms.check_model_folder(str(written))[0] is None

    # a relative link that climbs out of the MOUNT path and back into the real folder dangles too
    (real / "sub" / "up.bin").symlink_to("../../../../checkpoints/m/weights.bin")
    found = ms.check_model_folder(str(written))[0]
    assert found is not None and found[0] == "local_model_symlink_escape"
    (real / "sub" / "up.bin").unlink()

    # a relative link that climbs and returns inside the mount stays valid
    (real / "sub" / "back.bin").symlink_to("../sub/../weights.bin")
    assert ms.check_model_folder(str(written))[0] is None

    # a folder mounted at its own real path: an absolute link inside it is valid
    plain = make_model(tmp_path / "plain")
    (plain / "w.bin").write_text("x")
    (plain / "abs.bin").symlink_to(plain / "w.bin")
    assert ms.check_model_folder(str(plain))[0] is None


def test_a_folder_with_too_many_entries_or_levels_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ms, "MAX_ENTRIES", 5)
    many = make_model(tmp_path / "many")
    for number in range(6):
        (many / f"f{number}").write_text("x")
    assert ms.check_model_folder(str(many))[0][0] == "local_model_too_large"
    monkeypatch.setattr(ms, "MAX_DEPTH", 3)
    deep = make_model(tmp_path / "deep")
    (deep / "a" / "b" / "c" / "d").mkdir(parents=True)
    assert ms.check_model_folder(str(deep))[0][0] == "local_model_too_large"


def test_a_folder_error_names_the_path_and_never_the_content(tmp_path: Path) -> None:
    folder = make_model(tmp_path / "m")
    (folder / "bad\x1bname").symlink_to(tmp_path)
    code, message = ms.check_model_folder(str(folder))[0]
    assert code == "local_model_symlink_escape"
    assert "\x1b" not in message and str(folder) in message
