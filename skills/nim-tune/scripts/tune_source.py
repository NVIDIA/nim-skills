#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""tune_source: what run_campaign.py checks before it tunes a model-free NIM.

A model-free NIM is a generic LLM container (vllm-model-free-nim or sglang-model-free-nim) that
serves the checkpoint named in NIM_MODEL_PATH: a Hugging Face id, an NGC model, an object-store
path or a folder mounted from the host. The campaign names that source, a profile NAME that fixes
the parallel layout, a shared model cache and the engine arguments, so every one of them is checked
here, without a network, a GPU or Docker:

  - the model-source grammar (`classify_source`) and the image class (`is_model_free_image`, with
    the campaign flag in `is_model_free_campaign`);
  - the mount rules for the host folders a candidate can read (`mount_problem`,
    `check_model_folder`);
  - the refusal tables for engine arguments and environment names (`arg_refusal`, `env_refusal`);
  - the generated profile name (`profile_layout`), whose layout must match the GPUs.

Every function is pure or reads only file metadata (lstat, realpath); none opens a file of the
model folder. Library module for run_campaign.py and targets.py; it has no command line. Stdlib
only. Each table here is held independently of the other skills and tested against its own copy of
the shared test table (tests/test_tune_source.py).
"""

from __future__ import annotations

import os
import re
import stat

# ------------------------------------------------------------------------------ the image class

# the repository name (the last path segment of the image) decides; labels and tags never do
MODEL_FREE_LEAF = re.compile(r"^(vllm-|sglang-)?model-free-nim(-pb\d+|-experimental)?$")
# the repository that stopped at 2.0.13
END_OF_SUPPORT_LEAF = "model-free-nim"


def image_leaf(image: object) -> str:
    """The repository name of an image reference: no registry, no tag, no digest."""
    if not isinstance(image, str):
        return ""
    ref = image.split("@", 1)[0]
    return ref.rsplit("/", 1)[-1].split(":", 1)[0]


def is_model_free_image(image: object) -> bool:
    """True when the image's repository name is a model-free NIM; None and others are False."""
    return bool(MODEL_FREE_LEAF.fullmatch(image_leaf(image)))


def is_model_free_campaign(image: object, flag: object = None) -> bool:
    """True when a campaign tunes a model-free NIM: the image rule says so, or `flag` is true.

    The rule decides for an image it recognises: `model_free: false` never turns it off (that
    would skip every model-free check). The flag only adds an image the rule does not recognise,
    such as a mirror with another name. Only a real `true` counts.
    """
    return is_model_free_image(image) or flag is True


def image_backend(image: object) -> str | None:
    """`sglang` for the SGLang repositories, `vllm` for the other model-free ones, else None."""
    leaf = image_leaf(image)
    if not MODEL_FREE_LEAF.fullmatch(leaf):
        return None
    return "sglang" if leaf.startswith("sglang-") else "vllm"


def is_end_of_support(image: object) -> bool:
    """True for the model-free repository that stopped at 2.0.13."""
    return image_leaf(image) == END_OF_SUPPORT_LEAF


# ---------------------------------------------------------------------------- the model source

_SEG = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,95}")
_REV = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")
_LSEG = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,127}")
_KEY = re.compile(r"[A-Za-z0-9._/-]+")
_SCHEME = re.compile(r"^([A-Za-z][A-Za-z0-9+.-]*)://")
_FORBIDDEN = re.compile(r"[?#@%\\]")
# a folder mounted at its own path must not shadow what the image keeps there
_CONTAINER_PATHS = (
    "/opt/nim", "/workspace", "/usr", "/etc", "/bin", "/sbin", "/lib", "/lib64", "/proc",
    "/sys", "/dev", "/boot", "/run", "/root", "/home/nim",
)  # fmt: skip
MAX_SOURCE = 512
REMOTE_KINDS = ("hf", "ngc", "s3", "gs", "modelscope")
SERVED_NAME = re.compile(r"[A-Za-z0-9/][A-Za-z0-9._/-]{0,127}")
HEX40 = re.compile(r"[0-9a-f]{40}")


def _seg(text: str) -> bool:
    """A repository, bucket or team name: the segment rule, no `..`, and no trailing dot (a
    revision and a local folder segment have no dot rule of their own)."""
    return bool(_SEG.fullmatch(text)) and ".." not in text and not text.endswith(".")


def _repo_with_revision(rest: str) -> bool:
    """`ORG/NAME` or `ORG/NAME:REVISION`, each part a valid segment."""
    body, sep, rev = rest.partition(":")
    if sep and not _REV.fullmatch(rev):
        return False
    parts = body.split("/")
    return len(parts) == 2 and all(_seg(p) for p in parts)


def _inside(root: str, path: str) -> bool:
    """True when path is root or lies below it, compared by path component."""
    root, path = root.rstrip("/") or "/", path.rstrip("/") or "/"
    return path == root or root == "/" or path.startswith(root + "/")


def classify_source(value: object) -> tuple[str | None, str]:
    """The kind of a NIM_MODEL_PATH value and why it is refused: (kind, "") or (None, reason).

    Kinds are `hf`, `ngc`, `s3`, `gs`, `modelscope` and `local`. A reason is one of `empty`,
    `too_long`, `characters`, `leading_dash`, `scheme`, `relative`, `bare`, `grammar` or
    `reserved_path`; the value is never echoed here.
    """
    if not isinstance(value, str) or not value:
        return None, "empty"
    if len(value) > MAX_SOURCE:
        return None, "too_long"
    if any(ord(ch) < 32 or ord(ch) == 127 or ch.isspace() for ch in value):
        return None, "characters"
    if _FORBIDDEN.search(value):
        return None, "characters"
    if value.startswith("-"):
        return None, "leading_dash"
    found = _SCHEME.match(value)
    if found:
        scheme, rest = found.group(1), value[found.end() :]
        if scheme in ("hf", "modelscope"):
            return (scheme, "") if _repo_with_revision(rest) else (None, "grammar")
        if scheme == "ngc":
            body, sep, rev = rest.rpartition(":")
            parts = body.split("/")
            if sep and _REV.fullmatch(rev) and len(parts) in (2, 3) and all(_seg(p) for p in parts):
                return "ngc", ""
            return None, "grammar"
        if scheme in ("s3", "gs"):
            bucket, sep, key = rest.partition("/")
            keys = key.split("/")
            ok = (
                sep == "/"
                and _seg(bucket)
                and bool(_KEY.fullmatch(key))
                and all(k not in ("", ".", "..") for k in keys)
            )
            return (scheme, "") if ok else (None, "grammar")
        return None, "scheme"
    if value.startswith("/"):
        parts = value[1:].split("/")
        if value == "/" or os.path.normpath(value) != value:
            return None, "grammar"
        if not all(_LSEG.fullmatch(p) for p in parts):
            return None, "grammar"
        if any(_inside(root, value) for root in _CONTAINER_PATHS):
            return None, "reserved_path"
        return "local", ""
    if value.startswith(("./", "../", "~")) or value in (".", ".."):
        return None, "relative"
    if _repo_with_revision(value):
        return None, "bare"
    return None, "relative"


def source_kind(value: object) -> str | None:
    """The kind of a valid model source, or None when `classify_source` refuses it."""
    return classify_source(value)[0]


def pinned_revision(value: object) -> bool:
    """True for a Hugging Face source pinned to a 40-hex commit (code cannot change under it)."""
    if not isinstance(value, str) or classify_source(value)[0] != "hf":
        return False
    _, sep, rev = value[len("hf://") :].partition(":")
    return bool(sep and HEX40.fullmatch(rev))


def source_under(source: str, folder: str) -> bool:
    """True when a local model path is the folder or lies below it (a component test)."""
    return _inside(os.path.normpath(folder), os.path.normpath(source))


# --------------------------------------------------------------------------- the profile name


_LAYOUT = re.compile(r"vllm-tp(\d+)-pp(\d+)(-feat_lora)?")


def profile_layout(name: object) -> tuple[int, int, bool] | None:
    """(tensor parallel, pipeline parallel, LoRA) read from a profile name, or None.

    A model-free vLLM NIM names its generated profiles `vllm-tp<N>-pp<M>` and
    `vllm-tp<N>-pp<M>-feat_lora`. A 64-hex id or any other shape does not parse; the checks that
    need a layout are then skipped, never guessed.
    """
    if not isinstance(name, str):
        return None
    found = _LAYOUT.fullmatch(name)
    if not found:
        return None
    return int(found.group(1)), int(found.group(2)), bool(found.group(3))


# ---------------------------------------------------------------------- host folders and mounts

# folders under any home that hold credentials; a path through one is never mounted
_CREDENTIAL_PATHS = (
    (".ssh",), (".aws",), (".gnupg",), (".kube",), (".docker",), (".azure",),
    (".config", "gcloud"), (".netrc",), (".npmrc",), (".pypirc",),
    (".cache", "huggingface"), (".huggingface",),
)  # fmt: skip
# system folders and everything below them
_SYSTEM_PATHS = (
    "/etc", "/bin", "/sbin", "/usr", "/boot", "/proc", "/sys", "/dev", "/var/run", "/run",
    "/root", "/lib", "/lib64", "/opt/nim", "/workspace", "/home/nim",
)  # fmt: skip
# folders that hold other people's data: refused themselves, a folder below them is fine
_SHALLOW_PATHS = ("/var", "/srv", "/mnt", "/media", "/opt", "/data", "/home", "/Users")
MAX_ENTRIES = 20000
MAX_DEPTH = 12


def clip(text: object) -> str:
    """At most 128 characters with every control character removed (a name read from disk)."""
    return "".join(ch for ch in str(text) if ord(ch) >= 32 and ord(ch) != 127)[:128]


def _components_match(parts: list[str], needle: tuple[str, ...]) -> bool:
    """True when the components of a path contain the needle as consecutive names."""
    n = len(needle)
    return any(tuple(parts[i : i + n]) == needle for i in range(len(parts) - n + 1))


def _mount_reason(path: str, home: str | None) -> str | None:
    """Why one spelling of a path is never mounted, or None."""
    if path == "/":
        return "it is the root folder"
    if home and path == home:
        return "it is the home folder itself"
    if re.fullmatch(r"/(home|Users)/[^/]+", path):
        return "it is a home folder itself"
    if any(_inside(root, path) for root in _SYSTEM_PATHS):
        return "it is a system folder"
    if path in _SHALLOW_PATHS:
        return "it holds other people's data; name the folder below it"
    parts = [p for p in path.split("/") if p]
    if any(_components_match(parts, needle) for needle in _CREDENTIAL_PATHS):
        return "it is, or lies below, a folder that holds credentials"
    return None


def mount_problem(path: object, *, local: bool = True, must_exist: bool = True) -> str | None:
    """Why a host folder is never mounted into a NIM container, or None.

    The path is judged as written and, on this machine (`local`), by its real path, so a link
    that points into a credential folder is refused too. A remote host cannot be resolved from
    here: only the written path is judged. With `must_exist` a local folder must also be a
    directory.
    """
    if not isinstance(path, str) or not path.startswith("/"):
        return "it is not an absolute path"
    written = os.path.normpath(path)
    spellings = [written]
    home = None
    if local:
        home = os.path.realpath(os.path.expanduser("~"))
        real = os.path.realpath(written)
        if real != written:
            spellings.append(real)
        if must_exist and not os.path.isdir(real):
            return "it does not exist or is not a folder"
    for spelling in spellings:
        reason = _mount_reason(spelling, home)
        if reason:
            return reason
    return None


def _inside_the_mount(root: str, here: str, link: str) -> bool:
    """Whether a link inside the mounted folder points inside it as the container sees the path.

    The container mounts the folder at its written path `root`, so a link is read there, not by
    the host's real path: an absolute target must lie under `root`, and a relative one is joined
    to the folder that holds the link. A link that only resolves on the host (an absolute target
    on the host's real path of a mount that is itself a link) is dangling in the container.
    """
    try:
        target = os.readlink(link)
    except OSError:
        return False
    if not os.path.isabs(target):
        target = os.path.join(here, target)
    return _inside(os.path.normpath(root), os.path.normpath(target))


def check_model_folder(root: str, model: str | None = None) -> tuple[str, str] | None:
    """Walk a folder the container will read; return (code, message) for the first problem.

    Nothing is opened: every entry is read with lstat. A symbolic link is judged by its real path
    against the real folder (never a string prefix), and by the path the container will see
    (`root` is the mount path): an absolute link must point inside it. A link that leaves the
    folder fails the mount, as a Hugging Face cache `snapshots/` folder does when mounted alone. Directory links
    count and are not walked. `model` is the folder inside it that must hold a regular
    `config.json` (default: the folder itself). Codes: local_model_missing,
    local_model_no_config, local_model_symlink_escape, local_model_not_regular,
    local_model_too_large.
    """
    if not os.path.isdir(root):
        return "local_model_missing", f"{clip(root)} does not exist or is not a folder"
    real_root = os.path.realpath(root)
    problems: list[str] = []

    def unreadable(exc: OSError) -> None:
        """Note a folder the walk could not list."""
        problems.append(clip(exc.filename or root))

    count = 0
    for here, dirs, files in os.walk(root, followlinks=False, onerror=unreadable):
        dirs.sort()
        files.sort()
        rel = os.path.relpath(here, root)
        depth = 0 if rel == "." else rel.count(os.sep) + 1
        for name in [*dirs, *files]:
            count += 1
            if count > MAX_ENTRIES or depth + 1 > MAX_DEPTH:
                return "local_model_too_large", (
                    f"{clip(root)} holds more than {MAX_ENTRIES} entries or is deeper than "
                    f"{MAX_DEPTH} levels"
                )
            full = os.path.join(here, name)
            try:
                mode = os.lstat(full).st_mode
            except OSError:
                problems.append(clip(os.path.relpath(full, root)))
                continue
            if stat.S_ISLNK(mode):
                if not _inside(real_root, os.path.realpath(full)):
                    return "local_model_symlink_escape", (
                        f"{clip(os.path.relpath(full, root))} is a link that leaves "
                        f"{clip(root)}; the container could not follow it"
                    )
                if not _inside_the_mount(root, here, full):
                    return "local_model_symlink_escape", (
                        f"{clip(os.path.relpath(full, root))} is a link whose target depends on "
                        f"the host path; inside the container, where {clip(root)} is the mount "
                        "path, it points outside the mount"
                    )
    if problems:
        return "local_model_missing", f"{clip(problems[0])} cannot be read"
    config = os.path.join(model or root, "config.json")
    try:
        mode = os.lstat(config).st_mode
    except OSError:
        return "local_model_no_config", f"{clip(model or root)} has no config.json"
    if stat.S_ISLNK(mode):
        try:
            mode = os.stat(config).st_mode
        except OSError:
            return "local_model_no_config", f"{clip(model or root)} has a dangling config.json"
    if not stat.S_ISREG(mode):
        return "local_model_not_regular", f"{clip(config)} is not a regular file"
    return None


# ------------------------------------------------------------------------ the refusal tables

# engine arguments a model-free campaign never passes: they move the model, the listening
# address, a credential, a file the engine would load code or arguments from, or a network peer
_REFUSED_ARGS = (
    "--model", "--host", "--port", "--served-model-name", "--api-key", "--hf-token",
    "--middleware", "--logits-processors", "--worker-cls", "--allowed-local-media-path",
    "--code-revision", "--hf-overrides", "--hf-config-path", "--load-format", "--config",
    "--chat-template", "--tokenizer", "--tokenizer-mode", "--lora-modules",
    "--speculative-config", "--otlp-traces-endpoint", "--kv-transfer-config",
    "--kv-events-config", "--data-parallel-address", "--master-addr", "--headless",
    "--distributed-executor-backend", "--root-path",
)  # fmt: skip
REMOTE_CODE_ARG = "--trust-remote-code"
# the flags that choose the profile: the layout is the pin, never a candidate's setting
PIN_ARGS = ("--tensor-parallel-size", "-tp", "--pipeline-parallel-size", "-pp", "--enable-lora")
REFUSED_ENV = frozenset(
    {
        "NIM_PASSTHROUGH_ARGS", "HF_ENDPOINT", "HF_HUB_ENDPOINT", "AWS_ENDPOINT_URL",
        "AWS_ENDPOINT_URL_S3", "MODELSCOPE_ENDPOINT", "REQUESTS_CA_BUNDLE", "SSL_CERT_FILE",
        "SSL_CERT_DIR", "CURL_CA_BUNDLE", "PYTHONPATH", "PYTHONSTARTUP", "PYTHONHOME",
        "LD_PRELOAD", "LD_LIBRARY_PATH", "VLLM_PLUGINS", "VLLM_ALLOW_RUNTIME_LORA_UPDATING",
        "VLLM_USE_MODELSCOPE", "HF_HOME", "HF_HUB_CACHE", "TRANSFORMERS_CACHE", "NIM_CACHE_PATH",
        "NIM_REPOSITORY_OVERRIDE",
    }
)  # fmt: skip
REMOTE_CODE_ENV = "NIM_TRUST_CUSTOM_CODE"
PROXY_ENV = frozenset({"HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY"})
# the arguments and variables that need no review line in the plan
DOCUMENTED_ARGS = frozenset(
    {
        "--tensor-parallel-size", "--pipeline-parallel-size", "--max-model-len",
        "--enable-lora", "--gpu-memory-utilization", "--kv-cache-dtype", "--max-num-seqs",
        "--max-num-batched-tokens", "--enable-prefix-caching", "--enable-chunked-prefill",
        "--dtype", "--quantization", "--enable-auto-tool-choice", "--tool-call-parser",
        "--reasoning-parser", "-tp", "-pp",
    }
)  # fmt: skip
DOCUMENTED_ENV = frozenset(
    {
        "NIM_MODEL_PATH", "NIM_SERVED_MODEL_NAME", "NIM_MODEL_PROFILE", "NIM_MAX_MODEL_LEN",
        "NIM_LOG_LEVEL", "NIM_HTTP_API_PORT",
    }
)  # fmt: skip


def normalise_flag(token: object) -> str | None:
    """The name of an option token, or None for a value.

    A token that starts with `-` is an option; its name is the text before the first `=`,
    lower-cased, with `_` read as `-` so a refused name is caught in either spelling (the NIM
    rejects the underscore spelling itself, which `underscore_flag` reports).
    """
    if not isinstance(token, str) or not token.startswith("-"):
        return None
    return token.partition("=")[0].lower().replace("_", "-")


def _abbreviates(name: str, full: str) -> bool:
    """True when name is full, or a prefix of it with at least 3 characters after the dashes."""
    return name == full or (len(name.lstrip("-")) >= 3 and full.startswith(name))


def arg_refusal(token: object) -> tuple[str, str] | None:
    """How a campaign treats an engine argument: (`refused` or `remote_code`, name), or None.

    A name is refused when it equals a refused one or abbreviates it (conservative: the engine's
    parser may accept a unique prefix, so `--trust-remote` is refused and the fix says to write
    the full flag). `--no-trust-remote-code` is not a refusal. A name that holds `plugin` or
    starts with `--ssl-` is refused too.
    """
    name = normalise_flag(token)
    if name is None:
        return None
    if _abbreviates(name, REMOTE_CODE_ARG):
        return "remote_code", name
    if name.startswith("--ssl-") or name == "--ssl" or "plugin" in name:
        return "refused", name
    if any(_abbreviates(name, full) for full in _REFUSED_ARGS):
        return "refused", name
    return None


def pins_profile(token: object) -> bool:
    """True when an argument chooses the parallel layout (TP, PP) or LoRA."""
    name = normalise_flag(token)
    return name is not None and any(_abbreviates(name, pin) for pin in PIN_ARGS)


def leading_values(args: list[str]) -> list[str]:
    """The tokens before the first option: a model given as a positional argument sits here."""
    out: list[str] = []
    for token in args:
        if token.startswith("-"):
            break
        out.append(token)
    return out


def positional_values(args: list[str]) -> list[str]:
    """The tokens that are positional: those before the first option and all after a `--`."""
    out = leading_values(args)
    if "--" in args:
        out += args[args.index("--") + 1 :]
    return out


def source_valued(args: list[str]) -> bool:
    """True when any token that is not an option is a `scheme://` reference.

    No documented engine option takes one as a value; a model given after an option is still a
    model given on the launch line.
    """
    return any(not t.startswith("-") and _SCHEME.match(t) for t in args)


def underscore_flag(token: object) -> bool:
    """True for a `--long_option` spelled with an underscore: the NIM's parser rejects it."""
    return (
        isinstance(token, str)
        and token.startswith("--")
        and "_" in token.partition("=")[0]
    )


def spelling_problem(token: object) -> str | None:
    """`underscores` or `capital letters` for a long option the NIM's parser would reject, else None.

    The rule (the same as the sibling deploy skill): a long option equals its lower-case hyphen
    spelling exactly. argparse is case sensitive and takes hyphens only, so `--max_model_len`
    and `--Max-Model-Len` end in `unrecognized arguments`. Short flags and values are left alone.
    """
    if not isinstance(token, str) or not token.startswith("--"):
        return None
    spelled = token.partition("=")[0]
    if "_" in spelled:
        return "underscores"
    if spelled != spelled.lower():
        return "capital letters"
    return None


def looks_like_source(token: str) -> bool:
    """True for a value that names a model: a `scheme://` reference or an absolute path."""
    return bool(_SCHEME.match(token)) or token.startswith("/")


def env_refusal(name: object) -> str | None:
    """`refused`, `remote_code` or `proxy` for an environment name, else None (compared upper)."""
    if not isinstance(name, str):
        return None
    upper = name.upper()
    if upper in REFUSED_ENV:
        return "refused"
    if upper == REMOTE_CODE_ENV:
        return "remote_code"
    if upper in PROXY_ENV:
        return "proxy"
    return None


def truthy(value: object) -> bool:
    """True for a value that switches a feature on (true, 1, yes, on, any case)."""
    return str(value).strip().lower() in ("1", "true", "yes", "on")


def unreviewed_args(args: list[str]) -> list[str]:
    """Option names outside the documented set, in order, each once (listed in the plan)."""
    seen: list[str] = []
    for token in args:
        name = normalise_flag(token)
        skip = name in DOCUMENTED_ARGS or name == "--no-trust-remote-code"
        if name is None or skip or name.lstrip("-").isdigit():  # a negative number is a value
            continue
        if name not in seen:
            seen.append(name)
    return seen


def unreviewed_env(names: list[str]) -> list[str]:
    """Environment names outside the documented set, each once (a proxy variable is listed)."""
    out: list[str] = []
    for name in names:
        if name.upper() in DOCUMENTED_ENV or env_refusal(name) in ("refused", "remote_code"):
            continue
        if name not in out:
            out.append(name)
    return out
