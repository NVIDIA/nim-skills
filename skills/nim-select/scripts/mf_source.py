#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""mf_source: the model a model-free NIM is asked to serve, and what can be read about it
before anything is pulled.

`parse_source` turns what the user typed into one canonical `NIM_MODEL_PATH` string (a Hugging Face
id, a local folder, or a pass-through source such as `ngc://`). `HubClient` reads the public model
record and `config.json` of a Hugging Face repository, anonymously: no token is read or sent, the
host is built in, and the answer is hostile input (it is checked, capped and never echoed).
`read_local` reads `config.json` and the file sizes of a folder on this machine and opens no
weight file. This is the only module that names huggingface.co. Stdlib only. Run directly, it
prints a notice: it has no command of its own.
"""

from __future__ import annotations

import argparse
import dataclasses
import http.client
import json
import os
import re
import stat
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ns_common as ns

HF_BASE = "https://huggingface.co"  # built in: no environment variable changes it
USER_AGENT = "nim-select/0.1"
TIMEOUT = 20.0  # seconds, per socket operation of a request
DEADLINE = 60.0  # seconds, for one whole request (a server that sends a byte now and then)
INFO_CAP = 8 * 1024 * 1024  # bytes read of the model record
CONFIG_CAP = 1024 * 1024  # bytes read of config.json (the Hub's or a folder's)
INDEX_CAP = 4 * 1024 * 1024  # bytes read of model.safetensors.index.json
MAX_SIBLINGS = 50_000
MAX_ENTRIES = 20_000  # entries a model folder may hold
MAX_DEPTH = 12  # levels a model folder may nest
INCOMPLETE_SUFFIX = ".incomplete"  # what an interrupted Hugging Face download leaves behind (as in mf_estimate)
MAX_SOURCE = 512  # characters of a source

SEG = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,95}")
REV = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")
LSEG = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,127}")
KEY_SEG = re.compile(r"[A-Za-z0-9._-]{1,255}")
SERVED_NAME = re.compile(r"[A-Za-z0-9/][A-Za-z0-9._/-]{0,127}")
SHA = re.compile(r"[0-9a-f]{40}")
# Folders a same-path mount would shadow inside the container, and the folders under them.
LOCAL_REFUSED = (
    "/opt/nim", "/workspace", "/usr", "/etc", "/bin", "/sbin", "/lib", "/lib64", "/proc", "/sys",
    "/dev", "/boot", "/run", "/root", "/home/nim",
)  # fmt: skip
CREDENTIALS = {
    "ngc": ["NGC_API_KEY"],
    "s3": ["AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"],
    "gs": ["GOOGLE_APPLICATION_CREDENTIALS"],
    "modelscope": ["MODELSCOPE_API_TOKEN"],
}
PASS_THROUGH = ("ngc", "s3", "gs", "modelscope")
SOURCE_FIX = (
    "Give hf://ORG/MODEL[:REVISION], ORG/MODEL, or an absolute folder such as "
    "/data/models/my-llama; ngc://, s3://, gs:// and modelscope:// are passed through but cannot "
    "be sized"
)
FORBIDDEN_CHARS = re.compile(r"[?#@%\\\s\x00-\x1f\x7f]")
SCHEMES = ("file", "local", "http", "https", "ssh", "ftp", "git")


def clip(text: object, limit: int = 128) -> str:
    """`text` for a message: control characters removed, at most `limit` characters. Every value
    that comes from an answer of the Hub or from a folder goes through it before it is printed."""
    cleaned = "".join(ch if ch.isprintable() else " " for ch in str(text))
    cleaned = " ".join(cleaned.split())
    return cleaned if len(cleaned) <= limit else cleaned[: limit - 3] + "..."


def shown(value: object, limit: int = 64) -> str:
    """A string from a repository's own files for `reasons` or `facts`: only when it is a plain
    name (`[A-Za-z0-9._-]`, at most `limit` characters), else `unrecognized`. A repository owner
    cannot write a sentence into what the agent reads this way."""
    if isinstance(value, str) and re.fullmatch(rf"[A-Za-z0-9._-]{{1,{limit}}}", value):
        return value
    return "unrecognized"


@dataclasses.dataclass(frozen=True)
class Source:
    """A model source in its canonical form. `uri` is the exact `NIM_MODEL_PATH`; `repo` is
    `ORG/NAME` (hf, modelscope) or the NGC path; `revision` is the revision or version named in
    the source, else None; `path` is the folder of a local source."""

    kind: str
    raw: str
    uri: str
    repo: str | None = None
    revision: str | None = None
    path: str | None = None


def invalid(raw: str, why: str) -> ns.ScriptError:
    """`model_source_invalid` (exit 2): the reason and the accepted forms (SOURCE_FIX), never the
    source itself: a pasted URL may carry a credential, and clipping a value does not redact it."""
    return ns.ScriptError("model_source_invalid", f"the model source is not valid: {why}", SOURCE_FIX)


def valid_segment(text: str) -> bool:
    return bool(SEG.fullmatch(text)) and ".." not in text and not text.endswith(".")


def split_id(text: str) -> tuple[str, str | None] | None:
    """`ORG/NAME[:REV]` -> (`ORG/NAME`, REV or None); None when it breaks the grammar."""
    body, colon, revision = text.partition(":")
    parts = body.split("/")
    if len(parts) != 2 or not all(valid_segment(p) for p in parts):
        return None
    if colon and not REV.fullmatch(revision):
        return None
    return body, (revision if colon else None)


def parse_local(raw: str) -> Source:
    if len(raw) > MAX_SOURCE:
        raise invalid(raw, "longer than 512 characters")
    if raw == "/" or os.path.normpath(raw) != raw:
        raise invalid(raw, "give the absolute path without `..`, `.` or a trailing `/`")
    segments = raw[1:].split("/")
    if not all(LSEG.fullmatch(p) for p in segments):
        raise invalid(raw, "a folder name may hold only letters, digits and `._+-`")
    for refused in LOCAL_REFUSED:
        if raw == refused or raw.startswith(refused + "/"):
            raise invalid(raw, f"{refused} is a folder of the NIM container")
    return Source("local", raw, raw, path=raw)


def parse_source(text: str) -> Source:
    """The canonical source of what the user typed (the grammar of references/model-free.md).

    `hf://ORG/NAME[:REV]` and the bare `ORG/NAME[:REV]` are Hugging Face; `/abs/dir` is a local
    folder; `ngc://ORG[/TEAM]/NAME:VERSION`, `s3://`, `gs://` and `modelscope://` are passed
    through. Raises ScriptError `model_source_invalid` (exit 2) for anything else, and
    `model_source_relative_path` (exit 2) for a bare value that is a relative path here. Pure but
    for that one `os.path.exists` of a bare value."""
    raw = text if isinstance(text, str) else ""
    if not raw or raw != raw.strip():
        raise invalid(raw, "empty, or with spaces around it")
    if len(raw) > MAX_SOURCE:
        raise invalid(raw, "longer than 512 characters")
    if raw.startswith("-"):
        raise invalid(raw, "it starts with `-`")
    if FORBIDDEN_CHARS.search(raw):
        raise invalid(raw, "no `?`, `#`, `@`, `%`, backslash, space or control character")
    if raw.startswith("/"):
        return parse_local(raw)
    scheme, sep, rest = raw.partition("://")
    if not sep:
        parsed = split_id(raw)
        if parsed is None:
            raise invalid(raw, "not an ORG/MODEL id (a relative path is refused too)")
        if os.path.exists(raw):
            raise ns.ScriptError(
                "model_source_relative_path",
                "the model source is also a path in the current folder",
                "Give the absolute path of the folder, or hf://ORG/MODEL for the Hugging Face "
                "repository",
            )
        repo, revision = parsed
        uri = f"hf://{repo}" + (f":{revision}" if revision else "")
        return Source("hf", raw, uri, repo, revision)
    if scheme.lower() in SCHEMES or scheme not in ("hf", "modelscope", "ngc", "s3", "gs"):
        raise invalid(raw, "this scheme is not a model source")
    if scheme in ("hf", "modelscope"):
        parsed = split_id(rest)
        if parsed is None:
            raise invalid(raw, "not hf://ORG/MODEL[:REVISION]")
        repo, revision = parsed
        return Source(scheme, raw, raw, repo, revision)
    if scheme == "ngc":
        body, colon, version = rest.rpartition(":")
        parts = body.split("/")
        if not colon or len(parts) not in (2, 3) or not all(valid_segment(p) for p in parts):
            raise invalid(raw, "not ngc://ORG[/TEAM]/NAME:VERSION (the version is required)")
        if not REV.fullmatch(version):
            raise invalid(raw, "the NGC version breaks the grammar")
        return Source("ngc", raw, raw, body, version)
    if scheme in ("s3", "gs"):
        bucket, slash, key = rest.partition("/")
        keys = key.split("/") if key else []
        if (
            not valid_segment(bucket)
            or not slash
            or not keys
            or not all(KEY_SEG.fullmatch(p) and p not in (".", "..") for p in keys)
        ):
            raise invalid(raw, f"not {scheme}://BUCKET/KEY")
        return Source(scheme, raw, raw, f"{bucket}/{key}")
    raise invalid(raw, "this scheme is not a model source")  # not reached


def served_name_default(src: Source) -> str | None:
    """The served model name a source gets when the user names none: `ORG/NAME` (Hugging Face,
    ModelScope, NGC: the first and the last name), the last two names of an s3 or gs key, the
    folder's own name for a local folder (`+` becomes `-`). None when no valid name results."""
    if src.kind == "local":
        name = Path(src.path or "").name.replace("+", "-")
    elif src.kind in ("s3", "gs"):
        name = "/".join((src.repo or "").split("/")[-2:])
    elif src.repo:
        parts = src.repo.split("/")
        name = f"{parts[0]}/{parts[-1]}"
    else:
        return None
    return name if SERVED_NAME.fullmatch(name) else None


def check_served_name(name: str) -> str:
    """`name` when it is a valid `--served-model-name` (1 to 128 characters of `[A-Za-z0-9._/-]`,
    the first not `.` or `-`, no `:`), else ScriptError `bad_input`."""
    if SERVED_NAME.fullmatch(name):
        return name
    raise ns.ScriptError(
        "bad_input",
        f"--served-model-name {clip(name, 40)!r} is not a valid served name",
        "Use 1 to 128 characters of letters, digits and `._/-`, with no `:`",
    )


def tokenizer_hint(src: Source) -> str | None:
    """`ORG/NAME` of a Hugging Face source, else None: the tokenizer to give nim-benchmark."""
    return src.repo if src.kind == "hf" else None


def credentials_for(src: Source) -> list[str]:
    """Names of the variables the NIM needs for this source (never a value)."""
    return list(CREDENTIALS.get(src.kind, []))


# --- hostile JSON -----------------------------------------------------------------------------


class NonFiniteJSON(ValueError):
    """JSON that holds a number that is not finite (NaN, Infinity, 1e999999)."""


def _no_constant(name: str) -> Any:
    raise NonFiniteJSON(f"{name} is not JSON")


def _finite(text: str) -> float:
    value = float(text)
    if value in (float("inf"), float("-inf")):
        raise NonFiniteJSON("a number that is not finite")
    return value


def load_json(raw: bytes) -> Any:
    """The JSON in `raw`: ValueError for NaN, Infinity (also a number such as 1e999999), text that
    is not UTF-8 or JSON, or nesting that is too deep."""
    try:
        return json.loads(raw.decode("utf-8-sig"), parse_constant=_no_constant, parse_float=_finite)
    except RecursionError as exc:
        raise ValueError("nested too deep") from exc


# --- Hugging Face ----------------------------------------------------------------------------

HF_FIX_NETWORK = (
    "Check the network or proxy and retry once; or run list-model-profiles after the pull "
    "(nim-deploy)"
)
HF_BAD_FIX = (
    "Something other than the expected Hugging Face route answered; a redirect to another host "
    "is never followed. Check the proxy, or give a local folder"
)


@dataclasses.dataclass
class HubModel:
    """What the Hub says about one repository, each field checked. `config` is None with
    `config_problem` `gated`, `missing`, `unreadable`, `not_json` or `non_finite` (then
    `config_detail`)."""

    repo: str
    sha: str | None
    gated: bool
    siblings: list[dict[str, Any]]
    parameters: dict[str, int] | None
    config: dict[str, Any] | None = None
    config_problem: str | None = None
    config_detail: str | None = None
    corrected_from: str | None = None
    pinned: bool = True  # config.json was read at the same commit as the file sizes


def _int_or_none(value: object) -> int | None:
    if isinstance(value, int) and not isinstance(value, bool) and 0 <= value < 2**50:
        return value
    return None


def clean_info(info: object, requested: str) -> tuple[str, str | None, bool, list[dict[str, Any]], dict[str, int] | None]:
    """(repo, sha, gated, siblings, parameters) of a model record, every field checked: a field of
    the wrong type is dropped, never trusted. The record must name the repository asked for: the
    id may differ in case only (the Hub's canonical spelling, which a redirect also answers); a
    record for another repository is `hf_bad_response`, redirected or not."""
    if not isinstance(info, dict):
        raise ns.ScriptError(
            "hf_bad_response", "the model record is not a JSON object", HF_BAD_FIX, ns.EXIT_EXTERNAL
        )
    found = info.get("id")
    repo = found if isinstance(found, str) and split_id(found) == (found, None) else requested
    if repo.lower() != requested.lower():
        raise ns.ScriptError(  # a renamed repository is another repository: it is never sized as this one
            "hf_bad_response",
            "the model record names another repository than the one asked for",
            HF_BAD_FIX,
            ns.EXIT_EXTERNAL,
        )
    sha = info.get("sha") if isinstance(info.get("sha"), str) and SHA.fullmatch(info["sha"]) else None
    gated = info.get("gated") not in (False, None)
    siblings: list[dict[str, Any]] = []
    raw_siblings = info.get("siblings")
    for item in raw_siblings if isinstance(raw_siblings, list) else []:
        name = item.get("rfilename") if isinstance(item, dict) else None
        if isinstance(name, str) and 0 < len(name) <= 256 and "\x00" not in name:
            siblings.append({"rfilename": name, "size": _int_or_none(item.get("size"))})
        if len(siblings) >= MAX_SIBLINGS:
            break
    parameters: dict[str, int] | None = None
    tensors = info.get("safetensors")
    if isinstance(tensors, dict) and isinstance(tensors.get("parameters"), dict):
        counts = {
            str(k)[:16]: n
            for k, v in list(tensors["parameters"].items())[:32]
            if (n := _int_or_none(v)) is not None
        }
        parameters = counts or None
    return repo, sha, gated, siblings, parameters


class HubClient:
    """Reads two public routes of Hugging Face, anonymously (HF_BASE): the model record
    (`/api/models/ORG/NAME?blobs=true`, or `.../revision/REV?blobs=true`) and `config.json`
    (`/ORG/NAME/raw/REV/config.json`; `/resolve/` answers a redirect and is not used). Every
    request goes through `ns.open_url`, with fixed headers and no `Authorization`, a 20 s limit
    and a capped body. A redirect is followed once only when it stays on the same host and names
    one of those two routes for the same repository up to case (a differently cased id answers
    one), else `hf_bad_response`; the record must name that repository too. config.json is read
    at the commit the record names, so it is the same snapshot as the file sizes."""

    def __init__(self, opener: Any = None) -> None:
        self.opener = opener

    # one request, no redirect: (status, headers, body)
    def _once(self, path: str, cap: int) -> tuple[int, Any, bytes]:
        request = urllib.request.Request(
            HF_BASE + path,
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            method="GET",
        )
        opener = self.opener or ns.open_url
        try:
            with opener(request, TIMEOUT) as response:
                body = response.read(cap + 1)
                status, headers = int(response.status), response.headers
        except urllib.error.HTTPError as exc:
            try:
                body = exc.read(4096)
            except (OSError, http.client.HTTPException):
                body = b""
            status, headers = int(exc.code), exc.headers
            exc.close()
        except (urllib.error.URLError, TimeoutError, OSError, http.client.HTTPException) as exc:
            raise ns.ScriptError(
                "hf_unreachable",
                f"cannot reach huggingface.co: {clip(getattr(exc, 'reason', exc))}",
                HF_FIX_NETWORK,
                ns.EXIT_EXTERNAL,
            ) from exc
        if status == 200 and len(body) > cap:
            raise ns.ScriptError(
                "hf_bad_response",
                f"the answer for {clip(path, 60)} is larger than {cap:,} bytes",
                HF_BAD_FIX,
                ns.EXIT_EXTERNAL,
            )
        return status, headers, body

    def _route(self, location: str | None, shape: str, revision: str, repo: str) -> str | None:
        """The path of the one hop a redirect may take, or None. `shape` is `info` or `config`;
        the target must name `repo`, the repository asked for, up to its case (a redirect to the
        canonical spelling): another repository is never followed."""
        if not location:
            return None
        parts = urllib.parse.urlsplit(location)
        base = urllib.parse.urlsplit(HF_BASE)
        if parts.scheme or parts.netloc:
            if (parts.scheme, parts.netloc) != (base.scheme, base.netloc):
                return None
        elif not location.startswith("/") or location.startswith("//"):
            return None
        segments = [s for s in parts.path.split("/") if s != ""]
        if "//" in parts.path:
            return None
        if shape == "info" and segments[:2] == ["api", "models"]:
            rest = segments[2:]
            if len(rest) == 2 and revision == "main":
                tail = None
            elif len(rest) == 4 and rest[2] == "revision" and rest[3] == revision:
                tail = rest[3]
            else:
                return None
            target = "/".join(rest[:2])
            if split_id(target) != (target, None) or target.lower() != repo.lower():
                return None
            return f"/api/models/{target}" + (f"/revision/{tail}" if tail else "") + "?blobs=true"
        if shape == "config" and len(segments) == 5 and segments[2] == "raw":
            target = "/".join(segments[:2])
            if split_id(target) != (target, None) or target.lower() != repo.lower():
                return None
            if segments[3] != revision or segments[4] != "config.json":
                return None
            return f"/{target}/raw/{revision}/config.json"
        return None

    def _once_within(self, path: str, cap: int) -> tuple[int, Any, bytes]:
        """`_once` with a limit on the whole request, however slowly the answer arrives."""

        def late(why: str) -> tuple[int, Any, bytes]:
            raise ns.ScriptError(
                "hf_unreachable", f"huggingface.co {why}", HF_FIX_NETWORK, ns.EXIT_EXTERNAL
            )

        return ns.within(DEADLINE, lambda: self._once(path, cap), late, reraise=True)

    def _get(self, path: str, cap: int, shape: str, revision: str, repo: str) -> tuple[int, Any, bytes]:
        status, headers, body = self._once_within(path, cap)
        if 300 <= status < 400:
            hop = self._route(headers.get("Location") if headers else None, shape, revision, repo)
            if hop is None:
                raise ns.ScriptError(
                    "hf_bad_response",
                    f"huggingface.co answered HTTP {status}, a redirect that is not the "
                    "canonical spelling of the id of this repository",
                    HF_BAD_FIX,
                    ns.EXIT_EXTERNAL,
                )
            status, headers, body = self._once_within(hop, cap)
            if 300 <= status < 400:
                raise ns.ScriptError(
                    "hf_bad_response",
                    f"huggingface.co answered HTTP {status} twice in a row; a second redirect is "
                    "never followed",
                    HF_BAD_FIX,
                    ns.EXIT_EXTERNAL,
                )
            return status, headers, body
        return status, headers, body

    def model_info(self, repo: str, revision: str | None) -> tuple[Any, str]:
        """(the model record, the id as the Hub spells it). Errors: `hf_bad_revision` (404 with
        an invalid revision), `hf_not_found_or_private` (401, 403, 404), `hf_rate_limited` (429),
        `hf_http_error` (other statuses), `hf_bad_response` (not JSON, a redirect elsewhere)."""
        rev = revision or "main"
        path = f"/api/models/{repo}" + (f"/revision/{revision}" if revision else "") + "?blobs=true"
        status, headers, body = self._get(path, INFO_CAP, "info", rev, repo)
        self.check_status(status, headers, body, repo)
        try:
            return load_json(body), repo
        except ValueError:
            raise ns.ScriptError(
                "hf_bad_response",
                "the model record is not JSON (a proxy page may have answered)",
                HF_BAD_FIX,
                ns.EXIT_EXTERNAL,
            ) from None

    @staticmethod
    def check_status(status: int, headers: Any, body: bytes, repo: str) -> None:
        if status == 200:
            return
        said = ""
        if headers:
            said = headers.get("X-Error-Message") or ""
        said = (said + " " + body[:300].decode("utf-8", "replace")).lower()
        if status == 404 and "rev" in said and "invalid" in said:
            raise ns.ScriptError(
                "hf_bad_revision",
                f"{repo} has no such revision",
                "Use a branch, a tag or the full 40-character commit hash",
                ns.EXIT_PRECONDITION,
            )
        if status in (401, 403, 404):
            raise ns.ScriptError(
                "hf_not_found_or_private",
                f"huggingface.co has no public repository {repo} (HTTP {status}; a private or "
                "misspelled repository answers the same way without a token)",
                "Check the id on huggingface.co; a private or misspelled repository answers the "
                "same way without a token. For a private one the user deploys with HF_TOKEN; "
                "this skill cannot size it. The model id was sent to huggingface.co in the URL: "
                "for a confidential name give a local folder instead",
                ns.EXIT_PRECONDITION,
            )
        if status == 429:
            raise ns.ScriptError(
                "hf_rate_limited",
                "huggingface.co asks for fewer requests (HTTP 429)",
                "Wait a few minutes and retry once; or run list-model-profiles after the pull "
                "(nim-deploy)",
                ns.EXIT_EXTERNAL,
            )
        raise ns.ScriptError(
            "hf_http_error",
            f"huggingface.co answered HTTP {status} for {repo}",
            HF_FIX_NETWORK,
            ns.EXIT_EXTERNAL,
        )

    def config(self, repo: str, revision: str | None) -> tuple[dict[str, Any] | None, str | None, str | None]:
        """(config.json, problem, detail): `gated` for a 401 or 403 (the files need an account),
        `missing` for a 404, `not_json` when the body is no JSON object, `non_finite` for a NaN or Infinity; never an error for
        these, the caller sizes the weights alone."""
        rev = revision or "main"
        status, headers, body = self._get(f"/{repo}/raw/{rev}/config.json", CONFIG_CAP, "config", rev, repo)
        if status in (401, 403):
            return None, "gated", None
        if status == 404:
            return None, "missing", None
        if status != 200:
            self.check_status(status, headers, body, repo)
        try:
            data = load_json(body)
        except NonFiniteJSON:
            return None, "non_finite", "config.json has a number that is not finite"
        except ValueError:
            return None, "not_json", "config.json is not valid JSON"
        if not isinstance(data, dict):
            return None, "not_json", "config.json is not a JSON object"
        return data, None, None

    def fetch(self, src: Source) -> HubModel:
        """The model record and config.json of a Hugging Face source. config.json is read at the
        commit the record names (its validated `sha`), so the file sizes and the config are one
        snapshot even when the branch moves between the two requests. Without such a commit (the
        record gives none, and the source names no full commit hash) the config is read at the
        revision asked for and `pinned` is False: the two answers are not claimed to be one
        snapshot."""
        assert src.repo is not None
        info, requested = self.model_info(src.repo, src.revision)
        repo, sha, gated, siblings, parameters = clean_info(info, requested)
        pin = sha or (src.revision if src.revision and SHA.fullmatch(src.revision) else None)
        model = HubModel(repo, sha, gated, siblings, parameters, pinned=pin is not None)
        if repo != src.repo:
            model.corrected_from = src.repo
        model.config, model.config_problem, model.config_detail = self.config(repo, pin or src.revision)
        return model


# --- a folder on this machine -----------------------------------------------------------------


@dataclasses.dataclass
class FolderStats:
    files: int
    bytes: int
    incomplete: int = 0  # files named `*.incomplete` at any depth: what an interrupted download leaves


def _inside(real: str, root: str) -> bool:
    try:
        return os.path.commonpath([real, root]) == root
    except ValueError:
        return False


def _raise(exc: OSError) -> None:
    raise exc


def check_model_folder(path: str) -> tuple[str, FolderStats]:
    """The real path of a model folder and its size, after the one walk rule every skill applies
    before a folder is mounted: it is walked without following a link; each entry is read with
    `lstat`; a link must resolve inside the folder (judged by the real path and
    `os.path.commonpath`, never a string prefix), and a link to a folder is counted, never walked;
    at most MAX_ENTRIES entries and MAX_DEPTH levels. A link that leaves the folder (a Hugging
    Face cache `snapshots/` folder) is `local_path_symlink_escape`: a container that mounts only
    the folder cannot read it. The walk also counts the files named `*.incomplete`, wherever they
    are (Hugging Face keeps an unfinished download in `.cache/huggingface/download/`), by name only."""
    try:
        root = os.path.realpath(path)
        info = os.stat(root)
    except FileNotFoundError:
        raise ns.ScriptError(
            "local_path_not_found",
            f"the folder {clip(path, 100)} does not exist on this machine",
            "Give the absolute path as seen from this machine; if the folder is on the GPU host, "
            "run the check there",
            ns.EXIT_PRECONDITION,
        ) from None
    except OSError as exc:
        raise ns.ScriptError(
            "local_path_unreadable",
            f"cannot read {clip(path, 100)}: {exc.strerror}",
            "Give a folder this user can read",
            ns.EXIT_PRECONDITION,
        ) from exc
    if not stat.S_ISDIR(info.st_mode):
        raise ns.ScriptError(
            "local_path_not_found",
            f"{clip(path, 100)} is not a folder",
            "Give the absolute path of the folder that holds config.json and the weights",
            ns.EXIT_PRECONDITION,
        )
    entries = files = size = unfinished = 0

    def too_large(what: str) -> ns.ScriptError:
        return ns.ScriptError(
            "local_path_too_large",
            f"the folder {clip(path, 100)} {what}",
            f"Give a folder of at most {MAX_ENTRIES:,} files, {MAX_DEPTH} levels deep",
            ns.EXIT_PRECONDITION,
        )

    try:
        for here, folders, names in os.walk(root, onerror=_raise, followlinks=False):
            depth = 0 if here == root else here[len(root) :].count(os.sep)
            if depth > MAX_DEPTH:
                raise too_large(f"is more than {MAX_DEPTH} levels deep")
            walked = []
            for name in [*folders, *names]:
                entries += 1
                if entries > MAX_ENTRIES:
                    raise too_large(f"holds more than {MAX_ENTRIES:,} entries")
                full = os.path.join(here, name)
                mode = os.lstat(full)
                if stat.S_ISLNK(mode.st_mode):
                    real = os.path.realpath(full)
                    if not _inside(real, root):
                        raise ns.ScriptError(
                            "local_path_symlink_escape",
                            f"{clip(name, 60)} in the folder is a link that leaves it",
                            "A container that mounts only the folder cannot read a file outside "
                            "it (a Hugging Face cache snapshots/ folder is the usual case). Give "
                            "a folder of real files, such as one made by `huggingface-cli "
                            "download --local-dir` or `cp -L`",
                            ns.EXIT_PRECONDITION,
                        )
                    if os.path.isfile(real):
                        files += 1
                        size += os.stat(real).st_size
                        if name.endswith(INCOMPLETE_SUFFIX):
                            unfinished += 1
                elif stat.S_ISREG(mode.st_mode):
                    files += 1
                    size += mode.st_size
                    if name.endswith(INCOMPLETE_SUFFIX):
                        unfinished += 1
                if name in folders and not stat.S_ISLNK(mode.st_mode):
                    walked.append(name)
            folders[:] = walked
    except ns.ScriptError:
        raise
    except OSError as exc:
        raise ns.ScriptError(
            "local_path_unreadable",
            f"cannot read the folder {clip(path, 100)}: {exc.strerror}",
            "Give a folder this user can read",
            ns.EXIT_PRECONDITION,
        ) from exc
    return root, FolderStats(files, size, unfinished)


@dataclasses.dataclass
class LocalModel:
    path: str
    stats: FolderStats
    siblings: list[dict[str, Any]]
    config: dict[str, Any] | None
    config_problem: str | None
    config_detail: str | None
    index_total_size: int | None
    index_shards: list[str] | None = None  # the shard names model.safetensors.index.json lists


def _read_regular(root: str, name: str, cap: int) -> bytes | None:
    """The bytes of the file `name` of the folder (at most `cap`), None when there is none. The
    file is judged by `lstat` and `S_ISREG` on its real path, opened without following a link and
    without blocking: a FIFO or a device is `local_path_not_regular` and never opened; a file
    over `cap` is `local_path_too_large`."""
    full = os.path.join(root, name)
    try:
        os.lstat(full)
    except FileNotFoundError:
        return None
    real = os.path.realpath(full)
    if not _inside(real, root):
        raise ns.ScriptError(
            "local_path_symlink_escape",
            f"{name} is a link that leaves the folder",
            "Give a folder of real files",
            ns.EXIT_PRECONDITION,
        )
    try:
        info = os.lstat(real)
        if not stat.S_ISREG(info.st_mode):
            raise ns.ScriptError(
                "local_path_not_regular",
                f"{name} is not a regular file",
                "Give a folder of regular files",
                ns.EXIT_PRECONDITION,
            )
        if info.st_size > cap:
            raise ns.ScriptError(
                "local_path_too_large",
                f"{name} is larger than {cap:,} bytes",
                "Give the folder of a Hugging Face checkpoint (config.json is a few KB)",
                ns.EXIT_PRECONDITION,
            )
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        handle = os.open(real, flags)
        with os.fdopen(handle, "rb") as stream:
            opened = os.fstat(stream.fileno())
            if not stat.S_ISREG(opened.st_mode):
                raise ns.ScriptError(
                    "local_path_not_regular",
                    f"{name} is not a regular file",
                    "Give a folder of regular files",
                    ns.EXIT_PRECONDITION,
                )
            data = stream.read(cap + 1)
    except OSError as exc:
        raise ns.ScriptError(
            "local_path_unreadable",
            f"cannot read {name}: {exc.strerror}",
            "Give a folder this user can read",
            ns.EXIT_PRECONDITION,
        ) from exc
    if len(data) > cap:
        raise ns.ScriptError(
            "local_path_too_large",
            f"{name} is larger than {cap:,} bytes",
            "Give the folder of a Hugging Face checkpoint (config.json is a few KB)",
            ns.EXIT_PRECONDITION,
        )
    return data


def _json_problem(name: str, raw: bytes) -> tuple[Any, str | None]:
    """(data, None) or (None, `name:LINE: not valid JSON`): a parse error names the file and the
    line, never the content."""
    try:
        return load_json(raw), None
    except NonFiniteJSON:
        return None, f"{name}: has a number that is not finite"
    except json.JSONDecodeError as exc:
        return None, f"{name}:{exc.lineno}: not valid JSON"
    except ValueError:
        return None, f"{name}: not valid JSON"


def read_local(path: str) -> LocalModel:
    """The checkpoint folder `path`: its top-level file sizes, `config.json` (at most 1 MiB) and
    the `total_size` and the shard names of `model.safetensors.index.json` (at most 4 MiB), and in
    `stats` how many files named `*.incomplete` it holds at any depth. No weight file is opened.
    Errors (exit 3): `local_path_not_found`, `local_path_unreadable`, `local_path_not_regular`,
    `local_path_too_large`, `local_path_symlink_escape`. A config.json that is not JSON is not an
    error: `config_problem` says so and the weights are sized alone."""
    root, stats = check_model_folder(path)
    siblings: list[dict[str, Any]] = []
    try:
        names = sorted(os.listdir(root))
    except OSError as exc:
        raise ns.ScriptError(
            "local_path_unreadable",
            f"cannot read {clip(path, 100)}: {exc.strerror}",
            "Give a folder this user can read",
            ns.EXIT_PRECONDITION,
        ) from exc
    for name in names:
        full = os.path.join(root, name)
        try:
            if os.path.isfile(full):
                siblings.append({"rfilename": name, "size": os.stat(full).st_size})
        except OSError:
            continue
    config: dict[str, Any] | None = None
    problem = detail = None
    raw = _read_regular(root, "config.json", CONFIG_CAP)
    if raw is None:
        problem = "missing"
    else:
        data, why = _json_problem("config.json", raw)
        if why or not isinstance(data, dict):
            problem, detail = ("non_finite" if why and "not finite" in why else "not_json"), why or "config.json is not a JSON object"
        else:
            config = data
    total: int | None = None
    shards: list[str] | None = None
    raw_index = _read_regular(root, "model.safetensors.index.json", INDEX_CAP)
    if raw_index is not None:
        index, _ = _json_problem("model.safetensors.index.json", raw_index)
        meta = index.get("metadata") if isinstance(index, dict) else None
        total = _int_or_none(meta.get("total_size")) if isinstance(meta, dict) else None
        weight_map = index.get("weight_map") if isinstance(index, dict) else None
        if isinstance(weight_map, dict) and weight_map:
            # a value that is no plain name is kept as "" so that it counts as a missing shard
            names = {v if isinstance(v, str) and 0 < len(v) <= 256 else "" for v in weight_map.values()}
            shards = sorted(names)
    return LocalModel(root, stats, siblings, config, problem, detail, total, shards)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Model sources for the model-free command of nim-select; import it, do not "
        "run it.",
        epilog='Example: python3 -I "<SKILL_DIR>/scripts/mf_source.py" --help',
    )
    parser.parse_args(argv)
    ns.emit(True, "library", "done", {"note": "import this module; it has no command of its own"})


if __name__ == "__main__":
    main()
