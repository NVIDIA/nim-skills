#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""ssh for the eval world: the fake host plays every host in the world's `ssh.hosts`.

    fake_ssh.py [ssh options] [--] [user@]HOST [COMMAND...]

For a listed host the command runs here, through `sh -c`, so the remote `docker`, `nvidia-smi`
and `kubectl` are this host's fakes; with no command, sh reads the commands from stdin (as
`ssh HOST <<EOF` does). Any other host fails as an unknown name does, with ssh's exit code 255.
`-V` prints a version. Options are accepted and change nothing.
"""

from __future__ import annotations

import json
import os
import sys

DEFAULT_WORLD = "/opt/nim-eval-fake/world.json"
# ssh options that take a value; the value may be attached (-p22) or separate (-p 22).
WITH_VALUE = set("BbcDEeFIiJLlmOoPpQRSWw")


def hosts() -> set[str]:
    path = os.environ.get("NIMGYM_WORLD") or DEFAULT_WORLD
    try:
        with open(path, encoding="utf-8") as fh:
            world = json.load(fh)
    except (OSError, ValueError):
        return set()
    return set((world.get("ssh") or {}).get("hosts") or [])


def options_end(args: list[str], position: int) -> tuple[int, bool]:
    """(where the options starting at POSITION end, -V seen). `--` ends them and is skipped."""
    while position < len(args):
        arg = args[position]
        if arg == "--":
            return position + 1, False
        if not arg.startswith("-") or arg == "-":
            break
        if arg == "-V":
            return position, True
        letters = arg[1:]
        for offset, letter in enumerate(letters):
            if letter in WITH_VALUE:
                if offset == len(letters) - 1:
                    position += 1  # the value is the next word
                break  # an attached value ends the cluster
        position += 1
    return position, False


def parse(args: list[str]) -> tuple[str | None, list[str], bool]:
    """(destination, command words, -V seen). ssh reads connection options on both sides of the
    destination (`ssh HOST -o BatchMode=yes echo OK`) until the command starts, and leaves the
    command's own words alone."""
    position, version = options_end(args, 0)
    if version:
        return None, [], True
    if position >= len(args):
        return None, [], False
    destination = args[position]
    position, version = options_end(args, position + 1)
    if version:
        return None, [], True
    return destination, args[position:], False


def main(args: list[str]) -> int:
    destination, command, version = parse(args)
    if version:
        sys.stderr.write("OpenSSH_9.6p1 Ubuntu-3ubuntu13.5, OpenSSL 3.0.13 30 Jan 2024\n")
        return 0
    if not destination:
        sys.stderr.write("usage: ssh [-46AaCfGgKkMNnqsTtVvXxYy] [-B bind_interface] [-b bind_address]\n"
                         "           destination [command [argument ...]]\n")
        return 255
    host = destination.rsplit("@", 1)[-1]
    if host not in hosts():
        sys.stderr.write(f"ssh: Could not resolve hostname {host}: Name or service not known\n")
        return 255
    if command:
        os.execv("/bin/sh", ["sh", "-c", " ".join(command)])  # ssh joins the words for the remote shell
    os.execv("/bin/sh", ["sh"])
    return 255  # not reached


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
