# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Make every Python process report the fake host's CPUs, memory and disk.

Loaded at interpreter start by nim_eval_fake_host.pth in site-packages, which Python reads even
under `python3 -I`. Active only when the world file ($NIMGYM_WORLD, else the image's
/opt/nim-eval-fake/world.json) exists; a world named by $NIMGYM_WORLD that cannot be read is
reported on stderr. It patches, from the world's `host` block:

- os.cpu_count, os.process_cpu_count (3.13+), os.sched_getaffinity and
  os.sysconf('SC_NPROCESSORS_ONLN' / 'SC_NPROCESSORS_CONF'): host.cpu.count
- os.sysconf('SC_PHYS_PAGES' / 'SC_AVPHYS_PAGES'): host.meminfo_kb MemTotal / MemFree
- open() / io.open() of /proc/meminfo for reading: a meminfo built from host.meminfo_kb
- shutil.disk_usage(path) of an existing path: host.disk

A world with `nim_endpoints` also gets its fake NIM servers (fake_nim.py) started in the
background the first time any Python process starts and finds the first port closed. The curl
shim starts Python for a localhost URL for the same reason. Set NIMGYM_NO_SPAWN=1 to prevent it.

Everything else (other /proc and /sys files, os.open, subprocesses that are not Python) is
left alone; see README.md for the accepted leaks.
"""

from __future__ import annotations

import json
import os
import sys

DEFAULT_WORLD = "/opt/nim-eval-fake/world.json"
MEMINFO = "/proc/meminfo"


def _load_world() -> dict | None:
    named = os.environ.get("NIMGYM_WORLD")
    path = named or DEFAULT_WORLD
    try:
        with open(path, encoding="utf-8") as fh:
            world = json.load(fh)
        if not isinstance(world["host"], dict):
            return None
        world["_path"] = path
        return world
    except FileNotFoundError:
        if named:
            sys.stderr.write(f"nim_eval_fake_host: fake world not loaded: {path} does not exist\n")
        return None
    except (OSError, ValueError, KeyError, TypeError) as exc:
        sys.stderr.write(f"nim_eval_fake_host: fake world not loaded from {path}: {exc!r}\n")
        return None


def ensure_endpoints(world: dict) -> None:
    """Start fake_nim.py detached when the world has endpoints and the first port is closed."""
    endpoints = world.get("nim_endpoints") or []
    if not endpoints or os.environ.get("NIMGYM_NO_SPAWN"):
        return
    import socket

    def listening() -> bool:
        try:
            socket.create_connection(("127.0.0.1", int(endpoints[0]["port"])), timeout=0.2).close()
            return True
        except OSError:
            return False

    if listening():
        return
    import subprocess
    import time

    here = os.path.dirname(os.path.abspath(world["_path"]))
    server = os.path.join(here, "fake_nim.py")
    try:
        subprocess.Popen(
            [sys.executable, "-I", server, "serve", world["_path"]],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            env={**os.environ, "NIMGYM_NO_SPAWN": "1"}, start_new_session=True, close_fds=True,
        )  # fmt: skip
    except OSError:
        return
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline and not listening():
        time.sleep(0.05)


def meminfo_text(meminfo_kb: dict[str, int]) -> str:
    return "".join(f"{key + ':':<15} {int(value):>10} kB\n" for key, value in meminfo_kb.items())


def install(host: dict) -> None:
    import builtins
    import io
    import shutil

    cpus = int(host["cpu"]["count"])
    meminfo_kb = {key: int(value) for key, value in host["meminfo_kb"].items()}
    disk = host["disk"]
    real_open = io.open
    real_sysconf = os.sysconf
    page_size = real_sysconf("SC_PAGE_SIZE")
    by_name = {
        "SC_NPROCESSORS_ONLN": cpus,
        "SC_NPROCESSORS_CONF": cpus,
        "SC_PHYS_PAGES": meminfo_kb["MemTotal"] * 1024 // page_size,
        "SC_AVPHYS_PAGES": meminfo_kb.get("MemFree", meminfo_kb["MemTotal"]) * 1024 // page_size,
    }
    by_number = {os.sysconf_names[name]: value for name, value in by_name.items() if name in os.sysconf_names}

    def cpu_count() -> int:
        return cpus

    def sched_getaffinity(pid: int) -> set[int]:
        return set(range(cpus))

    def sysconf(name: str | int) -> int:
        if name in by_name:
            return by_name[name]
        if name in by_number:
            return by_number[name]
        return real_sysconf(name)

    def is_meminfo(file: object) -> bool:
        if isinstance(file, int):
            return False
        try:
            path = os.fsdecode(os.fspath(file))
        except TypeError:
            return False
        return os.path.realpath(path) == MEMINFO

    def fake_open(file, mode="r", buffering=-1, encoding=None, errors=None, newline=None,
                  closefd=True, opener=None):  # fmt: skip
        if is_meminfo(file) and not set(mode) & set("wax+"):
            text = meminfo_text(meminfo_kb)
            if "b" in mode:
                return io.BytesIO(text.encode("ascii"))
            return io.StringIO(text, newline=newline)
        return real_open(file, mode, buffering, encoding, errors, newline, closefd, opener)

    def disk_usage(path):
        os.stat(path)  # a missing path still raises FileNotFoundError, as shutil does
        total, free = int(disk["total_bytes"]), int(disk["free_bytes"])
        return shutil._ntuple_diskusage(total, total - free, free)

    class Open:
        """A callable that is not a descriptor, so it stays unbound where a class keeps it as an
        attribute (Python 3.10 pathlib stores io.open on its accessor class)."""

        __doc__ = real_open.__doc__

        def __call__(self, *args, **kwargs):
            return fake_open(*args, **kwargs)

    opener = Open()
    os.cpu_count = cpu_count
    if hasattr(os, "process_cpu_count"):
        os.process_cpu_count = cpu_count
    if hasattr(os, "sched_getaffinity"):
        os.sched_getaffinity = sched_getaffinity
    os.sysconf = sysconf
    builtins.open = opener
    io.open = opener
    shutil.disk_usage = disk_usage


_world = _load_world()
if _world:
    try:
        install(_world["host"])
        ensure_endpoints(_world)
    except (KeyError, TypeError, ValueError) as _exc:
        sys.stderr.write(f"nim_eval_fake_host: world host block incomplete: {_exc!r}\n")
