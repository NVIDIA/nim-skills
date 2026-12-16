# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Tests for scripts/nb_common.py: plan ids, secrets, endpoints and the output contract."""

from __future__ import annotations

import json
import subprocess
import sys
import time
import urllib.error
from pathlib import Path
from secrets import token_hex
from typing import Any

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import nb_common  # noqa: E402
from _family_fakes import Dripper, FakeNim  # noqa: E402


def test_plan_id_is_stable_and_changes_with_any_field() -> None:
    plan = {"mode": "perf", "loads": [8, 32], "endpoint": "http://a:8000"}
    assert nb_common.plan_id(plan) == nb_common.plan_id(dict(reversed(list(plan.items()))))
    assert nb_common.plan_id(plan) != nb_common.plan_id({**plan, "loads": [8, 33]})
    assert len(nb_common.plan_id(plan)) == 12


def test_scrubber_masks_token_shapes_and_registered_values() -> None:
    scrubber = nb_common.Scrubber()
    scrubber.add("a-very-private-value")
    text = "token hf_abcdefghijklmnopqrstuvwx and a-very-private-value and --api-key abcdef123456"
    out = scrubber.scrub(text)
    assert "hf_abcdefghijklmnopqrstuvwx" not in out
    assert "a-very-private-value" not in out
    assert "abcdef123456" not in out
    assert out.count(nb_common.MASK) == 3


def test_scrubber_reads_credential_named_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MY_SECRET_THING", "supersecretvalue1")
    assert "supersecretvalue1" not in nb_common.Scrubber().scrub("x supersecretvalue1 y")


def test_scrubber_masks_the_value_of_a_named_key_variable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NIM_EP_BEARER", "bearer-value-not-matched-by-name")
    scrubber = nb_common.Scrubber()
    assert "bearer-value" in scrubber.scrub("bearer-value-not-matched-by-name")
    scrubber.add_env("NIM_EP_BEARER")
    scrubber.add_env("NOT_SET_ANYWHERE")
    scrubber.add_env(None)
    assert scrubber.scrub("x bearer-value-not-matched-by-name y") == f"x {nb_common.MASK} y"


def test_get_json_registers_the_named_key_with_the_scrubber(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("NIM_EP_BEARER", "bearer-from-get-json-1")
    monkeypatch.setattr(nb_common, "SCRUBBER", nb_common.Scrubber())

    def refuse(*_a: Any, **_k: Any) -> Any:
        raise urllib.error.URLError("no route")

    monkeypatch.setattr(nb_common.urllib.request, "urlopen", refuse)
    with pytest.raises(urllib.error.URLError):
        nb_common.get_json("http://x/v1/models", "NIM_EP_BEARER")
    assert "bearer-from-get-json-1" not in nb_common.SCRUBBER.scrub("bearer-from-get-json-1")


@pytest.mark.parametrize("pod", [None, ("ns", "pod-0")])
@pytest.mark.parametrize("kind", ["file", "ftp-with-userinfo", "no-scheme"])
def test_get_json_reads_only_http_and_https(
    monkeypatch: pytest.MonkeyPatch, kind: str, pod: tuple[str, str] | None
) -> None:
    password = token_hex(8)  # generated, so the source holds no credential-like value
    url = {
        "file": "file:///etc/hostname",
        "ftp-with-userinfo": f"ftp://user:{password}@x/v1/models",
        "no-scheme": "x/v1/models",
    }[kind]

    def never(*_a: Any, **_k: Any) -> Any:
        raise AssertionError("nothing may run for a non-http(s) URL, in a pod or locally")

    monkeypatch.setattr(nb_common.urllib.request, "urlopen", never)
    monkeypatch.setattr(nb_common, "run_command", never)
    with pytest.raises(ValueError, match="only http and https") as raised:
        nb_common.get_json(url, pod=pod)
    assert password not in str(raised.value) and url not in str(raised.value)


URL_FORMS = {  # each puts the generated password {pw} in the userinfo of a different URL form
    "plain": "http://user:{pw}@host:8000",
    "uppercase-scheme": "HTTP://user:{pw}@host:8000",
    "space-in-userinfo": "http://user:{pw} tail@host:8000",
    "raw-at-in-password": "http://user:{pw}@x@host:8000",
    "leading-space": "  http://user:{pw}@host:8000",
    "other-scheme": "ftp://user:{pw}@host:8000",
    "scheme-relative": "//user:{pw}@host:8000",
    "no-scheme": "user:{pw}@host:8000",
}


@pytest.mark.parametrize("form", URL_FORMS)
def test_strip_userinfo_drops_the_credentials_of_every_url_form(form: str) -> None:
    password = token_hex(8)
    stripped = nb_common.strip_userinfo(URL_FORMS[form].format(pw=password))
    assert password not in stripped and stripped.endswith("host:8000")
    assert nb_common.strip_userinfo("http://host:8000/a@b") == "http://host:8000/a@b"


@pytest.mark.parametrize("pod", [None, ("ns", "pod-0")])
@pytest.mark.parametrize("form", URL_FORMS)
def test_check_endpoint_diagnostics_never_carry_url_credentials(
    monkeypatch: pytest.MonkeyPatch, pod: tuple[str, str] | None, form: str
) -> None:
    password = token_hex(8)  # generated, so the source holds no credential-like value
    base = URL_FORMS[form].format(pw=password)

    def never(*_a: Any, **_k: Any) -> Any:
        raise AssertionError("nothing may run for a URL that carries credentials")

    monkeypatch.setattr(nb_common.urllib.request, "urlopen", never)
    monkeypatch.setattr(nb_common, "run_command", never)
    _names, found = nb_common.check_endpoint(base, "m", pod=pod)  # get_json refuses the URL
    assert found and password not in json.dumps(found) and "host:8000" in json.dumps(found)

    def pod_failure(*_a: Any, **_k: Any) -> Any:
        raise nb_common.PodProbeError("connection refused")

    monkeypatch.setattr(nb_common, "served_models", pod_failure)
    _names, found = nb_common.check_endpoint(base, "m", pod=("ns", "pod-0"))
    assert found and password not in json.dumps(found) and "host:8000" in json.dumps(found)


@pytest.mark.parametrize("pod", [None, ("ns", "pod-0")])
@pytest.mark.parametrize("host", ["[::1", "exa\uff0fmple.com"])  # unclosed bracket, U+FF0F
def test_get_json_reports_an_unparsable_url_without_its_credentials(
    monkeypatch: pytest.MonkeyPatch, host: str, pod: tuple[str, str] | None
) -> None:
    password = token_hex(8)  # generated, so the source holds no credential-like value

    def never(*_a: Any, **_k: Any) -> Any:
        raise AssertionError("nothing may run for a URL that cannot be parsed")

    monkeypatch.setattr(nb_common.urllib.request, "urlopen", never)
    monkeypatch.setattr(nb_common, "run_command", never)
    with pytest.raises(ValueError, match="could not be parsed") as raised:
        nb_common.get_json(f"http://user:{password}@{host}/v1/models", pod=pod)
    assert str(raised.value) == "endpoint URL could not be parsed"
    assert password not in str(raised.value) and raised.value.__suppress_context__


@pytest.mark.parametrize("pod", [None, ("ns", "pod-0")])
def test_get_json_refuses_credentials_in_the_url(
    monkeypatch: pytest.MonkeyPatch, pod: tuple[str, str] | None
) -> None:
    password = token_hex(8)  # generated, so the source holds no credential-like value

    def never(*_a: Any, **_k: Any) -> Any:
        raise AssertionError("nothing may run for a URL that carries credentials")

    monkeypatch.setattr(nb_common.urllib.request, "urlopen", never)
    monkeypatch.setattr(nb_common, "run_command", never)
    with pytest.raises(ValueError, match="must not contain credentials") as raised:
        nb_common.get_json(f"http://user:{password}@host:8000/v1/models", pod=pod)
    assert password not in str(raised.value)


def is_running(pid: int) -> bool:
    try:
        stat = Path(f"/proc/{pid}/stat").read_text()
    except OSError:
        return False
    return stat.rsplit(")", 1)[1].split()[0] != "Z"


@pytest.mark.skipif(not Path("/proc").is_dir(), reason="needs /proc")
def test_a_timeout_kills_what_the_program_started(tmp_path: Path) -> None:
    pid_file = tmp_path / "pid"
    script = f"sleep 60 & echo $! > {pid_file}; wait"
    with pytest.raises(subprocess.TimeoutExpired):
        nb_common.run_command(["sh", "-c", script], timeout=1)
    pid = int(pid_file.read_text())
    deadline = time.monotonic() + 5
    while is_running(pid) and time.monotonic() < deadline:
        time.sleep(0.05)
    assert not is_running(pid)


def test_run_command_returns_the_output_and_the_exit_code() -> None:
    done = nb_common.run_command(["sh", "-c", "echo out; echo err >&2; exit 3"], timeout=30)
    assert (done.returncode, done.stdout, done.stderr) == (3, "out\n", "err\n")


@pytest.mark.parametrize("returncode", [0, 3])
@pytest.mark.parametrize(
    ("output", "expected"),
    [
        (b"progress \xe2", "progress \ufffd"),
        (b"progress \xe2\x94", "progress \ufffd"),
        (b"progress \xff", "progress \ufffd"),
        (b"progress \xe2\x94\x80", "progress \u2500"),
    ],
    ids=["truncated-one-byte", "truncated-two-bytes", "invalid-byte", "valid-utf8"],
)
def test_run_command_decodes_console_output_without_losing_exit_code(
    output: bytes, expected: str, returncode: int
) -> None:
    script = (
        f"import os; os.write(1, {output!r}); os.write(2, {output!r}); "
        f"raise SystemExit({returncode})"
    )
    done = nb_common.run_command([sys.executable, "-c", script], timeout=30)
    assert (done.returncode, done.stdout, done.stderr) == (returncode, expected, expected)


def test_write_json_scrubs_before_writing(tmp_path: Path) -> None:
    nb_common.SCRUBBER.add("write-me-not-1234")
    nb_common.write_json(tmp_path / "a" / "f.json", {"k": "write-me-not-1234"})
    assert "write-me-not-1234" not in (tmp_path / "a" / "f.json").read_text()


def test_split_endpoint_gives_both_forms_and_drops_userinfo() -> None:
    assert nb_common.split_endpoint("http://u:p@host:8000/v1/") == (
        "http://host:8000",
        "http://host:8000/v1",
    )
    assert nb_common.split_endpoint("https://host") == ("https://host", "https://host/v1")


def test_check_endpoint_reports_unreachable_and_missing_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def refuse(*_a: Any, **_k: Any) -> Any:
        raise urllib.error.URLError("no route")

    monkeypatch.setattr(nb_common, "get_json", refuse)
    names, errors = nb_common.check_endpoint("http://x", "m")
    assert names == [] and errors[0]["code"] == "endpoint_unreachable"

    monkeypatch.setattr(nb_common, "get_json", lambda *_a, **_k: {"data": [{"id": "other"}]})
    names, errors = nb_common.check_endpoint("http://x", "m")
    assert names == ["other"] and errors[0]["code"] == "model_not_served"
    assert "other" in errors[0]["message"]

    monkeypatch.setattr(nb_common, "get_json", lambda *_a, **_k: {"data": [{"id": "m"}]})
    assert nb_common.check_endpoint("http://x", "m") == (["m"], [])


def test_script_prints_one_contract_object() -> None:
    proc = subprocess.run(
        [sys.executable, str(SCRIPTS / "nb_common.py"), "--version"],
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        timeout=60,
        check=False,
    )
    assert proc.returncode == 0
    assert set(json.loads(proc.stdout)) == {"ok", "state", "next", "facts", "errors"}


def test_bad_flag_exits_2_with_a_contract_object() -> None:
    proc = subprocess.run(
        [sys.executable, str(SCRIPTS / "nb_common.py"), "--nope"],
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        timeout=60,
        check=False,
    )
    assert proc.returncode == 2
    assert json.loads(proc.stdout)["errors"][0]["code"] == "bad_input"


@pytest.mark.parametrize("version", ["0.12.0", "0.13.0"])
def test_client_pod_requires_the_pinned_aiperf_version(
    monkeypatch: pytest.MonkeyPatch, version: str
) -> None:
    """A running tool with a different version cannot satisfy the benchmark plan."""

    def command(argv: list[str], **kwargs: Any) -> Any:
        output = "Running" if argv[:3] == ["kubectl", "get", "pod"] else f"AIPerf {version}"
        return subprocess.CompletedProcess(argv, 0, output, "")

    monkeypatch.setattr(nb_common, "run_command", command)
    ready, errors = nb_common.check_client_pod("default", "bench-client")
    assert ready == (version == "0.13.0")
    assert bool(errors) == (version != "0.13.0")


# --- families: model lists, POST, health ----------------------------------------------------------


@pytest.mark.parametrize(
    ("payload", "names"),
    [
        ({"object": "list", "data": [{"id": "a/b"}, {"id": "c"}, {"nope": 1}]}, ["a/b", "c"]),
        ({"available_models": ["GenMol-2.0.0"]}, ["GenMol-2.0.0"]),
        ({"models": ["x", {"id": "y"}, {"name": "z"}, {"other": 1}, 5]}, ["x", "y", "z"]),
        ({"data": []}, []),
        ({"available_models": "GenMol"}, []),
        ({}, []),
        ([], []),
        ("text", []),
    ],
)
def test_served_models_three_shapes(
    payload: Any, names: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(nb_common, "get_json", lambda url, key=None, timeout=15, *, pod=None: payload)
    assert nb_common.served_models("http://x:8000") == names


def test_check_endpoint_model_name_rule_by_family(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(nb_common, "get_json", lambda url, key=None, timeout=15, *, pod=None: {"available_models": ["GenMol-2.0.0"]})
    monkeypatch.setattr(nb_common, "health_status", lambda base, key=None, timeout=10: 200)
    assert nb_common.check_endpoint("http://x", "genmol", None, family="bionemo") == (["GenMol-2.0.0"], [])
    names, errors = nb_common.check_endpoint("http://x", "genmol", None, family="embedding")
    assert errors[0]["code"] == "model_not_served" and names == ["GenMol-2.0.0"]
    # a chat check does not probe the health route
    monkeypatch.setattr(nb_common, "health_status", lambda *a, **k: pytest.fail("no health probe for a chat NIM"))
    assert nb_common.check_endpoint("http://x", "GenMol-2.0.0")[1] == []


@pytest.mark.parametrize(
    "url",
    ["file:///tmp/x", "ftp://host/x", "gopher://h", "http://user:pw@host/x", "http://user@host/x", "//host/x", "notaurl"],
)
def test_post_json_refuses_other_schemes_and_userinfo(url: str) -> None:
    with pytest.raises(ValueError) as stop:
        nb_common.post_json(url, {"a": 1})
    assert "pw" not in str(stop.value)  # the password never reaches a message
    with pytest.raises(ValueError):
        nb_common.get_status(url)


def test_post_json_sends_json_and_the_key_in_one_header(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BENCH_TEST_KEY", "kv-aa11bb22cc33dd44")
    with FakeNim("embedding", require_key="kv-aa11bb22cc33dd44") as fake:
        reply = nb_common.post_json(fake.url + "/v1/embeddings", {"model": "m", "input": ["a"], "input_type": "query"}, "BENCH_TEST_KEY")
        assert reply.status == 200 and reply.data["data"][0]["embedding"] and not reply.bad_json
        assert fake.seen[0].headers["Content-Type"] == "application/json"
        denied = nb_common.post_json(fake.url + "/v1/embeddings", {"input": ["a"]})  # no key
        assert denied.status == 401 and denied.data is None
        assert nb_common.get_status(fake.url + "/v1/health/ready", "BENCH_TEST_KEY") == 200
        assert nb_common.get_status(fake.url + "/v1/health/ready") == 401
    assert nb_common.health_status("http://127.0.0.1:1") is None  # nothing listens there


def test_post_json_error_status_gives_field_names_only() -> None:
    with FakeNim("embedding", infer_status=422) as fake:
        reply = nb_common.post_json(fake.url + "/v1/embeddings", {"input": ["a"]})
    assert reply.status == 422 and reply.fields == ("bogus_field",) and reply.data is None


def test_post_json_marks_an_unparsable_200_body() -> None:
    with FakeNim("embedding", infer_body="invalid_json") as fake:
        reply = nb_common.post_json(fake.url + "/v1/embeddings", {"input": ["a"]})
    assert reply.status == 200 and reply.bad_json and reply.data is None


def test_post_json_ignores_proxy_env_for_loopback(monkeypatch: pytest.MonkeyPatch) -> None:
    """A dead proxy in the environment must not stop, or see, a request to this machine."""
    for name in ("http_proxy", "HTTP_PROXY", "https_proxy", "HTTPS_PROXY"):
        monkeypatch.setenv(name, "http://127.0.0.1:9")
    with FakeNim("embedding") as fake:
        reply = nb_common.post_json(fake.url + "/v1/embeddings", {"model": "m", "input": ["a"], "input_type": "query"})
        assert reply.status == 200 and nb_common.get_status(fake.url + "/v1/health/ready") == 200
    loopback = nb_common._opener(nb_common._checked_url("http://127.0.0.1:8000/x"))
    other = nb_common._opener(nb_common._checked_url("http://10.0.0.5:8000/x"))

    def proxy_handlers(opener: Any) -> list[Any]:
        import urllib.request

        return [h for h in opener.handlers if isinstance(h, urllib.request.ProxyHandler)]

    assert proxy_handlers(loopback) == []  # no proxy handler at all for this machine
    assert proxy_handlers(other)  # elsewhere the environment's proxy applies, as for any client
    assert nb_common.is_loopback("localhost") and nb_common.is_loopback("::1") and not nb_common.is_loopback("10.0.0.5")


def test_post_json_refuses_redirects() -> None:
    """A 3xx is an answer, not a hop: the body is never sent to the new place, and never as a GET."""
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    hits: list[tuple[str, str]] = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_a: Any) -> None:
            pass

        def do_POST(self) -> None:  # noqa: N802
            hits.append(("POST", self.path))
            self.rfile.read(int(self.headers.get("Content-Length") or 0))
            self.send_response(307)
            self.send_header("Location", "/elsewhere")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def do_GET(self) -> None:  # noqa: N802
            hits.append(("GET", self.path))
            self.send_response(302)
            self.send_header("Location", "/elsewhere")
            self.send_header("Content-Length", "0")
            self.end_headers()

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{server.server_address[1]}"
        assert nb_common.post_json(base + "/here", {"secret": "body"}).status == 307
        assert nb_common.get_status(base + "/ready") == 302
    finally:
        server.shutdown()
        server.server_close()
    assert hits == [("POST", "/here"), ("GET", "/ready")]  # nothing was followed to /elsewhere


def test_a_connection_error_raises_for_the_caller_to_count() -> None:
    with pytest.raises(OSError):
        nb_common.post_json("http://127.0.0.1:1/x", {"a": 1}, timeout=2)


def test_approved_plan_ok() -> None:
    plan = {"mode": "perf", "endpoint": "http://a:8000", "model": "m", "key_env": None, "loads": [1]}
    pid = nb_common.plan_id(plan)
    assert nb_common.approved_plan_ok({**plan, "plan_id": pid}, pid)
    assert not nb_common.approved_plan_ok({**plan, "plan_id": pid}, None)
    assert not nb_common.approved_plan_ok({**plan, "plan_id": pid}, "")
    assert not nb_common.approved_plan_ok({**plan, "loads": [2], "plan_id": pid}, pid)
    assert not nb_common.approved_plan_ok({**plan, "plan_id": pid}, "0" * 12)
    # the deployment hash that --from adds after the id is made is no part of the plan
    assert nb_common.approved_plan_ok({**plan, "plan_id": pid, "deployment": "0" * 64}, pid)
    # the baseline side of one approved plan
    spec = {"kind": "endpoint", "endpoint": "http://b:8000", "model": "n", "key_env": None}
    approved = {**plan, "baseline": spec}
    pid = nb_common.plan_id(approved)
    side = {**approved, "endpoint": "http://b:8000/v1", "model": "n", "plan_id": pid,
            "candidate": {"endpoint": "http://a:8000", "model": "m", "key_env": None}}  # fmt: skip
    assert nb_common.approved_plan_ok(side, pid)
    assert not nb_common.approved_plan_ok({**side, "endpoint": "http://evil:8000"}, pid)
    assert not nb_common.approved_plan_ok({**side, "baseline": None}, pid)


def test_a_baseline_side_cannot_carry_more_than_the_identity_of_its_candidate() -> None:
    """The id is made from the plan the runner executes: a candidate may name only who it was."""
    plan = {"mode": "perf", "loads": [8, 32], "endpoint": "http://a:8000", "model": "m", "key_env": None}
    spec = {"kind": "endpoint", "endpoint": "http://b:8000", "model": "n", "key_env": "K"}
    approved = {**plan, "baseline": spec}
    pid = nb_common.plan_id(approved)
    who = {"endpoint": "http://a:8000", "model": "m", "key_env": None}
    side = {**approved, "endpoint": "http://b:8000/v1", "model": "n", "key_env": "K", "plan_id": pid, "candidate": who}
    assert nb_common.approved_plan_ok(side, pid)
    # the id of a different workload (loads [2]) must not be reachable by hiding the change in `candidate`
    other = nb_common.plan_id({**approved, "loads": [2]})
    smuggled = {**side, "candidate": {**who, "loads": [2]}, "plan_id": other}
    assert not nb_common.approved_plan_ok(smuggled, other)
    for bad in (
        {**who, "baseline": None},  # an extra key
        {"endpoint": "http://a:8000", "model": "m"},  # a key missing
        {**who, "extra": 1},
        ["endpoint", "model", "key_env"],  # not a mapping
        "http://a:8000",
        None,
        {},
    ):
        assert not nb_common.approved_plan_ok({**side, "candidate": bad}, pid), bad


@pytest.mark.parametrize("where", ["body", "headers"])
def test_post_json_stops_at_its_total_deadline_when_the_reply_trickles(where: str) -> None:
    """The socket timeout applies to each read; the deadline applies to the whole reply."""
    with Dripper(where) as slow:
        started = time.monotonic()
        with pytest.raises(TimeoutError):
            nb_common.post_json(slow.url, {"a": 1}, None, timeout=0.6)
        took = time.monotonic() - started
        assert 0.5 <= took < 1.5, took
        sent = slow.sent
        time.sleep(0.3)
        assert slow.sent - sent <= 6  # the connection was closed: the server is not served on
        assert slow.thread.is_alive()


def test_get_status_has_the_same_deadline() -> None:
    with Dripper("headers") as slow:
        started = time.monotonic()
        with pytest.raises(TimeoutError):
            nb_common.get_status(slow.url, None, timeout=0.5)
        assert time.monotonic() - started < 1.5


def test_a_fast_reply_and_an_error_status_are_unchanged_by_the_deadline() -> None:
    with FakeNim("embedding") as fake:
        reply = nb_common.post_json(fake.url + "/v1/embeddings", {"input": ["a"]}, None, timeout=0.5)
        assert reply.status == 200 and reply.data["data"][0]["index"] == 0
        assert nb_common.get_status(fake.url + "/v1/health/ready", None, timeout=0.5) == 200
        bad = nb_common.post_json(fake.url + "/v1/nothing", {}, None, timeout=0.5)
        assert bad.status >= 400 and bad.data is None


def test_the_readiness_status_does_not_wait_for_the_body() -> None:
    """HTTP 200 headers are the answer: a body that never ends must not turn ready into no answer."""
    with Dripper("body") as slow:
        base = slow.url.removesuffix("/v1/x")
        started = time.monotonic()
        assert nb_common.get_status(slow.url, None, timeout=0.5) == 200
        assert nb_common.health_status(base, None, timeout=0.5) == 200
        assert time.monotonic() - started < 1.0
        # a POST still reads its (bounded) body, so the same reply is cut at the deadline
        with pytest.raises(TimeoutError):
            nb_common.post_json(slow.url, {"a": 1}, None, timeout=0.5)


def test_an_error_status_is_returned_without_reading_its_body() -> None:
    import http.server
    import threading

    class Slow503(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response(503)
            self.send_header("Content-Length", "100000")
            self.end_headers()
            self.wfile.flush()
            time.sleep(1.5)  # the body never comes within the test

        def log_message(self, *_a: Any) -> None:
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Slow503)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        started = time.monotonic()
        assert nb_common.get_status(f"http://127.0.0.1:{server.server_address[1]}/x", None, timeout=0.5) == 503
        assert time.monotonic() - started < 1.0
    finally:
        server.shutdown()


def test_a_deeply_nested_error_body_keeps_its_status_and_names_no_fields() -> None:
    import http.server
    import threading

    deep = b"[" * 200_000 + b"]" * 200_000

    class Nested422(http.server.BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            self.rfile.read(int(self.headers.get("Content-Length", 0)))
            self.send_response(422)
            self.send_header("Content-Length", str(len(deep)))
            self.end_headers()
            self.wfile.write(deep)

        def log_message(self, *_a: Any) -> None:
            pass

    assert nb_common._field_names(deep) == ()
    assert nb_common._field_names(b'{"detail": [{"loc": ["body", "input"]}]}') == ("input",)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Nested422)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        reply = nb_common.post_json(f"http://127.0.0.1:{server.server_address[1]}/x", {"a": 1}, None, timeout=5)
        assert reply.status == 422 and reply.fields == () and reply.data is None
    finally:
        server.shutdown()
