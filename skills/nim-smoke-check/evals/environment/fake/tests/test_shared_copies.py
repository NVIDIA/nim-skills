# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The fake host is one tool kept in five skills (each skill folder must stand alone, and the eval
image is built from that folder only). The source is tools/eval-fake/: edit it there and copy the
file to the skills that hold it. This test shows any copy that differs from the source
or from its siblings. A skill installed on its own has no source and no siblings, so it skips."""

from pathlib import Path

import pytest

FAKE = Path(__file__).resolve().parents[1]
# The repository root is the nearest ancestor that holds skills/: this file lives at tools/eval-fake/tests/ in the source
# and at skills/<skill>/evals/environment/fake/tests/ in a copy, so a fixed number of parents cannot serve both.
ROOT = next((parent for parent in FAKE.parents if (parent / "skills").is_dir()), None)
if ROOT is None:  # a skill installed on its own: no repository around it
    pytest.skip("no skills/ folder above this file", allow_module_level=True)
SKILLS = ROOT / "skills"
SOURCE = ROOT / "tools" / "eval-fake"
SIBLINGS = ("nim-select", "nim-deploy", "nim-smoke-check", "nim-benchmark", "nim-tune")
SHARED = ("fake_tool.py", "nim_eval_fake_host.py", "nim_eval_fake_host.pth", "fake_nim.py", "fake_curl.py",
          "tests/test_shared_copies.py", "tests/test_fake_tools.py")
# The files a skill's image installs. A skill folder that is present must hold all of these; the others are not its own
# (nim-select has no fake NIM endpoint and only two skills have the curl shim), so they are not required there.
REQUIRED = {
    "nim-select": ("fake_tool.py", "nim_eval_fake_host.py", "nim_eval_fake_host.pth"),
    "nim-deploy": ("fake_tool.py", "nim_eval_fake_host.py", "nim_eval_fake_host.pth", "fake_nim.py", "fake_curl.py"),
    "nim-smoke-check": ("fake_tool.py", "nim_eval_fake_host.py", "nim_eval_fake_host.pth", "fake_nim.py"),
    "nim-benchmark": ("fake_tool.py", "nim_eval_fake_host.py", "nim_eval_fake_host.pth", "fake_nim.py", "fake_curl.py"),
    "nim-tune": ("fake_tool.py", "nim_eval_fake_host.py", "nim_eval_fake_host.pth", "fake_nim.py"),
}
ALWAYS = ("tests/test_shared_copies.py", "tests/test_fake_tools.py")


def fake_dir(skill):
    return SKILLS / skill / "evals" / "environment" / "fake"


@pytest.mark.parametrize("skill", SIBLINGS)
def test_a_skill_in_this_checkout_keeps_every_file_it_installs(skill):
    if not (SKILLS / skill).is_dir():  # present is decided by the skill folder, so a lost fake/ folder still fails
        pytest.skip(f"{skill} is not in this checkout")
    missing = [name for name in (*REQUIRED[skill], *ALWAYS) if not (fake_dir(skill) / name).is_file()]
    assert not missing, f"{skill} lost fake/{missing}: its image needs them"


@pytest.mark.parametrize("name", SHARED)
def test_every_copy_of_a_shared_file_is_the_same(name):
    copies = {s: fake_dir(s) / name for s in SIBLINGS}
    present = {s: p.read_bytes() for s, p in copies.items() if p.is_file()}
    if len(present) < 2:
        pytest.skip(f"fewer than two skills in this checkout hold fake/{name}")
    first = next(iter(present.values()))
    differ = sorted(s for s, body in present.items() if body != first)
    assert not differ, f"fake/{name} differs in {differ}: copy one version to every skill in {sorted(present)}"


@pytest.mark.parametrize("skill", SIBLINGS)
def test_every_copy_matches_the_source_in_tools(skill):
    if not SOURCE.is_dir() or not (SKILLS / skill).is_dir():
        pytest.skip("no tools/eval-fake source or no such skill in this checkout")
    wanted = (*REQUIRED[skill], *ALWAYS)
    stale = [n for n in wanted
             if not (fake_dir(skill) / n).is_file() or (fake_dir(skill) / n).read_bytes() != (SOURCE / n).read_bytes()]
    assert not stale, f"{skill} differs from tools/eval-fake in {stale}: copy it from tools/eval-fake"
