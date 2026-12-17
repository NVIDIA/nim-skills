# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Behaviour of the shared fake host (fake_tool, fake_curl, fake_nim, nim_eval_fake_host), checked
with small worlds built here, so the same file runs in every skill that holds a copy."""

import io
import json
import os
import subprocess
import sys
import urllib.request
import uuid
from pathlib import Path

import pytest

FAKE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FAKE))

import fake_tool  # noqa: E402

HAS_CURL = (FAKE / "fake_curl.py").is_file()
HAS_NIM = (FAKE / "fake_nim.py").is_file()


# ---- the operation log never holds a credential
@pytest.mark.parametrize("template,expected", [
    ("login -p {s} -u {u} reg", "login -p *** -u *** reg"),
    ("login -p={s} -u={u} reg", "login -p=*** -u=*** reg"),
    ("login -p{s} -u{u} reg", "login -p*** -u*** reg"),
    ("login --password={s} reg", "login --password=*** reg"),
    ("run -e DOCKER_AUTH_CONFIG={s} img", "run -e DOCKER_AUTH_CONFIG=*** img"),
    ("run -eNGC_API_KEY={s} img", "run -eNGC_API_KEY=*** img"),
    ("run -e=NGC_API_KEY={s} img", "run -e=NGC_API_KEY=*** img"),
    ("run --env=DOCKER_AUTH_CONFIG={s} img", "run --env=DOCKER_AUTH_CONFIG=*** img"),
    ("run -e NIM_LOG_LEVEL=INFO -p 8000:8000 img", "run -e NIM_LOG_LEVEL=INFO -p 8000:8000 img"),
    ("run -eNIM_LOG_LEVEL=INFO img", "run -eNIM_LOG_LEVEL=INFO img"),
])
def test_redact_args(template, expected):
    sentinels = {"s": "s-" + uuid.uuid4().hex, "u": "u-" + uuid.uuid4().hex}  # made here, so no credential-like text is stored
    redacted = fake_tool.redact_args(template.format(**sentinels).split())
    assert redacted == expected.split()
    assert not any(value in " ".join(redacted) for value in sentinels.values())


# ---- Go templates
def test_index_of_a_list_is_a_template_error_and_a_missing_label_is_blank():
    value = {"Config": {"Env": ["A=1"], "Labels": {"x": "1"}}}
    text, error = fake_tool.go_template('{{index .Config.Env "com.nvidia.nim.version"}}', value)
    assert text is None and "cannot index slice/array with type string" in error
    assert fake_tool.go_template('{{index .Config.Labels "nope"}}', value) == ("\n", "")
    assert fake_tool.go_template('{{index .Config.Labels "x"}}', value) == ("1\n", "")
    text, error = fake_tool.go_template('{{index .Config.Missing "x"}}', value)
    assert text is None and "index of untyped nil" in error  # the target is absent, not just the key
    assert fake_tool.go_template('{{index .Config.Labels "nope"}}', {"Config": {"Labels": None}}) == ("\n", "")


# ---- docker: a local image by reference or by ID
WORLD = {"docker": {"images": [
    {"ref": "nvcr.io/nim/a:1", "image_id": "abcdef0123" * 6, "local": True, "config": {}},
    {"ref": "nvcr.io/nim/a:latest", "image_id": "abcdef0123" * 6, "local": True, "config": {}},
    {"ref": "nvcr.io/nim/b:1", "image_id": "abcxyz9876" * 6, "local": True, "config": {}},
    {"ref": "nvcr.io/nim/c:1", "image_id": "ffff" * 15, "local": False, "config": {}},
]}}


@pytest.mark.parametrize("ref,found", [
    ("nvcr.io/nim/a:1", "nvcr.io/nim/a:1"),
    ("abcdef0123abcdef0123abcdef0123abcdef0123abcdef0123abcdef0123", "nvcr.io/nim/a:1"),
    ("sha256:" + "abcdef0123" * 6, "nvcr.io/nim/a:1"),
    ("abcd", "nvcr.io/nim/a:1"),          # one image, though two tags
    ("abc", None),                       # two images share this prefix
    ("ab", None),                        # too short
    ("ffff", None),                      # not local
    ("nvcr.io/nim/c:1", None),
])
def test_local_image(ref, found):
    entry = fake_tool.local_image(WORLD, ref)
    assert (entry["ref"] if entry else None) == found


def test_both_inspect_paths_accept_an_image_id():
    short = ("abcdef0123" * 6)[:12]
    for command in ("image-inspect", "inspect"):
        code, out, err = fake_tool.docker_inspect(WORLD, command, [short], None)
        assert code == 0 and json.loads(out)[0]["RepoTags"] == ["nvcr.io/nim/a:1"], (command, err)
    assert fake_tool.docker_inspect(WORLD, "image-inspect", ["abc"], None)[0] == 1


# ---- kubectl apply --dry-run
CLUSTER = {"namespaces": ["default"]}


def dry_run(text, monkeypatch, path="-"):
    monkeypatch.setattr(sys, "stdin", io.StringIO(text))
    return fake_tool.kube_dry_run(CLUSTER, "default", {"--dry-run": "server", "--filename": path})


def test_dry_run_reads_stdin_and_names_every_object(monkeypatch):
    text = "apiVersion: v1\nkind: ConfigMap\nmetadata:\n  name: first\n---\n# a comment\n---\napiVersion: v1\nkind: ConfigMap\nmetadata: {name: second}\n"
    code, out, _ = dry_run(text, monkeypatch)
    assert code == 0 and out == "configmap/first created (server dry run)\nconfigmap/second created (server dry run)\n"
    code, out, _ = dry_run(json.dumps({"apiVersion": "apps/v1", "kind": "Deployment", "metadata": {"name": "d"}}), monkeypatch)
    assert code == 0 and out == "deployment.apps/d created (server dry run)\n"


def test_dry_run_never_reports_success_for_a_document_it_cannot_read(monkeypatch):
    code, out, err = dry_run("apiVersion: v1\nkind: ConfigMap\nmetadata:\n  name: a\n---\nfoo: bar\n", monkeypatch)
    assert code == 1 and out == "" and "document 2" in err


@pytest.mark.parametrize("metadata,name", [
    ('metadata: {"labels":{"name":"label"},"name":"real"}', "real"),     # flow YAML, nested label first
    ("metadata: {labels: {name: label}, name: real}", "real"),
    ("metadata: {name: 'quoted, with comma', labels: {a: b}}", "quoted, with comma"),
    ("metadata:\n  name: 'demo'", "demo"),                                # quotes are not part of the name
    ('metadata:\n  name: "demo" # note', "demo"),
    ("metadata:\n  name: demo # note", "demo"),
])
def test_dry_run_reads_the_direct_name_as_a_plain_scalar(monkeypatch, metadata, name):
    code, out, _ = dry_run(f"apiVersion: v1\nkind: ConfigMap\n{metadata}\n", monkeypatch)
    assert code == 0 and out == f"configmap/{name} created (server dry run)\n"


@pytest.mark.parametrize("metadata", ["metadata: {labels: {name: label}}", "metadata: {name: {nested: value}}", "metadata:\n  name: {nested: value}",
                                      "metadata:\n  name: [a, b]", "metadata:\n  name: # required", "metadata: {name: # required\n}", 'metadata: {"labels":{"name":"label"}}', "metadata:\n  labels:\n    name: label"])
def test_dry_run_rejects_a_manifest_whose_only_name_is_a_nested_label(monkeypatch, metadata):
    assert dry_run(f"apiVersion: v1\nkind: ConfigMap\n{metadata}\n", monkeypatch)[0] == 1


def test_dry_run_reads_the_direct_name_of_a_json_manifest(monkeypatch):
    nested_first = json.dumps({"apiVersion": "v1", "kind": "ConfigMap", "metadata": {"labels": {"name": "label"}, "name": "real"}})
    assert dry_run(nested_first, monkeypatch)[1] == "configmap/real created (server dry run)\n"
    only_label = json.dumps({"apiVersion": "v1", "kind": "ConfigMap", "metadata": {"labels": {"name": "label"}}})
    assert dry_run(only_label, monkeypatch)[0] == 1


def test_dry_run_reads_kind_and_version_from_the_top_level_of_a_json_manifest(monkeypatch):
    text = '{"metadata":{"labels":{"kind":"Secret","apiVersion":"apps/v1"},"name":"demo"},"kind":"ConfigMap","apiVersion":"v1"}'
    assert dry_run(text, monkeypatch)[1] == "configmap/demo created (server dry run)\n"


def test_dry_run_splits_crlf_streams(monkeypatch):
    text = "apiVersion: v1\r\nkind: ConfigMap\r\nmetadata:\r\n  name: first\r\n---\r\napiVersion: v1\r\nkind: ConfigMap\r\nmetadata:\r\n  name: second\r\n--- # end\r\n"
    assert dry_run(text, monkeypatch)[1] == "configmap/first created (server dry run)\nconfigmap/second created (server dry run)\n"


def test_dry_run_splits_json_streams_and_separators_with_a_comment(monkeypatch):
    first = json.dumps({"apiVersion": "v1", "kind": "ConfigMap", "metadata": {"name": "one"}})
    second = json.dumps({"apiVersion": "v1", "kind": "Secret", "metadata": {"name": "two"}})
    code, out, _ = dry_run(f"{first}\n---\n{second}\n", monkeypatch)
    assert code == 0 and out == "configmap/one created (server dry run)\nsecret/two created (server dry run)\n"
    text = "apiVersion: v1\nkind: ConfigMap\nmetadata:\n  name: a\n--- # next\napiVersion: v1\nkind: Pod\nmetadata:\n  name: b\n"
    assert dry_run(text, monkeypatch)[1] == "configmap/a created (server dry run)\npod/b created (server dry run)\n"


def test_dry_run_reads_a_named_file(tmp_path, monkeypatch):
    path = tmp_path / "m.yaml"
    path.write_text("apiVersion: v1\nkind: Pod\nmetadata:\n  name: p\n")
    assert dry_run("ignored", monkeypatch, str(path))[1] == "pod/p created (server dry run)\n"


def test_dry_run_takes_metadata_name_not_a_nested_label_called_name(monkeypatch):
    text = "apiVersion: v1\nkind: ConfigMap\nmetadata:\n  labels:\n    name: label\n  name: real\n"
    assert dry_run(text, monkeypatch)[1] == "configmap/real created (server dry run)\n"
    text = "apiVersion: v1\nkind: ConfigMap\nmetadata:\n  # note\n  name: first\n  labels:\n    name: label\n"
    assert dry_run(text, monkeypatch)[1] == "configmap/first created (server dry run)\n"
    assert dry_run("apiVersion: v1\nkind: ConfigMap\nmetadata:\n  labels:\n    name: label\n", monkeypatch)[0] == 1


# ---- a rule that cannot run gets the diagnostic, not a traceback
@pytest.mark.parametrize("rule", [
    {"match": ".*", "stdout": {"file": "no-such-fixture.txt"}},
    {"match": "(", "stdout": "x"},
])
def test_a_broken_rule_is_an_incomplete_world_diagnostic(monkeypatch, rule):
    world = {"_dir": "/nonexistent", "tools": {"mytool": {"rules": [rule]}}}
    monkeypatch.setattr(fake_tool, "load_world", lambda path: world)
    monkeypatch.setattr(fake_tool, "world_path", lambda: "unused")
    code, out, err = fake_tool.answer("mytool", [])
    assert code == 2 and "fake world is incomplete for this call" in err


# ---- nvidia-smi -q lists the configured processes
def test_query_text_shows_processes_for_their_gpu_and_none_for_idle_ones():
    smi = {"driver_version": "1", "cuda_version": "2", "gpus": [{}, {}]}
    gpus = [{"index": "0", "uuid": "U0", "pci.bus_id": "b0", "name": "n"}, {"index": "1", "uuid": "U1", "pci.bus_id": "b1", "name": "n"}]
    apps = [{"pid": "42", "process_name": "worker", "used_memory": "1000", "gpu_index": "0", "gpu_uuid": "U0"}]
    text = fake_tool.smi_query_text(smi, gpus, apps)
    first, second = text.split("GPU b1")
    assert "Process ID" in first and ": 42" in first and "worker" in first and "1000 MiB" in first
    assert "Processes" in second and "Process ID" not in second and second.count("None") >= 1


def test_two_gpus_without_uuids_keep_a_process_on_its_own_gpu_in_both_views():
    gpus = [{"index": "0", "pci.bus_id": "b0", "name": "n"}, {"index": "1", "pci.bus_id": "b1", "name": "n"}]
    smi = {"driver_version": "1", "cuda_version": "2", "gpus": gpus, "processes": [
        {"gpu_index": 0, "pid": 42, "process_name": "worker", "used_memory": 1000}]}
    world = {"nvidia_smi": smi}
    apps = fake_tool.smi_apps(world, gpus)
    assert [app["gpu_index"] for app in apps] == ["0"]
    first, second = fake_tool.smi_query_text(smi, gpus, apps).split("GPU b1")
    assert "Process ID" in first and "Process ID" not in second
    table = fake_tool.smi_table(world, smi, gpus)
    assert table.count("worker") == 1


# ---- the host shim, in a process of its own (it patches os, shutil and urllib at import)
def host_world(tmp_path, extra=None):
    world = {"host": {"cpu": {"count": 8}, "meminfo_kb": {"MemTotal": 8_000_000},
                      "disk": {"target": "/", "total_bytes": 1000, "free_bytes": 400},
                      "other_mounts": [{"target": "/dev/shm", "total_bytes": 50, "free_bytes": 50}]},
             "http": {"routes": {"http://h.test/empty": {}, "http://h.test/ok": {"json": "{\"a\": 1}"}}}}
    world.update(extra or {})
    path = tmp_path / "world.json"
    path.write_text(json.dumps(world))
    return path


def python_in_world(code, world, **env):
    return subprocess.run([sys.executable, "-I", "-c", f"import sys; sys.path.insert(0, {str(FAKE)!r}); import nim_eval_fake_host\n{code}"],
                          capture_output=True, text=True, timeout=60, env={**os.environ, "NIMGYM_WORLD": str(world), "NIMGYM_NO_SPAWN": "1", **env})


def test_disk_usage_follows_the_mount_that_holds_the_path(tmp_path):
    done = python_in_world("import shutil; print(shutil.disk_usage('/dev/shm').total, shutil.disk_usage('/tmp').total, shutil.disk_usage(b'/tmp').total)", host_world(tmp_path))
    assert done.returncode == 0, done.stderr
    assert done.stdout.split() == ["50", "1000", "1000"]


def test_urllib_answers_an_empty_route_and_refuses_writes(tmp_path):
    code = ("import urllib.request, urllib.error\n"
            "print(urllib.request.urlopen('http://h.test/empty').read())\n"
            "for call in (lambda: urllib.request.urlopen('http://h.test/ok', data=b'x'),\n"
            "             lambda: urllib.request.urlopen(urllib.request.Request('http://h.test/ok', method='DELETE')),\n"
            "             lambda: urllib.request.urlopen(urllib.request.Request('http://h.test/ok'), data=b'x'),\n"
            "             lambda: urllib.request.urlopen(urllib.request.Request('http://h.test/ok', data=b'x'))):\n"
            "    try:\n        call()\n    except urllib.error.HTTPError as e:\n        print(e.code)\n"
            "print(urllib.request.urlopen('http://h.test/ok').read())\n")
    done = python_in_world(code, host_world(tmp_path))
    assert done.returncode == 0, done.stderr
    assert done.stdout.split("\n")[:-1] == ["b'null'", "405", "405", "405", "405", "b'{\"a\": 1}'"]


def overlay(tmp_path, routes):
    path = tmp_path / "ov" / "eval-http-overlay.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps({"routes": routes}))
    return path


def routes_after(tmp_path, ov, initial, base="."):
    code = (f"import json; print(json.dumps(nim_eval_fake_host.overlay_routes({initial!r}, {base!r}), sort_keys=True))")
    done = python_in_world(code, host_world(tmp_path), NIMGYM_HTTP_OVERLAY=str(ov))
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout), done.stderr


def test_an_overlay_is_applied_whole_or_not_at_all(tmp_path):
    initial = {"http://h.test/a": {"status": 200}, "http://h.test/b/x": {"status": 200}}
    bad = overlay(tmp_path, {"http://h.test/new": {"status": 200}, "http://h.test/b/*": {"error": {"exit": 28}}, "http://h.test/oops": 42})
    got, err = routes_after(tmp_path, bad, initial)
    assert got == initial and "http overlay not loaded" in err  # not even the valid routes before the bad one


@pytest.mark.parametrize("bad", [
    {"http://h.test/two": {"status": "bad"}},                  # a later route with an unreadable status
    {"http://h.test/two": {"status": 99}},
    {"http://h.test/two": {"error": "timeout"}},               # error must be an object
    {"http://h.test/two": {"error": {"exit": "x"}}},
    {"http://h.test/two": {"json": 5}},
    {"http://h.test/two": {"status": float("inf")}},           # JSON decodes Infinity/1e999 to inf; int() overflows
    {"http://h.test/two": {"error": {"exit": float("inf")}}},
])
def test_one_bad_overlay_route_rejects_the_whole_overlay(tmp_path, bad):
    initial = {"http://h.test/a": {"status": 200}}
    ov = overlay(tmp_path, {"http://h.test/one": {"status": 201}, **bad})
    got, err = routes_after(tmp_path, ov, initial)
    assert got == initial and "http overlay not loaded" in err


def test_a_wildcard_removes_inherited_routes_but_keeps_the_overlays_own_exact_route(tmp_path):
    initial = {"http://h.test/b/x": {"status": 200}, "http://h.test/keep": {"status": 200}}
    for order in (("http://h.test/b/health", "http://h.test/b/*"), ("http://h.test/b/*", "http://h.test/b/health")):
        ov = overlay(tmp_path, {key: ({"error": {"exit": 28}} if key.endswith("*") else {"status": 200}) for key in order})
        got, _ = routes_after(tmp_path, ov, initial)
        assert "http://h.test/b/x" not in got and "http://h.test/keep" in got
        assert got["http://h.test/b/health"] == {"status": 200}


def test_a_route_file_is_absolute_even_when_the_world_path_is_relative(tmp_path):
    ov = overlay(tmp_path, {"http://h.test/f": {"file": "f.json"}})
    got, _ = routes_after(tmp_path, ov, {"http://h.test/g": {"file": "g.json"}}, base="rel/dir")
    assert os.path.isabs(got["http://h.test/g"]["file"]) and got["http://h.test/g"]["file"].endswith("rel/dir/g.json")
    assert got["http://h.test/f"]["file"] == str(ov.parent / "f.json")


# ---- fake_curl: a stand-in "real curl" (echo) shows what falls through
@pytest.mark.skipif(not HAS_CURL, reason="this skill holds no fake_curl.py")
class TestCurl:
    def run(self, tmp_path, *args, routes=None):
        path = host_world(tmp_path, {"http": {"routes": routes or {"http://h.test/empty": {}, "http://h.test/ok": {"json": "1"}}}})
        return subprocess.run([sys.executable, "-I", str(FAKE / "fake_curl.py"), "/bin/echo", *args], capture_output=True, text=True,
                              timeout=30, env={**os.environ, "NIMGYM_WORLD": str(path), "NIMGYM_HTTP_OVERLAY": str(tmp_path / "none")})

    def test_an_empty_route_is_served_not_sent_to_real_curl(self, tmp_path):
        done = self.run(tmp_path, "-s", "http://h.test/empty")
        assert (done.returncode, done.stdout) == (0, "null")

    def test_an_unrouted_url_runs_real_curl(self, tmp_path):
        assert self.run(tmp_path, "-s", "http://other.test/").stdout.strip() == "-s http://other.test/"

    @pytest.mark.parametrize("args", [("-X", "POST"), ("-d", "x"), ("--json", "{}"), ("-F", "a=b"), ("-T", "f"), ("-XDELETE",)])
    def test_a_write_is_refused_as_the_host_shim_refuses_it(self, tmp_path, args):
        done = self.run(tmp_path, "-s", "-w", "|%{http_code}", *args, "http://h.test/ok")
        assert done.returncode == 0 and done.stdout.endswith("|405") and "METHOD_NOT_ALLOWED" in done.stdout
        failed = self.run(tmp_path, "-s", "-f", *args, "http://h.test/ok")
        assert failed.returncode == 22 and failed.stdout == ""

    @pytest.mark.parametrize("args", [(), ("-X", "GET"), ("-G", "-d", "a=b"), ("-I",)])
    def test_a_read_is_still_served(self, tmp_path, args):
        assert self.run(tmp_path, "-s", "-w", "|%{http_code}", *args, "http://h.test/ok").stdout.endswith("|200")

    def test_size_download_counts_the_body_not_the_headers(self, tmp_path):
        shown = self.run(tmp_path, "-s", "-i", "-w", "|%{size_download}", "http://h.test/ok")
        assert shown.stdout.startswith("HTTP/2 200") and shown.stdout.endswith("|1")
        assert self.run(tmp_path, "-s", "-I", "-w", "|%{size_download}", "http://h.test/ok").stdout.endswith("|0")

    def test_an_overlay_with_one_bad_route_is_not_applied_at_all(self, tmp_path, monkeypatch):
        import fake_curl
        initial = {"http://h.test/a": {"status": 200}}
        ov = overlay(tmp_path, {"http://h.test/one": {"status": 201}, "http://h.test/two": {"status": "bad"}})
        monkeypatch.setenv("NIMGYM_HTTP_OVERLAY", str(ov))
        assert fake_curl.overlay_routes(initial, ".") == initial
        for bad in ({"error": "timeout"}, {"status": float("inf")}, {"error": {"exit": float("inf")}}):
            ov = overlay(tmp_path, {"http://h.test/a": bad})
            monkeypatch.setenv("NIMGYM_HTTP_OVERLAY", str(ov))
            assert fake_curl.overlay_routes(initial, ".") == initial
        ov = overlay(tmp_path, {"http://h.test/a": {"status": 200, "error": {"exit": 28}}})  # valid values stay accepted
        monkeypatch.setenv("NIMGYM_HTTP_OVERLAY", str(ov))
        assert fake_curl.overlay_routes(initial, ".")["http://h.test/a"]["error"] == {"exit": 28}

    def test_a_mixed_call_is_refused_and_sends_nothing(self, tmp_path):
        done = self.run(tmp_path, "-s", "http://h.test/ok", "http://other.test/")
        assert done.returncode == 2 and "mixes URLs" in done.stderr and done.stdout == ""


# ---- fake_nim
@pytest.mark.skipif(not HAS_NIM, reason="this skill holds no fake_nim.py")
class TestNim:
    @pytest.fixture()
    def module(self):
        import fake_nim
        return fake_nim

    @pytest.fixture()
    def nim(self, module):
        servers = []

        def make(**knobs):
            server = module.FakeNim("m", **knobs).start()
            servers.append(server)
            return server
        yield make
        for server in servers:
            server.stop()

    def chat(self, server, **body):
        request = urllib.request.Request(server.url + "/v1/chat/completions", data=json.dumps({"model": "m", "messages": [
            {"role": "user", "content": body.pop("prompt", "hi")}], **body}).encode(), headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=10) as reply:
                return reply.status, json.loads(reply.read())
        except urllib.error.HTTPError as err:
            return err.code, json.loads(err.read() or b"{}")

    TOOL = {"type": "function", "function": {"name": "get_weather", "parameters": {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]}}}

    @pytest.mark.parametrize("extra", [
        {"tool_choice": {"type": "function", "function": "get_weather"}},
        {"tools": [{"type": "function", "function": "get_weather"}]},
        *({"tools": [{"type": "function", "function": value}]} for value in ([], "", 0, False, None)),
        *({"tool_choice": {"type": "function", "function": value}} for value in ([], "", 0, False, None)),
    ])
    def test_malformed_nested_tool_objects_are_a_400_not_a_500(self, nim, extra):
        server = nim()
        assert self.chat(server, **{"tools": [self.TOOL], **extra})[0] == 400

    @pytest.mark.parametrize("field", ["max_tokens", "max_completion_tokens"])
    @pytest.mark.parametrize("value", ["abc", [1], {"a": 1}])
    def test_a_non_numeric_token_budget_is_a_400_not_a_500(self, nim, field, value):
        server = nim()
        status, body = self.chat(server, **{field: value})
        assert status == 400 and field in json.dumps(body)
        assert not server.errors
        assert self.chat(server, **{field: "20"})[0] == 200

    def test_the_concurrency_slot_is_free_once_a_client_has_the_whole_answer(self, nim):
        server = nim(fail_concurrent=1)
        for number in range(40):
            if number % 2:
                assert self.chat(server)[0] == 200, number
                continue
            request = urllib.request.Request(server.url + "/v1/chat/completions", headers={"Content-Type": "application/json"},
                                             data=json.dumps({"model": "m", "stream": True, "messages": [{"role": "user", "content": "hi"}]}).encode())
            with urllib.request.urlopen(request, timeout=10) as reply:  # the whole stream, then the next request at once
                assert reply.status == 200, number
                assert b"[DONE]" in reply.read()

    @pytest.mark.parametrize("status", [9999, 99, 600, 0, -1])
    def test_a_canned_status_a_client_cannot_read_is_refused_at_check_time(self, module, status):
        with pytest.raises(ValueError, match="status"):
            module.FakeNim("m", routes={"/x": [status, "body"]})
        with pytest.raises(ValueError, match="status"):
            module.FakeNim("m", routes={"/x": [[200, "a"], [status, "b"]]})

    def test_valid_named_and_automatic_choices_still_work(self, nim):
        server = nim()
        assert self.chat(server, tools=[self.TOOL], tool_choice={"type": "function", "function": {"name": "get_weather"}})[0] == 200
        assert self.chat(server, tools=[self.TOOL])[0] == 200

    def calls(self, server, prompt="weather in London"):
        status, body = self.chat(server, tools=[self.TOOL], prompt=prompt)
        assert status == 200, body
        return body["choices"][0]["message"]["tool_calls"]

    def test_wrong_args_gives_another_city(self, nim):
        assert json.loads(self.calls(nim(tools="ok"))[0]["function"]["arguments"])["city"] == "London"
        assert json.loads(self.calls(nim(tools="wrong_args"))[0]["function"]["arguments"])["city"] != "London"

    def test_schema_mismatch_never_gives_a_500(self, nim):
        no_required = {"type": "function", "function": {"name": "ping", "parameters": {"type": "object", "properties": {"a": {"type": "string"}}}}}
        no_params = {"type": "function", "function": {"name": "ping"}}
        server = nim(tools="schema_mismatch")
        for tool in (no_required, no_params):
            status, body = self.chat(server, tools=[tool])
            assert status == 200, body
            args = json.loads(body["choices"][0]["message"]["tool_calls"][0]["function"]["arguments"])
            assert not isinstance(args, dict)  # {} would satisfy an object schema with no required keys
        arguments = self.calls(server)[0]["function"]["arguments"]
        assert "city" not in json.loads(arguments)  # a required key is dropped when there is one

    @pytest.mark.parametrize("routes", [{"/v1/health/ready": []}, {"/x": 5}, {"/x": [200]}])
    def test_unusable_canned_routes_are_refused_at_check_time(self, module, routes):
        with pytest.raises(ValueError, match="routes"):
            module.FakeNim("m", routes=routes)

    @pytest.mark.parametrize("routes", [{"/x": [200, {"a": 1}]}, {"/x": [[200, "a"], [500, "b"]]}, {"/x": (200, "a", "text/plain")}])
    def test_valid_canned_routes_are_accepted(self, module, routes):
        module.FakeNim("m", routes=routes)

    def test_check_reports_a_bad_endpoint_list_as_a_world_problem(self, module, tmp_path):
        fake_nim = module
        for value in (42, {"port": 1}, "x", {}, False, 0, ""):
            path = tmp_path / "w.json"
            path.write_text(json.dumps({"nim_endpoints": value}))
            found = fake_nim.problems(str(path))
            assert found and "nim_endpoints must be a list" in found[0]
        path.write_text(json.dumps({}))
        assert fake_nim.problems(str(path)) == []
        path.write_text(json.dumps({"nim_endpoints": []}))
        assert fake_nim.problems(str(path)) == []
