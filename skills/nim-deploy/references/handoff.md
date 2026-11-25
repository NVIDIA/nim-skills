# Deploying from nim-select and nim-tune results

<!--
SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
SPDX-License-Identifier: CC-BY-4.0 AND Apache-2.0
-->

The flow is select, then tune, then deploy. Files carry the values, so nobody retypes a profile id:

```
python3 "<SKILL_DIR>/scripts/nimdeploy.py" new --target docker \
  --from ~/.cache/nim-select/select.json --from OUT/final/recommended_config.json
```

`--from` is repeatable. `--target` may be left out when a host `select.json` (docker) or a tune
result alone names it. `--set` values always win; the summary marks them `user (overrides select)`.
`python3 "<SKILL_DIR>/scripts/handoff.py" FILE...` shows what the files give without a run.

## What each file gives
| file | how it is recognized | gives the run (source) |
|---|---|---|
| `select.json` (`nimselect.py select --out`) | `handoff`, `environment_summary` | `image`, `model_profile`, `gpus` (Docker `device=0,1`; nim CLI `0,1`; Kubernetes the count), `context` and `namespace` of a Kubernetes inspect (`select`) |
| `select.json` of `nim-select-cli` | the same file: both skills run `nimselect.py`, so `facts.handoff` has `model`, `image`, `model_profile`, `gpu_count`, `gpu_ids`, `gpus`, `verdict` (and `ngc_image` for a China image) | nim CLI runner: `model` = `handoff.image`, `--profile`, `--gpus 0,1` from `gpu_ids`. A tgcr, turingcm or lichan `handoff.image` is kept as given, never replaced by `ngc_image` |
| `env.json` (`nimselect.py inspect --out`) | `schema: nim-select/environment/v1` | nothing new; only with its `select.json`, checked to be the environment select used |
| `recommended_config.json` (nim-tune) | `apiVersion: nim-tune/v1`, `kind: RecommendedConfig`; schema `references/tune-result.schema.json` | `extra_args` (Docker: after the image; Helm `customArgs`; Operator `spec.args`), `env.NAME`, `replicas` (Kubernetes), the image pinned by `image_digest` on Docker (`tune`) |

Tuned env is what was measured: the shared base env plus the winner's own env (nim-tune writes the same kind of thing for a baseline win and a candidate win). `NIM_MODEL_PATH` and `NIM_SERVED_MODEL_NAME` become `model_path` and
`served_model_name`; `NIM_MODEL_PROFILE` must equal `model_profile`; `NIM_PASSTHROUGH_ARGS` and
secret-looking names are refused. `env_from_host` names: `NGC_API_KEY` is passed already;
`HF_TOKEN` becomes `pass_hf_token` (Docker) or a question for `hf_token_secret` (Kubernetes); any
other name is refused, because nim-deploy cannot pass it by name.

## Rules
| case | result |
|---|---|
| select only | summary `tuning`: "not tuned" |
| tune result without select | used; Docker asks for GPU device ids (`facts.questions`); Kubernetes asks for the usual inputs |
| select with `gpu_ids: null` (nim-select could not tell which GPUs are idle), Docker or nim CLI | `facts.questions` asks for the GPU ids; never the runner default of all GPUs. Answer with `set RUN gpus=...` |
| select `does_not_fit`, or no `handoff.model_profile` | refused, exit 3, ask the user |
| tune `baseline_won` | no tuned change: deployed without tuned arguments (`args` must be `[]`); `env` is still the base env the baseline was measured with (for example `NIM_MAX_MODEL_LEN`) and is applied as `env.NAME` like any tuned env; the summary says so |
| files disagree on model, image, profile, GPU count or GPU model (`handoff.gpu_name` against the tune result's `gpu_name`; case, spacing and the NVIDIA prefix are ignored) | refused, exit 3, both values in the message |
| the tune result has `gpu_name: null` (the campaign did not record it) | warning and the `confirm_handoff` question: its settings were not checked against this hardware |
| a tune result with a `gpu_name`, but no select file or a select without `handoff.gpu_name` | warning: check that the chosen GPUs are that model |
| a file older than 7 days, used by an earlier run, or an `env.json` from another inspect | `facts.questions`: ask; after a yes `set RUN confirm_handoff=yes` |
| select inspected a host but the target is Kubernetes (or the reverse), or another context or namespace | warning and the same question |
| the user changes `image` after `--from` | `facts.questions` asks for `model_profile` too (profile ids belong to one image version); any `model_profile` the user sets answers it. The render refuses until then |
| the user sets fewer `gpus` than the profile needs | `facts.questions` asks for `confirm_handoff=yes` |
| tuned on another target | args and env are kept; warning "measured on X" |
| malformed file, unknown version, missing field | exit 2 with the field path; never guessed |
| Docker, tune result with `image_digest` | the image is pinned to `IMAGE@DIGEST`. nim-select never records a digest (`handoff.image` is `nvcr.io/...:tag`), so nothing checks that the tag still resolves to the digest; the warning says so. The two-digest refusal above fires only for a hand-made select image with `@sha256:` |
| Kubernetes or nim CLI target with an image digest | the tag is rendered; a warning shows the digest |

Dates: a tune result has `created_at`; a `select.json` is dated by
`environment_summary.captured_at` (when its GPUs were inspected); an `env.json` by `captured_at`.
Each file's path, sha256, date and campaign id go into the run state, the approval token and the
approval record.

## The profile
The profile chosen in nim-select is the one that runs. It is always pinned: Docker and Helm
`NIM_MODEL_PROFILE`, Operator NIMCache `profiles` and `nimCache.profile`, nim CLI `--profile`.
The approval summary shows `handoff.profile` (id, a name built from backend, precision, TP and PP,
"chosen in nim-select", and how it is pinned). A profile the image does not have is never dropped
to let NIM pick another: stop and ask (triage `profile-not-found`). A blank `model_profile` is
refused (`profile_not_pinned`, exit 2), and `validate.py` fails a run made from results that has no
pinned profile, so no approval summary is produced for it.

After start, `verify.py ready` reads `GET /v1/metadata`. The public NIM API reference says it
returns the active profile, model info and license; the exact JSON shape is not verified against
a live NIM, so any key such as `activeProfile`, `selected_profile`, `profile_id` or
`model_profile` at any depth counts (a plural `profiles` list does not).
| result | meaning |
|---|---|
| `profile_check.status: confirmed` | the server names the pinned id; the name counts only when the server gave no id (coarse names such as `vllm-bf16-tp1-pp1` are shared by several profiles) |
| `mismatch` | it names another profile, or another 64-hex id next to a matching name: ready fails, the run goes to diagnose; ask the user |
| `not_confirmed` | no endpoint or no profile field: `facts.warnings` says PROFILE NOT CONFIRMED; tell the user |
