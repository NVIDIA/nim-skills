#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""Copy tools/eval-fake/ into each skill's evals/environment/fake/, the only files the skill's image sees.

    python tools/sync_eval_fake.py          write the copies
    python tools/sync_eval_fake.py --check  change nothing; exit 1 if any copy differs

Which skill gets which file comes from REQUIRED in tools/eval-fake/tests/test_shared_copies.py."""

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "tools" / "eval-fake"
ALWAYS = ("tests/test_shared_copies.py", "tests/test_fake_tools.py")


def required_files():
    tree = ast.parse((SOURCE / "tests" / "test_shared_copies.py").read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "REQUIRED":
            return ast.literal_eval(node.value)
    raise SystemExit("REQUIRED table not found in tools/eval-fake/tests/test_shared_copies.py")


def main(check):
    differing = []
    for skill, names in required_files().items():
        folder = ROOT / "skills" / skill / "evals" / "environment" / "fake"
        if not folder.is_dir():
            continue
        for name in (*names, *ALWAYS):
            target, wanted = folder / name, (SOURCE / name).read_bytes()
            if target.is_file() and target.read_bytes() == wanted:
                continue
            differing.append(f"skills/{skill}/evals/environment/fake/{name}")
            if not check:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(wanted)
    verb = "differs" if check else "written"
    print("\n".join(f"{verb}: {p}" for p in differing) or "all copies match tools/eval-fake")
    return 1 if check and differing else 0


if __name__ == "__main__":
    sys.exit(main("--check" in sys.argv[1:]))
