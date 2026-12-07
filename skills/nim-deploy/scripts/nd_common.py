#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""One import for the shared helpers of the nim-deploy scripts: `import nd_common as nd`.

nd_state holds the run state, the transitions and the JSON output contract; nd_render holds the
YAML writer, strict input parsing and the open/close steps of a render. Stdlib only.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nd_state
from nd_render import *  # noqa: F403
from nd_state import *  # noqa: F403

_SCRUB = re.compile(
    r"nvapi-[A-Za-z0-9_-]+|hf_[A-Za-z0-9]{8,}|(?i:bearer)\s+\S+|AKIA[0-9A-Z]{16}"
    r"|X-Amz-[A-Za-z-]+=\S+|[?&](?:token|key|signature)=\S+"
)


_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def scrub(text: str) -> str:
    """Replace credential shapes, e-mail addresses and the values of NGC_API_KEY and HF_TOKEN in
    the process environment; every log line the scripts print or store goes through it."""
    cleaned = _EMAIL.sub("[email]", _SCRUB.sub("[redacted]", str(text)))
    for name in ("NGC_API_KEY", "HF_TOKEN"):
        value = os.environ.get(name, "")
        if len(value) >= 4:
            cleaned = cleaned.replace(value, "[redacted]")
    return cleaned


def clip(text: Any, limit: int = 128) -> str:
    """A value read from an untrusted answer (an image label, `/v1/models`, `/v1/metadata`, a
    file name): control characters removed, at most `limit` characters, credentials scrubbed."""
    plain = "".join(char for char in str(text) if char.isprintable() or char == " ")
    return scrub(plain)[:limit]


if __name__ == "__main__":
    nd_state.emit(True, "library", "done", {"note": "import this module; it has no command line"})
