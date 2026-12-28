# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The docker runner: one `docker-run.sh` that starts a NIM LLM container.

It implements the runner contract in runners/__init__.py.

The script has GPUs, /dev/shm, the credentials the run needs (NGC_API_KEY for a catalog NIM or an
ngc:// source, HF_TOKEN when asked) passed by name only, a host model cache mounted at
/opt/nim/.cache, a local model folder mounted read-only (model-free runs) and the OpenAI API on
the container port. That port is not assumed: it comes from
the user, the image's own metadata, docs-supplied facts or, last, the documented NIM default (8000),
and the source is recorded as `port_source`. It is rendered into the run folder,
hashed at approval and run exactly as `bash <run folder>/docker-run.sh`.
"""

from __future__ import annotations

import re
import shlex
import shutil
import socket
import subprocess
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import families
import modelsource
import nd_common as nd
import nd_contract
from nd_common import RenderError, whole_number

from runners.imageinfo import inspect_image, resolve_container_port

DEFAULT_GPUS = "all"
CONTAINER_CACHE = "/opt/nim/.cache"
RESTART_POLICIES = ("no", "always", "unless-stopped", "on-failure")
_RESTART = re.compile(r"(no|always|unless-stopped|on-failure(:([1-9]|10))?)")
SCRIPT = "docker-run.sh"
INPUT_HELP = """\
docker run inputs (required: image; a model-free image also needs model_path and gpus):
  image              NIM image, e.g. nvcr.io/nim/meta/llama-3.1-8b-instruct:1.8
  name               container name (default: the image name without registry path, tag, digest;
                     a model-free image: engine and served name)
  container_port     the port the container serves on (default: from the image metadata, else 8000)
  port               host port mapped to container_port (default: container_port)
  gpus               all (default; a model-free image has no default) | a count (2) | device ids ("0,1")
  cache_dir          host model cache mounted at /opt/nim/.cache (default ~/.cache/nim)
  shm_size           /dev/shm size (default 16g)
  model_profile      NIM_MODEL_PROFILE (default: unset, NIM auto-selects; a model-free NIM: the
                     generated profile name, for example vllm-tp1-pp1)
  model_path         NIM_MODEL_PATH for a model-free NIM: hf://org/model, ngc://..., or an absolute
                     folder (mounted read-only at the same path)
  served_model_name  NIM_SERVED_MODEL_NAME (default: unset; a model-free image: ORG/NAME of the source)
  pass_hf_token      also pass HF_TOKEN by name from your environment (default false)
  env                extra non-secret environment, {NAME: value} (default: none)
  extra_args         engine arguments after the image, e.g. "--max-num-seqs 64" (default: none)
  confirm_remote_code  yes only after the user agreed to --trust-remote-code (model-free)
  run_as_host_user   add -u "$(id -u):0" so the cache stays writable (default true; a NeMo
                     Retriever gets -u "$(id -u)" and a BioNeMo NIM none: its image user runs)
  restart            docker restart policy (default unless-stopped; model-free and non-LLM
                     NIMs on-failure:3); on-failure:N takes N from 1 to 10
  family             llm | vlm | embedding | reranking | bionemo | other (default: the select
                     file, the image labels and name; shown in the approval summary)
  weights_dir        host folder that holds the model files of a NeMo Retriever NIM, mounted
                     read-only at /model (embedding: files under DIR/embed, reranking: DIR);
                     with it no credential is asked
  output_dir         host folder a BioNeMo NIM writes results to (Boltz-2 only), mounted at
                     /opt/nim/output
  engine_model_name  NIM_ENGINE_MODEL_NAME: the model a native NeMo Retriever serves, e.g.
                     nvidia/Nemotron-3.5-Embed-1B-BF16 (the image holds none)
  precision          NIM_ENGINE_PRECISION of a native NeMo Retriever, e.g. fp16
  bind_address       127.0.0.1 (default for a non-LLM NIM: its API has no authentication) or
                     0.0.0.0 (every interface; the summary says so); a chat NIM publishes on
                     every interface unless you set 127.0.0.1
  cache_mode         private (default) | world_writable: only a BioNeMo NIM that cannot write to
                     a private cache folder needs the second; the summary says so
  download_provider  hf | ngc: NIM_ENGINE_MODEL_DOWNLOAD_PROVIDER of a native NeMo Retriever
                     (nothing sets it by default)
Credential values are never read from the run or written to the script; export them first.
"""
_CONTAINER_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")
_SHM = re.compile(r"[1-9][0-9]*([kmg]b?)?", re.IGNORECASE)
_ENV_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_SECRET_NAME = re.compile(r"TOKEN|KEY|SECRET|PASSWORD|CREDENTIAL", re.IGNORECASE)
_SECRET_VALUE = re.compile(r"nvapi-|^hf_[A-Za-z0-9]{8,}")
_HOME_SAFE = re.compile(r"[^\"$`\\\n]*")


__all__ = [
    "inspect_image",
    "resolve_container_port",
]  # image metadata lives in runners/imageinfo.py


def required_inputs() -> tuple[str, ...]:
    return ("image",)  # the model is inside a regular NIM image; name, port and gpus default


def is_model_free(image: Any, inputs: dict[str, Any] | None = None) -> bool:
    """The one test lives in modelsource (the repository name decides, never a label)."""
    return modelsource.is_model_free(image, inputs)


def missing_inputs(inputs: dict[str, Any]) -> list[str]:
    """A model-free image has no model inside: the user names the source (hf://org/model) and the
    GPUs (a model-free run has no GPU default: the pin must match them)."""
    missing: list[str] = []
    if is_model_free(inputs.get("image"), inputs):
        missing = [key for key in ("model_path", "gpus") if not inputs.get(key)]
    several = "," in str(inputs.get("image_ports") or "") and not inputs.get("container_port")
    return missing + (["container_port"] if several else [])


def default_name(image: str) -> str:
    """The image name without registry path, tag and digest, as a valid container name."""
    leaf = image.split("@", 1)[0].rsplit("/", 1)[-1].split(":", 1)[0].lower()
    leaf = re.sub(r"[^a-z0-9_.-]+", "-", leaf).strip("-._")[:128]
    return leaf or "nim"


def default_served_name(inputs: dict[str, Any]) -> str | None:
    """The served name of a model-free source (ORG/NAME of the source), else None."""
    try:
        return modelsource.served_name_default(modelsource.parse_source(inputs.get("model_path")))
    except ValueError:
        return None


def model_free_name(image: str, inputs: dict[str, Any]) -> str:
    """The container name: the image leaf, except for a model-free image, whose leaf is the same
    for every model (a second deployment would collide): `<engine>-<slug of the served name>`."""
    served = inputs.get("served_model_name") or default_served_name(inputs)
    if not (is_model_free(image, inputs) and served):
        return default_name(image)
    slug = re.sub(r"[^a-z0-9]+", "-", str(served).lower()).strip("-")
    engine = modelsource.engine_of(image) or "vllm"
    return re.sub(r"[^a-z0-9_.-]+", "-", f"{engine}-{slug}")[:128].strip("-._") or default_name(image)


def default_inputs(
    inputs: dict[str, Any], previous: dict[str, Any] | None = None
) -> dict[str, dict[str, str]]:
    """Inputs the user did not give, as {key: {value, source, note}} (see nimdeploy.apply_defaults).

    `inputs` holds the user-given and docs-supplied values; `previous` the recorded entries, so an
    unchanged image is not looked up again."""
    image = str(inputs.get("image") or "")
    model_free = is_model_free(image, inputs)
    # A model-free run has no default for gpus.
    found: dict[str, dict[str, str]] = {}
    if not model_free:
        found["gpus"] = {"value": DEFAULT_GPUS, "source": "default"}
    if image:
        found["name"] = {"value": model_free_name(image, inputs), "source": "default"}
    served = default_served_name(inputs)
    if model_free and served and not inputs.get("served_model_name"):
        found["served_model_name"] = {"value": served, "source": "default"}
    container = inputs.get("container_port")
    if image:
        recorded = (previous or {}).get("image_ports") or {}
        if recorded.get("for_image") == image:  # reuse the earlier lookup (the family hints too)
            for key in ("container_port", "image_ports", *HINT_KEYS):
                entry = (previous or {}).get(key)
                if entry and entry.get("source") not in (None, "user", "docs"):
                    found[key] = {
                        k: entry[k] for k in ("value", "source", "note", "for_image") if k in entry
                    }
        else:
            res = resolve_container_port(image)
            found.update(image_hints(image))
            found["image_ports"] = {
                "value": ",".join(res["ports"]),
                "source": "image-metadata",
                "note": res["note"],
                "for_image": image,
            }
            if res["port"]:
                found["container_port"] = {
                    "value": res["port"],
                    "source": res["source"],
                    "note": res["note"],
                    "for_image": image,
                }
    if container:
        found.pop("container_port", None)
    resolved = container or found.get("container_port", {}).get("value")
    if resolved:
        found["port"] = {"value": str(resolved), "source": "default"}
    return found


HINT_KEYS = ("image_type", "image_protocol", "image_user")


def image_hints(image: str) -> dict[str, dict[str, str]]:
    """The family hints of an image, read with its other metadata (never pulls): the label
    `com.nvidia.nim.type`, the download protocol label and the image `User`, each as an
    `image-metadata` entry bound to this image. A hint the image does not carry is absent."""
    info = inspect_image(image)
    labels = info.get("labels") or {}
    values = {
        "image_type": labels.get("com.nvidia.nim.type"),
        "image_protocol": labels.get("com.nvidia.nim.model_download_protocol"),
        "image_user": info.get("user"),
    }
    return {
        key: {"value": str(value), "source": "image-metadata", "for_image": image}
        for key, value in values.items()
        if value
    }


def container_name(inputs: dict[str, Any]) -> str:
    return str(inputs.get("name") or "")


def deny_rules() -> list[dict[str, str]]:
    return []  # docker's own denies live in guard-rules.json


def ready_url(inputs: dict[str, Any]) -> str:
    return f"http://localhost:{inputs.get('port') or 8000}"


def _state_inputs(state: dict[str, Any]) -> dict[str, Any]:
    return nd.run_inputs(state)


def apply_command(state: dict[str, Any]) -> list[str]:
    return ["bash", str(nd.run_dir(state["run_id"]) / SCRIPT)]


def rollback_command(state: dict[str, Any]) -> list[str]:
    return ["docker", "rm", "-f", container_name(_state_inputs(state))]


def guard_forms(approval: Any) -> list[list[str]]:
    """The approved script, and stop or remove of the approved container."""
    name = str(approval.record.get("name") or "")
    return [
        ["bash", str(Path(approval.folder) / SCRIPT)],
        ["docker", "stop", name],
        ["docker", "rm", name],
        ["docker", "rm", "-f", name],
    ]


# --- render ---------------------------------------------------------------------------------


def _gpus(value: Any) -> str:
    if value == "all":
        return "all"
    if isinstance(value, list):
        devices = [str(item) for item in value]
    elif isinstance(value, int) or (isinstance(value, str) and value.isdigit()):
        if int(value) < 1:
            raise RenderError("gpus count must be at least 1")
        return str(int(value))
    elif isinstance(value, str):
        devices = value.removeprefix("device=").split(",")
    else:
        raise RenderError("gpus must be all, a count, or device ids")
    if not devices or not all(device.strip().isdigit() for device in devices):
        raise RenderError(f"gpus device ids must be numbers, got {value!r}")
    return shlex.quote('"device=' + ",".join(device.strip() for device in devices) + '"')


def _cache_expression(path: str, container: str = CONTAINER_CACHE) -> dict[str, str]:
    """Shell text for the cache dir; `~/` becomes "$HOME/..." so the shell expands it."""
    if path.startswith("~/"):
        rest = path[2:]
        if not _HOME_SAFE.fullmatch(rest):
            raise RenderError('cache_dir must not contain ", $, ` or \\')
        return {"dir": f'"$HOME/{rest}"', "volume": f'"$HOME/{rest}:{container}"'}
    if not path.startswith("/") or ":" in path or any(ord(char) < 32 for char in path):
        raise RenderError("cache_dir must be an absolute path (or start with ~/) without ':'")
    return {"dir": shlex.quote(path), "volume": shlex.quote(f"{path}:{container}")}


def _env_pair(variable: str, value: Any) -> str:
    text = str(value)
    if not _ENV_NAME.fullmatch(variable):
        raise RenderError(f"env name {variable!r} is not a valid variable name")
    if _SECRET_NAME.search(variable) or _SECRET_VALUE.search(text):
        raise RenderError(
            f"env {variable} looks like a credential; credentials are passed by name only"
        )
    if any(ord(char) < 32 for char in text):
        raise RenderError(f"env {variable} contains control characters")
    return shlex.quote(f"{variable}={text}")


def mounts(inputs: dict[str, Any]) -> list[dict[str, str]]:
    """Every host folder the container mounts, one entry each: {host, container, mode, role}.

    The cache entry is first; its `host` is the input string as the user wrote it (`~/...` stays),
    so the catalog goldens do not change. A model-free local source adds the `model` entry: its
    `host` is the REAL path of the folder (links resolved) and its `container` is the path as the
    user wrote it, the one NIM_MODEL_PATH names, mounted read-only. A NeMo Retriever, BioNeMo or
    other NIM takes the container path and default folder of the cache and the roles `weights`,
    `output` and the row's own from the family plan (real paths). The renderer, the validation,
    the listing step and the approval summary all read this function."""
    plan = families.docker_plan(inputs)
    found = [
        {
            "host": str(inputs.get("cache_dir") or (plan["cache_default"] if plan else "~/.cache/nim")),
            "container": plan["cache_container"] if plan else CONTAINER_CACHE,
            "mode": "rw",
            "role": "cache",
        }
    ]
    if is_model_free(inputs.get("image"), inputs) and inputs.get("model_path"):
        try:
            entry = modelsource.mount_for(modelsource.parse_source(inputs["model_path"]))
        except ValueError:
            entry = None
        if entry:
            found.append({**entry, "host": modelsource.real_path(entry["host"])})
    for role in plan["roles"] if plan else ():
        host = modelsource.real_path(str(inputs[role["input"]]))
        found.append({"host": host, "container": role["container"], "mode": role["mode"], "role": role["role"]})
    return found


def _restart(inputs: dict[str, Any], model_free: bool, plan: dict[str, Any] | None = None) -> str:
    default = nd_contract.MODEL_FREE_RESTART if model_free else "unless-stopped"
    if plan:
        default = plan["restart"]
    restart = str(inputs.get("restart", default))
    if not _RESTART.fullmatch(restart):
        raise RenderError(
            f"restart must be one of {', '.join(RESTART_POLICIES)} (on-failure:N takes N from 1 to 10)"
        )
    return restart


def restart_for(inputs: dict[str, Any]) -> str:
    """The `--restart` policy `render_text` puts in the script for these inputs (the approval
    summary reads this, so the user approves the policy that runs). Raises RenderError."""
    plan = families.docker_plan(inputs)
    return _restart(inputs, is_model_free(inputs.get("image"), inputs), plan)


def _guard(mount: dict[str, str]) -> str:
    """The script line that stops before `docker run` when a mounted folder is gone."""
    what = {"model": "model folder", "weights": "weights folder", "output": "output folder"}
    shown = shlex.quote(f"{what.get(mount['role'], 'folder')} missing: {mount['host']}")
    return f"[ -d {shlex.quote(mount['host'])} ] || {{ echo {shown} >&2; exit 1; }}"


def render_text(inputs: dict[str, Any]) -> str:
    image, name = inputs.get("image"), inputs.get("name")
    if not isinstance(image, str) or not nd.IMAGE_REFERENCE.fullmatch(image):
        raise RenderError("image must be a container image reference")
    if not isinstance(name, str) or not _CONTAINER_NAME.fullmatch(name):
        raise RenderError("name must be a docker container name: letters, digits, _ . - (max 128)")
    port, container_port = whole_number(inputs, "port"), whole_number(inputs, "container_port")
    if port > 65535 or container_port > 65535:
        raise RenderError("port and container_port must be between 1 and 65535")
    plan = families.docker_plan(inputs)  # None: a catalog LLM or VLM and every model-free run
    shm = str(inputs.get("shm_size", plan["shm"] if plan else "16g"))
    if not _SHM.fullmatch(shm):
        raise RenderError("shm_size must look like 16g")
    model_free = is_model_free(image, inputs)
    restart = _restart(inputs, model_free, plan)
    nd_contract.check_inputs(inputs, "docker")  # model-free runs only: source, arguments, env
    entries = mounts(inputs)
    cache_path = entries[0]["host"]
    cache = _cache_expression(cache_path, entries[0]["container"])
    # A catalog run keeps its old freedom (HOME may be /root, the cache may be /data): only a
    # model-free run also refuses system, container and broad folders for its cache. The root, the
    # home folders and the credential folders are refused for every run.
    problem = modelsource.mount_problem(cache_path, must_exist=False, system_folders=model_free)
    if problem:
        raise RenderError(f"cache_dir {cache_path!r} cannot be mounted: {problem}")
    keys = nd_contract.required_keys(inputs)
    pass_hf_token = nd.flag_input(inputs, "pass_hf_token")
    env = [*keys["required"], *keys["optional"]]
    served = inputs.get("served_model_name") or (default_served_name(inputs) if model_free else None)
    profile = inputs.get("model_profile")
    if plan and plan["spec"]["profile"] == "none":
        profile = None  # a NIM that selects its own build has no NIM_MODEL_PROFILE
    for key, variable, value in (
        ("model_profile", "NIM_MODEL_PROFILE", profile),
        ("model_path", "NIM_MODEL_PATH", inputs.get("model_path")),
        ("served_model_name", "NIM_SERVED_MODEL_NAME", served),
    ):
        if value:
            env.append(_env_pair(variable, value))
    if plan:
        env += [_env_pair(variable, value) for variable, value in plan["env"]]
    extra_env = (nd_contract.merged_env(inputs) if model_free else inputs.get("env")) or {}
    if not isinstance(extra_env, dict):
        raise RenderError("env must be a mapping of NAME to value")
    env += [_env_pair(variable, extra_env[variable]) for variable in sorted(extra_env)]
    flags = [
        f"--name {shlex.quote(name)}",
        f"--label {shlex.quote('nim-deploy.run=' + str(inputs.get('run_id', '')))}",
        f"--gpus {_gpus(inputs.get('gpus'))}",
        f"--shm-size={shm}",
    ]
    if plan:
        flags += [f"--ulimit {limit}" for limit in plan["ulimits"]]
        if plan["user_flag"]:
            flags.append(f"-u {plan['user_flag']}")
    elif nd.flag_input(inputs, "run_as_host_user", True):
        flags.append('-u "$(id -u):0"')
    flags += [f"-e {item}" for item in env]
    if keys["any_of"]:
        flags.append('"${KEY_ARGS[@]}"')  # the one name per group that is set, chosen at run time
    flags.append(f"-v {cache['volume']}")
    guards: list[str] = []
    for mount in entries[1:]:  # the cache is the first entry
        problem = modelsource.mount_problem(mount["host"], must_exist=False)
        if problem is None and (":" in mount["host"] or any(ord(c) < 32 for c in mount["host"])):
            problem = "a folder path cannot hold a colon or a control character (it would change the -v spec)"
        if problem:
            raise nd.ModelInputError(
                "model_source_invalid",
                f"{mount['container']!r} cannot be mounted: {problem}"
                if plan
                else f"model_path {mount['container']!r} cannot be mounted: {problem}",
                modelsource.SOURCE_FIX,
            )
        spec = shlex.quote(f"{mount['host']}:{mount['container']}:{mount['mode']}")
        flags.append(f"-v {spec}")
        guards.append(_guard(mount))
    chosen = plan["bind"] if plan else families.legacy_bind(inputs)
    bind = f"{chosen}:" if chosen else ""
    flags += [f"-p {bind}{port}:{container_port}", f"--restart {restart}"]
    flags.append(shlex.quote(image))
    flags += [shlex.quote(arg) for arg in nd.parse_extra_args(inputs.get("extra_args"))]
    provider_set = any(f"{families.PROVIDER_ENV}=" in item for item in env)  # the user chose one: it stays
    names = keys["required"] or keys["optional"] or [n for group in keys["any_of"] for n in group][:1]
    note = (
        f"# {names[0]} is read from your environment; its value is never written to this file."
        if names
        else "# This run passes no credential."
    )
    if keys["any_of"] and not (keys["required"] or keys["optional"]):
        listed = " or ".join(keys["any_of"][0])
        note = f"# {listed} is read from your environment (the first one set is passed); no value is written here."
        if "NGC_API_KEY" in keys["any_of"][0] and not provider_set:
            note += f"\n# NGC_API_KEY alone also sets {families.PROVIDER_ENV}=ngc, so the weights come from NGC."
    lines = [
        "#!/usr/bin/env bash",
        f"# Rendered by nim-deploy for run {inputs.get('run_id', '')}. Starts one NIM container.",
        note,
        "set -euo pipefail",
    ]
    lines += [f': "${{{key}:?export {key} before running this script}}"' for key in keys["required"]]
    if keys["any_of"]:
        # least privilege: of each group of names only the FIRST one that is set is passed (by name)
        lines.append("KEY_ARGS=()")
        for group in keys["any_of"]:
            listed = " ".join(group)
            # the NIM downloads from Hugging Face unless told otherwise: an NGC key alone selects NGC
            ngc = (
                f' [ "$key" != NGC_API_KEY ] || KEY_ARGS+=(-e {families.PROVIDER_ENV}=ngc);'
                if "NGC_API_KEY" in group and not provider_set
                else ""
            )
            lines.append('found=""')
            lines.append(
                f'for key in {listed}; do if [ -n "${{!key:-}}" ]; then KEY_ARGS+=(-e "$key");{ngc} '
                'found=1; break; fi; done'
            )
            lines.append(f'[ -n "$found" ] || {{ echo "export one of: {listed}" >&2; exit 1; }}')
    if pass_hf_token and "HF_TOKEN" in env:  # a family that names HF_TOKEN in an any_of group picks it there
        lines.append(': "${HF_TOKEN:?export HF_TOKEN before running this script}"')
    make = f"mkdir -m {plan['mkdir_mode']} -p" if plan and plan["mkdir_mode"] else "mkdir -p"
    lines += [f"{make} {cache['dir']}", *guards, "docker run -d \\"]
    lines += [f"  {flag} \\" for flag in flags[:-1]]
    lines.append(f"  {flags[-1]}")
    return "\n".join(lines) + "\n"


def render(inputs: dict[str, Any], run_dir: Path) -> list[Path]:
    path = run_dir / SCRIPT
    nd.write_atomic(path, render_text(inputs), mode=0o700)
    return [path]


# --- preflight ------------------------------------------------------------------------------


def port_free(port: Any) -> bool:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            # All interfaces on purpose: docker run -p PORT:... publishes on every address,
            # so a listener on any of them would conflict. The socket never accepts.
            sock.bind(("0.0.0.0", int(port)))  # nosec B104
        return True
    except OSError:
        return False


def _tool(argv: list[str]) -> subprocess.CompletedProcess[str]:
    nd.log("validate: running " + " ".join(argv))
    return subprocess.run(
        argv, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=120, check=False
    )


FOLDER_FIX = (
    "Check model_path: the folder must exist and be readable on this host, hold real files (not "
    "links that leave the folder), hold a config.json, and it is mounted read-only at the same path"
)
SYMLINK_FIX = (
    FOLDER_FIX + ". A Hugging Face cache snapshots folder is the usual case: its files are links "
    "into ../../blobs, so copy it with real files (cp -L, or huggingface-cli download --local-dir)"
)
FOLDER_FIXES = {"local_model_symlink_escape": SYMLINK_FIX}


def model_folder_errors(inputs: dict[str, Any]) -> list[dict[str, str]]:
    """The host checks of a local model folder: refused mount, missing, no config.json, a link
    that leaves the folder, not a regular file, too large. Read-only; never opens a file."""
    if not (is_model_free(inputs.get("image"), inputs) and inputs.get("model_path")):
        return []
    try:
        source = modelsource.parse_source(inputs["model_path"])
    except ValueError:
        return []
    if source.kind != "local":
        return []
    folder = str(source.path)
    problem = modelsource.mount_problem(folder, must_exist=False)
    if problem:
        return [nd.error("model_source_invalid", f"{folder} cannot be mounted: {problem}", FOLDER_FIX)]
    found, _, _ = modelsource.check_model_folder(folder)
    if found is None:
        return []
    code, message = found
    return [nd.error(code, message, FOLDER_FIXES.get(code, FOLDER_FIX))]


def preflight(state: dict[str, Any], offline: bool) -> tuple[str, list[dict[str, str]]]:
    """Free host port, docker reachable with an NVIDIA runtime, and no container of that name;
    a model-free run also checks its local model folder."""
    if offline:
        return "skipped", []
    errors: list[dict[str, str]] = model_folder_errors(nd.run_inputs(state))
    port, name = nd.input_value(state, "port"), nd.input_value(state, "name")
    if port and not port_free(port):
        fix = "Ask the user for a free port: nimdeploy.py set RUN port=NNNN, then re-render"
        errors.append(nd.error("port_in_use", f"host port {port} is busy", fix))
    if not shutil.which("docker"):
        fix = "Ask the user to install Docker"
        return "failed", [*errors, nd.error("docker_missing", "docker is not on PATH", fix)]
    info = _tool(["docker", "info", "--format", "{{json .}}"])
    if info.returncode != 0:
        fix = "Ask the user to start Docker or join the docker group"
        errors.append(
            nd.error("docker_missing", "\n".join(info.stderr.strip().splitlines()[-5:]), fix)
        )
    elif "nvidia" not in info.stdout.lower():
        fix = (
            "Ask the user to install the NVIDIA Container Toolkit and run: "
            "sudo nvidia-ctk runtime configure --runtime=docker && sudo systemctl restart docker"
        )
        errors.append(nd.error("no_nvidia_runtime", "docker info shows no NVIDIA runtime", fix))
    found = _tool(["docker", "ps", "-a", "--filter", f"name=^/{name}$", "--format", "{{.Names}}"])
    if found.stdout.strip():
        fix = f"Ask the user: pick another name (nimdeploy.py set RUN name=...) or remove {name}"
        errors.append(nd.error("name_in_use", f"a container named {name} already exists", fix))
    return ("failed" if errors else "ok"), errors
