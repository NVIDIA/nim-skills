#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""targets: where run_campaign.py deploys candidates and runs AIPerf.

K8sTarget deploys each candidate as a NIMService on the NIM Operator and runs AIPerf in a client
pod; DockerTarget runs each candidate as a container on one GPU host (locally or over ssh) and
AIPerf in a client container on the same Docker network. Both present a candidate's replicas as
pod-like dicts ({"metadata": {"name"}, "status": {"podIP", "containerStatuses"}, "spec":
{"nodeName"}}), so the campaign logic, failure classification and resume are shared.

Library module for run_campaign.py; it has no command line of its own. Stdlib only.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import shlex
import subprocess
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

LABEL = "nim-tune/campaign"
# names whose values are credentials; never written to a result file
# ("tokens" and "tokenizer" are engine settings, e.g. --max-num-batched-tokens, never secrets)
SECRET_NAME = re.compile(r"KEY|TOKEN(?!S|IZER)|SECRET|PASSW|CREDENTIAL|AUTH(?!OR)", re.IGNORECASE)
# well-known credential shapes, masked wherever they appear in text
TOKEN_SHAPES = re.compile(
    r"\b(?:nvapi-[A-Za-z0-9_\-]{16,}|hf_[A-Za-z0-9]{16,}|glpat-[A-Za-z0-9_\-]{16,}|"
    r"gh[pousr]_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9_\-]{20,}|AKIA[0-9A-Z]{16})\b|"
    r"(?<=Bearer )[A-Za-z0-9._\-]{16,}"
)
# a command-line flag that carries a credential: --api-key X, --hf-token=X
SECRET_FLAG = re.compile(
    r"(--?[A-Za-z0-9_-]*(?:key|token(?!s|izer)|secret|passw|credential|auth(?!or))"
    r"[A-Za-z0-9_-]*)(=|[ \t]+)(\"(?:[^\"\\\n]|\\.)*\"|'(?:[^'\\\n]|\\.)*'|[^\s\"',\]}\\]+)",
    re.IGNORECASE,
)


class Scrubber:
    """Masks credentials in any text the runner writes: results, logs, state and its output.

    It knows the values of credential-named variables in the runner's own environment and any
    value registered with add(), and masks well-known token shapes and secret-looking flags.
    """

    def __init__(self) -> None:
        """Start with the values of credential-named variables in the runner's environment."""
        self.values: set[str] = set()
        for k, v in os.environ.items():
            if SECRET_NAME.search(k) and len(v) >= 8:
                self.add(v)

    def add(self, value: Any) -> None:
        """Register a secret value, also in its JSON-escaped forms, so it is masked everywhere."""
        if isinstance(value, str | int) and len(str(value)) >= 6:
            v = str(value)
            # also as JSON escapes it ("a\"b", "é"), for text that was serialized first
            self.values |= {v, json.dumps(v)[1:-1], json.dumps(v, ensure_ascii=False)[1:-1]}

    def text(self, s: str) -> str:
        """The text with registered values, token shapes and secret-looking flags masked."""
        for v in sorted(self.values, key=len, reverse=True):
            s = s.replace(v, "***")
        s = TOKEN_SHAPES.sub("***", s)
        return SECRET_FLAG.sub(lambda m: f"{m.group(1)}{m.group(2)}***", s)

    def data(self, obj: Any) -> Any:
        """A copy of a JSON-ready value with every string masked; scrub before serializing."""
        if isinstance(obj, dict):
            return {self.text(str(k)): self.data(v) for k, v in obj.items()}
        if isinstance(obj, list | tuple):
            return [self.data(v) for v in obj]
        return self.text(obj) if isinstance(obj, str) else obj

    def dumps(self, obj: Any, **kwargs: Any) -> str:
        """JSON of the scrubbed value: every string is redacted before it is encoded.

        A text pass then masks a registered value in its escaped form; if that would break the
        JSON, the redacted-before-encoding text is kept instead (never invalid JSON).
        """
        clean = json.dumps(self.data(obj), **kwargs)
        masked = self.text(clean)
        try:
            json.loads(masked)
        except ValueError:
            return clean
        return masked


# Local input files (campaign, manifests, dataset), read once per run once frozen: the bytes
# the approved plan hashed are the bytes the run deploys, even if a file changes meanwhile.
_INPUTS: dict[str, bytes] = {}
_FROZEN = False


def freeze_inputs() -> None:
    """From now on each local input file is read once and its first bytes are kept."""
    global _FROZEN
    _INPUTS.clear()
    _FROZEN = True


def read_input(path: Path) -> bytes:
    """The bytes of a local input file; once inputs are frozen, every read gives the same bytes."""
    # keyed by the path as named (absolute, symlinks NOT resolved): retargeting a symlink after
    # the plan was hashed must not make a later read return other bytes
    key = os.path.abspath(path)
    if key in _INPUTS:
        return _INPUTS[key]
    data = path.read_bytes()
    if _FROZEN:
        _INPUTS[key] = data
    return data


RETRY_WAITS = (0, 5, 15, 30)  # seconds before each try of a failed read
NIM_PORT = 8000


class KubeError(Exception):
    """A target command failed (kubectl or docker); the campaign stops and can be resumed."""


class ClientLostError(KubeError):
    """The benchmark client stopped; the candidate is not at fault."""


def redact(obj: Any) -> Any:
    """A copy safe to write to a result file: every credential-like value masked, anywhere.

    Masks `{"name": N, "value": V}` entries (container, init container and NIMService env),
    `{"env": {N: V}}` maps (a candidate's env) and `NAME=value` arguments after `-e` in a docker
    run line, when N looks like a credential.
    """
    if isinstance(obj, dict):
        out = {k: redact(v) for k, v in obj.items()}
        if isinstance(out.get("name"), str) and "value" in out and SECRET_NAME.search(out["name"]):
            out["value"] = "***"
        if isinstance(out.get("env"), dict):  # a candidate's or docker block's {NAME: value}
            out["env"] = {
                k: "***" if SECRET_NAME.search(str(k)) else v  # any type: a number can be a key
                for k, v in out["env"].items()
            }
        return out
    if isinstance(obj, list):
        items = [redact(v) for v in obj]
        for i, v in enumerate(items):
            prev = items[i - 1] if i else None
            if not isinstance(v, str):
                continue
            if prev in ("-e", "--env") and "=" in v:
                name = v.partition("=")[0]
                if SECRET_NAME.search(name):
                    items[i] = f"{name}=***"
            elif isinstance(prev, str) and SECRET_FLAG.fullmatch(f"{prev} {v}"):
                items[i] = "***"  # ["--api-key", "value"]
            elif v.startswith("-") and "=" in v and SECRET_FLAG.fullmatch(v):
                items[i] = v.partition("=")[0] + "=***"  # "--api-key=value"
        return items
    return obj


def run_cmd(
    argv: list[str], stdin: str | None = None, timeout: float = 120
) -> subprocess.CompletedProcess[str]:
    """Run a command with a timeout and capture its text output; never raises on a bad exit code."""
    try:
        return subprocess.run(
            argv,
            input=stdin,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return subprocess.CompletedProcess(argv, 124, "", str(exc))


# ---------------------------------------------------------------- Kubernetes (NIM Operator)


class Kube:
    """Thin kubectl wrapper bound to one context and namespace."""

    def __init__(self, context: str, namespace: str, log: Callable[[str], None]) -> None:
        """Remember the context and namespace; NIM_TUNE_KUBECTL can name the kubectl binary."""
        self.bin = os.environ.get("NIM_TUNE_KUBECTL", "kubectl")
        self.base = [self.bin, "--context", context, "-n", namespace, "--request-timeout=60s"]
        self.context, self.namespace, self.log = context, namespace, log

    def run(
        self, *args: str, stdin: str | None = None, timeout: float = 120, check: bool = False
    ) -> subprocess.CompletedProcess[str]:
        """Run kubectl in the saved context and namespace; check=True raises KubeError on error."""
        proc = run_cmd([*self.base, *args], stdin, timeout)
        if check and proc.returncode != 0:
            raise KubeError(f"kubectl {' '.join(args[:3])}: {proc.stderr.strip()[-400:]}")
        return proc

    def json(self, *args: str) -> Any:
        """The object as JSON, None when it does not exist; retries other errors, then raises.

        A failed call must never read as "gone": that would remove a healthy NIMService or blame
        a healthy client.
        """
        last = ""
        for wait in RETRY_WAITS:
            time.sleep(wait)
            proc = self.run(*args, "-o", "json")
            if proc.returncode == 0:
                try:
                    return json.loads(proc.stdout)
                except json.JSONDecodeError:
                    last = "unreadable JSON"
                    continue
            if "NotFound" in proc.stderr or "not found" in proc.stderr:
                return None
            last = proc.stderr.strip()[-300:]
        raise KubeError(f"kubectl {' '.join(args[:3])} kept failing: {last}")

    def apply(self, obj: dict[str, Any], dry_run: bool = False) -> None:
        """Apply one object from JSON on stdin, as a server-side dry run when dry_run is set."""
        extra = ["--dry-run=server"] if dry_run else []
        self.run("apply", *extra, "-f", "-", stdin=json.dumps(obj), check=True)

    def pods(self, name: str) -> list[dict[str, Any]]:
        """The pods of one NIMService, found by its app label."""
        # the NIM Operator labels pods app=NAME; listing a busy namespace unfiltered is slow
        data = self.json("get", "pods", "-l", f"app={name}")
        items = data.get("items", []) if isinstance(data, dict) else []
        return [p for p in items if p["metadata"]["name"].startswith(f"{name}-")]

    def exec(self, pod: str, *cmd: str, timeout: float = 120) -> subprocess.CompletedProcess[str]:
        """Run a command inside a pod."""
        return self.run("exec", pod, "--", *cmd, timeout=timeout)


def to_json_manifest(kube: Kube, path: Path) -> dict[str, Any]:
    """Load a manifest; YAML is converted by kubectl (client-side, no cluster change).

    The bytes come from read_input, so they are the ones the approved plan hashed.
    """
    try:
        raw = read_input(path)
        text = raw.decode("utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise KubeError(f"cannot read {path}: {exc}") from None
    if path.suffix == ".json":
        data = json.loads(text)
    else:
        proc = kube.run("create", "--dry-run=client", "-o", "json", "-f", "-", stdin=text)
        if proc.returncode != 0:
            raise KubeError(f"cannot read {path}: {proc.stderr.strip()[-300:]}")
        data = json.loads(proc.stdout)
    if not isinstance(data, dict):
        raise KubeError(f"{path} is not one object")
    return data


def render(c: dict[str, Any], base: dict[str, Any], cand: dict[str, Any]) -> dict[str, Any]:
    """Return the NIMService for one candidate: name, label, replicas, GPUs, args and env."""
    m = copy.deepcopy(base)
    meta = m.setdefault("metadata", {})
    meta["name"] = f"{c['name_prefix']}-{cand['id']}"
    meta["namespace"] = c["namespace"]
    for k in ("resourceVersion", "uid", "creationTimestamp", "generation", "managedFields"):
        meta.pop(k, None)
    meta.setdefault("labels", {}).update({LABEL: c["name"], "nim-tune/candidate": cand["id"]})
    m.pop("status", None)
    spec = m.setdefault("spec", {})
    if c.get("node"):
        # pin to the approved node: anywhere else would use GPUs the user did not approve
        spec.setdefault("nodeSelector", {})["kubernetes.io/hostname"] = c["node"]
    spec["replicas"] = cand["replicas"]
    spec["args"] = list(cand["args"])
    limits = spec.setdefault("resources", {}).setdefault("limits", {})
    limits["nvidia.com/gpu"] = cand["gpus"]
    env = [e for e in spec.get("env", []) if e.get("name") not in cand["env"]]
    env += [{"name": k, "value": str(v)} for k, v in cand["env"].items()]
    spec["env"] = env
    return m


class K8sTarget:
    """Target that runs each candidate as a NIMService on a Kubernetes cluster."""

    kind = "nim-operator"
    what = "NIMService"

    def __init__(self, c: dict[str, Any], campaign_dir: Path, log: Callable[[str], None]) -> None:
        """Bind the target to the campaign settings and a kubectl wrapper."""
        self.c, self.dir, self.log = c, campaign_dir, log
        self.kube = Kube(c["context"], c["namespace"], log)
        self.client = ""
        self._base: dict[str, Any] | None = None

    def path(self, p: str) -> Path:
        """A path from the campaign file; a relative one is read from the campaign's folder."""
        q = Path(p)
        return q if q.is_absolute() else self.dir / q

    def base(self) -> dict[str, Any]:
        """The base NIMService manifest as JSON, loaded once."""
        if self._base is None:
            self._base = to_json_manifest(self.kube, self.path(self.c["base_manifest"]))
        return self._base

    # -- client
    def ensure_client(self) -> bool:
        """Start or reuse the client pod; True when this call created it."""
        manifest = to_json_manifest(self.kube, self.path(self.c["client_manifest"]))
        self.client = manifest["metadata"]["name"]
        pod = self.kube.json("get", "pod", self.client)
        for _ in range(30):
            if pod is None or not pod.get("metadata", {}).get("deletionTimestamp"):
                break
            # still listed as Running while it terminates: never reuse it
            self.log(f"client pod {self.client} is terminating; waiting for it to go")
            time.sleep(10)
            pod = self.kube.json("get", "pod", self.client)
        if pod is not None and pod.get("metadata", {}).get("deletionTimestamp"):
            raise ClientLostError(f"client pod {self.client} is still terminating after 5 minutes")
        created = False
        if pod is None:
            self.kube.apply(manifest)
            created = True
        elif pod.get("status", {}).get("phase") not in ("Pending", "Running"):
            raise ClientLostError(
                f"client pod {self.client} is {pod['status'].get('phase')}; it cannot run AIPerf"
            )
        self.kube.run(
            "wait", "--for=condition=Ready", f"pod/{self.client}", "--timeout=600s", timeout=660
        )
        return created

    def client_uid(self) -> str:
        """The uid of the AIPerf client pod, to notice when it is replaced."""
        return str(
            (self.kube.json("get", "pod", self.client) or {}).get("metadata", {}).get("uid", "")
        )

    def check_client(self) -> None:
        """Raise ClientLostError unless the client pod exists and is running."""
        pod = self.kube.json("get", "pod", self.client) or {}
        phase = pod.get("status", {}).get("phase")
        if pod.get("metadata", {}).get("deletionTimestamp"):
            phase = "terminating"
        if phase != "Running":
            raise ClientLostError(f"client pod {self.client} is {phase or 'gone'}")

    def client_exec(
        self, *cmd: str, stdin: str | None = None, timeout: float = 120
    ) -> subprocess.CompletedProcess[str]:
        """Run a command in the client pod, sending stdin when given."""
        if stdin is not None:
            return self.kube.run(
                "exec", "-i", self.client, "--", *cmd, stdin=stdin, timeout=timeout
            )
        return self.kube.exec(self.client, *cmd, timeout=timeout)

    def remove_client(self) -> None:
        """Delete the client pod without waiting for it to end."""
        self.kube.run("delete", "pod", self.client, "--wait=false")

    def client_fix(self) -> str:
        """The manual step that clears a lost client, for the error message."""
        return f"Delete pod {self.client}, then rerun the same command"

    # -- candidates
    def owner(self, name: str) -> str | None:
        """The campaign that owns `name` ('' if someone else's), or None if it does not exist."""
        obj = self.kube.json("get", "nimservice", name)
        if not obj:
            return None
        return str(obj["metadata"].get("labels", {}).get(LABEL, ""))

    def describe(self, cand: dict[str, Any]) -> dict[str, Any]:
        """The manifest for one candidate, rendered from the base manifest."""
        return render(self.c, self.base(), cand)

    def deploy(self, cand: dict[str, Any]) -> tuple[str, str] | None:
        """Apply the candidate's NIMService; returns None like the Docker target on success."""
        self.kube.apply(self.describe(cand))
        return None

    def dry_run(self, cand: dict[str, Any]) -> None:
        """Check the candidate's manifest with a server-side dry run."""
        self.kube.apply(self.describe(cand), dry_run=True)

    def ready_count(self, name: str) -> int:
        """How many replicas of the deployment are ready."""
        dep = self.kube.json("get", "deploy", name) or {}
        return int(dep.get("status", {}).get("readyReplicas", 0) or 0)

    def replicas(self, name: str) -> list[dict[str, Any]]:
        """The pods that serve one NIMService."""
        return self.kube.pods(name)

    def logs(self, replica: str, previous: bool = False, tail: int | None = None) -> str:
        """The log of one pod, optionally the previous container or only the last lines."""
        extra = (["--previous"] if previous else []) + ([f"--tail={tail}"] if tail else [])
        return self.kube.run("logs", replica, *extra).stdout

    def spec(self, replica: str, allow: list[str] | None = None) -> Any:
        """The pod's spec with literal credentials masked."""
        # a literal credential in any container, init container included, stays out of results
        return redact(self.kube.json("get", "pod", replica) or {})

    def exec(
        self, replica: str, *cmd: str, timeout: float = 120
    ) -> subprocess.CompletedProcess[str]:
        """Run a command inside one replica pod."""
        return self.kube.exec(replica, *cmd, timeout=timeout)

    def engagement_args(self, replica: str) -> list[str]:
        """The arguments that tell check_nim_engagement.py how to reach a pod."""
        return ["k8s", replica, "-n", self.c["namespace"], "--context", self.c["context"]]

    def remove(self, name: str) -> bool:
        """Delete one NIMService if this campaign made it; return whether it did."""
        if self.owner(name) != self.c["name"]:
            return False
        self.kube.run("delete", "nimservice", name, "--wait=true", timeout=600)
        for _ in range(30):
            if not self.kube.pods(name):
                break
            time.sleep(10)
        return True

    def gpus(self) -> str:
        """The last two nvidia.com/gpu lines of the target node, for the plan."""
        node = self.c.get("node")
        if not node:
            return "node not set"
        proc = self.kube.run("describe", "node", node)
        lines = [ln.strip() for ln in proc.stdout.splitlines() if "nvidia.com/gpu" in ln]
        return "; ".join(lines[-2:]) or "unavailable"

    def created_resources(self, names: list[str]) -> list[str]:
        """What a live run creates, for the plan shown to the user."""
        return [*names, f"client pod from {self.c['client_manifest']}"]


# ---------------------------------------------------------------- Docker on one GPU host


class DockerTarget:
    """Candidates as containers on one Docker host; AIPerf in a client container beside them.

    The campaign's `docker` block names the image, the GPU devices, the model environment, the
    host's NIM cache folder and, for a remote host, `ssh` (and `sudo` when the host needs it).
    Secrets are passed by name (`env_from_host`) or as a file on the host (`env_file`), never by
    value. Containers are labelled with the campaign and only those are ever removed.
    """

    kind = "docker"
    what = "container"

    def __init__(self, c: dict[str, Any], campaign_dir: Path, log: Callable[[str], None]) -> None:
        """Bind the target to the campaign settings; names the network and client container."""
        self.c, self.dir, self.log = c, campaign_dir, log
        self.d = c["docker"]
        self.network = self.d.get("network") or f"{c['name_prefix']}-net"
        self.client = f"{c['name_prefix']}-aiperf"
        self._home: str | None = None

    def host_path(self, p: str) -> str:
        """A path on the Docker host; `~/` is that host's home, read from the host itself."""
        if not p.startswith("~/"):
            return p
        if self._home is None:
            got = run_cmd(self.host_argv(["sh", "-c", 'printf %s "$HOME"']))
            if got.returncode != 0 or not got.stdout.startswith("/"):
                raise KubeError(
                    f"cannot read the home folder on the Docker host: {got.stderr[-200:]}"
                )
            self._home = got.stdout.strip()
        return f"{self._home}/{p[2:]}"

    # -- the docker CLI, local or over ssh
    def host_argv(self, argv: list[str]) -> list[str]:
        """The argv to run on the GPU host: add sudo, and wrap it in ssh when docker.ssh is set."""
        bin_ = os.environ.get("NIM_TUNE_DOCKER", "docker")
        if argv and argv[0] == "docker":
            argv = [*(["sudo", "-n"] if self.d.get("sudo") else []), bin_, *argv[1:]]
        if self.d.get("ssh"):
            # one remote shell line; every argument quoted, so values never split or expand
            return ["ssh", "-o", "BatchMode=yes", "--", self.d["ssh"], shlex.join(argv)]
        return argv

    def docker(
        self, *args: str, stdin: str | None = None, timeout: float = 120
    ) -> subprocess.CompletedProcess[str]:
        """Run one docker command on the GPU host (locally or over ssh)."""
        return run_cmd(self.host_argv(["docker", *args]), stdin, timeout)

    def inspect(self, name: str) -> dict[str, Any] | None:
        """`docker inspect` of one container, None if it does not exist; retries other errors."""
        last = ""
        for wait in RETRY_WAITS:
            time.sleep(wait)
            proc = self.docker("inspect", name)
            if proc.returncode == 0:
                try:
                    data = json.loads(proc.stdout)
                except json.JSONDecodeError:
                    last = "unreadable JSON"
                    continue
                return data[0] if isinstance(data, list) and data else None
            if "No such" in proc.stderr or "no such" in proc.stderr:
                return None
            last = proc.stderr.strip()[-300:]
        raise KubeError(f"docker inspect {name} kept failing: {last}")

    def labels(self, cid: str) -> list[str]:
        """The labels that mark a container as this campaign's, for one candidate."""
        return ["--label", f"{LABEL}={self.c['name']}", "--label", f"nim-tune/candidate={cid}"]

    def ensure_network(self) -> None:
        """Create the campaign's docker network if it does not exist."""
        if self.docker("network", "inspect", self.network).returncode != 0:
            made = self.docker(
                "network", "create", "--label", f"{LABEL}={self.c['name']}", self.network
            )
            if made.returncode != 0 and "already exists" not in made.stderr:
                raise KubeError(
                    f"docker network create {self.network}: {made.stderr.strip()[-300:]}"
                )

    # -- client
    def ensure_client(self) -> bool:
        """Make sure the network and client container exist; True if it started the client."""
        self.ensure_network()
        box = self.inspect(self.client)
        created = False
        if box is None:
            env = [x for k in self.d.get("client_env_from_host", ["HF_TOKEN"]) for x in ("-e", k)]
            started = self.docker(
                "run",
                "-d",
                "--name",
                self.client,
                "--network",
                self.network,
                *self.labels("aiperf-client"),
                *env,
                "--restart",
                "no",
                self.d.get("client_image", "python:3.12-slim"),
                "bash",
                "-c",
                f"pip install -q aiperf=={self.d.get('aiperf_version', '0.13.0')}"
                " && sleep infinity",
                timeout=300,
            )
            if started.returncode != 0:
                raise KubeError(f"cannot start {self.client}: {started.stderr.strip()[-300:]}")
            created = True
        elif not box.get("State", {}).get("Running"):
            raise ClientLostError(
                f"client container {self.client} is {box.get('State', {}).get('Status')}"
            )
        return created

    def client_uid(self) -> str:
        """The id of the client container, to notice when it is replaced."""
        return str((self.inspect(self.client) or {}).get("Id", ""))

    def check_client(self) -> None:
        """Raise ClientLostError unless the client container is running."""
        box = self.inspect(self.client) or {}
        if not box.get("State", {}).get("Running"):
            status = box.get("State", {}).get("Status") or "gone"
            raise ClientLostError(f"client container {self.client} is {status}")

    def client_exec(
        self, *cmd: str, stdin: str | None = None, timeout: float = 120
    ) -> subprocess.CompletedProcess[str]:
        """Run a command in the client container, sending stdin when given."""
        extra = ["-i"] if stdin is not None else []
        return self.docker("exec", *extra, self.client, *cmd, stdin=stdin, timeout=timeout)

    def remove_client(self) -> None:
        """Remove the client container and, if nothing else uses it, the network."""
        if self.owner(self.client) == self.c["name"]:
            self.docker("rm", "-f", self.client)
        # the network too, when this campaign made it and nothing else is still attached
        net = self.docker("network", "inspect", self.network)
        try:
            info = json.loads(net.stdout)[0] if net.returncode == 0 else {}
        except (json.JSONDecodeError, IndexError):
            info = {}
        if (info.get("Labels") or {}).get(LABEL) == self.c["name"] and not info.get("Containers"):
            self.docker("network", "rm", self.network)

    def client_fix(self) -> str:
        """The manual step that clears a lost client, for the error message."""
        return f"Remove container {self.client} (docker rm -f), then rerun the same command"

    # -- candidates
    def owner(self, name: str) -> str | None:
        """The campaign name on a container's label; None if it does not exist."""
        box = self.inspect(name)
        if box is None:
            return None
        return str((box.get("Config", {}).get("Labels") or {}).get(LABEL, ""))

    def devices(self, n: int) -> str:
        """The first n GPU indexes from docker.gpus, as a comma list."""
        devs = [str(x) for x in str(self.d["gpus"]).split(",") if str(x).strip()]
        return ",".join(devs[:n])

    def describe(self, cand: dict[str, Any]) -> dict[str, Any]:
        """The `docker run` arguments for one candidate (no secret values)."""
        name = f"{self.c['name_prefix']}-{cand['id']}"
        env = {**self.d.get("env", {}), **cand["env"]}
        argv = [
            "run",
            "-d",
            "--name",
            name,
            "--network",
            self.network,
            *self.labels(cand["id"]),
            "--gpus",
            f'"device={self.devices(cand["gpus"])}"',
            f"--shm-size={self.d.get('shm_size', '16g')}",
            "--restart",
            "no",
        ]
        if self.d.get("user"):
            argv += ["-u", str(self.d["user"])]
        for k in self.d.get("env_from_host", []):
            argv += ["-e", k]  # the value comes from the host's environment, never from here
        if self.d.get("env_file"):
            argv += ["--env-file", self.host_path(self.d["env_file"])]
        for k, v in env.items():
            argv += ["-e", f"{k}={v}"]
        if self.d.get("cache_dir"):
            argv += ["-v", f"{self.host_path(self.d['cache_dir'])}:/opt/nim/.cache"]
        argv += [*self.d.get("extra_run_args", []), self.d["image"], *cand["args"]]
        # the exact settings, as a label: a container from an older run is never measured
        print_ = json.dumps(redact(argv), sort_keys=True).encode()
        stamp = ["--label", f"nim-tune/fingerprint={hashlib.sha256(print_).hexdigest()[:16]}"]
        argv[2:2] = stamp
        return {"name": name, "docker": argv, "fingerprint": stamp[1].split("=", 1)[1]}

    def deploy(self, cand: dict[str, Any]) -> tuple[str, str] | None:
        """Start the candidate's container; None if started or already running as configured."""
        spec = self.describe(cand)
        box = self.inspect(spec["name"])
        if box is not None:
            labels = box.get("Config", {}).get("Labels") or {}
            if labels.get("nim-tune/fingerprint") == spec["fingerprint"]:
                return None  # this campaign's container with the same settings: reuse it
            if labels.get(LABEL) == self.c["name"]:
                # ours, but started with other settings (an older run): never measure it
                self.log(f"{spec['name']}: settings changed since it started; recreating it")
                self.docker("rm", "-f", spec["name"], timeout=300)
            else:
                return ("config", f"container {spec['name']} exists and is not this campaign's")
        started = self.docker(*spec["docker"], timeout=900)
        if started.returncode == 0:
            return None
        msg = started.stderr.strip()[-300:]
        bad = (
            "unknown flag",
            "invalid",
            "no such image",
            "manifest unknown",
            "could not select",
            "no such file or directory",  # a missing env file or mount: retrying cannot fix it
        )
        return ("config" if any(b in msg.lower() for b in bad) else "intermittent", msg)

    def dry_run(self, cand: dict[str, Any]) -> None:
        """Check the daemon and the files docker run will read, without starting anything."""
        if self.docker("version", "--format", "{{.Server.Version}}").returncode != 0:
            raise KubeError("cannot reach the Docker daemon on the target host")
        # the files docker run will read, checked on the host before any GPU is used
        checks = [("env_file", "-r"), ("cache_dir", "-d")]
        for key, test in checks:
            if self.d.get(key):
                where = self.host_path(self.d[key])
                if run_cmd(self.host_argv(["test", test, where])).returncode != 0:
                    raise KubeError(f"docker.{key} {where} is missing on the Docker host")

    def ready_count(self, name: str) -> int:
        """1 when the NIM's ready endpoint answers 200, else 0."""
        probe = (
            "import sys,urllib.request as u\n"
            "try:\n"
            "    print(u.urlopen('http://'+sys.argv[1]+':8000/v1/health/ready',timeout=5).status)\n"
            "except Exception:\n"
            "    print(0)\n"
        )
        # the probe runs in the client: a lost client must stop the campaign, not fail the NIM
        self.check_client()
        box = self.inspect(name) or {}
        if not box.get("State", {}).get("Running"):
            return 0
        return 1 if self.client_exec("python", "-c", probe, name).stdout.strip() == "200" else 0

    def replicas(self, name: str) -> list[dict[str, Any]]:
        """The container as a pod-like record; a stopped container counts as a restart."""
        box = self.inspect(name)
        if box is None:
            return []
        st = box.get("State", {})
        if st.get("Running"):
            state: dict[str, Any] = {"running": {}}
            last: dict[str, Any] = {}
        else:
            reason = "OOMKilled" if st.get("OOMKilled") else "Error"
            term = {"reason": reason, "exitCode": st.get("ExitCode")}
            state, last = {"terminated": term}, {"terminated": term}
        # a container that stopped counts as a restart: under load it means the server crashed
        restarts = int(box.get("RestartCount", 0) or 0) + (0 if st.get("Running") else 1)
        return [
            {
                "metadata": {"name": name},
                "spec": {"nodeName": self.d.get("ssh") or "localhost"},
                "status": {
                    "podIP": name,
                    "containerStatuses": [
                        {"restartCount": restarts, "state": state, "lastState": last}
                    ],
                },
            }
        ]

    def logs(self, replica: str, previous: bool = False, tail: int | None = None) -> str:
        """The container's log, optionally only the last lines."""
        if previous:
            return ""  # a stopped container keeps its own log
        proc = self.docker("logs", *([f"--tail={tail}"] if tail else []), replica, timeout=120)
        return proc.stdout + proc.stderr

    def spec(self, replica: str, allow: list[str] | None = None) -> Any:
        """The container's settings for the engagement check, without secret values.

        `docker inspect` resolves every variable, including those from env_from_host and
        env_file, so only an allow-list is kept: NIM_* and VLLM_* settings and the campaign's own
        non-secret `docker.env` names, never one that looks like a credential.
        """
        box = self.inspect(replica)
        if not box:
            return []
        declared = set(self.d.get("env", {})) | set(allow or [])  # the candidate's own names
        hidden = set(self.d.get("env_from_host", []))
        cfg = box.get("Config", {})
        env = []
        for item in cfg.get("Env") or []:
            name = item.partition("=")[0]
            ok = name.startswith(("NIM_", "VLLM_")) or name in declared
            if ok and name not in hidden and not SECRET_NAME.search(name):
                env.append(item)
        keep = {k: box.get(k) for k in ("Id", "Image", "Args", "RestartCount", "State")}
        keep["Config"] = {"Image": cfg.get("Image"), "Cmd": cfg.get("Cmd"), "Env": env}
        return [keep]

    def exec(
        self, replica: str, *cmd: str, timeout: float = 120
    ) -> subprocess.CompletedProcess[str]:
        """Run a command inside the container."""
        return self.docker("exec", replica, *cmd, timeout=timeout)

    def engagement_args(self, replica: str) -> list[str]:
        """The arguments that tell check_nim_engagement.py how to reach the container."""
        return ["docker", replica]

    def remove(self, name: str) -> bool:
        """Remove one container if this campaign made it; return whether it did."""
        if self.owner(name) != self.c["name"]:
            return False
        self.docker("rm", "-f", name, timeout=300)
        return True

    def gpus(self) -> str:
        """The GPU memory and use on the host, for the plan."""
        q = ["nvidia-smi", "--query-gpu=index,memory.used,utilization.gpu", "--format=csv,noheader"]
        proc = run_cmd(self.host_argv(q))
        return "; ".join(ln.strip() for ln in proc.stdout.splitlines()) or "unavailable"

    def created_resources(self, names: list[str]) -> list[str]:
        """What a live run creates, for the plan shown to the user."""
        return [*names, f"client container {self.client}", f"network {self.network}"]


Target = K8sTarget | DockerTarget


def make_target(c: dict[str, Any], campaign_dir: Path, log: Callable[[str], None]) -> Target:
    """The target for the campaign: Docker when target is docker, else Kubernetes."""
    if c.get("target") == "docker":
        return DockerTarget(c, campaign_dir, log)
    return K8sTarget(c, campaign_dir, log)
