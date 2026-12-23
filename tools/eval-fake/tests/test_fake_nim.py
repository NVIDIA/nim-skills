# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

import hashlib
import json
import socket
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import pytest

FAKE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FAKE))

import fake_nim  # noqa: E402


def chat(server, **fields):
    body = {"model": "m", "messages": [{"role": "user", "content": "hi"}], **fields}
    return Request(server.url + "/v1/chat/completions", data=json.dumps(body).encode(),
                   headers={"Content-Type": "application/json"})


@pytest.mark.parametrize("city_type", ["string", ["null", "string"]])
@pytest.mark.parametrize(("location", "expected"), [
    ({"type": "object", "properties": {"latitude": {"type": "integer"}, "longitude": {"type": "integer"}}},
     {"latitude": 2, "longitude": 2}),
    ({"type": ["string", "null"]}, "Tokyo"),
])
def test_tool_city_and_location_follow_their_schema(city_type, location, expected):
    properties = {"city": {"type": city_type}, "location": location}
    tool = {"type": "function", "function": {"name": "weather",
            "parameters": {"type": "object", "properties": properties}}}
    with fake_nim.FakeNim("m") as server:
        request = chat(server, tools=[tool], messages=[{"role": "user", "content": "weather in Tokyo"}])
        with urlopen(request, timeout=5) as response:
            call = json.load(response)["choices"][0]["message"]["tool_calls"][0]
    assert json.loads(call["function"]["arguments"]) == {
        "city": "Tokyo", "location": expected,
    }


@pytest.mark.parametrize(("parameters", "field"), [
    (["city"], "parameters"),
    ({"properties": ["city"]}, "properties"),
    ({"properties": None}, "properties"),
    ({"properties": {"location": {"enum": "Paris"}}}, "enum"),
    ({"properties": {"location": {"enum": 42}}}, "enum"),
    ({"properties": {"location": {"type": "object", "properties": "city"}}}, "properties"),
    ({"properties": {"cities": {"type": "array", "items": {"enum": {"a": "Paris"}}}}}, "enum"),
])
def test_invalid_tool_parameter_schemas_are_a_400(parameters, field):
    tool = {"type": "function", "function": {"name": "weather", "parameters": parameters}}
    with fake_nim.FakeNim("m") as server:
        with pytest.raises(HTTPError) as error:
            urlopen(chat(server, tools=[tool]), timeout=5).close()
        with error.value as response:
            assert response.code == 400
            detail = json.load(response)["error"]
            assert detail["param"] == "tools" and field in detail["message"]
        assert not server.errors


def schema_request(server, schema):
    return chat(server, response_format={"type": "json_schema", "json_schema": {"name": "bounds", "schema": schema}})


@pytest.mark.parametrize(("schema", "expected"), [
    ({"type": ["string", "null"], "const": None}, None),
    ({"type": ["string", "integer"], "enum": [2]}, 2),
    ({"type": ["string", "null"], "enum": [False, None]}, None),
])
def test_schema_literals_can_match_any_declared_type(schema, expected):
    with fake_nim.FakeNim("m") as server:
        with urlopen(schema_request(server, schema), timeout=5) as response:
            assert json.loads(json.load(response)["choices"][0]["message"]["content"]) == expected


def test_schema_samples_satisfy_numeric_and_length_bounds():
    schema = {"type": "object", "properties": {
        "long": {"type": "string", "minLength": 5},
        "short": {"type": "string", "maxLength": 1},
        "count": {"type": "integer", "minimum": 5.1, "maximum": 6.9},
        "rate": {"type": "number", "minimum": 0, "maximum": 0.5},
        "flags": {"type": "array", "minItems": 2, "maxItems": 3, "items": {"type": "boolean"}},
        "empty": {"type": "array", "maxItems": 0, "items": {"type": "integer"}},
    }}
    with fake_nim.FakeNim("m") as server:
        with urlopen(schema_request(server, schema), timeout=5) as response:
            value = json.loads(json.load(response)["choices"][0]["message"]["content"])
    assert len(value["long"]) >= 5
    assert len(value["short"]) <= 1
    assert value["count"] == 6
    assert 0 <= value["rate"] <= 0.5
    assert 2 <= len(value["flags"]) <= 3 and all(isinstance(flag, bool) for flag in value["flags"])
    assert value["empty"] == []


@pytest.mark.parametrize("schema", [
    {"type": "string", "pattern": "^[0-9]+$"},
    {"type": "integer", "minimum": 1.5, "maximum": 1.9},
    {"type": "array", "minItems": 1000000},
    {"type": "object", "required": ["unknown"]},
    {"type": ["string", "integer"], "const": True},
])
def test_unsupported_or_unsatisfiable_schemas_are_a_400(schema):
    with fake_nim.FakeNim("m") as server:
        with pytest.raises(HTTPError) as error:
            urlopen(schema_request(server, schema), timeout=5).close()
        with error.value as response:
            assert response.code == 400
            assert json.load(response)["error"]["param"] == "response_format"


def test_deeply_nested_array_schema_returns_400():
    schema = {"type": "integer"}
    for _ in range(600):
        schema = {"type": "array", "items": schema}
    with fake_nim.FakeNim("m") as server:
        with pytest.raises(HTTPError) as error:
            urlopen(schema_request(server, schema), timeout=5).close()
        with error.value as response:
            assert response.code == 400
            assert json.load(response)["error"]["param"] == "response_format"
        assert not server.errors


@pytest.mark.parametrize("field", ["max_tokens", "max_completion_tokens"])
def test_token_budget_requires_an_integer_value(field):
    with fake_nim.FakeNim("m") as server:
        for value in (True, False, 1.5, -1.5, 0, -1, "0", "-1", 0.0, -1.0):
            with pytest.raises(HTTPError) as error:
                urlopen(chat(server, **{field: value}), timeout=5).close()
            with error.value as reply:
                assert reply.code == 400
                assert json.load(reply)["error"]["param"] == field
        for value in (20, "20", 20.0):
            with urlopen(chat(server, **{field: value}), timeout=5) as reply:
                assert reply.status == 200
                assert json.load(reply)["choices"]


def write_world(tmp_path, endpoints):
    world = tmp_path / "world.json"
    world.write_text(json.dumps({"nim_endpoints": endpoints}), encoding="utf-8")
    return world


@pytest.mark.parametrize("knob", ["delay", "get_delay", "chunk_delay"])
def test_world_rejects_invalid_delays(tmp_path, capsys, knob):
    for value in (-0.1, float("nan"), float("inf"), float("-inf"), "0.5", True):
        world = write_world(tmp_path, [{"model": "m", "port": 8000, "knobs": {knob: value}}])
        assert fake_nim.main(["--check", str(world)]) == 1
        assert knob in capsys.readouterr().err
    for value in (0, 0.1):
        world = write_world(tmp_path, [{"model": "m", "port": 8000, "knobs": {knob: value}}])
        assert fake_nim.main(["--check", str(world)]) == 0


@pytest.mark.parametrize("status", [100, 101, 199])
def test_canned_route_requires_a_final_status(status):
    for config in ([status, "body"], [[200, "first"], [status, "body"]]):
        with pytest.raises(ValueError, match=r"routes\['/x'\].*status"):
            fake_nim.FakeNim("m", routes={"/x": config})


def test_world_reports_routes_that_are_not_mappings(tmp_path, capsys):
    world = write_world(tmp_path, [{"model": "m", "port": 8000, "knobs": {"routes": []}}])
    assert fake_nim.main(["--check", str(world)]) == 1
    assert "routes" in capsys.readouterr().err


def test_slot_stays_occupied_while_nonstreaming_body_is_written(monkeypatch):
    writing_body = threading.Event()
    allow_write = threading.Event()
    setup = fake_nim._Handler.setup

    def setup_with_paused_write(handler):
        setup(handler)
        write = handler.wfile.write

        def pause_write(data):
            if data.startswith(b"{") and handler.headers.get("X-Request-Id") == "paused":
                writing_body.set()
                assert allow_write.wait(5)
            return write(data)

        handler.wfile.write = pause_write

    monkeypatch.setattr(fake_nim._Handler, "setup", setup_with_paused_write)

    def first_chat(server):
        request = chat(server)
        request.add_header("X-Request-Id", "paused")
        with urlopen(request, timeout=5) as reply:
            return reply.status, json.load(reply)

    with fake_nim.FakeNim("m", fail_concurrent=1) as server, ThreadPoolExecutor() as pool:
        first = pool.submit(first_chat, server)
        try:
            assert writing_body.wait(5)
            with pytest.raises(HTTPError) as error:
                urlopen(chat(server), timeout=5).close()
            with error.value as reply:
                assert reply.code == 503
            assert server.posts()[0].ended is None
        finally:
            allow_write.set()
        status, body = first.result(timeout=5)
        assert status == 200 and body["choices"]
        assert server.posts()[0].ended is not None


def test_done_event_releases_streaming_slot_before_http_eof():
    with fake_nim.FakeNim("m", fail_concurrent=1, chunk_delay=0.1) as server:
        with urlopen(chat(server, stream=True), timeout=5) as stream:
            for line in stream:
                if line == b"data: [DONE]\n":
                    break
            else:
                pytest.fail("stream ended without [DONE]")
            with urlopen(chat(server), timeout=5) as reply:
                assert reply.status == 200
                assert json.load(reply)["choices"]
            assert server.posts()[0].ended is not None


def test_serve_starts_missing_endpoint_when_one_port_is_occupied(tmp_path):
    with fake_nim.FakeNim("existing") as existing, socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        missing_port = reservation.getsockname()[1]
        endpoints = [{"model": "existing", "port": existing.port}, {"model": "missing", "port": missing_port}]
        world = write_world(tmp_path, endpoints)
        existing.world_fingerprint = hashlib.sha256(json.dumps(endpoints, sort_keys=True).encode()).hexdigest()
        reservation.close()
        with subprocess.Popen([sys.executable, str(FAKE / "fake_nim.py"), "serve", str(world)],
                              stderr=subprocess.PIPE) as process:
            try:
                for _ in range(100):
                    try:
                        with urlopen(f"http://127.0.0.1:{missing_port}/v1/models", timeout=1) as reply:
                            assert json.load(reply)["data"][0]["id"] == "missing"
                        break
                    except URLError:
                        if process.poll() is not None:
                            pytest.fail(process.stderr.read().decode())
                        time.sleep(0.02)
                else:
                    pytest.fail("the missing endpoint never started")
            finally:
                if process.poll() is None:
                    process.terminate()
                    process.wait(timeout=5)


@pytest.mark.parametrize("fingerprint", [None, "stale-world"])
def test_serve_rejects_occupied_ports_from_outside_its_world(tmp_path, fingerprint):
    with fake_nim.FakeNim("different") as existing, socket.socket() as reservation:
        existing.world_fingerprint = fingerprint
        reservation.bind(("127.0.0.1", 0))
        missing_port = reservation.getsockname()[1]
        world = write_world(tmp_path, [{"model": "missing", "port": missing_port},
                                      {"model": "expected", "port": existing.port}])
        reservation.close()
        result = subprocess.run([sys.executable, str(FAKE / "fake_nim.py"), "serve", str(world)],
                                capture_output=True, text=True, timeout=2)
        assert result.returncode == 1
        assert f"127.0.0.1:{existing.port}" in result.stderr
        with pytest.raises(URLError):
            urlopen(f"http://127.0.0.1:{missing_port}/v1/models", timeout=1).close()
