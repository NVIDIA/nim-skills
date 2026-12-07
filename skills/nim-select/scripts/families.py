#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What select says about a NIM's family (`import families`; nimselect.py runs it).

A family is `llm`, `vlm`, `embedding`, `reranking`, `bionemo` or `other`, read from the NIM's
names (listing.family). This module holds the parts that send no request:
- what a profile means for a family, and whether the hand-off pins one (`profile_mode`):
  an embedding, reranking or BioNeMo NIM that publishes one profile, or none, is started with no
  pin (`automatic`: the NIM chooses its own build);
- the no-profile state of a NIM whose metadata NGC does not publish (native NeMo Retriever 2.x
  images): the verdict stays `unknown`, never an error, and the hand-off names the image and
  one GPU with no profile;
- End of Support and pull-access signals read from the NGC repository record;
- the keys every hand-off carries for nim-deploy and the agent (`handoff_keys`);
- the public support page of a NIM, where its memory need is written (no figure is kept here).
Stdlib only. Run directly, it prints a notice.
"""

from __future__ import annotations

import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fit
import listing
import ns_common as ns

# The families whose NIMs publish at most a few profiles that differ by precision, not by engine
# or GPU count: a native NeMo Retriever 2.x image publishes none, BioNeMo mostly one.
NO_PROFILE_FAMILIES = ("embedding", "reranking", "bionemo")
RETRIEVER_FAMILIES = ("embedding", "reranking")
SINGLE_PROFILE_FAMILIES = NO_PROFILE_FAMILIES
FROZEN_NOTE = "metadata not published; docs or first start are the test"
NO_PROFILE_REASON = "newest version; the NIM publishes no profile list"
NO_PROFILE_REASON_REQUESTED = "requested version; the NIM publishes no profile list"
PROFILE_MODES = ("pinned", "args", "automatic")
SUPPORT_STATES = ("current", "end_of_support", "experimental")
PULL_STATES = ("guest", "needs_login", "unknown")

END_OF_SUPPORT_WARNING = (
    "NGC marks this NIM End of Support: NVIDIA no longer maintains it. Say so, and ask whether "
    "the user still wants it before a hand-off."
)
LOGIN_WARNING = (
    "NGC lists this repository but offers no anonymous pull: the pull needs an NGC login. "
    "nim-deploy asks only for the NAME of the key variable, when it is needed. Never ask for or "
    "paste a key."
)
FAMILY_NOTES = {
    "embedding": (
        "A profile of an embedding NIM is a precision build of one model, not an engine choice; "
        "the NIM's support page lists its memory, this skill has no figure for it."
    ),
    "reranking": (
        "A profile of a reranking NIM is a precision build of one model, not an engine choice; "
        "the NIM's support page lists its memory, this skill has no figure for it."
    ),
}
SCOPE_NOTES = {
    "single": (
        "This NIM publishes one build for every GPU and runs on one GPU per container; there is "
        "no tensor-parallel choice. The only hardware evidence is its tested-GPU list."
    ),
    "precision": (
        "This NIM publishes several builds of one model that differ by precision (and "
        "sometimes by GPU); the profile is a precision choice, not an engine choice."
    ),
}
NOT_TESTED_NOTE = "This GPU is not on it, which makes the verdict unknown, not 'does not fit'."
VLM_NOTE = (
    "The profile records no image, video or context limit; the first request with your real "
    "images is the test. nim-tune does not tune vision-language NIMs; nim-deploy can start it."
)
NO_PROFILE_NOTES = (
    FROZEN_NOTE,
    "Select found no published profile list for this NIM. The NIM chooses its own build for the "
    "GPU, so nothing is pinned. This skill has no memory figure for it: the verdict is unknown, "
    "not confirmed.",
)
ENGINE_OPTIONS_FIX = (
    "These options apply to a NeMo Retriever NIM that publishes no profiles; drop {options}"
)

# The pages where each NIM's memory need is written (URLs only: a figure copied here would age).
# Read on 2026-12-07. The first four are the NIMs the skills were run on.
SUPPORT_PAGES = {
    "nvidia/nemotron-embed": (
        "https://docs.nvidia.com/nim/nemo-retriever/text-embedding/latest/support-matrix.html"
    ),
    "nvidia/nemotron-rerank": (
        "https://docs.nvidia.com/nim/nemo-retriever/text-reranking/latest/support-matrix.html"
    ),
    "openfold/openfold2": (
        "https://docs.nvidia.com/nim/bionemo/openfold2/latest/support-matrix.html"
    ),
    "mit/boltz2": "https://docs.nvidia.com/nim/bionemo/boltz2/latest/support-matrix.html",
    "nvidia/genmol": "https://docs.nvidia.com/nim/bionemo/genmol/latest/support-matrix.html",
    "arc/evo2-40b": "https://docs.nvidia.com/nim/bionemo/evo2/latest/prerequisites.html",
    "arc/evo2": "https://docs.nvidia.com/nim/bionemo/evo2/latest/prerequisites.html",
}
FAMILY_SUPPORT_PAGES = {
    "embedding": SUPPORT_PAGES["nvidia/nemotron-embed"],
    "reranking": SUPPORT_PAGES["nvidia/nemotron-rerank"],
    "vlm": "https://docs.nvidia.com/nim/vision-language-models/latest/support-matrix.html",
}
ENGINE_OPTION_NAMES = {"engine_model_name": "--engine-model-name", "precision": "--precision"}
# The one grammar of nim-deploy for NIM_ENGINE_MODEL_NAME and NIM_ENGINE_PRECISION: a value deploy
# takes passes through select unchanged.
ENGINE_VALUE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,127}")
ENGINE_MODEL_NAME = ENGINE_VALUE
PRECISION = ENGINE_VALUE


def nim_name(resource_id: object) -> str | None:
    """`ORG/NAME` of a NGC repository (`nim/mit/boltz2` -> `mit/boltz2`); None for anything that
    is not a `nim/ORG/NAME` path (a CND image)."""
    if not isinstance(resource_id, str):
        return None
    parts = resource_id.split("/")
    return "/".join(parts[1:]) if len(parts) == 3 and parts[0] == "nim" else None


def support_page(name: str | None, family: str) -> str | None:
    """The public support-matrix page of the NIM `name` (`ORG/NAME`), else the page of its family
    for an embedding, reranking or vision-language NIM, else None."""
    if name in SUPPORT_PAGES:
        return SUPPORT_PAGES[str(name)]
    return FAMILY_SUPPORT_PAGES.get(family)


def support_state(repo: Mapping[str, Any] | None, experimental: bool = False) -> str:
    """`end_of_support` when the repository's name or description says so (NGC writes
    `**End of Support**` at the start of the description, and `(End of Support)` in some display
    names), `experimental` when it is marked so, else `current`; unknown readers treat any other
    value as `current`."""
    record = repo or {}
    name = f"{record.get('displayName') or ''} {record.get('name') or ''}".lower()
    description = str(record.get("description") or "").lstrip(" \t\r\n*_#>").lower()
    if "end of support" in name or description.startswith("end of support"):
        return "end_of_support"
    if experimental or "experimental" in name:
        return "experimental"
    return "current"


def pull_state(repo: Mapping[str, Any] | None) -> str:
    """`guest` when NGC's repository record says a guest can pull (`canGuestPull` true),
    `needs_login` when it says no or says nothing (NGC shows such repositories as listed only),
    `unknown` when no record was read."""
    if repo is None:
        return "unknown"
    return "guest" if repo.get("canGuestPull") is True else "needs_login"


def image_facts(resolved: Mapping[str, Any], repo: Mapping[str, Any] | None) -> dict[str, Any]:
    """The image's facts for a hand-off: CPU architectures, size, whether NGC lists it as
    guest-pullable (`pull`), the support state and the name NGC shows."""
    record = repo or {}
    return {
        "architectures": resolved.get("architectures"),
        "size_gb": resolved.get("image_size_gb"),
        "can_guest_pull": record.get("canGuestPull"),
        "pull": pull_state(repo),
        "support_state": support_state(repo, bool(resolved.get("experimental"))),
        "nvaie_supported": resolved.get("nvaie_supported"),
        "display_name": record.get("displayName") or record.get("name"),
    }


def signal_warnings(state: str, pull: str, family: str) -> list[str]:
    """The warnings the agent reports: End of Support always; the login need for a NIM that is
    not an LLM or VLM (NGC shows most LLM repositories as listed only, and Locality covers the
    key of those)."""
    found = []
    if state == "end_of_support":
        found.append(END_OF_SUPPORT_WARNING)
    if pull == "needs_login" and family not in ("llm", "vlm"):
        found.append(LOGIN_WARNING)
    return found


def profile_scope(family: str, profiles_total: int | None) -> str | None:
    """Text only: `single` when the chosen image publishes one profile, `precision` for several,
    None when none are published and for an LLM or VLM."""
    if family not in SINGLE_PROFILE_FAMILIES or not profiles_total:
        return None
    return "single" if profiles_total == 1 else "precision"


def profile_mode_for(family: str, has_profile: bool, profiles_total: int | None) -> str:
    """`automatic` (no pin) when the hand-off has no profile id, or when the NIM is an embedding,
    reranking or BioNeMo NIM that publishes exactly one profile (a pinned id that a newer image
    does not know would fail the start); `pinned` otherwise."""
    if not has_profile:
        return "automatic"
    if family in SINGLE_PROFILE_FAMILIES and profiles_total == 1:
        return "automatic"
    return "pinned"


def tunable(family: str, backend: object) -> bool:
    """nim-tune takes a vLLM text LLM only: one rule everywhere."""
    return family == "llm" and backend == "vllm"


def handoff_keys(
    info: Mapping[str, Any], chosen: Mapping[str, Any], profiles_total: int | None
) -> dict[str, Any]:
    """The keys a hand-off adds to the ones nim-deploy always read: family and where it came
    from, whether the profile is pinned, what the profile means, the NIM's name, the support
    state, the pull signal, and `tunable`. `info` is the family facts of the command
    (family_info)."""
    family = str(info["family"])
    has_profile = bool(chosen.get("profile_id"))
    return {
        "family": family,
        "family_source": info["family_source"],
        "tunable": tunable(family, chosen.get("backend")),
        "profile_mode": profile_mode_for(family, has_profile, profiles_total),
        "profile_scope": profile_scope(family, profiles_total),
        "nim_name": info.get("nim_name"),
        "support_state": info["support_state"],
        "pull": info["pull"],
    }


def family_info(
    resolved: Mapping[str, Any],
    repo: Mapping[str, Any] | None,
    backends: Sequence[str] | None = None,
    user: str | None = None,
) -> dict[str, Any]:
    """The family facts of a resolved NIM: `family` and `family_source` (the user's --family, else
    the names of the repository and its display name, else the profiles' backends, else
    `default`), the NIM's name, its support state and the pull signal."""
    record = repo or {}
    rid = resolved.get("resource_id")
    if user is not None:
        family, source = user, "user"
    else:
        names = [str(record.get("displayName") or ""), str(record.get("name") or "")]
        family, source = listing.family([nim_name(rid) or str(rid or ""), *names], backends)
    return {
        "family": family,
        "family_source": source,
        "nim_name": nim_name(rid),
        "support_state": support_state(repo, bool(resolved.get("experimental"))),
        "pull": pull_state(repo),
    }


def no_published_profiles(considered: Sequence[Mapping[str, Any]], family: str) -> bool:
    """The no-profile state: a family that has profiles it does not publish, and every image
    select considered answered `not_published` (a 404 or an empty list; an `error` entry means
    the metadata could not be read, which is not this state)."""
    return (
        family in NO_PROFILE_FAMILIES
        and bool(considered)
        and all(item.get("metadata") == "not_published" for item in considered)
    )


def usable_group(env: Mapping[str, Any]) -> dict[str, Any] | None:
    """The GPU group the no-profile hand-off uses: among the groups with a GPU to use (an idle
    one on a host, any on Kubernetes) the one with the most memory per GPU, then environment
    order; else the first group with GPUs at all (the hand-off then names no GPU)."""
    groups = [g for g in env.get("groups") or [] if isinstance(g, dict)]
    options = fit.FitOptions()
    free = [g for g in groups if fit.gpus_available(g, dict(env), options)[0] >= 1]
    pool = free or groups
    if not pool:
        return None

    def memory(group: Mapping[str, Any]) -> float:
        value = group.get("memory_mib")
        ok = isinstance(value, int | float) and not isinstance(value, bool)
        return float(value) if ok else 0.0

    best = max(range(len(pool)), key=lambda i: (memory(pool[i]), -i))
    return pool[best]


def check_engine_options(values: Mapping[str, str | None]) -> None:
    """--engine-model-name and --precision, checked before any request (`bad_input`, exit 2)."""
    model, precision = values.get("engine_model_name"), values.get("precision")
    if model is not None and not ENGINE_MODEL_NAME.fullmatch(model):
        raise ns.ScriptError(
            "bad_input",
            "--engine-model-name must be a model id such as ORG/NAME (letters, digits, . _ - /, at most 128)",
            "Ask the user which model the NIM should serve, and pass its id as ORG/NAME",
        )
    if precision is not None and not PRECISION.fullmatch(precision):
        raise ns.ScriptError(
            "bad_input",
            "--precision must be one short word such as fp16 (letters, digits, . _ - /, at most 128)",
            "Ask the user for the precision, for example fp16 or bf16",
        )


def ignored_option_warnings(options: Mapping[str, Any]) -> list[str]:
    """One warning for each select option the user gave that the no-profile state does not apply
    (there is no profile list to apply it to). `options` maps the flag to its value; an unset
    flag (None, False) gives none."""
    return [
        f"{flag} was not applied: this NIM publishes no profile list to check it against."
        for flag, value in options.items()
        if value not in (None, False)
    ]


def arch_clash(host_arch: object, architectures: object) -> str | None:
    """The image's CPU architectures as text when both they and the host's are known and the host
    is not among them, else None (unknown never clashes)."""
    if not isinstance(host_arch, str) or not host_arch or not isinstance(architectures, list):
        return None
    listed = [a for a in architectures if isinstance(a, str) and a]
    if not listed or fit.normalise_arch(host_arch) in {fit.normalise_arch(a) for a in listed}:
        return None
    return ", ".join(listed)


def refuse_engine_options(values: Mapping[str, str | None], family: str | None = None) -> None:
    """The two options apply only to the no-profile state of a NeMo Retriever NIM; anywhere else
    they are `bad_input`. `family` is given in the no-profile state: another family than
    embedding or reranking (BioNeMo) refuses them too."""
    given = [ENGINE_OPTION_NAMES[k] for k, v in values.items() if v is not None]
    if given and family is not None:
        if family not in RETRIEVER_FAMILIES:
            raise ns.ScriptError(
                "bad_input",
                f"{' and '.join(given)} apply to a NeMo Retriever NIM, and this is a {family} NIM",
                ENGINE_OPTIONS_FIX.format(options=" and ".join(given)),
            )
    elif given:
        raise ns.ScriptError(
            "bad_input",
            f"{' and '.join(given)} apply to a NIM that publishes no profiles, and this one "
            "publishes some",
            ENGINE_OPTIONS_FIX.format(options=" and ".join(given)),
        )


def notes_for(
    info: Mapping[str, Any], result: Mapping[str, Any], published: int | None = None
) -> list[str]:
    """The family wording of a verdict: what a profile means for the family (a precision build of
    one model for embedding and reranking; one build for every GPU for BioNeMo, whose tested-GPU
    list is its only hardware evidence; no image, video or context limit for a vision-language
    NIM). `published` is the number of profiles the image lists."""
    family = str(info["family"])
    chosen = result.get("recommended") or result.get("best_unconfirmed") or {}
    total = published if published is not None else result.get("profiles_total")
    scope = profile_scope(family, total)
    found: list[str] = []
    if family in FAMILY_NOTES:
        found.append(FAMILY_NOTES[family])
    elif family == "bionemo" and scope:
        tested = scope == "single" and "gpu_not_tested" in (chosen.get("reasons") or ())
        found.append(f"{SCOPE_NOTES[scope]} {NOT_TESTED_NOTE}" if tested else SCOPE_NOTES[scope])
    elif family == "vlm":
        found.append(VLM_NOTE)
    return found


def main(argv: list[str] | None = None) -> None:
    import argparse

    parser = argparse.ArgumentParser(
        description="Family wording and the no-profile hand-off of nim-select (a library); "
        "`nimselect.py select` runs it.",
        epilog='Example: python3 -I "<SKILL_DIR>/scripts/nimselect.py" select '
        "nvidia/nemotron-embed --env ~/.cache/nim-select/env.json",
    )
    parser.parse_args(argv)
    note = "import this module; run nimselect.py select instead"
    ns.emit(True, "library", "done", {"note": note})


if __name__ == "__main__":
    main()
