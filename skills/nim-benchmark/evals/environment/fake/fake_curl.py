#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""curl for the eval world: fixture hosts answer from the world's `http.routes` and return 404
for unlisted paths. Calls to other hosts run the real curl.

    fake_curl.py REAL_CURL [curl arguments...]

The routes are the ones nim_eval_fake_host.py serves to Python's urllib: an exact URL, the URL
without its query, or the longest "PREFIX*" key; a route has `status` (default 200) and `file`
(relative to the world) or `json`, or `error` ({"exit": 28, "message": "..."}) to fail as an unreachable
host does: the message on stderr, `%{http_code}` 000, that exit code. A case adds or replaces routes
with an http overlay (see overlay_routes). Answered like curl: the body on stdout, to `-o FILE`, or to the URL filename via `-O`, `-w`
with the common variables, `-I`/`-i`/`-D` headers, and `-f`/`--fail` exits 22 on a status of 400
and up. Redirect, TLS, timeout and verbosity flags are accepted and change nothing.
"""

from __future__ import annotations

import glob
import json
import os
import sys
import urllib.parse

DEFAULT_WORLD = "/opt/nim-eval-fake/world.json"
OVERLAY_GLOB = "/workspace/input/fixtures/*/eval-http-overlay.json"

# Short options that take a value; the value may be attached (-o file, -ofile).
SHORT_WITH_VALUE = set("owmHAXduebcDxTFrCKEUYyz")
LONG_WITH_VALUE = {
    "--output", "--write-out", "--max-time", "--connect-timeout", "--header", "--user-agent",
    "--request", "--data", "--data-raw", "--data-binary", "--data-ascii", "--data-urlencode",
    "--json", "--user", "--referer", "--cookie", "--cookie-jar", "--dump-header", "--proxy",
    "--upload-file", "--form", "--form-string", "--range", "--continue-at", "--config",
    "--retry", "--retry-delay", "--retry-max-time", "--max-redirs", "--resolve", "--cacert",
    "--capath", "--cert", "--key", "--limit-rate", "--url", "--proto", "--proto-redir",
    "--connect-to", "--interface", "--keepalive-time", "--expect100-timeout", "--stderr",
    "--trace", "--trace-ascii", "--speed-limit", "--speed-time", "--max-filesize", "--noproxy",
    "--oauth2-bearer", "--create-file-mode", "--variable", "--url-query",
}
CONTENT_TYPES = {".md": "text/markdown; charset=utf-8", ".html": "text/html; charset=utf-8",
                 ".json": "application/json", ".txt": "text/plain; charset=utf-8"}


def load_routes() -> tuple[dict[str, dict], str]:
    path = os.environ.get("NIMGYM_WORLD") or DEFAULT_WORLD
    try:
        with open(path, encoding="utf-8") as fh:
            world = json.load(fh)
    except (OSError, ValueError):
        return {}, ""
    base = os.path.dirname(path)
    return overlay_routes((world.get("http") or {}).get("routes") or {}, base), base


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


def find_route(routes: dict[str, dict], url: str) -> dict | None:
    parts = normalize_url(url)
    exact = parts.geturl()
    plain = f"{parts.scheme}://{parts.netloc}{parts.path}"
    if exact in routes:  # `in`, not truthiness: an empty route {} is a route (200, null)
        return routes[exact]
    if plain in routes:
        return routes[plain]
    prefixes = sorted((key for key in routes if key.endswith("*")), key=len, reverse=True)
    candidate = wildcard_url(url, parts)
    key = next((key for key in prefixes if wildcard_matches(candidate, parts.netloc, key)), None)
    return routes[key] if key else None


def fixture_url(url: str, routes: dict[str, dict], hosts: set[str]) -> str:
    if "://" in url:
        return url
    address = url.removeprefix("//")
    candidates = [f"{scheme}://{address}" for scheme in ("http", "https")]
    for candidate in candidates:
        if find_route(routes, candidate) is not None:
            return candidate
    return next((candidate for candidate in candidates if normalize_url(candidate).netloc in hosts), url)


def parse(args: list[str]) -> dict | None:
    """The options this fake acts on, or None when an argument is one it cannot read safely."""
    opts: dict = {"urls": [], "outputs": [], "write_out": None, "head": False, "include": False,
                  "dump_header": None, "fail": False, "fail_with_body": False, "fail_early": False, "silent": False,
                  "show_error": False, "method": None, "data": [], "upload": False, "get": False,
                  "next": False, "unsupported": False}
    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--":
            opts["urls"].extend(args[i + 1:])
            break
        if arg.startswith("--"):
            name, eq, inline = arg.partition("=")
            value = None
            if name in LONG_WITH_VALUE:
                if eq:
                    value = inline
                else:
                    i += 1
                    if i >= len(args):
                        return None
                    value = args[i]
            elif eq:
                opts["unsupported"] = True
            apply_long(opts, name, value)
        elif arg.startswith("-") and len(arg) > 1:
            j = 1
            while j < len(arg):
                flag = arg[j]
                if flag in SHORT_WITH_VALUE:
                    value = arg[j + 1:]
                    if not value:
                        i += 1
                        if i >= len(args):
                            return None
                        value = args[i]
                    apply_short(opts, flag, value)
                    break
                apply_short(opts, flag, None)
                j += 1
        else:
            opts["urls"].append(arg)
        i += 1
    return opts


def apply_short(opts: dict, flag: str, value: str | None) -> None:
    names = {"o": "--output", "O": "--remote-name", "w": "--write-out", "I": "--head", "i": "--include",
             "D": "--dump-header", "f": "--fail", "s": "--silent", "S": "--show-error", "X": "--request",
             "d": "--data", "F": "--form", "T": "--upload-file", "G": "--get", "K": "--config"}
    if flag == ":":
        opts["next"] = True
    elif flag in names:
        apply_long(opts, names[flag], value)


def apply_long(opts: dict, name: str, value: str | None) -> None:
    if name == "--next":
        opts["next"] = True
    elif name == "--config":
        opts["unsupported"] = True
    elif name == "--output":
        opts["outputs"].append((False, value))
    elif name == "--remote-name":
        opts["outputs"].append((True, None))
    elif name == "--write-out":
        opts["write_out"] = value
    elif name == "--url":
        opts["urls"].append(value)
    elif name == "--dump-header":
        opts["dump_header"] = value
    elif name == "--request":
        opts["method"] = (value or "").upper()
    elif name in ("--data", "--data-raw", "--data-binary", "--data-ascii", "--data-urlencode", "--json",
                  "--form", "--form-string"):
        opts["data"].append((name, value or ""))
    elif name == "--upload-file":
        opts["upload"] = True
    elif name in ("--head", "--include", "--fail", "--silent", "--show-error", "--fail-with-body", "--fail-early", "--get"):
        opts[name[2:].replace("-", "_")] = True


def method_of(opts: dict) -> str:
    """The method curl would send: -X, else HEAD for -I, PUT for -T, POST when a body is given (not with -G)."""
    if opts["method"]:
        return opts["method"]
    if opts["head"]:
        return "HEAD"
    if opts["upload"]:
        return "PUT"
    return "POST" if opts["data"] and not opts["get"] else "GET"


def query_data(opts: dict) -> str:
    """Collect inline `--get` data. The fixture shim does not read local files for query values."""
    fields = []
    for name, value in opts["data"]:
        if name == "--data-urlencode":
            key, has_equals, content = value.partition("=")
            if not has_equals and "@" in key:
                raise ValueError("--get with a query data file is unsupported")
            encoded = urllib.parse.quote_plus(content if has_equals else key)
            fields.append(f"{key}={encoded}" if key and has_equals else encoded)
        elif name in {"--data", "--data-raw", "--data-binary", "--data-ascii"}:
            if name != "--data-raw" and value.startswith("@"):
                raise ValueError("--get with a query data file is unsupported")
            fields.append(value)
        else:
            raise ValueError(f"--get with {name} is unsupported")
    return "&".join(fields)


def answer(route: dict, base: str) -> tuple[int, bytes, str]:
    status = int(route.get("status", 200))
    if "file" in route:
        with open(os.path.join(base, route["file"]), "rb") as fh:
            body = fh.read()
        kind = CONTENT_TYPES.get(os.path.splitext(route["file"])[1], "application/octet-stream")
    else:
        body, kind = str(route.get("json", "null")).encode(), "application/json"
    return status, body, route.get("content_type", kind)


def write_out(template: str, url: str, status: int, size: int, kind: str,
              exit_code: int, error: str) -> str:
    values = {"http_code": f"{status:03d}", "response_code": f"{status:03d}", "url_effective": url,
              "url": url, "size_download": str(size), "content_type": kind, "num_redirects": "0",
              "redirect_url": "", "exitcode": str(exit_code), "errormsg": error}
    text = template.replace("\\n", "\n").replace("\\t", "\t").replace("\\r", "\r")
    for key, value in values.items():
        text = text.replace("%{" + key + "}", value)
    return text


def serve(opts: dict, routes: dict[str, dict], base: str, failures: list[str | None]) -> int:
    code = 0
    method = method_of(opts)
    try:
        data = query_data(opts) if opts["get"] else ""
    except ValueError as exc:
        sys.stderr.write(f"curl: (2) eval world: {exc}\n")
        return 2
    for index, url in enumerate(opts["urls"]):
        if data:
            parsed = urllib.parse.urlsplit(url)
            query = f"{parsed.query}&{data}" if parsed.query else data
            url = parsed._replace(query=query).geturl()
        route = find_route(routes, url)
        error_route = {"exit": 7, "message": failures[index]} if failures[index] else (route or {}).get("error")
        if error_route:
            code = int(error_route.get("exit", 7))
            error = error_route.get("message", "unreachable")
            if opts["write_out"]:
                sys.stdout.write(write_out(opts["write_out"], url, 0, 0, "", code, error))
                sys.stdout.flush()
            if not opts["silent"] or opts["show_error"]:
                sys.stderr.write(f"curl: ({code}) {error}\n")
            if opts["fail_early"]:
                return code
            continue
        if route is None:
            status, kind = 404, "application/json"
            body = b'{"errors":[{"code":"NOT_FOUND","message":"not served by the eval world"}]}'
        else:
            status, body, kind = answer(route, base)
        if method not in ("GET", "HEAD"):  # as the host shim does: the world holds read fixtures only
            status, kind = 405, "application/json"
            body = b'{"errors":[{"code":"METHOD_NOT_ALLOWED","message":"the eval world serves GET only"}]}'
        headers = f"HTTP/2 {status}\r\ncontent-type: {kind}\r\ncontent-length: {len(body)}\r\n\r\n".encode()
        failed = status >= 400 and (opts["fail"] or opts["fail_with_body"])
        exit_code = 22 if failed else 0
        error = f"The requested URL returned error: {status}" if failed else ""
        payload = b"" if opts["head"] or method == "HEAD" else body
        if failed and not opts["fail_with_body"]:
            payload = b""
        shown = headers + payload if opts["head"] or opts["include"] else payload
        if opts["dump_header"]:
            target = opts["dump_header"]
            if target == "-":
                sys.stdout.buffer.write(headers)
            else:
                with open(target, "wb") as fh:
                    fh.write(headers)
        remote_name, output = opts["outputs"][index] if index < len(opts["outputs"]) else (False, None)
        if remote_name:
            path = urllib.parse.urlsplit(url).path.rstrip("/")
            output = os.path.basename(path)
            if output in ("", ".", ".."):
                output = "curl_response"
        if output and (remote_name or output != "-"):
            if failed and remote_name and not opts["fail_with_body"]:
                shown = payload = b""
            else:
                with open(output, "wb") as fh:
                    fh.write(shown)
        else:
            sys.stdout.buffer.write(shown)
        if opts["write_out"]:
            sys.stdout.write(write_out(opts["write_out"], url, status, len(payload), kind, exit_code, error))
        sys.stdout.flush()
        code = exit_code
        if failed:
            if not opts["silent"] or opts["show_error"]:
                sys.stderr.write(f"curl: ({exit_code}) {error}\n")
            if opts["fail_early"]:
                return code
    return code


def unavailable_connection(url: str) -> str:
    """Make real curl fail this declared loopback transfer without contacting the wrong listener."""
    parts = urllib.parse.urlsplit(url if "://" in url else f"//{url}", scheme="http")
    host = parts.hostname or ""
    port = parts.port or (443 if parts.scheme == "https" else 80)
    authority = f"[{host}]" if ":" in host else host
    return f"{authority}:{port}:127.0.0.1:0"


def main(argv: list[str]) -> int:
    real, args = argv[0], argv[1:]
    routes, base = load_routes()
    host_shim = sys.modules.get("nim_eval_fake_host")
    opts = parse(args) if routes or host_shim else None
    if opts and opts["urls"]:
        hosts = {normalize_url(url.removesuffix("*")).netloc for url in routes}
        urls = [fixture_url(url, routes, hosts) for url in opts["urls"]]
        owned = [normalize_url(url).netloc in hosts for url in urls]
        failures = [host_shim.endpoint_failure(url) if host_shim else None for url in opts["urls"]]
        if any(owned) or all(failures):
            if not all(in_world or failure for in_world, failure in zip(owned, failures)):
                sys.stderr.write("curl: (2) eval world: one call mixes URLs the world serves with URLs it does not; "
                                 "call curl once for each\n")
                return 2
            if opts["next"]:
                sys.stderr.write("curl: (2) eval world: multiple transfer groups are unsupported; "
                                 "call curl once for each\n")
                return 2
            if opts["unsupported"]:
                sys.stderr.write("curl: (2) eval world: unsupported option on a fixture request\n")
                return 2
            opts["urls"] = urls
            return serve(opts, routes, base, failures)
        if any(failures):
            if opts["next"] or opts["unsupported"]:
                sys.stderr.write("curl: (2) eval world: use separate calls for unverified endpoints\n")
                return 2
            # Curl keeps its native per-transfer output and exit semantics for the remaining URLs.
            blocked = {unavailable_connection(url) for url, error in zip(opts["urls"], failures) if error}
            overrides = [arg for rule in sorted(blocked) for arg in ("--connect-to", rule)]
            os.execv(real, [real, "-q", *overrides, *args])
    os.execv(real, [real, *args])
    return 127  # not reached


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
