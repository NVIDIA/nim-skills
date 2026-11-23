#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""write_recommended: write OUT/final/recommended_config.json from a finished campaign.

The file is the machine-readable result nim-deploy reads (`nimdeploy.py new --from FILE`). It
names the config that won, and the model, image, digest, profile and GPU model that were
MEASURED. It is checked against references/recommended-config.schema.json before it is written.
Nothing is guessed: a missing model, profile or image digest is an error with the fix. The
profile must be pinned in the measured NIM's env (NIM_MODEL_PROFILE); a campaign model_profile
label alone is refused (`profile_not_pinned`). A
docker.env_file is refused (`env_file_unrecorded`) because its contents are never read; the flag
--env-file-secrets-only accepts a file that holds only secrets and adds a warning.

The winner is the case `compare_aiperf.py` recommends (highest load within the latency target).
It is promoted only when it is `better` than the untuned baseline on the target metric or on
tokens/s, is never `worse` on the target metric, was fully measured, and its settings were
engaged. Otherwise the baseline won: `baseline_won` true, `args` [] and `env` the shared base
env it was measured with (a candidate win adds its own env to the same base env), so a deploy
matches what was measured.

Prints one JSON object: {"ok", "state", "next", "facts", "errors": [{"code", "message", "fix"}]}.
Exit codes: 0 written, 2 bad input, 3 precondition failed (no results, no winner, a gate), 4 not
used, 5 not used.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, NoReturn

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_campaign as rc
import targets

SCHEMA = Path(__file__).resolve().parent.parent / "references" / "recommended-config.schema.json"
DIGEST_IN_ID = re.compile(r"@(sha256:[a-f0-9]{64})$")
_TYPES: dict[str, Any] = {
    "string": str,
    "integer": int,
    "number": int | float,
    "boolean": bool,
    "array": list,
    "object": dict,
    "null": type(None),
}


class ContractParser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        rc.emit(
            False,
            "error",
            "fix_errors",
            errors=[rc.err("bad_usage", message, "Run with --help and fix the arguments.")],
            code=rc.EXIT_INPUT,
        )


def fail(code: str, message: str, fix: str, exit_code: int = rc.EXIT_PRECONDITION) -> NoReturn:
    rc.emit(False, "refused", "fix_errors", {}, [rc.err(code, message, fix)], exit_code)


def schema_errors(value: Any, schema: dict[str, Any], where: str = "$") -> list[str]:
    """Problems of VALUE against SCHEMA (stdlib subset: type, const, enum, required, properties,
    additionalProperties, propertyNames, items, minLength, maxLength, minimum, pattern)."""
    if "type" in schema:
        names = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        ok = any(
            isinstance(value, _TYPES[n])
            and not (n in ("integer", "number") and isinstance(value, bool))
            for n in names
        )
        if not ok:
            return [f"{where}: expected {' or '.join(names)}, got {json.dumps(value)[:60]}"]
    if "const" in schema and value != schema["const"]:
        return [f"{where}: must be {json.dumps(schema['const'])}"]
    if "enum" in schema and value not in schema["enum"]:
        return [f"{where}: must be one of {schema['enum']}, got {json.dumps(value)[:60]}"]
    found: list[str] = []
    if isinstance(value, str):
        if len(value) < schema.get("minLength", 0):
            found.append(f"{where}: must not be empty")
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            found.append(f"{where}: longer than {schema['maxLength']} characters")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            found.append(f"{where}: {value!r} does not match {schema['pattern']}")
    if (
        isinstance(value, int | float)
        and not isinstance(value, bool)
        and value < schema.get("minimum", value)
    ):
        found.append(f"{where}: must be at least {schema['minimum']}")
    if isinstance(value, list) and "items" in schema:
        for i, item in enumerate(value):
            found += schema_errors(item, schema["items"], f"{where}[{i}]")
    if isinstance(value, dict):
        found += [f"{where}: missing {k!r}" for k in schema.get("required", []) if k not in value]
        props, extra = schema.get("properties", {}), schema.get("additionalProperties", True)
        for key, item in value.items():
            if "propertyNames" in schema:
                found += schema_errors(key, schema["propertyNames"], f"{where}.{key} (name)")
            if key in props:
                found += schema_errors(item, props[key], f"{where}.{key}")
            elif extra is False:
                found.append(f"{where}: unknown field {key!r}")
            elif isinstance(extra, dict):
                found += schema_errors(item, extra, f"{where}.{key}")
    return found


def read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        fail(
            "results_unreadable",
            f"{path}: {exc}",
            "Run the campaign to the end (run_campaign.py ... --approved PLAN_ID) in this folder.",
        )


def split_image(image: str) -> tuple[str, str | None]:
    name, _, digest = image.partition("@")
    return name, digest or None


def operator_config(out: Path, cid: str) -> tuple[str, dict[str, str], list[str]]:
    """Image, plain env and secret names of what was deployed: the saved NIMService."""
    record = read_json(out / cid / "deploy.json")
    spec = record.get("spec", {}) if isinstance(record, dict) else {}
    image = spec.get("image") or {}
    if not isinstance(image, dict) or not image.get("repository") or not image.get("tag"):
        fail(
            "image_unknown",
            f"{out / cid / 'deploy.json'} has no spec.image repository and tag",
            "Put the image with its tag in the campaign's base_manifest (spec.image), then "
            "measure again; the result is written from what was deployed.",
        )
    env: dict[str, str] = {}
    secret_names: list[str] = []
    for item in spec.get("env", []):
        if "value" in item:
            env[item["name"]] = str(item["value"])
        elif "valueFrom" in item:
            secret_names.append(item["name"])
    return f"{image['repository']}:{image['tag']}", env, secret_names


def docker_config(c: dict[str, Any], cand: dict[str, Any]) -> tuple[str, dict[str, str], list[str]]:
    d = c["docker"]
    env = {k: str(v) for k, v in {**d["env"], **cand["env"]}.items()}
    return str(d["image"]), env, list(d["env_from_host"])


def pod_digests(out: Path, cid: str) -> set[str]:
    """Repository digests the cluster reported for the pods (imageID) of one candidate.

    Docker's own `Image` field is the image id, not a pullable digest, so it is not used.
    """
    found: set[str] = set()
    for path in sorted((out / cid).glob("*.pod.json")):
        try:
            pod = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        statuses = (
            pod.get("status", {}).get("containerStatuses", []) if isinstance(pod, dict) else []
        )
        for status in statuses:
            match = DIGEST_IN_ID.search(str(status.get("imageID", "")))
            if match:
                found.add(match.group(1))
    return found


def docker_repository(ref: str) -> str:
    """Normalize Docker Hub aliases and strip tags without stripping registry ports."""
    name = ref.split("@", 1)[0]
    parent, slash, leaf = name.rpartition("/")
    name = (parent + slash + leaf.split(":", 1)[0]) if slash else name.split(":", 1)[0]
    parts = name.split("/")
    if len(parts) == 1 or (not any(c in parts[0] for c in ".:") and parts[0] != "localhost"):
        parts.insert(0, "docker.io")
    if parts[0] in ("docker.io", "index.docker.io", "registry-1.docker.io"):
        parts[0] = "docker.io"
        if len(parts) == 2:
            parts.insert(1, "library")
    return "/".join(parts)



def docker_digests(c: dict[str, Any], out: Path, cid: str) -> set[str]:
    """Resolve pullable digests only from the measured containers' immutable image IDs."""
    target = targets.DockerTarget(c, out, lambda _: None)
    found: set[str] = set()
    paths = sorted((out / cid).glob("*.pod.json"))
    repository = docker_repository(str(c["docker"]["image"]))
    missing = False
    try:
        if not paths:
            raise ValueError("no measured container records")
        for path in paths:
            boxes = read_json(path)
            if not isinstance(boxes, list) or not boxes:
                raise ValueError(f"{path} has no measured container")
            for box in boxes:
                image_id = box.get("Image", "")
                if not isinstance(image_id, str) or not rc.IMAGE_DIGEST.fullmatch(image_id):
                    raise ValueError(f"{path} has no immutable image ID")
                proc = target.docker("image", "inspect", image_id)
                if proc.returncode != 0:
                    raise ValueError("Docker cannot inspect the measured image")
                images = json.loads(proc.stdout)
                if not isinstance(images, list) or not images:
                    raise ValueError("Docker returned no measured image")
                matched = False
                for image in images:
                    for ref in image.get("RepoDigests") or []:
                        repo, separator, digest = str(ref).partition("@")
                        if (
                            docker_repository(repo) == repository
                            and separator
                            and rc.IMAGE_DIGEST.fullmatch(digest)
                        ):
                            found.add(digest)
                            matched = True
                missing = missing or not matched
        if missing and found:
            raise ValueError("a measured container has no digest for the configured repository")
    except (OSError, ValueError, TypeError, AttributeError, targets.KubeError) as exc:
        fail(
            "image_digest_unavailable",
            f"cannot obtain the measured Docker image digest: {exc}",
            "Restore access to the measured image on the campaign's Docker host, or measure "
            "again; campaign image_digest and reference digests cannot replace Docker evidence.",
        )
    return found


def changed_since_measured(
    recorded: dict[str, Any], c: dict[str, Any], cand: dict[str, Any]
) -> list[str]:
    """Names of the settings in campaign.json that differ from what the runner deployed."""
    current: dict[str, Any] = {k: cand.get(k) for k in ("gpus", "replicas", "args", "env")}
    if c["target"] == "docker":
        keys = ("image", "env", "env_from_host", "env_file")
        current["docker"] = {k: c["docker"].get(k) for k in keys}
    changed = [k for k in current if k != "docker" and current[k] != recorded.get(k)]
    if "docker" in current:
        before = recorded.get("docker") or {}
        changed += [f"docker.{k}" for k, v in current["docker"].items() if v != before.get(k)]
    return changed


def promotion_problem(
    cid: str,
    state: dict[str, Any],
    accuracy_checked: bool,
) -> tuple[str, str, str] | None:
    """(code, message, fix) when the winner may not be promoted as measured, else None."""
    if state.get("status") != "measured" or state.get("failed_runs"):
        return ("winner_not_measured", f"{cid} was not fully measured", "Rerun the campaign.")
    engaged = [e.get("state") for e in (state.get("engagement") or {}).values()]
    if not engaged or any(s != "engaged" for s in engaged):
        return (
            "winner_not_engaged",
            f"{cid}: the engine did not prove the setting reached it (states: {engaged})",
            "Add an engagement_pattern to the candidate and measure it again.",
        )
    if state.get("needs_accuracy_check") and not accuracy_checked:
        return (
            "accuracy_check_needed",
            f"{cid} changes precision or speculative decoding and has no accuracy check",
            "Run the accuracy check, then pass --accuracy-checked; or keep the baseline.",
        )
    return None


def separated(comparisons: list[dict[str, Any]], cid: str, sla_metric: str) -> str | None:
    """Why the winner is not clearly better than the baseline, or None when it is."""
    mine = [x for x in comparisons if x["case"] == cid]
    if any(x["metric"] == sla_metric and x["verdict"] == "worse" for x in mine):
        return f"{cid} is worse than the untuned NIM on {sla_metric}"
    if not any(x["verdict"] == "better" and x["metric"] in (sla_metric, "otps_avg") for x in mine):
        return f"{cid} is not better than the untuned NIM outside the repeat spread"
    return None


def verdict_text(
    cid: str, baseline: str, rec: dict[str, Any], boundary: dict[str, Any], sla: dict[str, Any]
) -> str:
    base = boundary.get(baseline, {})
    target = f"{sla['metric']}<={sla['max_ms']} ms"
    if cid == baseline:
        return f"untuned NIM kept: within {target} up to {rec['max_concurrency']} concurrent"
    return (
        f"{cid} holds {rec['max_concurrency']} concurrent within {target} "
        f"(untuned: {base.get('max_concurrency')}), {rec['otps_per_gpu']} tokens/s per GPU"
    )[:300]


def main(argv: list[str] | None = None) -> None:
    parser = ContractParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Example: python3 scripts/write_recommended.py campaign.json --out .",
    )
    parser.add_argument("campaign", type=Path, help="the campaign file of the final campaign")
    parser.add_argument("--out", type=Path, required=True, help="the run folder holding results")
    parser.add_argument(
        "--accuracy-checked",
        action="store_true",
        help="the user ran the accuracy check a precision or speculative winner needs",
    )
    parser.add_argument(
        "--allow-unpinned-image",
        action="store_true",
        help="write image_digest null when no digest is known (the deploy cannot pin the image)",
    )
    parser.add_argument(
        "--env-file-secrets-only",
        action="store_true",
        help="docker.env_file holds only secrets (no tuned settings): write the result with a "
        "warning that the file's contents are not recorded",
    )
    parser.add_argument("--created-at", help="ISO 8601 time to record (default: now, UTC)")
    parser.add_argument("--dry-run", action="store_true", help="print the result, write nothing")
    args = parser.parse_args(argv)

    c, errors = rc.load_campaign(args.campaign)
    if errors:
        rc.emit(False, "refused", "fix_errors", {}, errors, rc.EXIT_INPUT)
    out: Path = args.out
    states = read_json(out / "campaign_state.json").get("candidates", {})
    baseline = c["baseline"]
    if states.get(baseline, {}).get("status") != "measured":
        fail(
            "baseline_unmeasured",
            f"the untuned NIM {baseline!r} has no complete measurement in {out}",
            "Run the campaign to the end; nothing can be recommended without the baseline.",
        )
    unfinished = sorted(
        f"{k} ({v.get('status')})"
        for k, v in states.items()
        if v.get("status") not in ("measured", "pruned", "rejected")
    )
    if unfinished:
        fail(
            "candidate_not_measured",
            f"not fully measured: {', '.join(unfinished)}; a recommendation would hide that",
            "Rerun the campaign to finish them, or write the result from a final campaign that "
            "holds only the untuned NIM and the winner.",
        )
    if not c.get("sla"):
        fail(
            "sla_missing",
            "the campaign has no sla, so no case can be said to meet a latency target",
            'Add "sla": {"metric": "ttft_p99", "max_ms": N} to campaign.json and rerun it.',
        )
    result = rc.compare(c, out, states)
    if not result.get("ok"):
        rc.emit(
            False, "incomplete", "fix_errors", {}, result.get("errors", []), rc.EXIT_PRECONDITION
        )
    facts = result["facts"]
    rec = facts.get("recommendation")
    if not rec:
        fail(
            "no_recommendation",
            f"no case meets {c['sla']['metric']}<={c['sla']['max_ms']} ms at any measured load",
            "Tell the user the target is not met; ask for a looser target or other hardware. "
            "Do not write a recommendation.",
        )

    winner: str = rec["case"]
    reason = None
    if winner != baseline:
        problem = promotion_problem(winner, states.get(winner, {}), args.accuracy_checked)
        if problem:
            fail(*problem)
        reason = separated(facts["comparisons"], winner, c["sla"]["metric"])
    baseline_won = winner == baseline or reason is not None
    chosen = baseline if baseline_won else winner
    cand = next(x for x in c["candidates"] if x["id"] == chosen)
    recorded = states.get(chosen, {}).get("measured")
    if not isinstance(recorded, dict):
        fail(
            "measured_config_unrecorded",
            f"{chosen} has no record of the settings it was measured with in {out}",
            "Measure the campaign again with this version of run_campaign.py in a new --out "
            "folder; a result is written only from settings the runner recorded.",
        )
    changed = changed_since_measured(recorded, c, cand)
    if changed:
        fail(
            "campaign_changed",
            f"campaign.json differs from what {chosen} was measured with: {', '.join(changed)}",
            "Restore those settings in campaign.json to the ones that were run, or measure the "
            "changed campaign again in a new --out folder.",
        )

    if c["target"] == "docker":
        # what was measured: the shared base env, plus the winner's own env (none for the baseline)
        image_ref, env, secret_names = docker_config(
            c, {**cand, "env": {}} if baseline_won else cand
        )
    else:
        image_ref, env, secret_names = operator_config(out, chosen)
    env_file = c["docker"].get("env_file") if c["target"] == "docker" else None
    if env_file and not args.env_file_secrets_only:
        fail(
            "env_file_unrecorded",
            f"docker.env_file {env_file} was passed to the measured NIM; this writer never reads "
            "secret values, so it cannot tell which settings or secrets the file supplied and the "
            "result could differ from what was measured",
            "Move the non-secret settings into docker.env and the secret names into "
            "docker.env_from_host, then measure again. With docker.sudo the names cannot be "
            "passed that way: if the file holds only secrets (such as HF_TOKEN), run this "
            "again with --env-file-secrets-only to write the result with a warning.",
        )
    image, ref_digest = split_image(image_ref)
    if not re.fullmatch(r"[^@\s]+:[^@:/\s]+", image):
        fail(
            "image_untagged",
            f"image {image!r} has no version tag",
            "Use the image with its tag (nvcr.io/nim/...:2.1.4) in the campaign and measure again.",
        )

    model = c.get("model")
    if not model:
        fail(
            "model_unknown",
            "the campaign does not name the NIM model (workload.model is the served name)",
            'Add "model": "<name as nim-select gives it>" to campaign.json (nim-select '
            "facts.handoff.model), then run this again.",
        )
    # The profile counts only when the measured NIM was pinned to it: model_profile is a label the
    # runner does not use, and an unpinned NIM may have picked another profile on its own.
    pinned = env.get("NIM_MODEL_PROFILE")
    label = c.get("model_profile")
    if not pinned:
        fail(
            "profile_not_pinned" if label else "profile_unknown",
            "the measured NIM environment has no NIM_MODEL_PROFILE"
            + (f" (campaign model_profile {label!r} is only a label)" if label else "")
            + "; an unpinned NIM may have chosen another profile, so the result would not "
            "reproduce what was measured",
            "Set NIM_MODEL_PROFILE=<profile id> in docker.env (or in the NIMService spec.env of "
            'the base manifest), add "model_profile" with the same id to campaign.json '
            "(nim-select facts.handoff.model_profile), and measure again.",
        )
    if label and label != pinned:
        fail(
            "profile_conflict",
            f"campaign model_profile and NIM_MODEL_PROFILE name different profiles: "
            f"{sorted({label, pinned})}",
            "Fix campaign.json so one profile id is named; use the one the NIM was measured on.",
        )
    profile = pinned

    measured_digests = (
        docker_digests(c, out, chosen) if c["target"] == "docker" else pod_digests(out, chosen)
    )
    digests = {d for d in (c.get("image_digest"), ref_digest) if d} | measured_digests
    if len(digests) > 1:
        fail(
            "image_digest_conflict",
            f"different digests are recorded for {image}: {sorted(digests)}",
            "Keep the digest of the image that was measured in campaign.json image_digest.",
        )
    if c["target"] == "docker":
        digests = measured_digests
    if not digests and not args.allow_unpinned_image:
        fail(
            "image_digest_unknown",
            f"no digest is recorded for {image}; Docker does not report a pullable one",
            "Check RepoDigests of the measured image on the campaign host; or pass "
            "--allow-unpinned-image to write null (the deploy then runs the tag as it is).",
        )
    digest = next(iter(digests), None)

    secrets = sorted(set(secret_names) | set(c.get("docker", {}).get("env_from_host", [])))
    record = {
        "apiVersion": "nim-tune/v1",
        "kind": "RecommendedConfig",
        "created_at": args.created_at or datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "campaign": c["name"],
        "model": model,
        "image": image,
        "image_digest": digest,
        "model_profile": profile,
        "target": c["target"],
        "gpus": cand["gpus"],
        "gpu_name": c.get("gpu_name"),
        "replicas": cand["replicas"],
        "args": [] if baseline_won else list(cand["args"]),
        "env": env,
        "env_from_host": secrets,
        "baseline_won": baseline_won,
        "verdict": reason
        if reason
        else verdict_text(chosen, baseline, rec, facts["sla_boundary"], c["sla"]),
    }
    record = json.loads(rc.SCRUB.dumps(record))
    problems = schema_errors(record, json.loads(SCHEMA.read_text(encoding="utf-8")))
    if problems:
        fail(
            "schema_violation",
            "; ".join(problems),
            "Fix the named campaign field (model, image, digest, env names) and run again.",
            rc.EXIT_INPUT,
        )
    target = out / "final" / "recommended_config.json"
    if not args.dry_run:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    facts_out: dict[str, Any] = {
        "path": str(target),
        "written": not args.dry_run,
        "winner": chosen,
        "baseline_won": baseline_won,
        "recommended_config": record,
    }
    warnings = []
    if digest is None:
        warnings.append("image_digest is null: the deploy cannot pin the measured image")
    if record["gpu_name"] is None:
        warnings.append(
            "gpu_name is null: campaign.json has no gpu_name, so the deploy cannot check that "
            "the GPU matches the one measured and will ask the user"
        )
    if env_file:
        warnings.append(
            f"docker.env_file {env_file} was passed to the measured NIM and is not recorded: the "
            "secrets it supplies (for example HF_TOKEN) are not in env_from_host, so the deploy "
            "must be given them another way"
        )
    if warnings:
        facts_out["warnings"] = warnings
    rc.emit(True, "written", "done", facts_out)


if __name__ == "__main__":
    main()
