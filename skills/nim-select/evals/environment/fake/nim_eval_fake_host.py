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
- urllib.request (the skill's catalog and Harbor reads): a GET to a host named in the world's `http`
  block, or in a case's http overlay (see overlay_routes), answers from it, a path it does not list
  answers 404; a route with `error` raises URLError, as an unreachable host does; other hosts are
  untouched

A world with `nim_endpoints` also gets its fake NIM servers (fake_nim.py) started in the
background the first time any Python process starts and finds a port closed. The curl
shim starts Python for a localhost URL for the same reason. Set NIMGYM_NO_SPAWN=1 to prevent it.

Everything else (other /proc and /sys files, os.open, subprocesses that are not Python) is
left alone; see README.md for the accepted leaks.
"""

from __future__ import annotations

import glob
import json
import os
import sys
import urllib.parse

DEFAULT_WORLD = "/opt/nim-eval-fake/world.json"
MEMINFO = "/proc/meminfo"
OVERLAY_GLOB = "/workspace/input/fixtures/*/eval-http-overlay.json"


def _load_world() -> dict | None:
    named = os.environ.get("NIMGYM_WORLD")
    path = named or DEFAULT_WORLD
    try:
        with open(path, encoding="utf-8") as fh:
            world = json.load(fh)
        if not isinstance(world["host"], dict):
            if named:
                sys.stderr.write(f"nim_eval_fake_host: world host block incomplete: {path} has no host object\n")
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


def whole_number(key: str, what: str, value: object) -> int:
    """Accept integers and their text representation without rounding JSON numbers."""
    try:
        if isinstance(value, bool) or (isinstance(value, float) and not value.is_integer()):
            raise ValueError
        return int(value)
    except (OverflowError, TypeError, ValueError) as exc:
        raise ValueError(f"route {key!r}: {what} {value!r} is not a whole number") from exc


def check_route(key: object, route: object) -> None:
    """Raise TypeError or ValueError for a route the shims could not answer from: each field they read is checked."""
    if not isinstance(key, str) or not isinstance(route, dict):
        raise TypeError(f"route {key!r} must be an object")
    url = urllib.parse.urlsplit(key.removesuffix("*"))
    if url.scheme not in {"http", "https"} or not url.hostname or url.port == 0 or "*" in url.netloc:
        raise ValueError(f"route {key!r} must have a valid HTTP(S) authority")
    for field in ("file", "json", "content_type"):
        if not isinstance(route.get(field, ""), str):
            raise TypeError(f"route {key!r}: {field} must be text")
    status = route.get("status", 200)
    if not 100 <= whole_number(key, "status", status) <= 599:
        raise ValueError(f"route {key!r}: status {status!r} is not an HTTP status")
    error = route.get("error")
    if error:
        if not isinstance(error, dict):
            raise TypeError(f"route {key!r}: error must be an object")
        whole_number(key, "error exit", error.get("exit", 7))
        if not isinstance(error.get("message", ""), str):
            raise TypeError(f"route {key!r}: error message must be text")


def normalize_url(url: str) -> urllib.parse.SplitResult:
    parts = urllib.parse.urlsplit(url)
    authority = parts.netloc.lower()
    default_port = {"http": 80, "https": 443}.get(parts.scheme)
    try:
        if default_port is not None and parts.port == default_port:
            authority = authority.rsplit(":", 1)[0]
    except ValueError:
        pass  # Invalid request ports are left for the real client to diagnose.
    return parts._replace(netloc=authority)


def wildcard_url(url: str, parts: urllib.parse.SplitResult) -> str:
    """Preserve query and fragment delimiters, including empty ones, for prefix matching."""
    before_fragment, fragment_marker, _ = url.partition("#")
    normalized = parts._replace(query="", fragment="").geturl()
    if "?" in before_fragment:
        normalized += "?" + parts.query
    if fragment_marker:
        normalized += "#" + parts.fragment
    return normalized


def normalize_route_key(key: str) -> str:
    if not key.endswith("*"):
        return normalize_url(key).geturl()
    prefix = key[:-1]
    return wildcard_url(prefix, normalize_url(prefix)) + "*"


def wildcard_matches(url: str, authority: str, key: str) -> bool:
    prefix = key[:-1]
    return url.startswith(prefix) and urllib.parse.urlsplit(prefix).netloc == authority


def overlay_routes(routes: dict[str, dict], base: str) -> dict[str, dict]:
    """The world's routes with each case overlay laid over them: $NIMGYM_HTTP_OVERLAY, else every
    fixtures/*/eval-http-overlay.json a case staged (`{"routes": {...}}`). An overlay route replaces
    the world's route for the same URL, and a "PREFIX*" overlay route every world route under it. A
    route `file` is made absolute, relative to the file that names it. An overlay is applied as a
    unit: a malformed one changes nothing, so the world stays as it was."""
    def absolute(route: dict, folder: str) -> dict:
        return dict(route, file=os.path.abspath(os.path.join(folder, route["file"]))) if "file" in route else route

    merged = {normalize_route_key(url): absolute(route, base) for url, route in routes.items()}
    for path in sorted(glob.glob(os.environ.get("NIMGYM_HTTP_OVERLAY") or OVERLAY_GLOB)):
        try:
            with open(path, encoding="utf-8") as fh:
                extra = json.load(fh)["routes"]
            if not isinstance(extra, dict):
                raise TypeError("routes must be an object")
            folder = os.path.dirname(path)
            staged = {}
            for key, route in extra.items():
                check_route(key, route)  # every route is read before any is applied: all or nothing
                item = absolute(route, folder)
                if "file" in item:
                    filename = item["file"]
                    if not os.path.isfile(filename):
                        raise ValueError(f"route {key!r}: expected a readable fixture file: {filename}")
                    with open(filename, "rb"):
                        pass
                staged[normalize_route_key(key)] = item
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            sys.stderr.write(f"eval world: http overlay not loaded from {path}: {exc!r}\n")
            continue
        for key in staged:  # a wildcard removes the inherited routes under it, never this overlay's own
            if key.endswith("*"):
                merged = {
                    url: kept for url, kept in merged.items()
                    if not wildcard_matches(url, urllib.parse.urlsplit(url.removesuffix("*")).netloc, key)
                }
        merged.update(staged)
    return merged


def ensure_endpoints(world: dict) -> set[int]:
    """Start the fake NIM and return declared ports that did not verify as this world."""
    endpoints = world.get("nim_endpoints") or []
    if not endpoints:
        return set()
    import hashlib
    from http.client import HTTPConnection, HTTPException

    ports = [int(endpoint["port"]) for endpoint in endpoints]
    # Keep the identity check in sync with fake_nim.py's world startup.
    fingerprint = hashlib.sha256(json.dumps(endpoints, sort_keys=True).encode()).hexdigest()

    def ready(port: int) -> bool:
        connection = HTTPConnection("127.0.0.1", port, timeout=0.2)
        try:
            connection.request("GET", "/.well-known/nim-eval-fake")
            response = connection.getresponse()
            return response.status == 204 and response.getheader("X-NIM-Eval-World") == fingerprint
        except (OSError, HTTPException):
            return False
        finally:
            connection.close()

    pending = [port for port in ports if not ready(port)]
    if not pending or os.environ.get("NIMGYM_NO_SPAWN"):
        return set(pending)
    import subprocess
    import time

    # Never from beside a selected world: the server is part of the installed environment, which
    # is this file's own directory, or /opt/nim-eval-fake when this file was copied to site-packages.
    server = next(
        (path for path in (os.path.join(folder, "fake_nim.py") for folder in (
            os.path.dirname(os.path.abspath(__file__)), os.path.dirname(DEFAULT_WORLD)))
         if os.path.isfile(path)),
        None,
    )
    if server is None:
        sys.stderr.write("nim_eval_fake_host: fake_nim.py not found in the installed environment\n")
        return set(pending)
    try:
        subprocess.Popen(
            [sys.executable, "-I", server, "serve", world["_path"]],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            env={**os.environ, "NIMGYM_NO_SPAWN": "1"}, start_new_session=True, close_fds=True,
        )  # fmt: skip
    except OSError:
        return set(pending)
    deadline = time.monotonic() + 5
    while pending and time.monotonic() < deadline:
        time.sleep(0.05)
        pending = [port for port in ports if not ready(port)]
    if pending:
        sys.stderr.write(f"nim_eval_fake_host: not every fake NIM endpoint serves this world; pending ports: {pending}\n")
    return set(pending)


def endpoint_failure(url: str) -> str | None:
    """Report a failed identity check for a declared loopback endpoint."""
    if not _failed_endpoint_ports:
        return None
    try:
        parts = urllib.parse.urlsplit(url if "://" in url else f"//{url}", scheme="http")
        if parts.scheme not in ("http", "https") or (parts.hostname or "").rstrip(".") not in (
            "localhost", "127.0.0.1", "::1"
        ):
            return None
        port = parts.port
    except ValueError:
        return None
    if port is None:
        port = 443 if parts.scheme == "https" else 80
    if port in _failed_endpoint_ports:
        return f"loopback port {port} does not serve this fake NIM world"
    return None


def curl_endpoint_status(args: list[str]) -> int:
    """Keep the thin localhost curl shims from delegating an unverified fixture request."""
    for arg in args:
        url = arg.removeprefix("--url=")
        if failure := endpoint_failure(url):
            sys.stderr.write(f"curl: {failure}\n")
            return 7
    return 0


def meminfo_text(meminfo_kb: dict[str, int]) -> str:
    return "".join(f"{key + ':':<15} {int(value):>10} kB\n" for key, value in meminfo_kb.items())


def install(host: dict) -> None:
    import builtins
    import io
    import shutil

    cpus = int(host["cpu"]["count"])
    meminfo_kb = {key: int(value) for key, value in host["meminfo_kb"].items()}
    disk = host["disk"]
    mounts = [disk, *host.get("other_mounts", [])]  # the root disk first: the fallback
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
        full = os.path.realpath(os.fsdecode(os.fspath(path)))  # the mount with the longest target that holds the path, as df picks
        inside = [m for m in mounts if full == m["target"] or full.startswith(m["target"].rstrip("/") + "/")]
        mount = max(inside, key=lambda m: len(m["target"]), default=disk)
        total, free = int(mount["total_bytes"]), int(mount["free_bytes"])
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


def install_http(routes: dict[str, dict], base: str) -> None:
    """Answer GETs to the hosts in `routes` (URL without query, or with it, to answer as the
    skill's `urllib.request` opener would: a body, or HTTPError for a status of 400 and up).
    urllib.request is patched when it is first imported, so a process that never fetches pays
    nothing."""
    import importlib.abc
    import importlib.util

    def _read(path: str) -> bytes:
        with open(path, "rb") as fh:
            return fh.read()

    hosts = {normalize_url(url.removesuffix("*")).netloc for url in routes}
    wildcards = [key for key in routes if key.endswith("*")]  # "URL*": every path that starts so

    def patch(request_module) -> None:
        import io
        import urllib.error
        import urllib.response

        real_open = request_module.OpenerDirector.open

        def answer(self, fullurl, data=None, timeout=None):
            url = fullurl if isinstance(fullurl, str) else fullurl.full_url
            if failure := endpoint_failure(url):
                raise urllib.error.URLError(ConnectionError(failure))
            parts = normalize_url(url)
            if parts.netloc not in hosts:
                return real_open(self, fullurl, data) if timeout is None else real_open(self, fullurl, data, timeout)
            plain = f"{parts.scheme}://{parts.netloc}{parts.path}"
            exact = parts.geturl()
            candidate = wildcard_url(url, parts)
            route = routes.get(exact) if exact in routes else routes.get(plain) if plain in routes else routes.get(
                next((key for key in sorted(wildcards, key=len, reverse=True)
                      if wildcard_matches(candidate, parts.netloc, key)), "")
            )  # `in`, not truthiness: an empty route {} is a route (200, null)
            if route is not None and route.get("error"):
                error = route["error"]
                reason = TimeoutError if int(error.get("exit", 7)) == 28 else ConnectionError
                raise urllib.error.URLError(reason(error.get("message", "unreachable")))
            has_data = data is not None or getattr(fullurl, "data", None) is not None
            explicit = None if isinstance(fullurl, str) else getattr(fullurl, "method", None)
            method = explicit or ("POST" if has_data else "GET")  # the real opener applies `data` before it reads the method
            if method not in ("GET", "HEAD"):  # the world holds read fixtures: never report a write that did not happen
                msg = b'{"errors":[{"code":"METHOD_NOT_ALLOWED","message":"the eval world serves GET only"}]}'
                raise urllib.error.HTTPError(url, 405, "HTTP 405", {"Content-Type": "application/json"}, io.BytesIO(msg))
            code, body = 404, b'{"errors":[{"code":"NOT_FOUND","message":"not served by the eval world"}]}'
            if route is not None:
                code = int(route.get("status", 200))
                body = _read(os.path.join(base, route["file"])) if "file" in route else route.get("json", "null").encode()
            headers = {"Content-Type": (route or {}).get("content_type", "application/json")}
            if method == "HEAD":
                body = b""
            if code >= 400:
                raise urllib.error.HTTPError(url, code, f"HTTP {code}", headers, io.BytesIO(body))
            return urllib.response.addinfourl(io.BytesIO(body), headers, url, code)

        request_module.OpenerDirector.open = answer

    class Loader(importlib.abc.Loader):
        def __init__(self, real) -> None:
            self.real = real

        def create_module(self, spec):
            return self.real.create_module(spec)

        def exec_module(self, module) -> None:
            self.real.exec_module(module)
            patch(module)

    class Finder(importlib.abc.MetaPathFinder):
        def find_spec(self, name, path=None, target=None):
            if name != "urllib.request":
                return None
            sys.meta_path.remove(self)
            try:
                spec = importlib.util.find_spec(name)
            finally:
                sys.meta_path.insert(0, self)
            if spec and spec.loader:
                spec.loader = Loader(spec.loader)
            return spec

    if "urllib.request" in sys.modules:
        patch(sys.modules["urllib.request"])
    else:
        sys.meta_path.insert(0, Finder())


_failed_endpoint_ports: set[int] = set()
_world = _load_world()
if _world:
    try:
        install(_world["host"])
        _failed_endpoint_ports = ensure_endpoints(_world)
        _routes = overlay_routes((_world.get("http") or {}).get("routes") or {}, os.path.dirname(_world["_path"]))
        if _routes or _failed_endpoint_ports:
            install_http(_routes, os.path.dirname(_world["_path"]))
    except (KeyError, TypeError, ValueError) as _exc:
        sys.stderr.write(f"nim_eval_fake_host: world host block incomplete: {_exc!r}\n")
