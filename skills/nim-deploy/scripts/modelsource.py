#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The model source of a model-free NIM: which image is one, which source strings are valid, what a
local model folder may hold, and which host folders may be mounted.

`NIM_MODEL_PATH` is the one canonical source string (`hf://org/model[:rev]`, `ngc://...`, an
absolute folder). The grammar below is the contract with nim-select and nim-tune: each skill has
its own copy and the same test table. Pure functions; the only file access is `check_model_folder`
and `mount_problem` (read-only, `lstat` only, never opens a file). Stdlib only.
"""

from __future__ import annotations

import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from nd_render import ModelInputError

# The repository name decides, never a label: the model-free image has an empty name label.
MODEL_FREE_LEAF = re.compile(r"^(vllm-|sglang-)?model-free-nim(-pb\d+|-experimental)?$")
# A select.json is a file anyone can hand over: its image must be exactly one of these.
SELECT_IMAGE = re.compile(
    r"^nvcr\.io/nim/nvidia/(vllm|sglang)-model-free-nim:[0-9]+\.[0-9]+\.[0-9]+$"
)

SEG = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,95}")
REV = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")
LSEG = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,127}")
KEY_SEG = re.compile(r"[A-Za-z0-9._-]+")
SERVED_NAME = re.compile(r"[A-Za-z0-9/][A-Za-z0-9._/-]{0,127}")
HEX40 = re.compile(r"[0-9a-f]{40}")
FORBIDDEN_CHARS = re.compile(r"[?#@%\\\s\x00-\x1f\x7f]")
FORBIDDEN_SCHEMES = ("file://", "local://", "http://", "https://", "ssh://")
KINDS = ("hf", "ngc", "s3", "gs", "modelscope", "local")
MAX_SOURCE = 512
# A same-path mount of these would shadow a folder of the image (or the host's system).
CONTAINER_PREFIXES = (
    "/opt/nim",
    "/workspace",
    "/usr",
    "/etc",
    "/bin",
    "/sbin",
    "/lib",
    "/lib64",
    "/proc",
    "/sys",
    "/dev",
    "/boot",
    "/run",
    "/root",
    "/home/nim",
)
# Host folders that are only refused as the folder itself (their subfolders are fine).
BROAD_FOLDERS = ("/var", "/srv", "/mnt", "/media", "/opt", "/data", "/home", "/Users", "/tmp")
# The folders that hold the home folders: refused as themselves for every mount.
HOME_PARENTS = ("/home", "/Users")
# Below any folder of a path (any user, any home folder), for every mount role and mode.
CREDENTIAL_DIRS = (
    ".ssh",
    ".aws",
    ".gnupg",
    ".kube",
    ".docker",
    ".azure",
    ".config/gcloud",
    ".netrc",
    ".npmrc",
    ".pypirc",
    ".cache/huggingface",
    ".huggingface",
)
MAX_ENTRIES, MAX_DEPTH = 20000, 12
CREDENTIALS = {
    "hf": [],
    "local": [],
    "ngc": ["NGC_API_KEY"],
    "s3": ["AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"],
    "gs": ["GOOGLE_APPLICATION_CREDENTIALS"],
    "modelscope": ["MODELSCOPE_API_TOKEN"],
}
SOURCE_FIX = (
    "Use hf://ORG/NAME[:REVISION], ngc://ORG/TEAM/NAME:VERSION or an absolute folder; a bare "
    "ORG/NAME, a relative path, a query string and credentials are refused. Then render again"
)


@dataclass(frozen=True)
class ModelSource:
    raw: str
    kind: str  # one of KINDS
    canonical: str
    repo: str | None = None  # hf and modelscope: ORG/NAME
    revision: str | None = None
    path: str | None = None  # local: the folder


# --- the image ------------------------------------------------------------------------------


def repo_leaf(image: Any) -> str:
    """The last path segment of an image reference without `@digest` and `:tag`, lower case."""
    text = str(image or "").split("@", 1)[0].strip()
    return text.rsplit("/", 1)[-1].split(":", 1)[0].lower()


def model_free_image(image: Any) -> bool:
    """The ONE model-free test: the repository leaf (shared table in tests/test_contract.py)."""
    return bool(image) and bool(MODEL_FREE_LEAF.fullmatch(repo_leaf(image)))


def is_model_free(image: Any, inputs: dict[str, Any] | None = None) -> bool:
    """Input `model_free` wins (text, parsed strictly); else the image repository leaf decides."""
    import nd_state as ns  # at use time: nd_state.missing_inputs imports this module

    given = (inputs or {}).get("model_free")
    if given not in (None, ""):
        try:
            return ns.flag(given)
        except ValueError:
            pass
    return model_free_image(image)


def engine_of(image: Any) -> str | None:
    """`vllm` or `sglang` for a model-free image, else None (the plain repository is vLLM)."""
    if not model_free_image(image):
        return None
    return "sglang" if repo_leaf(image).startswith("sglang-") else "vllm"


def is_end_of_support(image: Any) -> bool:
    """`model-free-nim` (no engine prefix) stopped at 2.0.13 and does not redirect."""
    return repo_leaf(image) == "model-free-nim"


def registry_host(image: Any) -> str | None:
    """The registry host of an image reference, or None for a Docker Hub style name."""
    first = str(image or "").split("/", 1)[0]
    return first if "/" in str(image or "") and ("." in first or ":" in first) else None


# --- the source -----------------------------------------------------------------------------


def _bad(message: str, fix: str = SOURCE_FIX) -> ModelInputError:
    return ModelInputError("model_source_invalid", message, fix)


def _seg(text: str) -> bool:
    return bool(SEG.fullmatch(text)) and ".." not in text and not text.endswith(".")


def _hf_like(rest: str, scheme: str, raw: str) -> ModelSource:
    ident, colon, revision = rest.partition(":")
    parts = ident.split("/")
    if len(parts) != 2 or not all(_seg(part) for part in parts):
        raise _bad(f"{scheme} source must be {scheme}://ORG/NAME[:REVISION]")
    if colon and not REV.fullmatch(revision):
        raise _bad("the revision must be a branch, a tag or a commit: letters, digits, . _ -")
    return ModelSource(raw, scheme, raw, repo=ident, revision=revision or None)


def _local(raw: str) -> ModelSource:
    parts = raw.split("/")[1:]
    if raw == "/" or not all(LSEG.fullmatch(part) for part in parts):
        raise _bad(
            "a local folder must be an absolute path of letters, digits and . _ + - only "
            "(no spaces, quotes, colons or a segment that starts with a dot)"
        )
    if os.path.normpath(raw) != raw:
        raise _bad("a local folder must be a normalised absolute path (no '..', '//' or '/./')")
    for prefix in CONTAINER_PREFIXES:
        if raw == prefix or raw.startswith(prefix + "/"):
            raise _bad(
                f"{prefix} is a folder of the image or the host system: a mount there would "
                "shadow it. Use another folder"
            )
    return ModelSource(raw, "local", raw, path=raw)


def parse_source(value: Any) -> ModelSource:
    """The source grammar of references/model-free.md; ModelInputError(model_source_invalid)."""
    raw = value if isinstance(value, str) else ""
    if not raw or raw != raw.strip():
        raise _bad("model_path is empty or has spaces around it")
    if len(raw) > MAX_SOURCE:
        raise _bad(f"model_path is longer than {MAX_SOURCE} characters")
    if raw.startswith("-"):
        raise _bad("model_path must not start with a dash")
    if FORBIDDEN_CHARS.search(raw):
        raise _bad(
            "model_path must not hold ? # @ % a backslash, spaces or control characters: no query "
            "string, credential or file selector"
        )
    lowered = raw.lower()
    if lowered.startswith(FORBIDDEN_SCHEMES):
        raise _bad("this scheme is not a model source")
    if raw.startswith("/"):
        return _local(raw)
    scheme, sep, rest = raw.partition("://")
    if not sep:
        if raw.startswith(("./", "../", "~")) or raw.count("/") >= 1:
            plain = r"[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*(:[A-Za-z0-9._-]+)?"
            hint = f" Use hf://{raw}" if re.fullmatch(plain, raw) else ""
            raise _bad(f"model_path {raw!r} has no scheme and is not an absolute folder.{hint}")
        raise _bad("model_path needs a scheme (hf://, ngc://) or an absolute folder")
    if scheme in ("hf", "modelscope"):
        return _hf_like(rest, scheme, raw)
    if scheme == "ngc":
        ident, _, version = rest.rpartition(":")
        parts = ident.split("/")
        if not ident or len(parts) not in (2, 3) or not all(_seg(p) for p in parts):
            raise _bad("ngc source must be ngc://ORG[/TEAM]/NAME:VERSION")
        if not REV.fullmatch(version):
            raise _bad("an ngc source needs a version: ngc://ORG[/TEAM]/NAME:VERSION")
        return ModelSource(raw, "ngc", raw, repo="/".join(parts), revision=version)
    if scheme in ("s3", "gs"):
        bucket, _, key = rest.partition("/")
        segments = key.split("/") if key else []
        if not _seg(bucket) or not segments or not all(
            KEY_SEG.fullmatch(s) and s not in (".", "..") for s in segments
        ):
            raise _bad(f"{scheme} source must be {scheme}://BUCKET/KEY with plain key segments")
        return ModelSource(raw, scheme, raw, path=key)
    raise _bad(f"unknown source scheme {scheme!r}")


def check_source(value: Any, target: str) -> ModelSource:
    """parse_source plus the target rules: a local folder is a Docker feature."""
    source = parse_source(value)
    if source.kind == "local" and target in ("helm", "nim-operator"):
        raise ModelInputError(
            "local_model_unsupported_on_kubernetes",
            "a local model folder is mounted on Docker only",
            "A local folder is mounted on Docker only. On Kubernetes use hf:// or ngc://, or ask "
            "the platform team for a volume that holds the model",
        )
    import nd_state as ns  # at use time (import cycle otherwise)

    if ns.looks_secret("model_path", source.raw):
        raise _bad("model_path looks like a credential")
    return source


def credentials_for(source: ModelSource) -> list[str]:
    """Variable NAMES the NIM reads for this source (never values)."""
    return list(CREDENTIALS[source.kind])


def served_name_default(source: ModelSource) -> str:
    """What the NIM serves when nothing sets NIM_SERVED_MODEL_NAME, as a name that passes
    SERVED_NAME (no revision, no `:`)."""
    if source.kind in ("hf", "modelscope"):
        name = str(source.repo)
    elif source.kind == "ngc":
        parts = str(source.repo).split("/")
        name = f"{parts[0]}/{parts[-1]}"
    elif source.kind in ("s3", "gs"):
        name = "/".join(str(source.path).split("/")[-2:])
    else:
        name = str(source.path).rsplit("/", 1)[-1].replace("+", "-")
    return name.replace(":", "_")


def check_served_name(name: Any) -> str:
    """The served model name grammar: first character [A-Za-z0-9/], then [A-Za-z0-9._/-]."""
    if not isinstance(name, str) or not SERVED_NAME.fullmatch(name):
        raise ModelInputError(
            "model_source_invalid",
            f"served_model_name {str(name)[:60]!r} is not a valid served model name",
            "Use letters, digits, . _ - and / only (at most 128 characters), then render again",
        )
    return name


def tokenizer_hint(source: ModelSource) -> str | None:
    """ORG/NAME for a Hugging Face source (shown to the user, never an automatic default)."""
    return source.repo if source.kind == "hf" else None


def mount_for(source: ModelSource) -> dict[str, str] | None:
    """The read-only mount of a local folder (same path in the container), else None."""
    if source.kind != "local":
        return None
    return {"host": str(source.path), "container": str(source.path), "mode": "ro", "role": "model"}


def has_pinned_revision(source: ModelSource) -> bool:
    return source.kind == "hf" and bool(source.revision and HEX40.fullmatch(source.revision))


# --- host folders ---------------------------------------------------------------------------


def _under(path: str, root: str) -> bool:
    return path == root or path.startswith(root.rstrip("/") + "/")


def _components_match(parts: list[str], needle: tuple[str, ...]) -> bool:
    """True when the components of a path contain the needle as consecutive names."""
    n = len(needle)
    return any(tuple(parts[i : i + n]) == needle for i in range(len(parts) - n + 1))


def _mount_reason(path: str, home: str | None, system_folders: bool = True) -> str | None:
    """Why one spelling of a path (written or real) is never mounted, or None. Without
    `system_folders` the system, container and broad-folder tests are skipped (the root, the home
    folders and the credential folders are still refused)."""
    if path == "/" or (home and path == home):
        return "the folder is the root or the home folder itself"
    if system_folders:
        for root in (*CONTAINER_PREFIXES, "/var/run"):
            if _under(path, root):
                return f"{root} is a system or container folder"
    if re.fullmatch(r"/(home|Users)/[^/]+", path):
        return "the folder is a home folder itself"
    if path in (BROAD_FOLDERS if system_folders else HOME_PARENTS):
        return f"{path} is too broad: use a folder below it"
    parts = [p for p in path.split("/") if p]
    for hidden in CREDENTIAL_DIRS:
        if _components_match(parts, tuple(hidden.split("/"))):
            return f"{hidden} holds credentials"
    return None


def mount_problem(path: str, must_exist: bool = True, system_folders: bool = True) -> str | None:
    """Why this host folder must not be mounted (a message), else None.

    Judged as written and by its REAL path (links resolved): refuses `/`, the home folder of this
    user and of any other (`/home/NAME`, `/Users/NAME`), system and container-critical folders, a
    few broad folders as themselves, and a credential folder (`.ssh`, `.aws`, ...) anywhere in
    the path, under any user's home or not. Same rule as the nim-tune skill's. With `must_exist`
    the folder must exist and be a directory. A non-empty read-write folder is not refused: the
    default cache is shared by design.

    `system_folders=False` is for the cache folder of a catalog run, which has a fixed place in the
    container and shadows nothing: the system, container and broad-folder tests are skipped, so
    the default cache folder renders for root (HOME=/root) and `/data` may be the cache. The root,
    the folders that hold home folders, the home folders and the credential folders stay refused."""
    text = str(path)
    if text.startswith("~/") or text == "~":
        text = os.path.expanduser(text)
    if not text.startswith("/"):
        return "the folder must be an absolute path"
    written = os.path.normpath(text)
    real = os.path.realpath(written)
    home = os.path.realpath(os.path.expanduser("~"))
    for spelling in dict.fromkeys((written, real)):
        reason = _mount_reason(spelling, home, system_folders)
        if reason:
            return reason
    if must_exist and not os.path.isdir(real):
        return "the folder does not exist or is not a directory"
    return None


def check_model_folder(path: str) -> tuple[tuple[str, str] | None, int, int]:
    """Walk a local model folder without following links or opening files.

    Returns ((code, message) or None, files, bytes). Codes: local_model_missing,
    local_model_no_config, local_model_symlink_escape, local_model_not_regular,
    local_model_too_large. A link is judged by its real path against the real root with
    `commonpath` (never a string prefix), and by the path the container sees (the folder is mounted
    at the path as written: an absolute link must point inside it); links to directories count and
    are not walked. The message names the path and a relative file name, never file content."""
    root = os.path.realpath(path)
    if not os.path.isdir(root):
        return ("local_model_missing", f"{path} is not a folder on this host"), 0, 0
    mount = os.path.normpath(os.path.abspath(path))  # where the container sees the folder
    files = size = entries = 0
    for here, dirs, names in os.walk(root, followlinks=False):
        depth = 0 if here == root else here[len(root) :].count(os.sep)
        if depth >= MAX_DEPTH:
            msg = f"{path} is deeper than {MAX_DEPTH} levels"
            return ("local_model_too_large", msg), files, size
        for name in [*dirs, *names]:
            entries += 1
            if entries > MAX_ENTRIES:
                msg = f"{path} holds more than {MAX_ENTRIES} entries"
                return ("local_model_too_large", msg), files, size
            full = os.path.join(here, name)
            shown = _shown(os.path.relpath(full, root))
            try:
                info = os.lstat(full)
            except OSError:
                return ("local_model_missing", f"cannot read {shown} in {path}"), files, size
            if stat.S_ISLNK(info.st_mode):
                target = os.path.realpath(full)
                try:
                    inside = os.path.commonpath([root, target]) == root
                except ValueError:
                    inside = False
                if not inside:
                    msg = f"{shown} in {path} is a link that leaves the folder"
                    return ("local_model_symlink_escape", msg), files, size
                if not _holds_in_container(full, here, root, mount):
                    msg = (
                        f"{shown} in {path} is a link that depends on the host path; the "
                        "container sees the folder at the path it is mounted at and could not "
                        "follow it"
                    )
                    return ("local_model_symlink_escape", msg), files, size
                continue
            if stat.S_ISREG(info.st_mode):
                files += 1
                size += info.st_size
            elif not stat.S_ISDIR(info.st_mode):
                msg = f"{shown} in {path} is not a regular file or folder"
                return ("local_model_not_regular", msg), files, size
    config = os.path.join(root, "config.json")
    try:
        info = os.lstat(config)
        if stat.S_ISLNK(info.st_mode):
            info = os.stat(config)  # the link stays inside the folder: judged above
        if not stat.S_ISREG(info.st_mode):
            return ("local_model_not_regular", f"config.json in {path} is not a file"), files, size
    except OSError:
        return ("local_model_no_config", f"{path} has no config.json"), files, size
    return None, files, size


def _holds_in_container(link: str, here: str, root: str, mount: str) -> bool:
    """Whether a link that stays inside the real folder also resolves inside the mount.

    The container sees the folder at `mount` (the path as written), not at its real host path.
    An absolute link is valid only if it points inside `mount`; a relative link is resolved from
    the link's folder as the container sees it, and must stay inside `mount`."""
    try:
        target = os.readlink(link)
    except OSError:
        return False
    if os.path.isabs(target):
        resolved = os.path.normpath(target)
    else:
        seen = os.path.join(mount, os.path.relpath(here, root))
        resolved = os.path.normpath(os.path.join(seen, target))
    try:
        return os.path.commonpath([mount, resolved]) == mount
    except ValueError:
        return False


def _shown(relative: str) -> str:
    """A file name safe to print: control characters removed, at most 80 characters."""
    return "".join(c for c in relative if c.isprintable())[:80]


def folder_note(path: str) -> str:
    """The summary line of a `model` mount."""
    problem, files, size = check_model_folder(path)
    if problem is not None and problem[0] in ("local_model_missing", "local_model_too_large"):
        return f"the container can read everything under {path}"
    gb = size / 1e9
    return f"the container can read everything under {path}: {files} files, {gb:.1f} GB"


def real_path(path: str) -> str:
    return str(Path(os.path.realpath(path)))
