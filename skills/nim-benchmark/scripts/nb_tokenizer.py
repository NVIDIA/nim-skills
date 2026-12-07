#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""nb_tokenizer: check that the tokenizer value of a speed run is one the load client can use.

AIPerf loads the tokenizer by its Hugging Face id. A model-free NIM is started with a model
source such as hf://org/model or a folder path; those spellings are not tokenizer ids. This
module refuses them before the plan, so the run does not fail later inside the client:
  an empty value, or one that starts with "-" (it could pass as another option): bad_input.
  a value with a URI scheme (hf://org/model, hf:org/model): bad_input; the fix gives the plain id.
  a host folder with --client docker or kubernetes: tokenizer_not_reachable; the client
    cannot see the host.
  a folder with --client local that is not an absolute path (./tok, ../tok, ~/tok) or is not
    there: tokenizer_not_found. The local client runs in the run folder and the shell does not
    expand a quoted ~, so only an absolute path means the same place to this check and to AIPerf.
A Hugging Face id is not looked up: no network call, no guess. Nothing is rewritten silently.
`builtin` is not an id: it names the tokenizer AIPerf carries inside (no download, no Hugging Face
account), which counts tokens approximately for any other model, so the report says so.
A BioNeMo run has no tokenizer: for that family nothing is checked. Stdlib only.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from nb_common import error

Errors = list[dict[str, str]]

SCHEME = re.compile(r"^[a-z][a-z0-9+.-]*:", re.IGNORECASE)
HF_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*$")
PATH_PREFIXES = ("/", "./", "../", "~")
BUILTIN = "builtin"
PLAIN_ID_FIX = "Give the Hugging Face id (org/model) of the model's tokenizer, without a scheme"


def uri_fix(value: str) -> str:
    """The fix for a value with a URI scheme: name the plain id when it is a Hugging Face one."""
    if value.lower().startswith("hf://"):
        rest = value[len("hf://") :]
        repo, sep, revision = rest.partition(":")
        if HF_ID.fullmatch(repo) and (not sep or re.fullmatch(r"[A-Za-z0-9._-]+", revision)):
            fix = (
                f"Give the Hugging Face id ({repo}) without hf://; the plan shows what runs, "
                "so nothing is rewritten silently"
            )
            if sep:
                fix += (
                    f". The plan cannot pin a revision: the client loads the default one "
                    f"of {repo}"
                )
            return fix
        return (
            "Give the Hugging Face id (org/model) without hf://; the plan shows what runs, "
            "so nothing is rewritten silently"
        )
    return f"{PLAIN_ID_FIX}; the plan shows what runs, so nothing is rewritten silently"


def is_builtin(tokenizer: str | None) -> bool:
    """Whether the value is the built-in tokenizer, whose token counts are approximate."""
    return tokenizer == BUILTIN


def tokenizer_errors(tokenizer: str, client: str, family: str = "llm") -> Errors:
    """Return the errors for a tokenizer value and the load client that will use it.

    `family` is the NIM family of the run: a BioNeMo run has no tokenizer, so none is checked.
    """
    if family == "bionemo" or is_builtin(tokenizer):
        return []
    if not tokenizer or tokenizer.startswith("-"):
        return [
            error(
                "bad_input",
                "--tokenizer is empty or starts with -: it would not be read as a tokenizer id",
                PLAIN_ID_FIX,
            )
        ]
    if SCHEME.match(tokenizer):
        return [
            error(
                "bad_input",
                "--tokenizer is a Hugging Face id, not a URI: the client cannot load a value "
                "with a scheme such as hf://",
                uri_fix(tokenizer),
            )
        ]
    if not tokenizer.startswith(PATH_PREFIXES):
        return []
    if client != "local":
        return [
            error(
                "tokenizer_not_reachable",
                f"--tokenizer is a host folder, and the {client} client cannot reach it",
                "The load client cannot see a host folder; use the Hugging Face id of the base "
                "model, or --client local",
            )
        ]
    if not tokenizer.startswith("/"):
        return [
            error(
                "tokenizer_not_found",
                "--tokenizer is a folder given as a relative path or with ~, and the local client "
                "runs in the run folder, so the path would point to another place",
                "Give the absolute path of the folder that holds the tokenizer files, or the "
                "Hugging Face id of the base model",
            )
        ]
    if not Path(tokenizer).is_dir():
        return [
            error(
                "tokenizer_not_found",
                "--tokenizer names a folder that does not exist on this host",
                "Give the folder that holds the tokenizer files, or the Hugging Face id of the "
                "base model",
            )
        ]
    return []
