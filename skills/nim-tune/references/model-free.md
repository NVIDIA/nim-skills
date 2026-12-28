# Tuning a model-free NIM

<!--
SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
SPDX-License-Identifier: CC-BY-4.0 AND Apache-2.0
-->

A model-free NIM (`vllm-model-free-nim`) is one generic LLM container. It serves the checkpoint
named in `NIM_MODEL_PATH` (a Hugging Face id, an NGC model, an object-store path or a folder on
the host) and builds its profiles when it starts. Tune it like any NIM: runtime settings on the
profile it runs, one setting per candidate. This page lists what is different. Public background:
the model-free NIM and the model profiles and selection pages of the NVIDIA NIM LLM documentation.

Scope: the vLLM image on Docker or the NIM Operator. The runner decides from the image
repository's last path segment (`model-free-nim`, with an optional `vllm-` or `sglang-` prefix and
an optional `-experimental` or `-pbN` suffix). `"model_free": true` in the campaign adds an image
whose repository has another name, such as a mirror. Otherwise leave `model_free` out: `false` on
a model-free image is refused (`bad_input`), because it would switch off every check on this page.
A campaign that is not model-free is checked as before.

- SGLang image (`sglang-model-free-nim`): refused (`backend_unsupported`); say so and offer
  `nim-deploy` and `nim-benchmark`.
- Repository `model-free-nim` (stopped at 2.0.13): refused (`model_free_end_of_support`); use
  `vllm-model-free-nim`.
- A hand-off with `tunable: false` (a vision-language checkpoint, SGLang): do not offer tuning.
- LoRA: a campaign cannot change it (`--enable-lora` in a candidate is profile selection). Say so
  and offer `nim-deploy`.

## From `nim-select`'s hand-off to `campaign.json`

Read `~/.cache/nim-select/select.json`, `facts.handoff`. Show the user the mapping before the dry
run.

| campaign.json | from the hand-off |
|---|---|
| `target` | `docker` (a NIM Operator campaign starts from a NIMService that `nim-deploy` made) |
| `docker.image` | `image` |
| `docker.gpus` | `gpu_ids` joined by commas |
| `gpu_budget`, every candidate's `gpus` | `gpu_count` |
| `docker.env.NIM_MODEL_PATH` | `model_source` |
| `docker.env.NIM_SERVED_MODEL_NAME` | `served_model_name` |
| `docker.env.NIM_MODEL_PROFILE` and `model_profile` | `model_profile`: the generated profile NAME, for example `vllm-tp2-pp1`; the same value in both |
| `docker.env.NIM_MAX_MODEL_LEN` | `max_model_len`, only when it is not null (the variable and the `--max-model-len` argument both started on image 2.1.7 with the pin; if the baseline refuses either, report the error and ask) |
| `docker.env_from_host` | the secret names in `credentials` (`HF_TOKEN` for a gated model) |
| `docker.cache_dir` | the user's host folder; required for a remote source |
| `docker.model_dir` | the folder that holds the model, when `model_source_kind` is `local` |
| `model` | `model_source` (the exact `NIM_MODEL_PATH`) |
| `workload.model` | `served_model_name` |
| `workload.tokenizer` | `tokenizer_hint` (a Hugging Face id); when it is null, ask the user for the base model's id: the AIPerf client cannot read a host folder |
| `--gpu-memory-utilization`, `--kv-cache-dtype` in `engine_args` | not mapped: they are knobs a campaign tries |

Without a hand-off, ask for the source, the served name, the GPUs and the profile name (the NIM's
`list-model-profiles` output names them, or `nim-select`).

## Example

A pinned Hugging Face model on two GPUs of this host, then the same with a local folder.

```json
{
  "name": "qwen7b-mf-docker",
  "target": "docker",
  "gpu_budget": 2,
  "baseline": "before",
  "model": "hf://Qwen/Qwen2.5-7B-Instruct",
  "model_profile": "vllm-tp2-pp1",
  "docker": {
    "image": "nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.7",
    "gpus": "0,1",
    "env": {"NIM_MODEL_PATH": "hf://Qwen/Qwen2.5-7B-Instruct",
            "NIM_SERVED_MODEL_NAME": "Qwen/Qwen2.5-7B-Instruct",
            "NIM_MODEL_PROFILE": "vllm-tp2-pp1"},
    "env_from_host": ["HF_TOKEN"],
    "cache_dir": "/data/nim-cache"
  },
  "workload": {"model": "Qwen/Qwen2.5-7B-Instruct", "tokenizer": "Qwen/Qwen2.5-7B-Instruct"},
  "candidates": [
    {"id": "before", "gpus": 2},
    {"id": "seqs128", "gpus": 2, "args": ["--max-num-seqs", "128"], "why": "queueing at load 32"}
  ]
}
```

For a folder, replace the source and the cache: `"model": "/data/models/acme-7b"`,
`"env": {"NIM_MODEL_PATH": "/data/models/acme-7b", ...}`, `"model_dir": "/data/models"` in the
docker block (no `cache_dir`), and set `workload.tokenizer` to the base model's Hugging Face id.

## New campaign fields

| field | meaning |
|---|---|
| `model_free` | `true` marks an image that the image rule above does not recognise (a mirror with another name) as model-free. Otherwise leave it out: the image repository decides, and `false` on a model-free image is refused (`bad_input`) |
| `docker.model_dir` | An absolute host folder, mounted read-only at the same path. `NIM_MODEL_PATH` must be this folder or lie under it. Letters, digits and `. _ + -` only; never a system folder, a home folder itself, `/data`, `/mnt` and the like themselves, or one that holds credentials. The dry run reads the folder (nothing is opened) |
| `docker.allow_cold_start` | `true` accepts one model download per candidate when there is no `cache_dir` |
| `confirm_remote_code` | `true` only after the user said yes in words (see Refused) |

## What the runner checks before anything starts

Each error has a code, a message and a fix; the exit code is 2 unless noted.

| code | when |
|---|---|
| `model_source_missing`, `model_source_invalid` | no `NIM_MODEL_PATH` in `docker.env` (or the base NIMService's `spec.env`); or it breaks the grammar: `hf://ORG/NAME[:REV]`, `ngc://ORG[/TEAM]/NAME:VERSION`, `s3://` or `gs://`, `modelscope://ORG/NAME[:REV]`, or an absolute folder. A bare `org/name`, a relative path, `file://`, `http://`, a query string, `@`, `%`, a space or a credential is invalid |
| `model_source_unreadable` | the base NIMService sets `NIM_MODEL_PATH` with `valueFrom` (or without a value): the runner cannot read it, so it can neither check the source nor compare it with `model`. Write the source as a plain `value` in `spec.env` (`valueFrom` is for a secret such as `HF_TOKEN`) and set `model` to the same string. The approved run refuses it too, and `write_recommended.py` refuses a result whose NIMService ran without a readable `NIM_MODEL_PATH` (exit 3: `model_source_unreadable`, or `model_source_missing` when it has none) |
| `model_source_mismatch` | the campaign's `model` is not the `NIM_MODEL_PATH` of the shared environment (or of the base NIMService's `spec.env`). A result names the model and carries the environment, so both must be the exact same source; `write_recommended.py` refuses the same (exit 3). A campaign with no `model` is not refused here: the writer asks for it (`model_unknown`) |
| `model_source_positional` | a candidate's `args`, or the base manifest's `spec.args`, starts with the model, has a model after `--`, or holds a `scheme://` value anywhere. Put it in `NIM_MODEL_PATH`: a positional model silently beats the variable, and the launch line shows only a temporary folder, so no setting can be proved |
| `served_name_mismatch` | `NIM_SERVED_MODEL_NAME` differs from `workload.model` (the smoke test and AIPerf send `workload.model`). Warning `served_name_unset`: set it, so the name does not depend on the NIM version |
| `parallel_size_mismatch` | the profile NAME parses (`vllm-tp<N>-pp<M>[-feat_lora]`) and N x M differs from a candidate's `gpus`; otherwise the run fails after the pull |
| `profile_selection_in_candidate` | a candidate sets `--tensor-parallel-size`, `-tp`, `--pipeline-parallel-size`, `-pp`, `--enable-lora`, `NIM_TENSOR_PARALLEL_SIZE`, `NIM_PIPELINE_PARALLEL_SIZE`, or a `NIM_MODEL_PROFILE` that differs from the shared one. A candidate may not set a `NIM_MODEL_PATH` that differs from the shared one either (`model_source_invalid`: the model is the constant of the study). A pin that only one candidate carries, when the shared env has none, stays valid measured evidence, but two candidates pinned to different profiles are refused with this code (a pin must equal the baseline's), and each pin is checked against that candidate's GPUs (`parallel_size_mismatch`). A pin whose id does not parse (a 64-hex id) names no layout to check against the GPUs, and another GPU count is another layout: a candidate whose `gpus` differs from the baseline's is refused with this code too, once the profile is pinned (in the shared env, or on the baseline or the candidate). A candidate already refused for its pin or its parallel sizes is not reported again. Without any pin nothing declares a layout: the plan only warns (`model_free_unpinned`) |
| `model_cache_missing` | a remote source and no `docker.cache_dir`: every candidate would download again. Set `cache_dir` (a host folder mounted at `/opt/nim/.cache`) or `allow_cold_start`. This also stops an older model-free campaign that ran without a cache folder: it now needs `allow_cold_start` |
| `local_model_not_mounted`, `model_dir_invalid`, `model_dir_extra_mount` (all exit 2, also when the real path of `model_dir` is the cause) | a folder source outside `docker.model_dir`, or no `model_dir`; an unsafe or malformed `model_dir`; a `-v`, `--volume`, `--mount`, `--volumes-from` or `--tmpfs` in `extra_run_args` (the model folder has `model_dir`, the cache has `cache_dir`) |
| `local_model_missing`, `local_model_no_config`, `local_model_symlink_escape`, `local_model_not_regular`, `local_model_too_large` (dry run, exit 3) | the folder is missing or unreadable; has no `config.json`; holds a link that resolves outside it (a Hugging Face cache `snapshots/` folder mounted alone fails this way; an absolute link that only resolves on the host path is refused too, because the container sees the folder at `docker.model_dir`; tell the user which links to replace with real files, for example with `cp -L` or `huggingface-cli download --local-dir`, let the user do it and repeat the dry run; never change host files yourself); `config.json` is not a regular file; more than 20,000 entries or deeper than 12 levels |
| `backend_unsupported`, `model_free_end_of_support` | the images above |
| `bad_input` | `"model_free": false` on a model-free image: it would skip the source, argument and env checks. Leave `model_free` out (the image repository decides). Every other check still runs on the campaign, so one run lists all the errors |
| `engine_arg_refused`, `env_refused` | see Refused. An unsafe `docker.cache_dir` (a system folder, a credential folder, or a link into one) is refused with exit 2 as `dry_run_failed` |

Warnings (shown in `facts.warnings` of the dry run, never a refusal): `model_free_unpinned` (no
`NIM_MODEL_PROFILE` in the shared env: the NIM picks the profile, and `write_recommended.py` will
refuse the result, `profile_unknown` or `profile_not_pinned`), `served_name_unset`,
`model_cache_not_shared`, `base_args_dropped`. `facts.model_free` shows the source, the profile
layout, the cache, the served name, the unreviewed arguments and variables, and the advised
`--ready-timeout`.

## Refused engine arguments and variables

A flag is read by its name: lower case, `_` as `-`, the text after `=` ignored (an option written with underscores or capital letters is refused on its own, see below). It is refused when
it equals a refused name or abbreviates one with at least 3 letters (`--trust-remote` counts), so
write the full flag. An abbreviation of `--trust-remote-code` is refused even with the confirmation. The same table applies to every candidate's `args` and to the base manifest.

- Arguments: `--model`, `--host`, `--port`, `--served-model-name`, `--api-key`, `--hf-token`,
  `--ssl-*`, `--middleware`, any name that holds `plugin`, `--logits-processors`, `--worker-cls`,
  `--allowed-local-media-path`, `--code-revision`, `--hf-overrides`, `--hf-config-path`,
  `--load-format`, `--config` (it can load every other argument from a file), `--chat-template`,
  `--tokenizer`, `--tokenizer-mode`, `--lora-modules`, `--speculative-config`,
  `--otlp-traces-endpoint`, `--kv-transfer-config`, `--kv-events-config`,
  `--data-parallel-address`, `--master-addr`, `--headless`, `--distributed-executor-backend`,
  `--root-path`. A first argument that is not an option is refused too, and so is any long option that is not in lower case with hyphens (`--max_model_len`, `--Max-Model-Len`: the NIM rejects them; write `--max-model-len`).
- Variables (any case): `NIM_PASSTHROUGH_ARGS`, `HF_ENDPOINT`, `HF_HUB_ENDPOINT`,
  `AWS_ENDPOINT_URL`, `AWS_ENDPOINT_URL_S3`, `MODELSCOPE_ENDPOINT`, `REQUESTS_CA_BUNDLE`,
  `SSL_CERT_FILE`, `SSL_CERT_DIR`, `CURL_CA_BUNDLE`, `PYTHONPATH`, `PYTHONSTARTUP`, `PYTHONHOME`,
  `LD_PRELOAD`, `LD_LIBRARY_PATH`, `VLLM_PLUGINS`, `VLLM_ALLOW_RUNTIME_LORA_UPDATING`,
  `VLLM_USE_MODELSCOPE`, `HF_HOME`, `HF_HUB_CACHE`, `TRANSFORMERS_CACHE`, `NIM_CACHE_PATH`,
  `NIM_REPOSITORY_OVERRIDE`. They send a token to another host, or load code from a folder, or move
  the cache the campaign shares. Never set them yourself; tell the user. The same names are
  refused in `docker.env_from_host`. The content of an `env_file` is never read by the runner: do
  not write one for a model-free run, put every setting in `docker.env`.
- Remote code: `--trust-remote-code` and `NIM_TRUST_CUSTOM_CODE=true` run code from the model
  repository inside a container that holds the user's tokens. They are accepted only with
  `"confirm_remote_code": true` (the user said yes in words) and a source pinned to a 40-hex
  commit (`hf://ORG/NAME:<sha>`); the dry run then says so. `--no-trust-remote-code` is fine.
- Proxy variables (`HTTP_PROXY`, `HTTPS_PROXY`, ...) are accepted and listed as unreviewed, like
  every argument and variable outside the documented set (`--max-model-len`,
  `--gpu-memory-utilization`, `--kv-cache-dtype`, `--max-num-seqs`, `--max-num-batched-tokens`,
  `--enable-prefix-caching`, `--enable-chunked-prefill`, `--dtype`, `--quantization`, the tool and
  reasoning parser options; `NIM_MODEL_PATH`, `NIM_SERVED_MODEL_NAME`, `NIM_MODEL_PROFILE`,
  `NIM_MAX_MODEL_LEN`, `NIM_LOG_LEVEL`, `NIM_HTTP_API_PORT`).

## The profile, the cache and the first start

- The profile of a model-free NIM is a generated name, `vllm-tp<N>-pp<M>` (and `-feat_lora`). It
  is the same for every model and does not carry a hash on 2.1.7. Pin the NAME nim-select handed
  off in the shared env, and the same value as `model_profile`: the result writer needs both. The
  runner never guesses it. A tuned result then carries that NAME, `NIM_MODEL_PATH`,
  `NIM_SERVED_MODEL_NAME` and the tuned `args`; `nim-deploy` reads it with `--from`.
- The NAME together with candidate arguments (`NIM_MODEL_PROFILE` plus `--max-num-seqs`) is what
  the NIM's documentation describes (an argument overrides what the profile sets). It started on
  image 2.1.7: the pin with `--max-model-len 8192` reported the pinned profile and that context.
  If the baseline start rejects the pair, report the error and ask the user; never drop the pin to
  make it start.
- Write every engine flag in lower case with hyphens (`--max-model-len`). The NIM's own argument
  parser is case sensitive and rejects the underscore spelling (`--max_model_len`: unrecognized
  arguments, exit 2), so the runner
  refuses it (`engine_arg_refused`) before anything starts.
- The engine takes a share of each GPU's memory (`--gpu-memory-utilization`, 0.9 by default, 0.92
  seen on one GPU) whatever the model size, and a start fails when less than that is free
  (`Free memory on device cuda:0 (...) on startup is less than desired GPU memory utilization`).
  Use GPUs that nothing else holds: check `nvidia-smi` before the dry run. Lowering the share is a
  different baseline, so ask the user before it goes into every candidate.
- Without `NIM_SERVED_MODEL_NAME` the NIM serves the repository id of an `hf://` source and the
  container path of a local folder; set it, and keep `workload.model` equal to it.
- A candidate may not move the pin. Layout (TP, PP, LoRA) is profile selection: report it as its
  own study, never as tuning. A different `gpus` is a layout change too: every candidate keeps the
  baseline's `gpus` (the untuned NIM's GPUs per replica), whether or not the pinned profile's name
  parses (`profile_selection_in_candidate`).
- The NIM Operator: `targets.render` replaces `spec.args` of the base NIMService with the
  candidate's and keeps `spec.env`, so the model source and the pin must be plain values in
  `spec.env` (the base NIMService that `nim-deploy` makes has them there; a source set with
  `valueFrom` is refused, `model_source_unreadable`). Arguments in the base `spec.args` are
  dropped by every candidate (`base_args_dropped`). A volume the NIMService creates is deleted
  with it, so every candidate downloads the model again (`model_cache_not_shared`): use an
  existing claim (`storage.pvc` with `create: false` and a name) or a NIMCache. The token comes
  from the base manifest's `valueFrom`; the skill never creates a secret.
- The first start downloads the model: an image pull, the weights and the profile build. It can
  pass the default `--ready-timeout 2700` for a large model. For a remote source the dry run
  advises `--ready-timeout 3600`; use the same value in the dry run and the run (the plan id
  covers it). With a shared `cache_dir` only the baseline pays. To warm the cache alone, run the
  baseline with `--max-candidates 1`.
- A local folder: mounted read-only at its own path. The NIM image's default user may not read a
  folder that only your account can read: set `docker.user` (for example `"1000:0"`), or ask the
  user to make the files readable (tell the user which files; never change permissions or copy
  files yourself, and repeat the dry run after the user has). The container can read everything under `model_dir`, so name the model's own
  folder or its parent, never a folder that holds more. On a remote host (`docker.ssh`) the dry run
  tests only that the folder and `config.json` exist; the link and size checks need the folder on
  this machine.

## Not done here

- The profile the NIM chose is not read back from `/v1/metadata`; the pin is the evidence.
- `/v1/models` is not read before the smoke test; keep `NIM_SERVED_MODEL_NAME` equal to
  `workload.model`.
- A local tokenizer folder for AIPerf: `workload.tokenizer` is a Hugging Face id.
- `s3://`, `gs://` and `modelscope://` sources need credentials that `nim-deploy` cannot pass: a
  campaign can run on them, but the result cannot be deployed by `nim-deploy`.
- SGLang and LoRA campaigns.
