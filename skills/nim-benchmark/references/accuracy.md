# Accuracy mode

<!--
SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
SPDX-License-Identifier: CC-BY-4.0 AND Apache-2.0
-->

Read this for `scripts/nimbench.py accuracy`: the test sets, the Gym image, and how a verdict is made.

## What a run does
For each test set the script runs `gym eval run --benchmark SET` in a NeMo Gym container. NeMo Gym
needs Python 3.13.14 or newer, so it never runs on this host. Gym turns its requests into chat
completions, which a NIM serves. The script then reads the rollout lines and the aggregate metrics
file, checks them, and scores the set.

| setting | default |
|---|---|
| test sets | `gsm8k`, `ifeval`, `mmlu_pro` (`--sets`) |
| items | every item; `mmlu_pro` is cut to 2,000. `--limit N` sets all, `--full` removes every cut |
| sampling | `--temperature 0`, `--max-tokens 4096`, `--repeats 1` answer per item |
| image | `--gym-image IMAGE`, using the local ID from `gym-build` or a trusted registry digest |

Gym marks these test sets experimental.

## Get the Gym image

Install and start Docker with Buildx. From the skill directory, run this setup command once:

```bash
python3 scripts/nimbench.py gym-build
```

The command uses the pinned NeMo Gym v0.7.0 release's `docker/Dockerfile` and loads the image
into the active Docker context. Allow time and disk space for the CUDA base image and its
dependencies. The builder needs access to GitHub, NGC and the package sources used by the
Dockerfile. No requests go to the NIM during setup.
[Pinned NeMo Gym source](https://github.com/NVIDIA-NeMo/Gym/tree/1f8afc71d45fac14872d86fe300374afa2001e7a)

On Apple Silicon, use `gym-build --platform linux/arm64` with Docker Desktop. The upstream
Dockerfile and its CUDA base support Linux arm64 and amd64. The image runs in Docker's Linux
environment and sends requests to the NIM endpoint. If the build or its dependencies fail on
Apple Silicon, use a Linux amd64 host that can reach the endpoint and build with
`--platform linux/amd64`.

Copy the full value from `facts.gym_image` into the accuracy command. Use the same Docker
context for setup and measurement:

```bash
python3 scripts/nimbench.py accuracy --endpoint https://nim.example.com/v1 \
  --model MODEL --gym-image IMAGE_ID --out runs/example --dry-run
```

The local value is a Docker image ID of the form `sha256:<64 hex>`. The runner verifies that
this ID exists in Docker and runs it with pulling disabled. For a shared build, use the
trusted registry image as `name@sha256:<64 hex>` instead. Moving tags, shortened IDs and bare hex
values are refused. Use an image you trust with your keys and test data. The endpoint key
goes in as `+policy_api_key=${oc.env:NAME}`, with the variable name passed on the command line.

## Connect to the endpoint

The container uses Docker bridge networking. The model, baseline and judge endpoints must be
reachable from that network. For a host-only endpoint, use a reachable URL or ask the user to
authorize `--allow-host-network` before planning. The dry-run plan records the network mode.

For a localhost port-forward on Docker Desktop 4.34 or later, sign in to Docker Desktop.
Go to **Settings → Resources → Network**, select **Enable host networking**, and choose
**Apply and restart**. Keep the port-forward running and include the authorized
`--allow-host-network` flag in the dry run and the approved run. Where host networking is
unavailable, give Gym an endpoint reachable from the Docker bridge network.
[Docker Desktop setup](https://docs.docker.com/engine/network/drivers/host/#docker-desktop)

## Vision-language models
`--vlm` makes the default test sets the vision ones. Gym 0.7.0 has two that fit a single question
and answer:

| test set | what it asks | notes |
|---|---|---|
| `labbench2_vlm` | scientific figure, table and protocol questions | data licence CC-BY-SA-4.0 |
| `gdp_pdf` | professional reasoning over PDFs, a pass rate over criteria | scores are partial credit |

Both are graded by an **LLM judge**: a second model that sees the prompts, the images and the answers.
So you must name it with `--judge-endpoint`, `--judge-model` and, for a key, `--judge-api-key-env`.
It is part of the plan, and the approval covers it.

- The judge must not be a model being measured. The same endpoint and model as the candidate or the
  baseline is refused (`self_judging`). One judge grades both sides, and it is in the manifest, so a
  baseline with another judge is refused.
- The judge's endpoint is checked before any load. Check where its data goes: Gym's own default judge for
  these sets is an outside service, which is why the skill makes you name one.
- Vision sets keep no rollouts: they hold the images. `scores.json` keeps the rewards.
- Not supported: `hle_diamond` (Gym lets the model under test judge itself, which is unfair between
  endpoints) and the agent sets such as `osworld` (many steps, no single answer).
- These sets are far from the usual VLM benchmarks (MMMU, ChartQA, DocVQA), which Gym 0.7.0 does not
  have. Say so when you report a vision score.

## What counts
- The rollout count must match the aggregate file: `task_count` tasks times `--repeats`.
- At most 5% of answers may hit the output token limit. More makes the score invalid
  (`answers_truncated`): a reasoning model needs a larger `--max-tokens`.
- A set that already finished under the same plan id is skipped on a rerun.
- A failed set is listed. Other sets can still run after ordinary scoring or cleanup failures.
  With a baseline, a set that has no `scores.json` on either side (or only one left by an
  earlier plan) gets `no verdict`.

### Confirm a timed-out client stopped
1. If the script reports that the Gym container may still be running, keep both the timeout
   and stop errors. Use the container named in the script's structured error and check that it
   belongs to the approved run before asking to stop it. If the identity is unclear, ask the user
   for the run evidence or check the container with read-only Docker metadata.
2. Ask the user for approval before issuing a command to stop that container.
3. Wait for the user to confirm it stopped before any retry, additional set, baseline, or
   comparison. An unconfirmed stop ends the current workflow.

## The score and the verdict
- One score is the share of items answered right, with its 95% range: Wilson for right-or-wrong
  rewards, a normal range for partial credit. GSM8K (1,319 items) at 90% has a range of about ±1.6.
- With a baseline, both sides answer the same items. The verdict uses the paired difference
  (candidate minus baseline, in points) and its 95% range:

| the whole range is | verdict |
|---|---|
| above minus the margin (default 1.0, `--margin`) | `pass` |
| below minus the margin | `fail` |
| on both sides of it | `inconclusive`: not proven |

- Under 30 paired items (`MIN_VERDICT_ITEMS` in `scripts/nb_stats.py`, for example `--limit 10`)
  the verdict is always `inconclusive`: the normal range needs about 30 items to hold.
- When every item moved by the same amount (often: both sides gave the same answers), the spread is
  zero and proves nothing. The range is then the difference ± 300 / items points (the rule of
  three): ±10 at 30 items, ±0.3 at 1,000.
- `--margin` changes the verdict, so it is part of the plan id: a new margin needs a new approval.

- At 1,319 items the paired range is about ±1.2 points, wider than a 1-point margin. Expect
  `inconclusive` for small drops. More items, or `--repeats 4` with `--temperature 0.7`, narrows it.
  Repeats at temperature 0 give the same answers and add nothing.

## Errors
| code | exit | fix |
|---|---|---|
| `bad_handoff` | 2 | `--from` names a file that is not a nim-deploy `endpoint.json`; pass `facts.endpoint_file` from `nimdeploy.py record RUN --result ok` |
| `handoff_not_verified` | 3 | the deploy run did not pass its checks; finish nim-deploy's verify step first |
| `handoff_mismatch` | 3 | `--endpoint` or `--model` disagrees with the `--from` file; ask the user which one they mean |
| `handoff_endpoint_required` | 2 | `--from` with `--api-key-env` requires the trusted URL for that key in `--endpoint` |
| `image_not_pinned` | 2 | use `facts.gym_image` from `gym-build` or a trusted `name@sha256:<64 hex>` |
| `judge_required`, `self_judging` | 2 | name a judge model that is not a model measured |
| `docker_missing` | 3 | install Docker |
| `gym_image_missing` | 3 | check that Docker is running and uses the same context as `gym-build`; if needed, build again and replan with the emitted ID |
| `gym_build_failed` | 4 | follow `errors[].fix`; check the builder and any Docker error on stderr |
| `endpoint_unreachable`, `model_not_served` | 3 | check the URL and the served names |
| `tool_failed` | 4 | follow `errors[].fix`: restore output-folder access after cleanup failure, check the Docker client after startup failure, or read a saved log when named; if a client may still be running, ask the user for approval before stopping it and rerun only after the user confirms it has stopped |
| `answers_truncated` | 4 | raise `--max-tokens`, then run again |
| `literal_secret`, `bad_input` | 2 | a key goes in a variable; fix the flag |
| `not_approved` | 5 | run `--dry-run` again and ask the user |
| `baseline_mismatch` | 5 | the images, sets, items, temperature or token limit differ |

Cleanup failures keep any earlier timeout or scoring error. The failed set has no successful
score, and comparisons require it to appear in the run's successful-set summary. Scores are
saved only after vision rollout cleanup succeeds; cached vision scores must pass that cleanup
again before reuse. Other sets continue after ordinary scoring or cleanup failures. If the
Gym container cannot be confirmed stopped after a timeout, further sets and the baseline do
not run until it is stopped.
