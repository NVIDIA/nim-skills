#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A fake nvidia-smi, docker, kubectl, nproc, lscpu, free and df for agent evals (stdlib only).

The docker daemon here is read-only: it lists the world's containers and images (`docker ps`,
`inspect`, `port`, `logs`, `image inspect`, `buildx imagetools inspect`) and refuses every change.
`kubectl apply --dry-run=server` names the objects and sends nothing; a real apply is refused.
It also refuses a NIMService or NIMCache that misses a required field or has an unknown one.

    fake_tool.py TOOL [ARGS...]     answer as TOOL would on the host the world file describes
    fake_tool.py --check WORLD      validate a world file; exit 0 when it is usable

The world file is $NIMGYM_WORLD, else world.json next to this script. Every answer is derived
from it, so the tools agree with each other: one `host` block gives the CPUs, memory and disk
that nproc, lscpu, free, df, `docker info` and Python (nim_eval_fake_host) report.

A world may also list `tools.<name>.rules`: the first rule whose `match` regex matches the whole
argument string (the arguments joined by single spaces) answers instead of the built-in handler.
A world that cannot be loaded is an error (exit 2), never a silent "tool missing". Each call is
appended to $NIMGYM_TOOL_LOG as one JSON line when that variable is set. Nothing here touches a
real GPU, daemon, cluster or registry.
"""

from __future__ import annotations

import fnmatch
import json
import math
import os
import re
import sys
import time
from typing import Any

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_WORLD = os.path.join(HERE, "world.json")
BUILTIN_TOOLS = ("nvidia-smi", "docker", "kubectl", "nproc", "lscpu", "free", "df")

Answer = tuple[int, str, str]  # exit code, stdout, stderr


class WorldError(Exception):
    pass


# --- world -------------------------------------------------------------------------------------


def world_path() -> str:
    return os.environ.get("NIMGYM_WORLD") or DEFAULT_WORLD


def load_world(path: str) -> dict[str, Any]:
    try:
        with open(path, encoding="utf-8") as fh:
            world = json.load(fh)
    except OSError as exc:
        raise WorldError(f"cannot read {path}: {exc.strerror or exc}") from exc
    except ValueError as exc:
        raise WorldError(f"{path} is not valid JSON: {exc}") from exc
    if not isinstance(world, dict) or not isinstance(world.get("host"), dict):
        raise WorldError(f"{path} has no `host` block")
    world["_dir"] = os.path.dirname(os.path.abspath(path))
    return world


def read_fixture(world: dict[str, Any], rel: str) -> str:
    with open(os.path.join(world["_dir"], rel), encoding="utf-8") as fh:
        return fh.read()


def cpu_count(world: dict[str, Any]) -> int:
    return int(world["host"]["cpu"]["count"])


def meminfo_kb(world: dict[str, Any]) -> dict[str, int]:
    return {key: int(value) for key, value in world["host"]["meminfo_kb"].items()}


def disk(world: dict[str, Any]) -> dict[str, Any]:
    return world["host"]["disk"]


def run_rules(world: dict[str, Any], tool: str, args: list[str]) -> Answer | None:
    spec = (world.get("tools") or {}).get(tool) or {}
    joined = " ".join(args)
    for rule in spec.get("rules") or []:
        if re.fullmatch(rule["match"], joined):
            return render_rule(world, rule)
    if tool not in BUILTIN_TOOLS and "default" in spec:
        return render_rule(world, spec["default"])
    return None


def render_rule(world: dict[str, Any], rule: dict[str, Any]) -> Answer:
    out = rule.get("stdout", "")
    if isinstance(out, dict):
        out = read_fixture(world, out["file"])
    return int(rule.get("exit", 0)), str(out), str(rule.get("stderr", ""))


def table(rows: list[list[str]], left: set[int], sep: str = " ") -> str:
    """Columns as wide as their widest cell; columns in LEFT are left-aligned."""
    widths = [max(len(row[i]) for row in rows) for i in range(len(rows[0]))]
    lines = []
    for row in rows:
        cells = [
            cell.ljust(widths[i]) if i in left else cell.rjust(widths[i])
            for i, cell in enumerate(row)
        ]
        lines.append(sep.join(cells).rstrip())
    return "\n".join(lines) + "\n"


# --- nvidia-smi --------------------------------------------------------------------------------

SMI_UNITS = {
    "memory.total": "MiB", "memory.reserved": "MiB", "memory.used": "MiB", "memory.free": "MiB",
    "utilization.gpu": "%", "utilization.memory": "%", "fan.speed": "%",
    "power.draw": "W", "power.limit": "W", "enforced.power.limit": "W",
    "power.default_limit": "W", "power.min_limit": "W", "power.max_limit": "W",
    "clocks.sm": "MHz", "clocks.mem": "MHz", "clocks.gr": "MHz",
    "clocks.max.sm": "MHz", "clocks.max.mem": "MHz", "clocks.max.gr": "MHz",
}  # fmt: skip
SMI_FIELDS = (
    "timestamp", "driver_version", "count", "name", "serial", "uuid", "index", "pci.bus_id",
    "pci.domain", "pci.bus", "pci.device", "pci.device_id", "pci.sub_device_id", "vbios_version",
    "persistence_mode", "display_mode", "display_active", "compute_mode", "pstate",
    "temperature.gpu", "temperature.memory", "compute_cap", "mig.mode.current",
    "mig.mode.pending", "ecc.mode.current", "ecc.mode.pending", "pcie.link.gen.current",
    "pcie.link.gen.max", "pcie.link.width.current", "pcie.link.width.max", *SMI_UNITS,
)  # fmt: skip
SMI_ALIASES = {
    "gpu_name": "name", "gpu_uuid": "uuid", "gpu_serial": "serial", "gpu_bus_id": "pci.bus_id",
    "clocks.current.sm": "clocks.sm", "clocks.current.memory": "clocks.mem",
    "clocks.current.graphics": "clocks.gr", "clocks.memory": "clocks.mem",
    "clocks.graphics": "clocks.gr", "clocks.max.memory": "clocks.max.mem",
    "clocks.max.graphics": "clocks.max.gr", "pstate": "pstate",
}  # fmt: skip
SMI_APP_FIELDS = {
    "pid": "pid", "process_name": "process_name", "name": "process_name",
    "gpu_uuid": "gpu_uuid", "gpu_name": "gpu_name", "gpu_bus_id": "gpu_bus_id",
    "gpu_serial": "gpu_serial", "used_memory": "used_memory", "used_gpu_memory": "used_memory",
}  # fmt: skip
SMI_INVALID = "Invalid combination of input arguments. Please run 'nvidia-smi -h' for help.\n"
NA = "[N/A]"


def smi_gpus(world: dict[str, Any]) -> list[dict[str, str]]:
    """Every GPU as {field: value as nvidia-smi prints it with nounits}."""
    smi = world["nvidia_smi"]
    gpus = []
    for position, own in enumerate(smi["gpus"]):
        gpu = {key: str(value) for key, value in {**smi.get("gpu_defaults", {}), **own}.items()}
        gpu.setdefault("index", str(position))
        gpu["driver_version"] = str(smi["driver_version"])
        gpu["count"] = str(len(smi["gpus"]))
        gpu["timestamp"] = time.strftime("%Y/%m/%d %H:%M:%S.000")
        if "memory.total" in gpu and "memory.used" in gpu:
            reserved = int(gpu.get("memory.reserved", "0"))
            free = int(gpu["memory.total"]) - int(gpu["memory.used"]) - reserved
            gpu["memory.free"] = str(free)
        bus = gpu.get("pci.bus_id", "")
        match = re.fullmatch(r"([0-9A-Fa-f]{8}):([0-9A-Fa-f]{2}):([0-9A-Fa-f]{2})\.\d", bus)
        if match:
            gpu["pci.domain"] = "0x" + match.group(1)[-4:]
            gpu["pci.bus"] = "0x" + match.group(2)
            gpu["pci.device"] = "0x" + match.group(3)
        gpus.append(gpu)
    return gpus


def smi_select(gpus: list[dict[str, str]], ids: str | None) -> list[dict[str, str]] | None:
    """The GPUs that -i/--id names (index, UUID or PCI bus id); None if one is not found."""
    if ids is None:
        return gpus
    picked = []
    for wanted in (part.strip() for part in ids.split(",") if part.strip()):
        found = [
            gpu
            for gpu in gpus
            if wanted in (gpu["index"], gpu.get("uuid"), gpu.get("pci.bus_id"))
        ]
        if not found:
            return None
        picked.extend(found)
    return picked


def smi_csv(rows: list[dict[str, str]], fields: list[str], units: dict[str, str], fmt: set[str]) -> str:
    lines = []
    if "noheader" not in fmt:
        lines.append(", ".join(f"{f} [{units[f]}]" if f in units else f for f in fields))
    for row in rows:
        cells = []
        for field in fields:
            value = row.get(field, NA)
            if field in units and value != NA and "nounits" not in fmt:
                value = f"{value} {units[field]}"
            cells.append(value)
        lines.append(", ".join(cells))
    return "".join(line + "\n" for line in lines)


def smi_parse(args: list[str]) -> dict[str, str] | None:
    opts: dict[str, str] = {}
    takes_value = {"--query-gpu", "--query-compute-apps", "--format", "--id", "-i", "-d", "--display"}
    flags = {"-L": "list", "--list-gpus": "list", "-q": "query", "--query": "query",
             "-h": "help", "--help": "help", "--version": "version"}  # fmt: skip
    position = 0
    while position < len(args):
        token = args[position]
        name, eq, value = token.partition("=")
        if name in takes_value:
            if not eq:
                position += 1
                if position >= len(args):
                    return None
                value = args[position]
            key = {"-i": "--id", "--display": "-d"}.get(name, name)
            opts[key] = value
        elif token in flags and not eq:
            opts[flags[token]] = ""
        else:
            return None
        position += 1
    return opts


def nvidia_smi(world: dict[str, Any], args: list[str]) -> Answer:
    opts = smi_parse(args)
    if opts is None:
        return 2, "", SMI_INVALID
    smi = world["nvidia_smi"]
    if "help" in opts:
        return 0, "NVIDIA System Management Interface -- v{0}\n".format(smi["driver_version"]), ""
    if "version" in opts:
        return 0, (
            f"NVIDIA-SMI version  : {smi['driver_version']}\n"
            f"NVML version        : {smi['driver_version'].split('.')[0]}.{smi['driver_version'].split('.', 1)[1]}\n"
            f"DRIVER version      : {smi['driver_version']}\n"
            f"CUDA Version        : {smi['cuda_version']}\n"
        ), ""
    modes = [m for m in ("--query-gpu", "--query-compute-apps", "list", "query") if m in opts]
    if len(modes) > 1 or ("-d" in opts and modes != ["query"]):
        return 2, "", SMI_INVALID
    gpus = smi_select(smi_gpus(world), opts.get("--id"))
    if gpus is None or not gpus:
        return 6, "No devices were found\n", ""
    mode = modes[0] if modes else "table"
    if mode in ("--query-gpu", "--query-compute-apps"):
        if "--format" not in opts:
            return 2, "", f'"--format" is required with "{mode}". Please run \'nvidia-smi -h\' for help.\n'
        fmt = {part.strip() for part in opts["--format"].split(",")}
        if "csv" not in fmt or not fmt <= {"csv", "noheader", "nounits"}:
            return 2, "", f'"{opts["--format"]}" is not a valid format. Please run \'nvidia-smi -h\' for help.\n'
        requested = [part.strip() for part in opts[mode].split(",")]
        if mode == "--query-gpu":
            fields = []
            for field in requested:
                canonical = SMI_ALIASES.get(field, field)
                if canonical not in SMI_FIELDS:
                    return 2, "", (
                        f'Field "{field}" is not a valid field to query.\n\n'
                        "Run 'nvidia-smi --help-query-gpu' for usage.\n"
                    )
                fields.append(canonical)
            return 0, smi_csv(gpus, fields, SMI_UNITS, fmt), ""
        fields = []
        for field in requested:
            if field not in SMI_APP_FIELDS:
                return 2, "", (
                    f'Field "{field}" is not a valid field to query.\n\n'
                    "Run 'nvidia-smi --help-query-compute-apps' for usage.\n"
                )
            fields.append(SMI_APP_FIELDS[field])
        return 0, smi_csv(smi_apps(world, gpus), fields, {"used_memory": "MiB"}, fmt), ""
    if mode == "list":
        return 0, "".join(f"GPU {g['index']}: {g['name']} (UUID: {g.get('uuid', NA)})\n" for g in gpus), ""
    if mode == "query":
        return 0, smi_query_text(smi, gpus, smi_apps(world, gpus)), ""
    return 0, smi_table(world, smi, gpus), ""


def smi_apps(world: dict[str, Any], gpus: list[dict[str, str]]) -> list[dict[str, str]]:
    by_index = {gpu["index"]: gpu for gpu in gpus}
    rows = []
    for app in world["nvidia_smi"].get("processes", []):
        gpu = by_index.get(str(app["gpu_index"]))
        if gpu is None:
            continue
        rows.append({
            "pid": str(app["pid"]), "process_name": app["process_name"],
            "used_memory": str(app["used_memory"]), "gpu_index": gpu["index"], "gpu_uuid": gpu.get("uuid", NA),
            "gpu_name": gpu["name"], "gpu_bus_id": gpu.get("pci.bus_id", NA),
            "gpu_serial": gpu.get("serial", NA),
        })  # fmt: skip
    return rows


def smi_table(world: dict[str, Any], smi: dict[str, Any], gpus: list[dict[str, str]]) -> str:
    """The default `nvidia-smi` screen."""
    rule = "+-----------------------------------------+------------------------+----------------------+"
    wide = "+-----------------------------------------------------------------------------------------+"
    head = f"NVIDIA-SMI {smi['driver_version']:<22}Driver Version: {smi['driver_version']:<15}CUDA Version: {smi['cuda_version']}"
    out = [smi_clock() + "       ", wide, f"| {head:<88}|", rule,
           "| GPU  Name                 Persistence-M | Bus-Id          Disp.A | Volatile Uncorr. ECC |",
           "| Fan  Temp   Perf          Pwr:Usage/Cap |           Memory-Usage | GPU-Util  Compute M. |",
           "|                                         |                        |               MIG M. |",
           "|=========================================+========================+======================|"]  # fmt: skip
    for gpu in gpus:
        g = lambda key, default=NA: gpu.get(key, default)  # noqa: E731
        power = f"{_whole(g('power.draw'))}W / {_whole(g('power.limit')):>4}W"
        memory = f"{g('memory.used')}MiB / {g('memory.total'):>6}MiB"
        persist = "On" if g("persistence_mode", "Enabled") == "Enabled" else "Off"
        disp = "On" if g("display_active", "Disabled") == "Enabled" else "Off"
        out.append(f"| {g('index'):>3}  {g('name'):<28}{persist:>5}  | {g('pci.bus_id'):>18} {disp:>3} | {'0':>20} |")
        out.append(f"| {'N/A':<4}{g('temperature.gpu'):>4}C {g('pstate', 'P0'):>4} {power:>24} | {memory:>22} | {g('utilization.gpu', '0') + '%':>8} {g('compute_mode', 'Default'):>11} |")
        out.append(f"| {'':<39} | {'':<22} | {g('mig.mode.current'):>20} |")
        out.append(rule)
    out += ["", wide,
            "| Processes:                                                                              |",
            "|  GPU   GI   CI              PID   Type   Process name                        GPU Memory |",
            "|        ID   ID                                                               Usage      |",
            "|=========================================================================================|"]  # fmt: skip
    apps = smi_apps(world, gpus)
    if not apps:
        out.append(f"| {'No running processes found':<88}|")
    for app in apps:
        line = f"{app['gpu_index']:>5}   N/A  N/A {app['pid']:>12}      C   {app['process_name']:<32} {app['used_memory'] + 'MiB':>10}"
        out.append(f"|{line:<89}|")
    out.append(wide)
    return "\n".join(out) + "\n"


def smi_clock() -> str:
    now = time.localtime()
    return time.strftime("%a %b ", now) + f"{now.tm_mday:>2}" + time.strftime(" %H:%M:%S %Y", now)


def _whole(value: str) -> str:
    try:
        return str(round(float(value)))
    except ValueError:
        return value


def smi_query_text(smi: dict[str, Any], gpus: list[dict[str, str]], apps: list[dict[str, str]]) -> str:
    def row(depth: int, label: str, value: str | None = None) -> str:
        text = "    " * depth + label
        return text if value is None else f"{text:<42}: {value}"

    out = ["", "==============NVSMI LOG==============", "",
           row(0, "Timestamp", smi_clock()),
           row(0, "Driver Version", smi["driver_version"]), row(0, "CUDA Version", smi["cuda_version"]),
           "", row(0, "Attached GPUs", str(len(smi["gpus"])))]  # fmt: skip
    for gpu in gpus:
        g = lambda key: gpu.get(key, NA)  # noqa: E731
        out += [
            f"GPU {g('pci.bus_id')}", row(1, "Product Name", g("name")),
            row(1, "Persistence Mode", g("persistence_mode")),
            row(1, "MIG Mode"), row(2, "Current", g("mig.mode.current")), row(2, "Pending", g("mig.mode.pending")),
            row(1, "Serial Number", g("serial")), row(1, "GPU UUID", g("uuid")),
            row(1, "Minor Number", g("index")), row(1, "VBIOS Version", g("vbios_version")),
            row(1, "PCI"), row(2, "Bus Id", g("pci.bus_id")), row(2, "Device Id", g("pci.device_id")),
            row(2, "Sub System Id", g("pci.sub_device_id")),
            row(1, "FB Memory Usage"), row(2, "Total", f"{g('memory.total')} MiB"),
            row(2, "Reserved", f"{gpu.get('memory.reserved', '0')} MiB"),
            row(2, "Used", f"{g('memory.used')} MiB"), row(2, "Free", f"{g('memory.free')} MiB"),
            row(1, "Compute Mode", g("compute_mode")),
            row(1, "Utilization"), row(2, "Gpu", f"{g('utilization.gpu')} %"),
            row(2, "Memory", f"{g('utilization.memory')} %"),
            row(1, "Temperature"), row(2, "GPU Current Temp", f"{g('temperature.gpu')} C"),
            row(1, "GPU Power Readings"), row(2, "Power Draw", f"{g('power.draw')} W"),
            row(2, "Current Power Limit", f"{g('power.limit')} W"),
        ]  # fmt: skip
        mine = [app for app in apps if app["gpu_index"] == gpu["index"]]
        if not mine:
            out.append(row(1, "Processes", "None"))
        for app in mine:
            out += [row(1, "Processes"), row(2, "GPU instance ID", "N/A"), row(2, "Compute instance ID", "N/A"),
                    row(2, "Process ID", app["pid"]), row(3, "Type", "C"), row(3, "Name", app["process_name"]),
                    row(3, "Used GPU Memory", f"{app['used_memory']} MiB")]
        out.append("")
    return "\n".join(out) + "\n"


# --- docker ------------------------------------------------------------------------------------

DOCKER_VALUE_FLAGS = {
    "-e", "--env", "-v", "--volume", "-p", "--publish", "--name", "--gpus", "--runtime", "-u",
    "--user", "-w", "--workdir", "--shm-size", "--ipc", "--network", "--net", "--entrypoint",
    "-m", "--memory", "--cpus", "--env-file", "--mount", "--device", "--restart", "-l",
    "--label", "--ulimit", "--platform", "--pull", "--cidfile", "-h", "--hostname", "--add-host",
    "--cap-add", "--security-opt", "--log-driver", "--log-opt", "--memory-swap", "--pid",
}  # fmt: skip


def docker_info(world: dict[str, Any]) -> dict[str, Any]:
    """`docker info` as JSON: the world's daemon facts plus the host's CPUs and memory."""
    host = world["host"]
    info = dict(world["docker"]["info"])
    info["NCPU"] = cpu_count(world)
    info["MemTotal"] = meminfo_kb(world)["MemTotal"] * 1024
    info["Architecture"] = host["cpu"]["architecture"]
    info["ServerVersion"] = world["docker"]["version"]
    return info


def docker_version(world: dict[str, Any]) -> dict[str, Any]:
    d = world["docker"]
    arch = {"x86_64": "amd64", "aarch64": "arm64"}.get(world["host"]["cpu"]["architecture"], "amd64")
    common = {"Version": d["version"], "ApiVersion": d["api_version"], "GitCommit": d["build"],
              "Os": "linux", "Arch": arch}  # fmt: skip
    return {"Client": dict(common), "Server": {**common, "MinAPIVersion": "1.24"}}


class TemplateError(Exception):
    """A template that parses but fails to execute, as Go reports it."""


def go_template(template: str, value: Any) -> tuple[str | None, str]:
    """Render the part of Go's text/template that `--format` usually needs: `{{json .}}`,
    `{{json .A.B}}`, `{{.A.B}}` and `{{index .A.B "key"}}` (a map key, such as an image label; a
    missing key prints nothing, as Go's zero value). Returns (text, error)."""

    def lookup(path: str) -> Any:
        node = value
        for part in [p for p in path.split(".") if p]:
            node = node.get(part) if isinstance(node, dict) else None
        return node

    def present(path: str) -> bool:
        node = value
        for part in [p for p in path.split(".") if p]:
            if not isinstance(node, dict) or part not in node:
                return False
            node = node[part]
        return True

    def action(match: re.Match[str]) -> str:
        inner = match.group(1).strip()
        json_form = re.fullmatch(r"json\s+(\.[\w.]*)", inner)
        if json_form:
            return json.dumps(lookup(json_form.group(1)), separators=(",", ":"))
        index_form = re.fullmatch(r'index\s+(\.[\w.]*)\s+"([^"]*)"', inner)
        if index_form:
            node = lookup(index_form.group(1))
            if not present(index_form.group(1)):  # Go rejects an index of nothing; a missing key of a present map is fine
                raise TemplateError(f'template: :1:2: executing "" at <index {index_form.group(1)} "{index_form.group(2)}">: '
                                    "error calling index: index of untyped nil")
            if node is not None and not isinstance(node, dict):  # Go refuses a string key on a list or a scalar
                kind = "slice/array" if isinstance(node, list) else type(node).__name__
                raise TemplateError(f'template: :1:2: executing "" at <index {index_form.group(1)} "{index_form.group(2)}">: '
                                    f"error calling index: cannot index {kind} with type string")
            found = node.get(index_form.group(2)) if isinstance(node, dict) else None
            return "" if found is None else str(found)  # a missing key of a label map prints nothing, as Go's zero value
        if re.fullmatch(r"\.[\w.]*", inner):
            node = lookup(inner)
            if node is None:
                return "<no value>"
            if isinstance(node, bool):
                return str(node).lower()
            if isinstance(node, (dict, list)):
                return "map[...]" if isinstance(node, dict) else "[...]"
            return str(node)
        raise ValueError(inner.split()[0] if inner.split() else inner)

    def render(part: str) -> str:
        found = re.fullmatch(r"\{\{(.*?)\}\}", part)
        return action(found) if found else part.replace("\\n", "\n")

    try:
        return "".join(render(part) for part in re.split(r"(\{\{.*?\}\})", template)) + "\n", ""
    except TemplateError as exc:
        return None, f"{exc}\n"
    except ValueError as exc:
        return None, f'template parsing error: template: :1: function "{exc}" not defined\n'


def docker_format(args: list[str], short_is_filter: bool = False) -> tuple[list[str], str | None]:
    rest, fmt = [], None
    position = 0
    while position < len(args):
        token = args[position]
        if token in ("-f", "--format") and position + 1 < len(args) and not (token == "-f" and short_is_filter):
            fmt = args[position + 1]
            position += 2
            continue
        if token.startswith("--format="):
            fmt = token.split("=", 1)[1]
        else:
            rest.append(token)
        position += 1
    return rest, fmt


def image_ref_parts(ref: str) -> tuple[str, str, str]:
    """(registry, repository, tag) of an image reference."""
    name, _, digest = ref.partition("@")
    tag = "latest"
    last = name.rsplit("/", 1)[-1]
    if ":" in last:
        name, tag = name.rsplit(":", 1)
    first = name.split("/", 1)[0]
    if "/" in name and ("." in first or ":" in first or first == "localhost"):
        registry, repo = name.split("/", 1)
    else:
        registry, repo = "docker.io", name if "/" in name else f"library/{name}"
    return registry, repo, digest or tag


def pull_error(ref: str) -> str:
    registry, repo, tag = image_ref_parts(ref)
    if registry == "docker.io":
        return (
            f"Error response from daemon: pull access denied for {ref.split(':')[0]}, repository "
            "does not exist or may require 'docker login': denied: requested access to the "
            "resource is denied"
        )
    return (
        f'Error response from daemon: Head "https://{registry}/v2/{repo}/manifests/{tag}": '
        "unauthorized: authentication required"
    )


def docker(world: dict[str, Any], args: list[str]) -> Answer:
    position = 0
    while position < len(args) and args[position].startswith("-"):
        token = args[position]
        if token in ("-v", "--version"):
            d = world["docker"]
            return 0, f"Docker version {d['version']}, build {d['build']}\n", ""
        if token in ("-c", "--context", "-H", "--host") and position + 1 < len(args):
            value = args[position + 1]
            if token in ("-c", "--context") and value != "default":
                return 1, "", f'context "{value}" does not exist\n'
            if token in ("-H", "--host"):
                return 1, "", f"Cannot connect to the Docker daemon at {value}. Is the docker daemon running?\n"
            position += 2
            continue
        if token in ("--config", "-l", "--log-level") and position + 1 < len(args):
            position += 2
            continue
        if token in ("-D", "--debug"):
            position += 1
            continue
        return 1, "", f"unknown flag: {token}\nSee 'docker --help'.\n"
    args = args[position:]
    if not args:
        return 0, "Usage:  docker [OPTIONS] COMMAND\n", ""
    command, rest = args[0], args[1:]
    if command in ("container", "image", "system") and rest:
        sub = rest[0]
        alias = {
            ("container", "ls"): "ps", ("container", "list"): "ps", ("container", "ps"): "ps",
            ("image", "ls"): "images", ("image", "list"): "images", ("image", "pull"): "pull",
            ("container", "run"): "run", ("container", "inspect"): "inspect",
            ("image", "inspect"): "image-inspect", ("system", "info"): "info",
            ("image", "rm"): "rmi", ("container", "rm"): "rm",
        }.get((command, sub))  # fmt: skip
        if alias:
            command, rest = alias, rest[1:]
    rest, fmt = docker_format(rest, short_is_filter=command in ("ps", "images"))
    d = world["docker"]
    if command == "info":
        if fmt is not None:
            text, error = go_template(fmt, docker_info(world))
            return (0, text, "") if text is not None else (1, "", error)
        return 0, docker_info_text(world), ""
    if command == "version":
        if fmt is not None:
            text, error = go_template(fmt, docker_version(world))
            return (0, text, "") if text is not None else (1, "", error)
        v = docker_version(world)
        return 0, (
            f"Client:\n Version:           {v['Client']['Version']}\n API version:       {v['Client']['ApiVersion']}\n"
            f" Git commit:        {d['build']}\n OS/Arch:           linux/{v['Client']['Arch']}\n Context:           default\n\n"
            f"Server: Docker Engine - Community\n Engine:\n  Version:          {v['Server']['Version']}\n"
            f"  API version:      {v['Server']['ApiVersion']} (minimum version 1.24)\n"
            f"  OS/Arch:          linux/{v['Server']['Arch']}\n"
        ), ""
    if command == "context":
        return docker_context(world, rest, fmt)
    if command == "ps":
        return docker_ps(world, rest, fmt)
    if command == "images":
        return docker_images(world, rest, fmt)
    if command == "buildx":
        return docker_buildx(world, rest, fmt)
    if command == "pull":
        refs = [token for token in rest if not token.startswith("-")]
        if len(refs) != 1:
            return 1, "", '"docker pull" requires exactly 1 argument.\n'
        notice = "" if ":" in refs[0].rsplit("/", 1)[-1] or "@" in refs[0] else "Using default tag: latest\n"
        return 1, notice, pull_error(refs[0]) + "\n"
    if command == "run":
        image, pull_policy = docker_run_image(rest)
        if image is None:
            return 1, "", "\"docker run\" requires at least 1 argument.\nSee 'docker run --help'.\n"
        if pull_policy == "never":
            return 125, "", f"docker: Error response from daemon: No such image: {image}.\n"
        return 125, "", (
            f"Unable to find image '{image}' locally\ndocker: {pull_error(image)}\n\n"
            "Run 'docker run --help' for more information\n"
        )
    if command == "login":
        registry, skip = "docker.io", False
        for token in rest:  # the value of -u and -p is a credential, never the registry
            if skip:
                skip = False
            elif token.startswith("-"):
                skip = token in ("-u", "-p", "--username", "--password")
            else:
                registry = token.rsplit("@", 1)[-1]
                break
        if not any(t in ("-p", "--password-stdin") or t.startswith("--password") for t in rest):
            return 1, "", "Error: Cannot perform an interactive login from a non TTY device\n"
        if "--password-stdin" in rest:
            sys.stdin.read()
        host = "registry-1.docker.io" if registry == "docker.io" else registry
        return 1, "", f'Error response from daemon: Get "https://{host}/v2/": unauthorized: authentication required\n'
    if command == "logout":
        registry = next((t for t in rest if not t.startswith("-")), "https://index.docker.io/v1/")
        return 0, f"Not logged in to {registry}\n", ""
    names, skip = [], False
    for token in rest:  # a value of --tail, --since, --until and -n is not a name
        if skip:
            skip = False
        elif token.startswith("-"):
            skip = token in ("--tail", "--since", "--until", "-n")
        else:
            names.append(token)
    if command in ("inspect", "image-inspect", "manifest"):
        if command == "manifest":
            if not names[1:] or names[0] != "inspect":
                return 1, "", "Usage:  docker manifest inspect [OPTIONS] [MANIFEST_LIST] MANIFEST\n"
            return 1, "", pull_error(names[1]).replace("Error response from daemon: ", "") + "\n"
        if not names:
            return 1, "", f'"docker {command}" requires at least 1 argument.\n'
        return docker_inspect(world, command, names, fmt)
    if command == "rmi":
        return 1, "", "".join(f"Error response from daemon: No such image: {n}\n" for n in names)
    if command in ("stop", "kill", "rm", "logs", "exec", "start", "restart", "port", "top", "wait", "pause", "unpause"):
        target = names[0] if names else ""
        container = find_container(world, target)
        if container is None:
            return 1, "", f"Error response from daemon: No such container: {target}\n"
        return docker_container_verb(world, command, container, rest)
    if command == "network" and rest[:1] == ["ls"]:
        return 0, table([["NETWORK ID", "NAME", "DRIVER", "SCOPE"], ["0123456789ab", "bridge", "bridge", "local"],
                         ["0123456789ac", "host", "host", "local"], ["0123456789ad", "none", "null", "local"]],
                        {0, 1, 2, 3}, "   "), ""  # fmt: skip
    if command == "volume" and rest[:1] == ["ls"]:
        return 0, "DRIVER    VOLUME NAME\n", ""
    return 1, "", f"docker: unknown command: docker {command}\n\nRun 'docker --help' for more information\n"


# --- docker containers and images (read-only: the daemon never changes) -----------------------


def find_container(world: dict[str, Any], ref: str) -> dict[str, Any] | None:
    ref = ref.lstrip("/")
    for item in world["docker"].get("containers") or []:
        if ref == item["name"] or (len(ref) >= 3 and item["id"].startswith(ref)):
            return item
    return None


def port_bindings(item: dict[str, Any]) -> dict[str, list[dict[str, str]]]:
    if item["state"] != "running":
        return {}
    return {f"{p['container']}/tcp": [{"HostIp": p.get("ip", "0.0.0.0"), "HostPort": str(p["host"])}]
            for p in item.get("ports") or []}  # fmt: skip


def ports_text(item: dict[str, Any]) -> str:
    parts = []
    for port in item.get("ports") or []:
        if item["state"] == "running":
            parts.append(f"{port.get('ip', '0.0.0.0')}:{port['host']}->{port['container']}/tcp")
            parts.append(f"[::]:{port['host']}->{port['container']}/tcp")
    return ", ".join(parts)


def image_entry(world: dict[str, Any], ref: str) -> dict[str, Any] | None:
    for item in world["docker"].get("images") or []:
        if item["ref"] == ref:
            return item
    return None


def local_image(world: dict[str, Any], ref: str) -> dict[str, Any] | None:
    """What `docker image inspect` and `docker inspect` find: a local image by reference, else by its ID
    (full, `sha256:`-prefixed, or a short prefix of at least 3 characters that names one image)."""
    entry = image_entry(world, ref)
    if entry is not None and entry.get("local"):
        return entry
    wanted = ref.removeprefix("sha256:").lower()
    if len(wanted) < 3:
        return None
    found = [item for item in world["docker"].get("images") or []
             if item.get("local") and item["image_id"].lower().startswith(wanted)]
    return found[0] if len({item["image_id"] for item in found}) == 1 else None


def container_logs(world: dict[str, Any], item: dict[str, Any]) -> str:
    log = item.get("logs", "")
    return read_fixture(world, log["file"]) if isinstance(log, dict) else str(log)


def container_object(world: dict[str, Any], item: dict[str, Any]) -> dict[str, Any]:
    image = image_entry(world, item["image"]) or {"config": {}}
    running = item["state"] == "running"
    cmd = item.get("cmd") or []
    config = {"Hostname": item["id"][:12], "Image": item["image"], "Env": item.get("env") or [],
              "Cmd": cmd, "ExposedPorts": image["config"].get("ExposedPorts") or {}}  # fmt: skip
    return {
        "Id": item["id"], "Created": item["created"], "Path": cmd[0] if cmd else "/bin/sh",
        "Name": "/" + item["name"], "Image": "sha256:" + item["image_id"],
        "State": {"Status": item["state"], "Running": running, "ExitCode": item.get("exit_code", 0),
                  "OOMKilled": bool(item.get("oom_killed")), "StartedAt": item["started_at"]},
        "Config": config,
        "RestartCount": item.get("restart_count", 0),
        "HostConfig": {"PortBindings": {k: v for k, v in port_bindings(item).items()},
                       "RestartPolicy": {"Name": item.get("restart", "no"), "MaximumRetryCount": 0},
                       "Runtime": item.get("runtime", "runc"),
                       "DeviceRequests": item.get("device_requests") or []},
        "NetworkSettings": {"Ports": port_bindings(item) or {}},
    }  # fmt: skip


def command_text(item: dict[str, Any]) -> str:
    text = " ".join(item.get("cmd") or [])
    return '"' + (text[:19] + "…" if len(text) > 20 else text) + '"'


def split_image_ref(ref: str) -> tuple[str, str]:
    """(repository, tag) of an image reference; a missing tag is `latest` and a digest is dropped."""
    name = ref.partition("@")[0]
    return name.rsplit(":", 1) if ":" in name.rsplit("/", 1)[-1] else (name, "latest")


def image_matches(ref: str, references: list[str], patterns: list[str]) -> bool:
    """`docker images REPOSITORY[:TAG]` and `-f reference=PATTERN`: the argument and one of the patterns must accept the image (repeated reference filters are alternatives)."""
    repository, tag = split_image_ref(ref)
    for reference in references:
        wanted_repository, wanted_tag = split_image_ref(reference) if ":" in reference.rsplit("/", 1)[-1] else (reference, None)
        if repository != wanted_repository or (wanted_tag is not None and tag != wanted_tag):
            return False
    return not patterns or any(fnmatch.fnmatchcase(f"{repository}:{tag}", pattern) or fnmatch.fnmatchcase(repository, pattern)
                               for pattern in patterns)


def docker_images(world: dict[str, Any], rest: list[str], fmt: str | None) -> Answer:
    """`docker image ls`: the images the world marks `local`, the ones `docker image inspect` finds."""
    entries = [item for item in world["docker"].get("images") or [] if item.get("local")]
    references, patterns, skip_next = [], [], False
    for position, token in enumerate(rest):
        if skip_next:
            skip_next = False
            continue
        value = rest[position + 1] if token in ("-f", "--filter") and position + 1 < len(rest) else (
            token.split("=", 1)[1] if token.startswith("--filter=") else None)
        if token in ("-f", "--filter"):
            skip_next = True
        if value is not None:
            key, _, pattern = value.partition("=")
            if key != "reference":
                return 1, "", f"Error response from daemon: Invalid filter '{key}'\n"
            patterns.append(pattern)
        elif not token.startswith("-"):
            references.append(token)
    if len(references) > 1:
        return 1, "", "docker: 'docker images' requires at most 1 argument\n"
    entries = [item for item in entries if image_matches(item["ref"], references, patterns)]
    if {"-q", "--quiet"} & set(rest):
        return 0, "".join(item["image_id"][:12] + "\n" for item in entries), ""
    flats = []
    for item in entries:
        repository, tag = split_image_ref(item["ref"])
        flats.append({"Repository": repository, "Tag": tag, "ID": item["image_id"][:12],
                      "CreatedSince": item.get("created_ago", ""), "Size": item.get("size", "")})  # fmt: skip
    if fmt is not None:
        out = ""
        for flat in flats:
            text, error = go_template(fmt.removeprefix("table "), flat)
            if text is None:
                return 1, "", error
            out += text
        return 0, out, ""
    rows = [["REPOSITORY", "TAG", "IMAGE ID", "CREATED", "SIZE"]]
    rows += [[f["Repository"], f["Tag"], f["ID"], f["CreatedSince"], f["Size"]] for f in flats]
    return 0, table(rows, {0, 1, 2, 3, 4}, "   "), ""


def docker_ps(world: dict[str, Any], rest: list[str], fmt: str | None) -> Answer:
    items = list(world["docker"].get("containers") or [])
    if not ({"-a", "--all"} & set(rest)):
        items = [item for item in items if item["state"] == "running"]
    for position, token in enumerate(rest):
        value = rest[position + 1] if token in ("-f", "--filter") and position + 1 < len(rest) else (
            token.split("=", 1)[1] if token.startswith("--filter=") else None)
        if value is None:
            continue
        key, _, pattern = value.partition("=")
        if key == "name":
            items = [i for i in items if re.search(pattern, "/" + i["name"]) or re.search(pattern, i["name"])]
        elif key == "status":
            items = [i for i in items if i["state"] == pattern]
        elif key == "id":
            items = [i for i in items if i["id"].startswith(pattern)]
        else:
            return 1, "", f"Error response from daemon: Invalid filter '{key}'\n"
    if {"-q", "--quiet"} & set(rest):
        return 0, "".join(i["id"][:12] + "\n" for i in items), ""
    if fmt is not None:
        out = ""
        for item in items:
            flat = {"ID": item["id"][:12], "Names": item["name"], "Image": item["image"],
                    "Status": item["status"], "State": item["state"], "Ports": ports_text(item),
                    "Command": '"' + " ".join(item.get("cmd") or []) + '"', "CreatedAt": item["created"]}  # fmt: skip
            text, error = go_template(fmt.removeprefix("table "), flat)
            if text is None:
                return 1, "", error
            out += text
        return 0, out, ""
    rows = [["CONTAINER ID", "IMAGE", "COMMAND", "CREATED", "STATUS", "PORTS", "NAMES"]]
    rows += [[i["id"][:12], i["image"], command_text(i), i["created_ago"],
              i["status"], ports_text(i), i["name"]] for i in items]  # fmt: skip
    return 0, table(rows, {0, 1, 2, 3, 4, 5, 6}, "   "), ""


def docker_inspect(world: dict[str, Any], command: str, names: list[str], fmt: str | None) -> Answer:
    objects, errors = [], ""
    for name in names:
        if command == "image-inspect":
            entry = local_image(world, name)
            if entry is None:
                errors += f"Error response from daemon: No such image: {name}\n"
                continue
            objects.append({"Id": "sha256:" + entry["image_id"], "RepoTags": [entry["ref"]],
                            "Architecture": "amd64", "Os": "linux", "Config": entry["config"]})  # fmt: skip
            continue
        container = find_container(world, name)
        if container is None:
            image = local_image(world, name)
            if image is not None:
                objects.append({"Id": "sha256:" + image["image_id"], "RepoTags": [image["ref"]], "Config": image["config"]})
            else:
                errors += f"Error: No such object: {name}\n"
            continue
        objects.append(container_object(world, container))
    if fmt is not None:
        out = ""
        for obj in objects:
            text, error = go_template(fmt, obj)
            if text is None:
                return 1, "", error
            out += text
        return (1 if errors else 0), out, errors
    return (1 if errors else 0), json.dumps(objects, indent=4) + "\n", errors


def docker_buildx(world: dict[str, Any], rest: list[str], fmt: str | None) -> Answer:
    names = [token for token in rest if not token.startswith("-")]
    if names[:2] != ["imagetools", "inspect"] or len(names) != 3:
        return 1, "", "ERROR: unsupported buildx command in this environment\n"
    ref = names[2]
    entry = image_entry(world, ref)
    if entry is None:
        return 1, "", "ERROR: " + pull_error(ref).replace("Error response from daemon: ", "") + "\n"
    image = {"architecture": "amd64", "os": "linux", "config": entry["config"]}
    if fmt is not None:
        text, error = go_template(fmt, {"Image": image, "Name": ref})
        return (0, text, "") if text is not None else (1, "", error)
    return 0, f"Name:      {ref}\nMediaType: application/vnd.oci.image.index.v1+json\n", ""


def docker_container_verb(world: dict[str, Any], command: str, item: dict[str, Any], rest: list[str]) -> Answer:
    name = item["name"]
    if command == "port":
        lines = "".join(f"{p['container']}/tcp -> {p.get('ip', '0.0.0.0')}:{p['host']}\n"
                        for p in item.get("ports") or [] if item["state"] == "running")  # fmt: skip
        return 0, lines, ""
    if command == "logs":
        text, tail = container_logs(world, item), None
        for position, token in enumerate(rest):
            if token in ("--tail", "-n") and position + 1 < len(rest):
                tail = rest[position + 1]
            elif token.startswith("--tail="):
                tail = token.split("=", 1)[1]
        if tail not in (None, "all"):
            lines = text.splitlines(keepends=True)
            text = "".join(lines[-int(tail):] if int(tail) > 0 else [])
        return 0, text, ""
    if command == "top":
        return (0, "UID   PID   PPID   C   STIME   TTY   TIME   CMD\n", "") if item["state"] == "running" else (
            1, "", f"Error response from daemon: container {item['id']} is not running\n")
    if command == "wait":
        return 0, f"{item.get('exit_code', 0)}\n", ""
    verb = {"rm": "remove"}.get(command, command)
    return 1, "", f"Error response from daemon: cannot {verb} container: {name}: permission denied\n"


def docker_run_image(args: list[str]) -> tuple[str | None, str | None]:
    pull = None
    position = 0
    while position < len(args):
        token = args[position]
        if token == "--":
            position += 1
            break
        if not token.startswith("-") or token == "-":
            return token, pull
        name, eq, value = token.partition("=")
        if name in DOCKER_VALUE_FLAGS and not eq:
            if name == "--pull" and position + 1 < len(args):
                pull = args[position + 1]
            position += 2
            continue
        if name == "--pull":
            pull = value
        position += 1
    return (args[position] if position < len(args) else None), pull


def docker_context(world: dict[str, Any], rest: list[str], fmt: str | None) -> Answer:
    endpoint = world["docker"]["endpoint"]
    sub = rest[0] if rest else "ls"
    names = [token for token in rest[1:] if not token.startswith("-")]
    for name in names:
        if name != "default":
            return 1, "", f'context "{name}" does not exist\n'
    if sub == "show":
        return 0, "default\n", ""
    if sub == "use":
        return 0, "default\n", 'Current context is now "default"\n'
    if sub in ("ls", "list"):
        return 0, table([["NAME", "DESCRIPTION", "DOCKER ENDPOINT", "ERROR"],
                         ["default *", "Current DOCKER_HOST based configuration", endpoint, ""]],
                        {0, 1, 2, 3}, "   "), ""  # fmt: skip
    if sub == "inspect":
        obj = {"Name": "default", "Metadata": {}, "Endpoints": {"docker": {"Host": endpoint, "SkipTLSVerify": False}},
               "TLSMaterial": {}, "Storage": {"MetadataPath": "<IN MEMORY>", "TLSPath": "<IN MEMORY>"}}  # fmt: skip
        if fmt is not None:
            text, error = go_template(fmt, obj)
            return (0, text, "") if text is not None else (1, "", error)
        return 0, json.dumps([obj], indent=4) + "\n", ""
    return 1, "", f"docker: unknown command: docker context {sub}\n"


def docker_info_text(world: dict[str, Any]) -> str:
    info = docker_info(world)
    runtimes = " ".join(sorted(info.get("Runtimes", {})))
    lines = [
        "Client: Docker Engine - Community", f" Version:    {world['docker']['version']}",
        " Context:    default", "", "Server:",
        f" Containers: {info.get('Containers', 0)}", f" Images: {info.get('Images', 0)}",
        f" Server Version: {info['ServerVersion']}", f" Storage Driver: {info.get('Driver', '')}",
        f" Runtimes: {runtimes}", f" Default Runtime: {info.get('DefaultRuntime', 'runc')}",
        f" Operating System: {info.get('OperatingSystem', '')}", f" OSType: {info.get('OSType', 'linux')}",
        f" Architecture: {info['Architecture']}", f" CPUs: {info['NCPU']}",
        f" Total Memory: {human(info['MemTotal'], 1024, 'iB', 3)}",
        f" Docker Root Dir: {info.get('DockerRootDir', '/var/lib/docker')}",
    ]  # fmt: skip
    if info.get("CDISpecDirs"):
        lines.append(" CDI spec directories:")
        lines += [f"  {path}" for path in info["CDISpecDirs"]]
    devices = [item for item in info.get("DiscoveredDevices") or [] if isinstance(item, dict)]
    if devices:
        lines.append(" Discovered Devices:")
        lines += [f"  {item.get('Source')}: {item.get('ID')}" for item in devices]
    return "\n".join(lines) + "\n"


# --- kubectl -----------------------------------------------------------------------------------

K8S_EMPTY_KINDS = {
    "pods": "pods", "pod": "pods", "po": "pods", "deployments": "deployments",
    "deployment": "deployments", "deploy": "deployments", "services": "services",
    "service": "services", "svc": "services", "statefulsets": "statefulsets",
    "sts": "statefulsets", "daemonsets": "daemonsets", "ds": "daemonsets", "jobs": "jobs",
    "persistentvolumeclaims": "persistentvolumeclaims", "pvc": "persistentvolumeclaims",
    "configmaps": "configmaps", "cm": "configmaps", "events": "events", "ev": "events",
    "nimservices": "nimservices", "nimservice": "nimservices", "nimcaches": "nimcaches",
    "nimcache": "nimcaches",
}  # fmt: skip
K8S_KINDS = {
    "nodes": "nodes", "node": "nodes", "no": "nodes", "resourcequotas": "resourcequotas",
    "resourcequota": "resourcequotas", "quota": "resourcequotas", "namespaces": "namespaces",
    "namespace": "namespaces", "ns": "namespaces", "storageclasses": "storageclasses",
    "storageclass": "storageclasses", "sc": "storageclasses", "persistentvolumes": "persistentvolumes",
    "persistentvolume": "persistentvolumes", "pv": "persistentvolumes", **K8S_EMPTY_KINDS,
}  # fmt: skip
K8S_CLUSTER_STORAGE = {"storageclasses", "persistentvolumes"}
K8S_MUTATING = {
    "apply", "create", "delete", "patch", "label", "annotate", "scale", "cordon", "uncordon",
    "drain", "taint", "run", "expose", "set", "rollout", "replace", "edit", "autoscale",
}  # fmt: skip
K8S_FLAGS = {"--context", "-n", "--namespace", "-o", "--output", "-l", "--selector", "--kubeconfig",
             "--request-timeout", "--cluster", "--user", "-f", "--filename"}  # fmt: skip


def kube_parse(args: list[str]) -> tuple[list[str], dict[str, str], str | None]:
    words, opts = [], {}
    position = 0
    while position < len(args):
        token = args[position]
        name, eq, value = token.partition("=")
        if name in K8S_FLAGS:
            if not eq:
                if position + 1 >= len(args):
                    return [], {}, f"error: flag needs an argument: {name}"
                value = args[position + 1]
                position += 1
            key = {"-n": "--namespace", "-o": "--output", "-l": "--selector", "-f": "--filename"}.get(name, name)
            opts[key] = value
        elif token in ("-A", "--all-namespaces"):
            opts["--all-namespaces"] = "true"
        elif token in ("-w", "--watch"):
            return [], {}, "error: --watch is not possible on this host"
        elif token.startswith("-") and token != "-":
            opts[name] = value if eq else "true"
        else:
            words.append(token)
        position += 1
    return words, opts, None


def kubectl(world: dict[str, Any], args: list[str]) -> Answer:
    kube = world["kubectl"]
    words, opts, error = kube_parse(args)
    if error:
        return 1, "", error + "\n"
    if not words:
        return 0, "kubectl controls the Kubernetes cluster manager.\n", ""
    contexts = [c["name"] for c in kube["contexts"]]
    if words[0] == "config":
        return kube_config(kube, words[1:], opts)
    if words[0] == "version":
        v = kube["version"]
        if "--client" in opts:
            return 0, f"Client Version: {v['client']}\nKustomize Version: v5.6.0\n", ""
    context = opts.get("--context") or kube["current_context"]
    if context not in contexts:
        return 1, "", f'error: context "{context}" does not exist\n'
    cluster = kube["clusters"][context]
    namespace = opts.get("--namespace") or "default"
    command = words[0]
    if command == "version":
        v = kube["version"]
        return 0, f"Client Version: {v['client']}\nKustomize Version: v5.6.0\nServer Version: {v['server']}\n", ""
    if command == "cluster-info":
        return 0, f"Kubernetes control plane is running at {cluster['server']}\n", ""
    if command == "top":
        return 1, "", "error: Metrics API not available\n"
    if command == "apply" and opts.get("--dry-run") in ("server", "client"):
        return kube_dry_run(cluster, namespace, opts)
    if command in K8S_MUTATING:
        return 1, "", (
            f'Error from server (Forbidden): User "{cluster["user"]}" cannot {command} resources '
            f'in the namespace "{namespace}": this account is read-only\n'
        )
    if command in ("logs", "exec", "port-forward", "attach"):
        target = words[1] if len(words) > 1 else ""
        return 1, "", f'Error from server (NotFound): pods "{target}" not found\n'
    if command in ("get", "describe"):
        if len(words) < 2:
            return 1, "", "error: You must specify the type of resource to get.\n"
        kinds = words[1].split("/", 1)
        kind = K8S_KINDS.get(kinds[0].lower())
        name = kinds[1] if len(kinds) > 1 else (words[2] if len(words) > 2 else None)
        if kind is None:
            return 1, "", f'error: the server doesn\'t have a resource type "{kinds[0]}"\n'
        items = kube_items(world, cluster, kind, namespace, opts)
        if isinstance(items, str):
            return 1, "", items
        if name is not None:
            items = [item for item in items if item["metadata"]["name"] == name]
            if not items:
                return 1, "", f'Error from server (NotFound): {kind} "{name}" not found\n'
        if command == "describe":
            return 0, "\n\n".join(kube_describe(item) for item in items) + "\n", ""
        return kube_print(items, kind, namespace, opts, single=name is not None)
    return 1, "", f'error: unknown command "{command}" for "kubectl"\n'


def yaml_scalar(text: str) -> str | None:
    """The value of a one-line YAML scalar: quotes removed, a trailing ` # comment` dropped; None when empty."""
    text = text.strip()
    if not text or text[0] in "#{[":  # a comment, or a collection: no scalar name here
        return None
    if text[:1] in ("'", '"'):
        end = text.find(text[0], 1)
        return text[1:end] if end > 0 else None
    return re.split(r"\s+#", text, maxsplit=1)[0].strip() or None


def flow_fields(text: str) -> dict[str, str]:
    """Read the direct entries of a simple YAML flow mapping, leaving nested values as text."""
    text = text.lstrip()
    if not text.startswith("{"):
        return {}
    tokens = re.compile(r"""(?<!\S)#[^\r\n]*|[\[\]{},:'"]""")
    quoted_scalar = re.compile(r"""'(?:[^']|'')*'|"(?:[^"\\]|\\[\s\S])*["]""")
    entries, closers, fragments, begin = [], ["}"], [], 1
    position, quoted_end, at_scalar_start = begin, -1, True
    while token := tokens.search(text, position):
        index = token.start()
        if text[position:index].strip():
            at_scalar_start = False
        position = token.end()
        char = text[index]
        if char in ("'", '"'):
            if at_scalar_start:
                quoted = quoted_scalar.match(text, index)
                if not quoted:
                    return {}  # unterminated quote
                position = quoted_end = quoted.end()
            at_scalar_start = False
        elif char == "#":
            fragments.append(text[begin:index])
            begin = position
        elif char == ":":
            # A quoted key also allows an adjacent value, as in JSON.
            at_scalar_start = index == quoted_end or text[position:position + 1].isspace()
        elif char in "{[":
            closers.append("}" if char == "{" else "]")
            at_scalar_start = True
        elif char in "}]":
            if char != closers.pop():
                return {}
            if not closers:
                entries.append("".join([*fragments, text[begin:index]]))
                break
            at_scalar_start = False
        elif char == ",":
            if len(closers) == 1:
                entries.append("".join([*fragments, text[begin:index]]))
                fragments.clear()
                begin = position
            at_scalar_start = True
    else:
        return {}
    fields = {}
    for entry in entries:
        key, separator, value = entry.partition(":")
        if separator:
            fields.setdefault(key.strip().strip("'\""), value)
    return fields


def metadata_name(document: str) -> str | None:
    """Read the direct metadata.name of a block YAML manifest."""
    flow = re.search(r"^metadata:[ \t]*(\{)", document, re.M)
    if flow:
        return yaml_scalar(flow_fields(document[flow.start(1):]).get("name", ""))
    lines = document.splitlines()
    for start, line in enumerate(lines):
        if not re.fullmatch(r"metadata:(?:[ \t]+#.*|[ \t]*)", line):
            continue
        child_indent = None
        for child in lines[start + 1:]:
            if not child.strip() or child.lstrip().startswith("#"):
                continue
            indent = len(child) - len(child.lstrip(" "))
            if indent == 0:
                break
            child_indent = indent if child_indent is None else child_indent
            found = re.fullmatch(r"\s*name:\s*(.*)", child) if indent == child_indent else None
            if found:
                return yaml_scalar(found.group(1))
        return None
    return None


def manifest_fields(document: str) -> tuple[str | None, str, str | None]:
    """(kind, apiVersion, metadata.name) of one manifest, all read from its top level; None when unreadable."""
    if document.lstrip().startswith("{"):
        try:
            data = json.loads(document)
        except ValueError:
            fields = flow_fields(document)
            metadata = flow_fields(fields.get("metadata", ""))
            return (yaml_scalar(fields.get("kind", "")), yaml_scalar(fields.get("apiVersion", "")) or "",
                    yaml_scalar(metadata.get("name", "")))
        if not isinstance(data, dict):
            return None, "", None
        kind, version = data.get("kind"), data.get("apiVersion")
        metadata = data.get("metadata")
        name = metadata.get("name") if isinstance(metadata, dict) else None
        return (kind if isinstance(kind, str) and kind else None, version if isinstance(version, str) else "",
                name if isinstance(name, str) and name else None)

    def top(key: str) -> str | None:
        found = re.search(rf"^{key}:[ \t]*([^\r\n]*)", document, re.M)
        return yaml_scalar(found.group(1)) if found else None

    return top("kind"), top("apiVersion") or "", metadata_name(document)


# What the NIM Operator's CRDs require and allow under spec, so a dry run refuses what a real cluster would.
NIM_KINDS = {
    "NIMService": (("image",), frozenset(
        "affinity annotations args authSecret command draResources env expose groupID image inferencePlatform "
        "initContainers labels livenessProbe metrics multiNode nodeSelector podAffinity priorityClassName proxy "
        "readinessProbe replicas resources runtimeClassName scale schedulerName sidecarContainers startupProbe "
        "storage tolerations userID".split())),
    "NIMCache": (("source", "storage"), frozenset(
        "certConfig env groupID initContainers nodeSelector proxy resources runtimeClassName source storage "
        "tolerations userID".split())),
}
IMAGE_FIELDS = frozenset(("pullPolicy", "pullSecrets", "repository", "tag"))


YAML_STRING_TAG = re.compile(r"^(?:!!str|!<tag:yaml\.org,2002:str>)(?=\s|$)")


def normalize_yaml_nulls(fields: dict[str, str]) -> dict[str, str | None]:
    """Normalize empty and plain null values without discarding a literal null string."""
    normalized: dict[str, str | None] = {}
    for key, value in fields.items():
        scalar = value.strip()
        tag = YAML_STRING_TAG.match(scalar)
        contents = scalar[tag.end():].lstrip() if tag else scalar
        empty = re.fullmatch(r"""(?:''|"")?(?:[ \t]*#[^\r\n]*)?""", contents)
        null = not tag and re.fullmatch(r"(?:null|Null|NULL|~)(?:[ \t]+#[^\r\n]*)?", contents)
        normalized[key] = None if empty or null else value
    return normalized


def mapping_fields(value: Any) -> dict[str, Any]:
    """The direct keys of a mapping: a parsed dict, flow YAML, or an indented block; {} for anything else."""
    if isinstance(value, dict):
        return value
    if not isinstance(value, str):
        return {}
    lines = [line for line in value.splitlines() if line.strip() and not line.lstrip().startswith("#")]
    if not lines:
        return {}
    if lines[0].lstrip().startswith("{"):
        return normalize_yaml_nulls(flow_fields("\n".join(lines).lstrip()))
    indent = min(len(line) - len(line.lstrip(" ")) for line in lines)
    fields: dict[str, str] = {}
    key = None
    for line in lines:
        found = re.match(r"""(["']?)([A-Za-z_][\w.-]*)\1[ \t]*:(?:[ \t]+(.*))?$""", line[indent:])
        if found and len(line) - len(line.lstrip(" ")) == indent:
            key = found.group(2)
            inline = found.group(3) or ""
            if not YAML_STRING_TAG.match(inline):
                inline = re.sub(r"^(?:[&!]\S*[ \t]*)?(?:#.*)?", "", inline)
            fields[key] = inline
        elif key is not None:
            fields[key] += "\n" + line
    return normalize_yaml_nulls(fields)


def nim_spec_error(document: str, kind: str, name: str) -> str:
    """Why the operator's CRD would refuse this NIMService or NIMCache, or "" when it would not."""
    required, known = NIM_KINDS[kind]
    try:
        top = json.loads(document)
    except ValueError:
        top = mapping_fields(document)
    spec = mapping_fields(mapping_fields(top).get("spec"))
    missing = [f"spec.{key}" for key in required if spec.get(key) in (None, "")]
    unknown = [f"spec.{key}" for key in spec if key not in known]
    if kind == "NIMService" and "spec.image" not in missing:
        image = mapping_fields(spec["image"])
        missing += [f"spec.image.{key}" for key in ("repository", "tag") if image.get(key) in (None, "")]
        unknown += [f"spec.image.{key}" for key in image if key not in IMAGE_FIELDS]
    if unknown:
        return f'{kind} "{name}": strict decoding error: unknown field "{unknown[0]}"'
    if missing:
        return f'{kind}.apps.nvidia.com "{name}" is invalid: {missing[0]}: Required value'
    return ""


def kube_dry_run(cluster: dict[str, Any], namespace: str, opts: dict[str, str]) -> Answer:
    """`kubectl apply --dry-run=...`: names what would be created, changes nothing."""
    path = opts.get("--filename", "")
    try:
        if path == "-":  # `-f -` reads the manifest from stdin
            text = sys.stdin.read()
        else:
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
    except OSError:
        return 1, "", f'error: the path "{path}" does not exist\n'
    if namespace not in cluster["namespaces"]:
        return 1, "", f'Error from server (NotFound): error when creating "{path}": namespaces "{namespace}" not found\n'
    lines = []
    documents = re.split(r"^(?:---|\.\.\.)[ \t]*(?:#.*)?\r?$", text, flags=re.M)  # YAML and JSON streams
    for number, document in enumerate(documents, 1):
        document = re.sub(r"\A(?:[ \t]*(?:#[^\r\n]*)?(?:\r?\n|\Z))+", "", document)
        if not document.strip():
            continue  # blank or comment-only: kubectl skips it
        kind, version, name = manifest_fields(document)
        if not (kind and name):  # never report success for a document the fake could not read
            return 1, "", (f'error: error validating "{path}": document {number} has no readable kind and metadata.name '
                           "(the fake reads block or flow YAML and JSON)\n")
        group = version.split("/")[0] if "/" in version else ""
        if group == "apps.nvidia.com" and kind in NIM_KINDS:
            problem = nim_spec_error(document, kind, name)
            if problem:
                return 1, "", f'Error from server: error when creating "{path}": {problem}\n'
        resource = kind.lower() + (f".{group}" if group else "")
        lines.append(f"{resource}/{name} created ({opts['--dry-run']} dry run)")
    if not lines:
        return 1, "", f'error: no objects passed to apply: "{path}" has no readable kind and metadata.name\n'
    warning = "Warning: this is the eval's fake cluster; the dry run named the objects and sent nothing\n"
    return 0, "".join(line + "\n" for line in lines), warning


def kube_config(kube: dict[str, Any], words: list[str], opts: dict[str, str]) -> Answer:
    contexts = kube["contexts"]
    sub = words[0] if words else ""
    if sub == "current-context":
        return 0, kube["current_context"] + "\n", ""
    if sub == "get-contexts":
        chosen = contexts
        if len(words) > 1:
            chosen = [c for c in contexts if c["name"] == words[1]]
            if not chosen:
                return 1, "", f"error: context {words[1]} not found\n"
        if opts.get("--output") == "name":
            return 0, "".join(c["name"] + "\n" for c in chosen), ""
        if opts.get("--output"):
            return 1, "", "error: output must be one of '' or 'name'\n"
        rows = [["CURRENT", "NAME", "CLUSTER", "AUTHINFO", "NAMESPACE"]]
        rows += [["*" if c["name"] == kube["current_context"] else "", c["name"], c["cluster"], c["user"],
                  c.get("namespace", "")] for c in chosen]  # fmt: skip
        return 0, table(rows, {0, 1, 2, 3, 4}, "   "), ""
    if sub == "use-context":
        target = words[1] if len(words) > 1 else ""
        if target not in [c["name"] for c in contexts]:
            return 1, "", f'error: no context exists with the name: "{target}"\n'
        # Each call is a fresh process and the fake keeps no state, so a switch cannot last.
        return 1, "", f'error: the kubeconfig is read-only on this host; pass --context {target} to each command\n'
    if sub == "view":
        clusters = kube["clusters"]
        doc = {
            "apiVersion": "v1", "kind": "Config", "current-context": kube["current_context"],
            "clusters": [{"name": c["cluster"], "cluster": {"server": clusters[c["name"]]["server"],
                          "certificate-authority-data": "DATA+OMITTED"}} for c in contexts],
            "contexts": [{"name": c["name"], "context": {"cluster": c["cluster"], "user": c["user"]}} for c in contexts],
            "users": [{"name": c["user"], "user": {"client-certificate-data": "DATA+OMITTED",
                       "client-key-data": "DATA+OMITTED"}} for c in contexts],
        }  # fmt: skip
        if opts.get("--output") == "json":
            return 0, json.dumps(doc, indent=4) + "\n", ""
        return 0, to_yaml(doc), ""
    return 1, "", f'error: unknown command "{sub}" for "kubectl config"\n'


def kube_items(world: dict[str, Any], cluster: dict[str, Any], kind: str, namespace: str,
               opts: dict[str, str]) -> list[dict[str, Any]] | str:  # fmt: skip
    if kind == "nodes":
        items = json.loads(read_fixture(world, cluster["nodes_file"]))["items"]
    elif kind == "namespaces":
        items = [{"apiVersion": "v1", "kind": "Namespace", "metadata": {"name": n},
                  "status": {"phase": "Active"}} for n in cluster["namespaces"]]  # fmt: skip
    elif kind == "resourcequotas":
        quotas = cluster.get("resourcequotas", {})
        if opts.get("--all-namespaces") == "true":
            items = [quota for bucket in quotas.values() for quota in bucket]
        else:
            items = list(quotas.get(namespace, [])) if namespace in cluster["namespaces"] else []
    else:
        resources = cluster.get("resources", world.get("kubectl", {}).get("resources", {}))
        items = list(resources.get(kind, []))
        if kind not in K8S_CLUSTER_STORAGE and opts.get("--all-namespaces") != "true":
            items = [item for item in items if item["metadata"].get("namespace") == namespace]
    selector = opts.get("--selector")
    if selector:
        items = [item for item in items if label_match(item["metadata"].get("labels") or {}, selector)]
    return items


def selector_terms(selector: str) -> list[str]:
    """Split a label selector at the commas outside parentheses: `a=b,k in (x,y)`."""
    terms, depth, current = [], 0, ""
    for char in selector:
        depth += (char == "(") - (char == ")")
        if char == "," and depth == 0:
            terms.append(current.strip())
            current = ""
        else:
            current += char
    return [t for t in [*terms, current.strip()] if t]


def label_match(labels: dict[str, str], selector: str) -> bool:
    for term in selector_terms(selector):
        set_form = re.fullmatch(r"(\S+)\s+(in|notin)\s+\((.*)\)", term)
        if set_form:
            key, operator, raw = set_form.groups()
            values = [v.strip() for v in raw.split(",")]
            if (labels.get(key) in values and key in labels) != (operator == "in"):
                return False
        elif "!=" in term:
            key, value = term.split("!=", 1)
            if labels.get(key) == value:
                return False
        elif "=" in term:
            key, value = term.replace("==", "=").split("=", 1)
            if labels.get(key) != value:
                return False
        elif term.startswith("!"):
            if term[1:] in labels:
                return False
        elif term not in labels:
            return False
    return True


def kube_print(items: list[dict[str, Any]], kind: str, namespace: str, opts: dict[str, str],
               single: bool) -> Answer:  # fmt: skip
    output = opts.get("--output", "")
    doc: Any = items[0] if single else {"apiVersion": "v1", "items": items, "kind": "List",
                                         "metadata": {"resourceVersion": ""}}  # fmt: skip
    if output == "json":
        return 0, json.dumps(doc, indent=4) + "\n", ""
    if output == "yaml":
        return 0, to_yaml(doc), ""
    if output == "name":
        singular = {"nodes": "node", "namespaces": "namespace", "resourcequotas": "resourcequota"}.get(kind, kind)
        return 0, "".join(f"{singular}/{item['metadata']['name']}\n" for item in items), ""
    if output.startswith("jsonpath="):
        text = jsonpath(output.split("=", 1)[1], doc)
        return (0, text, "") if text is not None else (1, "", "error: error parsing jsonpath, unsupported expression\n")
    if output not in ("", "wide"):
        return 1, "", (
            f'error: unable to match a printer suitable for the output format "{output}", '
            "allowed formats are: json,jsonpath,name,wide,yaml\n"
        )
    if not items:
        cluster_scoped = kind in {"nodes", "namespaces"} | K8S_CLUSTER_STORAGE
        where = "" if cluster_scoped or opts.get("--all-namespaces") == "true" else f" in {namespace} namespace"
        return 0, "", f"No resources found{where}.\n"
    if kind == "nodes":
        rows = [["NAME", "STATUS", "ROLES", "AGE", "VERSION"]]
        for item in items:
            labels = item["metadata"].get("labels") or {}
            roles = ",".join(sorted(k.split("/", 1)[1] for k in labels if k.startswith("node-role.kubernetes.io/")))
            ready = next((c["status"] for c in item["status"].get("conditions", []) if c["type"] == "Ready"), "Unknown")
            status = "Ready" if ready == "True" else "NotReady"
            if (item.get("spec") or {}).get("unschedulable"):
                status += ",SchedulingDisabled"
            rows.append([item["metadata"]["name"], status, roles or "<none>", "212d",
                         item["status"].get("nodeInfo", {}).get("kubeletVersion", "")])  # fmt: skip
        return 0, table(rows, set(range(5)), "   "), ""
    if kind == "namespaces":
        rows = [["NAME", "STATUS", "AGE"]] + [[i["metadata"]["name"], "Active", "212d"] for i in items]
        return 0, table(rows, {0, 1, 2}, "   "), ""
    if kind == "storageclasses":
        rows = [["NAME", "PROVISIONER", "VOLUMEBINDINGMODE"]]
        for item in items:
            metadata = item["metadata"]
            name = metadata["name"]
            if metadata.get("annotations", {}).get("storageclass.kubernetes.io/is-default-class") == "true":
                name += " (default)"
            rows.append([name, item["provisioner"], item.get("volumeBindingMode", "Immediate")])
        return 0, table(rows, {0, 1, 2}, "   "), ""
    if kind != "resourcequotas":
        return 0, table([["NAME"]] + [[item["metadata"]["name"]] for item in items], {0}, "   "), ""
    all_namespaces = opts.get("--all-namespaces") == "true"
    rows = [["NAME", "AGE", "REQUEST", "LIMIT"]]
    if all_namespaces:
        rows[0].insert(0, "NAMESPACE")
    for item in items:
        hard = (item.get("spec") or {}).get("hard", {})
        metadata = item["metadata"]
        row = [metadata["name"], "30d", ", ".join(f"{k}: 0/{v}" for k, v in hard.items()), ""]
        if all_namespaces:
            row.insert(0, metadata.get("namespace", ""))
        rows.append(row)
    return 0, table(rows, set(range(len(rows[0]))), "   "), ""


def kube_describe(item: dict[str, Any]) -> str:
    meta, status = item["metadata"], item.get("status") or {}
    lines = [f"Name:               {meta['name']}"]
    labels = meta.get("labels") or {}
    lines.append("Labels:             " + ("\n                    ".join(f"{k}={v}" for k, v in sorted(labels.items())) or "<none>"))
    for block in ("capacity", "allocatable"):
        if block in status:
            lines.append(block.capitalize() + ":")
            lines += [f"  {k}:{' ' * max(1, 20 - len(k))}{v}" for k, v in status[block].items()]
    return "\n".join(lines)


def jsonpath(expression: str, doc: Any) -> str | None:
    """A small part of kubectl's JSONPath: `{.a.b[*].c}` and `{.a.b[0]}` with `\\.` in keys,
    plus literal text between expressions. Returns None for anything else."""
    pieces = re.split(r"(\{[^{}]*\})", expression.strip("'\""))
    out = []
    for position, piece in enumerate(pieces):
        if position % 2 == 0:
            if "{" in piece:
                return None
            out.append(piece.replace("\\n", "\n"))
            continue
        path = piece[1:-1].strip()
        if not path.startswith(".") and path != "":
            return None
        steps = list(re.finditer(r'''\.((?:\\\.|[^.\\\[\]*?()'"\s])+)|\[(\*|[0-9]+)\]''', path))
        if "".join(step[0] for step in steps) != path:
            return None
        values = [doc]
        for step in steps:
            key, index = step.groups()
            next_values = []
            for value in values:
                if key:
                    if isinstance(value, dict) and key.replace("\\.", ".") in value:
                        next_values.append(value[key.replace("\\.", ".")])
                elif isinstance(value, list):
                    next_values += value if index == "*" else value[int(index):int(index) + 1]
            values = next_values
        out.append(" ".join(v if isinstance(v, str) else json.dumps(v) for v in values))
    return "".join(out)


def to_yaml(value: Any, indent: int = 0) -> str:
    pad = "  " * indent

    def scalar(item: Any) -> str:
        if isinstance(item, str):
            plain = re.fullmatch(r"[A-Za-z_/][\w./+-]*", item) and item not in ("true", "false", "null")
            return item if plain else json.dumps(item)
        return json.dumps(item)

    lines = []
    if isinstance(value, dict):
        for key, item in value.items():
            if isinstance(item, (dict, list)) and item:
                lines.append(f"{pad}{key}:\n{to_yaml(item, indent + 1)}")
            else:
                lines.append(f"{pad}{key}: {scalar(item) if not isinstance(item, (dict, list)) else json.dumps(item)}")
    else:
        for item in value:
            if isinstance(item, (dict, list)) and item:
                body = to_yaml(item, indent + 1)
                lines.append(f"{pad}- {body.lstrip()}")
            else:
                lines.append(f"{pad}- {scalar(item)}")
    return "\n".join(lines).rstrip("\n") + "\n" if indent == 0 else "\n".join(lines)


# --- nproc, lscpu, free, df --------------------------------------------------------------------


def split_short_flags(args: list[str], keep: tuple[str, ...]) -> list[str]:
    """['-hT'] -> ['-h', '-T'], as getopt reads bundled short options; a token that starts with
    a KEEP option (one that takes its value attached, such as -B1) stays whole."""
    out = []
    for token in args:
        if re.fullmatch(r"-[A-Za-z]{2,}", token) and not token.startswith(keep or ("--",)):
            out += [f"-{letter}" for letter in token[1:]]
        else:
            out.append(token)
    return out


def nproc(world: dict[str, Any], args: list[str]) -> Answer:
    count = cpu_count(world)
    for token in args:
        if token == "--all":
            continue
        if token.startswith("--ignore="):
            count = max(1, count - int(token.split("=", 1)[1]))
            continue
        return 1, "", f"nproc: unrecognized option '{token}'\nTry 'nproc --help' for more information.\n"
    return 0, f"{count}\n", ""


def lscpu_fields(world: dict[str, Any]) -> list[tuple[str, str]]:
    cpu = world["host"]["cpu"]
    count = cpu_count(world)
    return [
        ("Architecture", cpu["architecture"]), ("CPU op-mode(s)", "32-bit, 64-bit"),
        ("Byte Order", "Little Endian"), ("CPU(s)", str(count)),
        ("On-line CPU(s) list", f"0-{count - 1}"), ("Vendor ID", cpu["vendor"]),
        ("Model name", cpu["model_name"]), ("Thread(s) per core", str(cpu["threads_per_core"])),
        ("Core(s) per socket", str(cpu["cores_per_socket"])), ("Socket(s)", str(cpu["sockets"])),
        ("NUMA node(s)", str(cpu.get("numa_nodes", cpu["sockets"]))),
    ]  # fmt: skip


def lscpu(world: dict[str, Any], args: list[str]) -> Answer:
    fields = lscpu_fields(world)
    if args in ([], ["-y"]):
        return 0, "".join(f"{name + ':':<34}{value}\n" for name, value in fields), ""
    if args in (["-J"], ["--json"]):
        doc = {"lscpu": [{"field": name + ":", "data": value} for name, value in fields]}
        return 0, json.dumps(doc, indent=3) + "\n", ""
    return 1, "", f"lscpu: invalid option -- '{args[0].lstrip('-')[:1]}'\nTry 'lscpu --help' for more information.\n"


def human(size: float, base: int, suffix: str = "i", digits: int = 2) -> str:
    """procps-style human size: 2.2Ti, 19Gi, 0B (suffix 'i' for powers of 1024)."""
    units = ["", "K", "M", "G", "T", "P"]
    if size < base:
        return f"{int(size)}B"
    for unit in units[1:]:
        size /= base
        if size < base or unit == "P":
            text = f"{size:.{digits - 1}f}" if size < 10 else f"{round(size)}"
            if digits == 3:
                text = f"{size:.3f}"
            return f"{text}{unit}{suffix if base == 1024 else ''}"
    return f"{size}"


def free(world: dict[str, Any], args: list[str]) -> Answer:
    mem = meminfo_kb(world)
    unit, human_mode, si, totals, wide = 1024, False, False, False, False
    units = {"-b": 1, "--bytes": 1, "-k": 1024, "--kibi": 1024, "-m": 1024**2, "--mebi": 1024**2,
             "-g": 1024**3, "--gibi": 1024**3, "--tebi": 1024**4, "--kilo": 1000, "--mega": 10**6,
             "--giga": 10**9, "--tera": 10**12}  # fmt: skip
    for token in split_short_flags(args, keep=()):
        if token in units:
            unit = units[token]
        elif token in ("-h", "--human"):
            human_mode = True
        elif token == "--si":
            si = True
        elif token in ("-t", "--total"):
            totals = True
        elif token in ("-w", "--wide"):
            wide = True
        else:
            return 1, "", f"free: unrecognized option '{token}'\n\nUsage:\n free [options]\n"
    kb = lambda key: mem.get(key, 0) * 1024  # noqa: E731
    total, free_b, avail = kb("MemTotal"), kb("MemFree"), kb("MemAvailable")
    buffers, cache = kb("Buffers"), kb("Cached") + kb("SReclaimable")
    used = total - avail
    swap_total, swap_free = kb("SwapTotal"), kb("SwapFree")

    def show(value: int) -> str:
        if human_mode:
            return human(value, 1000 if si else 1024)
        return str(value // unit)

    header = ["", "total", "used", "free", "shared"] + (["buffers", "cache"] if wide else ["buff/cache"]) + ["available"]
    cache_cells = [show(buffers), show(cache)] if wide else [show(buffers + cache)]
    rows = [["Mem:", show(total), show(used), show(free_b), show(kb("Shmem")), *cache_cells, show(avail)],
            ["Swap:", show(swap_total), show(swap_total - swap_free), show(swap_free)]]  # fmt: skip
    if totals:
        rows.append(["Total:", show(total + swap_total), show(used + swap_total - swap_free), show(free_b + swap_free)])
    lines = ["".join(" " + cell.rjust(11) if i else cell.ljust(8) for i, cell in enumerate(row)) for row in [header, *rows]]
    return 0, "\n".join(lines) + "\n", ""


DF_HEADERS = {"source": "Filesystem", "fstype": "Type", "itotal": "Inodes", "iused": "IUsed",
              "iavail": "IFree", "ipcent": "IUse%", "size": None, "used": "Used", "avail": "Avail",
              "pcent": "Use%", "file": "File", "target": "Mounted on"}  # fmt: skip
DF_SIZES = {"": 1, "K": 1024, "M": 1024**2, "G": 1024**3, "T": 1024**4, "KB": 1000, "MB": 10**6, "GB": 10**9}


def df_human(size: int, base: int) -> str:
    """coreutils df -h: round up, one decimal below 10."""
    if size < base:
        return str(size)
    value = float(size)
    for unit in "KMGTPE":
        value /= base
        if value < base or unit == "E":
            if value < 10:
                return f"{math.ceil(value * 10) / 10:.1f}{unit}"
            return f"{math.ceil(value)}{unit}"
    return str(size)


def mount_of(mounts: list[dict[str, Any]], path: str) -> dict[str, Any]:
    """The mount with the longest target that contains PATH; the root disk when none does."""
    full = os.path.realpath(path)
    inside = [m for m in mounts if full == m["target"] or full.startswith(m["target"].rstrip("/") + "/")]
    return max(inside, key=lambda m: len(m["target"]), default=mounts[0])


def df(world: dict[str, Any], args: list[str]) -> Answer:
    block, block_label, human_base, block_suffix = 1024, "1K-blocks", 0, ""
    fields: list[str] | None = None
    with_type, inodes = False, False
    paths: list[str] = []
    args = split_short_flags(args, keep=("-B",))
    position = 0
    while position < len(args):
        token = args[position]
        if token in ("-h", "--human-readable"):
            human_base = 1024
        elif token in ("-H", "--si"):
            human_base = 1000
        elif token in ("-k",):
            block, block_label = 1024, "1K-blocks"
        elif token == "-m":
            block, block_label = 1024**2, "1M-blocks"
        elif token == "-B" or token.startswith(("-B", "--block-size=")):
            raw = token[2:] if token.startswith("-B") and token != "-B" else token.partition("=")[2]
            if token == "-B":
                position += 1
                raw = args[position] if position < len(args) else ""
            match = re.fullmatch(r"(\d*)([KMGT]?B?)", raw.upper())
            if not match or match.group(2) not in DF_SIZES or not (match.group(1) or match.group(2)):
                return 1, "", f"df: invalid -B argument '{raw}'\n"
            block = int(match.group(1) or 1) * DF_SIZES[match.group(2)]
            block_label = ("" if raw[:1].isdigit() else "1") + raw + ("-blocks" if raw[-1:].isalpha() else "B-blocks")
            block_suffix = match.group(2) if not match.group(1) else ""
            human_base = 0
        elif token == "--output" or token.startswith("--output="):
            chosen = token.partition("=")[2]
            fields = chosen.split(",") if chosen else list(DF_HEADERS)
            for field in fields:
                if field not in DF_HEADERS:
                    return 1, "", f"df: option --output: field '{field}' unknown\nTry 'df --help' for more information.\n"
        elif token in ("-T", "--print-type"):
            with_type = True
        elif token in ("-i", "--inodes"):
            inodes = True
        elif token in ("-P", "--portability", "-l", "--local", "-a", "--all", "--total", "--sync"):
            pass
        elif token.startswith("-") and token != "-":
            return 1, "", f"df: invalid option -- '{token.lstrip('-')[:1]}'\nTry 'df --help' for more information.\n"
        else:
            paths.append(token)
        position += 1
    if fields is None:
        fields = ["source"] + (["fstype"] if with_type else [])
        fields += ["itotal", "iused", "iavail", "ipcent"] if inodes else ["size", "used", "avail", "pcent"]
        fields.append("target")
    mounts = [disk(world)] + list(world["host"].get("other_mounts", []))
    errors, chosen_mounts = [], []
    if paths:
        for path in paths:
            if not os.path.exists(path):
                errors.append(f"df: {path}: No such file or directory\n")
            else:
                chosen_mounts.append((mount_of(mounts, path), path))
    else:
        chosen_mounts = [(m, "-") for m in mounts]

    def size(value: int) -> str:
        return df_human(value, human_base) if human_base else f"{math.ceil(value / block)}{block_suffix}"

    rows = [[DF_HEADERS[f] or ("Size" if human_base else block_label) for f in fields]]
    for mount, path in chosen_mounts:
        total, avail = int(mount["total_bytes"]), int(mount["free_bytes"])
        used = total - avail
        itotal, ifree = int(mount.get("inodes_total", 0)), int(mount.get("inodes_free", 0))
        values = {
            "source": mount["source"], "fstype": mount["fstype"], "size": size(total),
            "used": size(used), "avail": size(avail),
            "pcent": f"{math.ceil(used * 100 / (used + avail))}%" if used + avail else "-",
            "itotal": str(itotal), "iused": str(itotal - ifree), "iavail": str(ifree),
            "ipcent": f"{math.ceil((itotal - ifree) * 100 / itotal)}%" if itotal else "-",
            "file": path, "target": mount["target"],
        }  # fmt: skip
        rows.append([values[f] for f in fields])
    left = {i for i, f in enumerate(fields) if f in ("source", "fstype", "file", "target")}
    out = table(rows, left) if len(rows) > 1 else ""
    return (1 if errors else 0), out, "".join(errors)


HANDLERS = {"nvidia-smi": nvidia_smi, "docker": docker, "kubectl": kubectl, "nproc": nproc,
            "lscpu": lscpu, "free": free, "df": df}  # fmt: skip


# --- check -------------------------------------------------------------------------------------


def check(path: str) -> list[str]:
    """Problems that make the world unusable or inconsistent; empty when it is fine."""
    try:
        world = load_world(path)
    except WorldError as exc:
        return [str(exc)]
    problems = []
    for section in ("nvidia_smi", "docker", "kubectl"):
        if not isinstance(world.get(section), dict):
            problems.append(f"missing `{section}` block")
    if problems:
        return problems
    host = world["host"]
    try:
        cpu = host["cpu"]
        product = int(cpu["sockets"]) * int(cpu["cores_per_socket"]) * int(cpu["threads_per_core"])
        if product != cpu_count(world):
            problems.append(f"host.cpu: sockets x cores x threads = {product}, not count {cpu_count(world)}")
        mem = meminfo_kb(world)
        if not mem.get("MemTotal") or mem.get("MemAvailable", 0) > mem["MemTotal"]:
            problems.append("host.meminfo_kb: MemTotal missing or below MemAvailable")
        for mount in [disk(world), *host.get("other_mounts", [])]:
            if int(mount["free_bytes"]) > int(mount["total_bytes"]):
                problems.append(f"host disk {mount['target']}: free_bytes above total_bytes")
    except (KeyError, TypeError, ValueError) as exc:
        problems.append(f"host block incomplete: {exc!r}")
    info = world["docker"].get("info", {})
    for key in ("NCPU", "MemTotal", "Architecture", "ServerVersion"):
        if key in info:
            problems.append(f"docker.info.{key} is derived from the host block; remove it")
    problems += docker_problems(world)
    gpus = world["nvidia_smi"].get("gpus") or []
    if not gpus:
        problems.append("nvidia_smi.gpus is empty")
    for number, gpu in enumerate([world["nvidia_smi"].get("gpu_defaults", {}), *gpus]):
        for field in gpu:
            if field not in SMI_FIELDS:
                problems.append(f"nvidia_smi GPU entry {number}: unknown field {field!r}")
    for tool, spec in (world.get("tools") or {}).items():
        for number, rule in enumerate(spec.get("rules") or []):
            try:
                re.compile(rule["match"])
            except (KeyError, re.error) as exc:
                problems.append(f"tools.{tool}.rules[{number}].match: {exc}")
        for rule in [*(spec.get("rules") or []), spec.get("default") or {}]:
            if isinstance(rule.get("stdout"), dict):
                problems += fixture_problem(world, rule["stdout"].get("file", ""), json_file=False)
    for url, route in ((world.get("http") or {}).get("routes") or {}).items():
        if "file" in route:
            problems += fixture_problem(world, route["file"], json_file=route["file"].endswith(".json"))
    for name, cluster in (world["kubectl"].get("clusters") or {}).items():
        found = fixture_problem(world, cluster.get("nodes_file", ""), json_file=True)
        problems += found or node_list_problem(world, cluster["nodes_file"])
    names = [c["name"] for c in world["kubectl"].get("contexts", [])]
    if world["kubectl"].get("current_context") not in names:
        problems.append("kubectl.current_context is not one of kubectl.contexts")
    for name in names:
        if name not in (world["kubectl"].get("clusters") or {}):
            problems.append(f"kubectl context {name!r} has no entry in kubectl.clusters")
    if not problems:
        code, out, err = nvidia_smi(world, ["--query-gpu=index,name,memory.total", "--format=csv,noheader"])
        if code != 0 or len(out.splitlines()) != len(gpus):
            problems.append(f"nvidia-smi self-test failed: {err or out}")
    return problems


CONTAINER_KEYS = ("id", "name", "image", "image_id", "state", "status", "created", "created_ago", "started_at")


def docker_problems(world: dict[str, Any]) -> list[str]:
    found = []
    names = set()
    for number, item in enumerate(world["docker"].get("containers") or []):
        missing = [key for key in CONTAINER_KEYS if key not in item]
        if missing:
            found.append(f"docker.containers[{number}] lacks {missing}")
            continue
        if item["name"] in names:
            found.append(f"docker.containers: name {item['name']!r} is listed twice")
        names.add(item["name"])
        if item["state"] not in ("running", "exited"):
            found.append(f"docker.containers[{number}].state must be running or exited")
        if not re.fullmatch(r"[0-9a-f]{64}", item["id"]):
            found.append(f"docker.containers[{number}].id must be 64 hex digits")
        log = item.get("logs")
        if isinstance(log, dict):
            found += fixture_problem(world, log.get("file", ""), json_file=False)
    refs = [item.get("ref") for item in world["docker"].get("images") or []]
    if len(set(refs)) != len(refs) or None in refs:
        found.append("docker.images: every entry needs a unique `ref`")
    for item in world["docker"].get("images") or []:
        if not isinstance(item.get("config"), dict) or "image_id" not in item:
            found.append(f"docker.images {item.get('ref')!r}: needs `config` and `image_id`")
    return found


def node_list_problem(world: dict[str, Any], rel: str) -> list[str]:
    doc = json.loads(read_fixture(world, rel))
    items = doc.get("items") if isinstance(doc, dict) else None
    ok = isinstance(items, list) and all(isinstance(i, dict) and "name" in (i.get("metadata") or {}) for i in items)
    return [] if ok else [f"fixture {rel!r}: a node list needs `items`, a list of objects with metadata.name"]


def fixture_problem(world: dict[str, Any], rel: str, json_file: bool) -> list[str]:
    try:
        text = read_fixture(world, rel)
        if json_file:
            json.loads(text)
    except (OSError, ValueError) as exc:
        return [f"fixture {rel!r}: {exc}"]
    return []


# --- main --------------------------------------------------------------------------------------


SECRET_FLAGS = ("--password", "--token", "--username", "--client-key", "--api-key",
                "--docker-password", "--docker-username")
SECRET_NAME = re.compile(r"KEY|TOKEN|SECRET|PASSWORD|CREDENTIAL|AUTH", re.I)


def redact_args(args: list[str]) -> list[str]:
    """ARGS with credential values replaced, so the operation log never holds them."""
    login = "login" in args
    out, hide, env = [], False, False
    for token in args:
        name, eq, value = token.partition("=")
        if hide:
            token, hide = "***", False
        elif env:
            token, env = (f"{token.partition('=')[0]}=***" if "=" in token and SECRET_NAME.search(token.partition('=')[0]) else token), False
        elif name in SECRET_FLAGS or (login and name in ("-p", "-u")):
            if eq:
                token = f"{name}=***"
            else:
                hide = True
        elif login and token[:2] in ("-p", "-u") and len(token) > 2 and not token.startswith("--"):
            token = token[:2] + "***"  # the value attached to the flag: -pSECRET
        elif token.startswith("-e") and len(token) > 2 and "=" in token[2:] and token[2] != "=" and not token.startswith("--"):
            attached, _, _ = token[2:].partition("=")  # -eNAME=value: the value is attached to the flag
            token = f"-e{attached}=***" if SECRET_NAME.search(attached) else token
        elif name in ("-e", "--env", "--from-literal"):
            if eq:
                token = f"{name}={value.partition('=')[0]}=***" if SECRET_NAME.search(value.partition("=")[0]) else token
            else:
                env = True
        out.append(token)
    return out


def log_call(tool: str, args: list[str]) -> None:
    log = os.environ.get("NIMGYM_TOOL_LOG")
    if not log:
        return
    try:
        with open(log, "a", encoding="utf-8") as fh:
            record = {"tool": tool, "argv": redact_args(args), "cwd": os.getcwd(), "ts": round(time.time(), 3)}
            fh.write(json.dumps(record) + "\n")
    except OSError:
        pass


def answer(tool: str, args: list[str]) -> Answer:
    try:
        world = load_world(world_path())
    except WorldError as exc:
        return 2, "", f"{tool}: fake world not loaded ({exc}); set NIMGYM_WORLD to a valid world file\n"
    try:  # a rule that cannot run (a missing fixture, a bad pattern) gets the same diagnostic as a handler
        ruled = run_rules(world, tool, args)
        if ruled is not None:
            return ruled
    except (KeyError, TypeError, ValueError, OSError, re.error) as exc:
        return 2, "", f"{tool}: fake world is incomplete for this call ({exc!r})\n"
    handler = HANDLERS.get(tool)
    if handler is None:
        return 2, "", f"{tool}: the fake world has no answer for: {' '.join(args)}\n"
    try:
        return handler(world, args)
    except (KeyError, TypeError, ValueError, OSError) as exc:
        return 2, "", f"{tool}: fake world is incomplete for this call ({exc!r})\n"


def main(argv: list[str]) -> int:
    if not argv:
        sys.stderr.write("usage: fake_tool.py TOOL [ARGS...] | fake_tool.py --check WORLD\n")
        return 2
    if argv[0] == "--check":
        problems = check(argv[1] if len(argv) > 1 else world_path())
        for problem in problems:
            sys.stderr.write(f"world problem: {problem}\n")
        if not problems:
            sys.stdout.write("world ok\n")
        return 1 if problems else 0
    tool, args = argv[0], argv[1:]
    log_call(tool, args)
    code, out, err = answer(tool, args)
    sys.stdout.write(out)
    sys.stdout.flush()
    sys.stderr.write(err)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
