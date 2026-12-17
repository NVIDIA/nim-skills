# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The fake host is one tool kept in five skills (each skill folder must stand alone, and the eval
image is built from that folder only). Edit it in one skill, copy it to the others, and this test
shows any copy left behind. A skill installed on its own has no siblings, so the test skips."""

from pathlib import Path

import pytest

FAKE = Path(__file__).resolve().parents[1]
SKILLS = FAKE.parents[3]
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
    if not fake_dir(skill).is_dir():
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
