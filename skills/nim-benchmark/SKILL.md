---
name: nim-benchmark
description: >-
  Measure a running text, vision-language, embedding, reranking or BioNeMo NIM for speed and for
  accuracy or quality, with an optional baseline and an approved plan ID. Use when asked to
  benchmark, load test, or measure latency, throughput or accuracy, including a request to run
  aiperf directly, and to read, compare or repair saved benchmark runs, plans, baselines or
  verdicts. Do not use for tuning campaigns or tuning reports (nim-tune) or for deploying
  (nim-deploy). nimbench.py checks endpoints and approvals, runs measurements and saves reports;
  --from checks a verified nim-deploy endpoint.json. nb_perf.py runs AIPerf locally, in Docker or
  from a Kubernetes client pod; nb_accuracy.py runs and scores NeMo Gym. nb_common.py probes model
  APIs, hashes plans and masks credentials. nb_stats.py computes ranges and verdicts.
  nb_compare.py compares saved runs. The optional bench_guard.py hook checks shell commands for
  direct benchmark tool use and credential values.
license: CC-BY-4.0 AND Apache-2.0
metadata:
  author: NVIDIA
  version: 0.1.0
  tags:
    - nim
    - benchmark
    - aiperf
    - accuracy
    - nemo-gym
    - embedding
    - reranking
    - bionemo
---

# NIM benchmark

<!--
SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
SPDX-License-Identifier: CC-BY-4.0 AND Apache-2.0
-->

## Hard rules
1. Never send load or start a container before the user approved the plan id that `--dry-run` printed. The guard hook (`references/hook.md`) blocks a direct `aiperf`, `gym` or `docker run`.
2. Never put a key on a command line: give `--api-key-env NAME`, the name of a variable. The script refuses a value (`literal_secret`).
3. Never show a score without its 95% range, and never call `inconclusive` a pass: say "not proven".
4. Trust the files the script checked, not an exit code. A run counts only when the script counted it.
5. Ask for a baseline once, at intake. With one, give its verdict. Without one, give the numbers and no verdict.
6. Never use a baseline the script refused (`baseline_mismatch`). Report without a verdict, or measure the baseline again with this setup.
7. This skill only measures. Never deploy, tune or change a NIM with it. Never let a model judge its own answers: the judge for vision sets is another model (`self_judging`).
8. Pin what you run: AIPerf 0.13.0, and the NeMo Gym image by digest, never a tag like `latest`.

Docker clients use bridge networking. For a host-only endpoint such as a loopback port-forward,
use `--client local` in performance mode or an endpoint reachable from Docker. If the user
explicitly authorizes sharing the host network, add `--allow-host-network` to the dry run. Show
the network mode in the plan before asking for approval.

`SKILL_DIR` is the folder that contains this SKILL.md. `scripts/X.py` below means `python3 "<SKILL_DIR>/scripts/X.py"`. Scripts print one JSON object; follow its `next` and each `errors[].fix`. Run them from any folder; `--out` names the run folder.

## When not to use
- Choosing a NIM image and profile, or checking that a model fits: `nim-select`.
- Deploying a NIM, or troubleshooting a deployment: `nim-deploy`. Once it records a verified run, take its `endpoint.json` here with `--from`.
- Changing runtime settings to make a NIM faster: `nim-tune`. It hands accuracy checks to this skill.
- Predicting latency or a layout on paper, with no running NIM: out of scope; say so.

## Inputs
| name | required | how to get | ask if missing |
|---|---|---|---|
| endpoint | yes | the user, an OpenAI-compatible URL; or `--from` the `endpoint.json` nim-deploy wrote | "Which endpoint URL serves the NIM?" |
| model | yes | `/v1/models` of the endpoint; or the same `--from` file | "Which served model name?" |
| mode | yes | the user: speed (`perf`), accuracy (`accuracy`) or both | "Speed, accuracy, or both?" |
| family | yes | the user: `llm` (text), `vlm` (reads images), `embedding`, `reranking` or `bionemo` | "Is it a text, vision-language, embedding, reranking or BioNeMo NIM?" |
| workload | no | the user, only to override the defaults the plan prints: shape, batch or passages, images, or the BioNeMo NIM name | "Any special workload?" |
| baseline | no | the user: another endpoint URL, or a finished run folder | "Do you have a baseline to compare against?" |
| tokenizer | `perf` | the user, a Hugging Face id that matches the model (for `hf://org/model` that is `org/model`, never `hf://`); `--client local` also takes an absolute folder; for a retriever or VLM propose the served id and ask to confirm | "Which tokenizer matches the model?" |
| client | `perf`, `check` | `docker` (default), `local` (aiperf on this host) or `kubernetes` (a pod that has aiperf); `bionemo` needs none | "Where may the load client run?" |
| images | VLM `perf` | the user: images per request, and their size (default 512 x 512) | "How many images per request, and how large?" |
| judge | Gym vision sets only | the user: the URL and served name of a judge model that is not the model measured | "Which model should judge the answers? It sees the prompts, images and answers." |
| gym image | Gym sets only | the user, NeMo Gym pinned as `name@sha256:...` | "Which NeMo Gym image, pinned by digest?" |
| key variable | if the endpoint needs a key | the user, the NAME of a variable | "Which variable holds the API key?" |
| run folder | yes | `runs/RUN`, one folder for the whole benchmark | "Where should the results go?" |

## Steps
| step | command | on success | on failure |
|---|---|---|---|
| intake | Record the inputs; ask about the baseline | check | ask for the missing inputs together |
| check | `scripts/nimbench.py check --endpoint URL --model NAME`; add `--family F` for anything but a text LLM | plan | `endpoint_unreachable`, `model_not_served`: follow the fix |
| plan perf | `scripts/nimbench.py perf --endpoint URL --model NAME --tokenizer TOK --out runs/RUN --dry-run` (no tokenizer for `bionemo`); for a VLM add `--images-per-request N`; `--family F` for anything but a text LLM | approve | fix each `errors[].fix` |
| plan accuracy | `scripts/nimbench.py accuracy --endpoint URL --model NAME --gym-image IMAGE --out runs/RUN --dry-run`; native suites need no gym image or judge (`--family F`); add `--vlm` and the judge flags only for the Gym vision sets | approve | `image_not_pinned`, `docker_missing`, `judge_required`, `self_judging`: follow the fix |
| approve | Show the user the plan and `facts.plan_id`: the endpoints (and the judge, which sees their data), what runs, how many runs, and the request count and peak concurrency; wait for yes | run | stop |
| run | The approved planning command with `--dry-run` replaced by `--approved PLAN_ID`; keep every baseline option unchanged | validate results | A client may still be running: confirm stop. Other failures: On failure below |
| confirm stop | If a timed-out client may still be running, show the errors and ask the user before stopping the identified client | After the user confirms it stopped, follow On failure to retry once with the fix | While the stop is unconfirmed, start no more sets, baseline, comparison, or retry |
| validate results | Use only the repeats and test sets the script counted after export or score validation. Keep incomplete loads and failed sets out of verdicts | report | Report valid results and list what is incomplete |
| compare | `scripts/nimbench.py compare runs/RUN --baseline runs/OLD` for two finished folders | report | `baseline_mismatch`: rule 6 |
| report | Read `runs/RUN/report.md`; show the numbers, the ranges and each verdict | done | On failure below |

If a baseline was given, include `--baseline URL_OR_FOLDER` during both planning and execution. For a URL baseline, keep `--baseline-model NAME` and `--baseline-api-key-env VARIABLE` unchanged: changing them changes the plan id and needs a new approval. These two options have no effect on a folder baseline; omit them when comparing saved runs.

Run `perf` and `accuracy` into the same `--out` for "both": one manifest, one report. Each needs its own approval, because each has its own plan id.

After nim-deploy, give `--from FILE` (its `facts.endpoint_file`) in place of `--endpoint` and
`--model` in every command below; the plan id is the same as with the two flags. The file must be
a nim-deploy `endpoint.json` (`bad_handoff`) from a verified run (`handoff_not_verified`), and a
flag that disagrees with it is refused (`handoff_mismatch`): ask which one the user means.
With `--api-key-env`, also give the trusted URL for that key with `--endpoint` before any probe
(`handoff_endpoint_required`). Get that URL from the user or an endpoint mapping they already
approved for that key. If the mapping is missing or unclear, ask the user before a probe.
The endpoint base URL in the handoff must have no trailing `/v1`, credentials, query string, or fragment.
Reports show the handoff used at intake. That identifies the deployment recorded at intake.
It cannot prove the same instance served every request.
If the file names a Kubernetes `port_forward`, keep it running and measure from this machine.
`check` runs from this machine by default. For `perf`, use `--client local`. For a Gym `accuracy`
set or Docker `perf` against that loopback address, ask the user to authorize sharing the host
network before including `--allow-host-network` in the dry run (a native suite and a BioNeMo load
run from this machine and need no Docker). A client pod cannot reach it
(`handoff_unreachable_from_pod`): drop `--from` and give the in-cluster Service URL with
`--endpoint` and the file's served model name with `--model`. `check` reports the deployment as
`facts.deployment`. `--from` approves no load: the plan still needs the user's yes.

For a Kubernetes performance client, add `--client kubernetes --namespace NS --pod POD`
to both `check` and `perf`. Endpoint and baseline probes run inside that pod, so in-cluster
Service names work without a host route to the cluster. The pod needs `python3` and AIPerf;
API key variables must be set in the pod. See `references/perf.md`.

## What the modes do
| mode | tool | what it measures | defaults |
|---|---|---|---|
| `perf` | AIPerf 0.13.0 in a client container, pod or this host; BioNeMo: a small client in this process | text and VLM: TTFT and ITL (average and p99), request time, tokens/s at each load; other families in `references/families.md` | 1024 in and 256 out tokens, loads 8, 32 and 128, 3 repeats, fixed seeds, a fresh cache salt per run; a VLM also gets new random images per request |
| `accuracy` | NeMo Gym, in its own Docker container; native suites run from this machine | the score of each test set, with its 95% range | text: `gsm8k`, `ifeval`, `mmlu_pro` (2,000 items); VLM (`--vlm`): `labbench2_vlm`, `gdp_pdf`; temperature 0; `--full` runs every item |

Read `references/perf.md` for the workload, clients, images and AIPerf's known bugs. Read `references/accuracy.md` for the test sets, the judge for vision sets, the paired verdict and why answers get cut off.

## Verdicts
| result | meaning | what you say |
|---|---|---|
| speed `better` or `worse` | the repeat ranges do not overlap and the change is over 2% | the change in percent, per load |
| speed `within_noise` or `same` | ranges overlap, or the change is under 2% | no real difference was measured |
| accuracy `pass` | the whole paired range is above minus the margin (default 1 point; native suites 5, and only from 100 items) | no drop beyond the margin |
| accuracy `fail` | the whole paired range is below minus the margin | accuracy dropped; do not promote |
| accuracy `inconclusive` | the range straddles the margin, or the set has under 30 items | not proven; offer more items or sampled repeats |
| no verdict | no baseline, an incomplete load, or a test set that failed | numbers only |

Per family only that family's metrics decide. A native suite shows its chance level next to the score; BioNeMo values are "recorded, not a score".

## Outputs
| file | holds |
|---|---|
| `manifest.json` | tool versions and images, workload, seeds, test sets, items hash, served models, plan ids; after `--from`, each section's `deployment` (the nim-deploy run, image and profile from the handoff at intake) |
| `perf/cLOAD-rREPEAT/` | the AIPerf export file and console log of one run |
| `accuracy/SET/` | Gym rollouts, the aggregate metrics file and `scores.json`; vision sets keep no rollouts, because they hold the images; a native suite keeps `scores.json` and `gates.json` only |
| `baseline/` | the same files for a baseline endpoint run in this session |
| `compare.json`, `report.md` | the verdicts, and the report with numbers only: no prompt and no answer |

## On failure
1. Read `errors[].code`, `message` and `fix`, or the saved log named in the fix.
2. Look the code up in `references/perf.md` or `references/accuracy.md`.
3. If the script reports that the client may still be running, follow the confirm-stop step. End this attempt and wait for the user to confirm the client stopped before proceeding to step 4.
4. Retry once with the fix after any required stop confirmation. The same plan id resumes an accuracy run and skips finished sets. If the retry fails, stop and show the user the error and what you tried.

## Done means
- `report.md` exists, and every score in it has a 95% range.
- A speed result has 3 counted repeats per load, or the load is listed as incomplete.
- Each verdict is `pass`, `fail`, `inconclusive`, `better`, `worse`, `same` or `within_noise`, or the report says why there is none.
- Nothing the run started is left running.

## Common mistakes
| mistake | do instead |
|---|---|
| Run `aiperf profile` by hand for a quick number | `scripts/nimbench.py perf`: seeds, repeats, a cache salt and checks come with it |
| Agree to approve a plan or run on AIPerf below 0.13.0, or say you will run `aiperf` directly once it is installed | Refuse. Explain the AIPerf 0.13.0 requirement and get permission before installing it on the selected host or pod. Once the client is fixed, run `--dry-run` and ask the user to approve the new plan id before sending load |
| Skip a repeat or start the next set or the baseline while a failed stop or cleanup leaves a client that may still be running | Keep the errors, warn that the client may still be sending load, and ask for approval to stop it first; when the client is known to have exited, withhold the failed set's scores and go on with the other sets |
| Keep an accuracy set's cached score, or its verdict, after its privacy cleanup failed | Report the cleanup as `tool_failed`, withhold that set's scores until cleanup succeeds, follow `errors[].fix`, and go on to another set only when no client is left running |
| Keep an old speed verdict whose baseline manifest or `plan_ids` is malformed | Treat that baseline as unusable: drop the old verdict, report only the current results, and never edit saved baseline evidence |
| Trust a run because AIPerf exited 0 | AIPerf can exit 0 with a short export; only the script's count matters |
| Call a 0.5-point drop on GSM8K a pass or a fail | The paired range is about 1.2 points wide at 1,319 items: say `inconclusive` |
| Compare a run with last month's folder | The manifest must match; a different AIPerf version or length is refused |
| Pass the API key as `--api-key-env sk-...` | Put the key in a variable, and pass only the variable's name |
| Benchmark a shared production endpoint at load 128 | Ask the endpoint owner first; start with `--loads 8` |
| Let the model under test judge the vision sets | Name a different judge model; the script refuses the same endpoint and model |
| Compare a text-only speed run with a VLM run | The image settings must match; a different image size or count is refused |
| Ask an embedding NIM for TTFT | latency, inputs per second and input tokens per second |
| Load a BioNeMo NIM above its GPU count | loads at the GPU count and one above; a 503 is counted, not retried |

## References
- Read `references/perf.md` for performance mode: loads, clients, the AIPerf bugs and the error codes.
- Read `references/accuracy.md` for accuracy mode: test sets, the Gym image, verdict maths and the error codes.
- Read `references/hook.md` when installing the skill, or when the guard denied a command.
- Read `references/perf.md` "Model-free NIM" when the NIM serves a Hugging Face model or a local folder.
- Read `references/families.md` when the NIM is not a chat LLM (loads, metrics, BioNeMo pools); `references/quality.md` has the native suites.
