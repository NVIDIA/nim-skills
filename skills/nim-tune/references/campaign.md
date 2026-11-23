# Campaign file

<!--
SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
SPDX-License-Identifier: CC-BY-4.0 AND Apache-2.0
-->

`scripts/run_campaign.py` reads one JSON file that describes a whole measured series: where to
deploy, what to measure, the latency target, and the candidates. Paths are relative to the file.
Keep the file in the run folder and run from there with `--out .`.

## Fields

| field | required | meaning |
|---|---|---|
| `name` | yes | Campaign id; labels every NIMService or container it creates (`nim-tune/campaign`) |
| `target` | no | `nim-operator` (default) or `docker` |
| `context`, `namespace` | `nim-operator` | The kube context and namespace the user authorized |
| `node` | no | Node name; candidates are pinned to it (`nodeSelector`) and one scheduled elsewhere fails; GPU allocation is recorded at the start and end |
| `gpu_budget` | yes | Total GPUs the user authorized; a candidate above it is rejected |
| `base_manifest` | `nim-operator` | A working NIMService (YAML or JSON): image, pull secrets, auth secret, model env, storage, probes, node selector. Secrets are referenced, never created |
| `client_manifest` | `nim-operator` | CPU-only pod on the same node with `aiperf==0.13.0` installed, kept alive with `sleep infinity`; reused if it already runs |
| `docker` | `docker` | The Docker target, below |
| `name_prefix` | no | NIMService or container name is `PREFIX-ID` (default `nimtune`); include the user's name |
| `model` | for the result file | The NIM model as nim-select names it (`facts.handoff.model`), not the served name. Read by `scripts/write_recommended.py` only |
| `model_profile` | for the result file | The profile id the NIM was measured on (`facts.handoff.model_profile`). Required together with the pin: `NIM_MODEL_PROFILE` in `docker.env` (or `spec.env` of the base manifest) with the same id, so the measured NIM really ran that profile; the runner does not use `model_profile` itself. `write_recommended.py` refuses an unpinned NIM (`profile_not_pinned`) and never guesses it |
| `image_digest` | for the result file | `sha256:...` of the measured image. Docker does not report a pullable digest: take it from `docker image inspect --format '{{index .RepoDigests 0}}' IMAGE`. On the NIM Operator the pod's `imageID` is used when it has one |
| `gpu_name` | for the result file | The GPU model the campaign ran on, as `nvidia-smi --query-gpu=name --format=csv,noheader` prints it (or nim-select `facts.handoff.gpu_name`), for example `NVIDIA H100 NVL`. A non-empty string. `write_recommended.py` copies it into the result so nim-deploy can refuse a result tuned on other hardware. When absent the result has `gpu_name: null` and a warning, and nim-deploy asks the user before using it |
| `baseline` | yes | Candidate id of the untuned or current-best NIM |
| `workload.model`, `workload.tokenizer` | yes | Served model name and the Hugging Face tokenizer id |
| `workload.isl`, `workload.osl` | no | Input and output tokens (default 1024 and 256) |
| `workload.concurrency` | no | Fixed loads measured for every candidate (default 8, 32, 128) |
| `workload.repeats` | no | Repeats per load, at least 3 (default 3); seed is 100 x load + repeat |
| `workload.dataset` | no | `{"file": PATH, "type": "multi_turn"}`: a real-text AIPerf JSONL written by `scripts/prep_dataset.py`, relative to the campaign file. The runner copies it into the client pod once (checked by SHA-256) and records the hash in every manifest, so runs on other data are never compared. Required for speculative decoding |
| `workload.extra_inputs` | no | Passed to AIPerf `--extra-inputs`. Default `ignore_eos:true` for synthetic prompts (every request returns exactly `osl` tokens); `temperature:0.0` with a dataset (greedy, so every candidate generates the same tokens and each turn keeps its real length) |
| `workload.dataset_args` | no | Extra AIPerf dataset arguments; without `workload.dataset` they replace the synthetic `--isl/--osl` (check names with `aiperf profile --help`) |
| `workload.cache_salt` | no | A fresh `cache_salt` per run (default true); dropped automatically if the server rejects it |
| `sla.metric`, `sla.max_ms` | no | Latency target, e.g. `ttft_p99` at most 1000 ms. A load passes only when its worst repeat meets it and no request failed |
| `sla.search` | no | `{start, max, resolution_pct}`: per candidate, find the highest concurrency that meets the target (defaults 8, 512, 10) |
| `candidates[]` | yes | `id` (`[a-z0-9-]`), `gpus` per replica, `replicas`, `args` (engine arguments, replaces the base list), `env` (added or overriding variables), `why` (the hypothesis and evidence), `engagement_pattern` (a regex for the startup log, required when only `env` changes something the launch line cannot show, such as a `NIM_*` variable) |

## Docker

With `"target": "docker"`, each candidate is one container on one GPU host, and AIPerf runs in a
client container (`PREFIX-aiperf`, `python:3.12-slim` with `aiperf`, `sleep infinity`) on a Docker
network (`PREFIX-net`) with them, so it reaches each NIM by name on port 8000. Every candidate has
one replica; its `gpus` are the first of `docker.gpus`.

| `docker` field | required | meaning |
|---|---|---|
| `image` | yes | The NIM image with its tag |
| `gpus` | yes | GPU indices the user authorized, e.g. `"0,1,2,3"` (`--gpus "device=..."`) |
| `env` | no | Non-secret variables, e.g. `{"NIM_MODEL_PATH": "hf://Qwen/Qwen2.5-7B-Instruct", "NIM_SERVED_MODEL_NAME": "qwen7b"}` |
| `env_from_host` | no | Secret names passed as `-e NAME`, so the value comes from the host's environment, e.g. `["NGC_API_KEY", "HF_TOKEN"]` |
| `env_file` | no | An env file on the host (`--env-file`), for secrets the ssh session's environment lacks; `~/` is the host's home. The dry run checks that it exists |
| `client_env_from_host` | no | Names passed to the client container (default `["HF_TOKEN"]`, for gated tokenizers) |
| `cache_dir` | no | Host folder mounted at `/opt/nim/.cache`, so each candidate reuses the downloaded model; `~/` is the host's home, and the dry run checks it exists |
| `shm_size`, `user`, `extra_run_args` | no | `--shm-size` (default `16g`), `-u` (e.g. `"1000:0"` for cache permissions), more `docker run` arguments |
| `ssh`, `sudo` | no | `user@host` to run every Docker command on a remote GPU host over ssh; `sudo` when that host needs it |
| `client_image`, `aiperf_version`, `network` | no | Defaults `python:3.12-slim`, `0.13.0`, `PREFIX-net` |

```json
{
  "name": "qwen7b-h100-docker",
  "target": "docker",
  "gpu_budget": 2,
  "name_prefix": "nimtune-alice",
  "baseline": "before",
  "docker": {
    "image": "nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.4",
    "gpus": "2,3",
    "ssh": "alice@gpu-host-01",
    "env": {"NIM_MODEL_PATH": "hf://Qwen/Qwen2.5-7B-Instruct", "NIM_SERVED_MODEL_NAME": "qwen7b"},
    "env_from_host": ["NGC_API_KEY", "HF_TOKEN"],
    "cache_dir": "~/nim-cache",
    "user": "1000:0"
  },
  "workload": {"model": "qwen7b", "tokenizer": "Qwen/Qwen2.5-7B-Instruct",
               "concurrency": [8, 32], "repeats": 3},
  "candidates": [
    {"id": "before", "gpus": 2},
    {"id": "mnt4096", "gpus": 2, "args": ["--max-num-batched-tokens", "4096"]}
  ]
}
```

## Example

Phase 1 runtime tuning of Qwen2.5-7B on NIM 2.1.4, keeping the untuned NIM's profile (TP4 on 4
GPUs). Every candidate changes one engine setting:

```json
{
  "name": "qwen7b-h200-rt1",
  "context": "my-cluster",
  "namespace": "nim-tuning",
  "node": "gpu-node-01",
  "gpu_budget": 4,
  "base_manifest": "nimservice.base.yaml",
  "client_manifest": "aiperf-client.yaml",
  "name_prefix": "nimtune-alice",
  "baseline": "before",
  "workload": {"model": "qwen7b", "tokenizer": "Qwen/Qwen2.5-7B-Instruct",
               "isl": 1024, "osl": 256, "concurrency": [8, 32, 128], "repeats": 3},
  "sla": {"metric": "ttft_p99", "max_ms": 1000,
          "search": {"start": 8, "max": 512, "resolution_pct": 10}},
  "candidates": [
    {"id": "before", "gpus": 4, "args": [], "why": "untuned NIM, its own profile"},
    {"id": "mnt4096", "gpus": 4, "args": ["--max-num-batched-tokens", "4096"],
     "why": "smaller step budget: less prefill per step, lower ITL under load"},
    {"id": "mnt16384", "gpus": 4, "args": ["--max-num-batched-tokens", "16384"],
     "why": "larger step budget: prefill drains faster, lower TTFT under load"},
    {"id": "seqs64", "gpus": 4, "args": ["--max-num-seqs", "64"],
     "why": "cap the batch near the target load to protect latency"},
    {"id": "kvfp8", "gpus": 4, "args": ["--kv-cache-dtype", "fp8"],
     "why": "halve KV bandwidth in decode; needs an accuracy check"}
  ]
}
```

## What a run writes

| path | holds |
|---|---|
| `OUT/campaign_state.json` | Status per candidate (`measured`, `failed` with `kind` config or intermittent, `pruned` or `rejected` before deploy, `stopped`), `needs_accuracy_check`, attempts, engagement, counters, SLA search, stop condition, active time |
| `OUT/campaign.log` | Progress log |
| `OUT/engine_flags.txt` | `vllm serve --help=all` from the baseline pod (or `--engine-flags FILE`); later candidates are checked against it |
| `OUT/ID/deploy.json` | The exact NIMService or `docker run` arguments used (no secret values) |
| `OUT/ID/POD.startup.log`, `POD.failure.log` | Engine logs, kept before removal |
| `OUT/ID/cC-rR/aiperf.log`, `profile_export_aiperf.csv` | AIPerf console log (always) and CSV (when read back) |
| `OUT/ID/manifest.json` | Workload, AIPerf version, node, client and candidate; `compare_aiperf.py` refuses to compare cases whose measurement setup differs |
| `OUT/final/before_after.md` | The before-and-after table, best case per load and the highest load within the target |

A rerun with the same `--out` resumes: finished runs are skipped, a candidate that failed on its
configuration is not retried, and active time keeps counting toward `--max-hours`.

## Running on a shared cluster

Lessons from the first campaigns on a busy shared cluster (about 3,400 pods in the namespace, October 2026):

- **Slow API.** Listing every pod in a busy namespace took 1 to 2 minutes and could time out. The
  runner lists only the candidate's pods (`-l app=NAME`, the NIM Operator's label), which takes
  about 1 second. Expect the first `kubectl` calls of a run to be slow anyway.
- **An empty pod list never passes.** If the runner sees fewer pods than replicas after the
  Deployment reports ready, it fails the candidate as intermittent (retried once) rather than
  skipping the engagement check.
- **Start it once, supervised, from the campaign folder.** `nohup python3 SKILL_DIR/scripts/run_campaign.py
  campaign.json --out . --max-hours H --approved PLAN_ID --supervise >> campaign.nohup.log 2>&1 &`.
  Paths in the campaign file are relative to the file itself. Add `--keep-awake` on a laptop
  (`caffeinate` on macOS, `systemd-inhibit` on Linux). `--supervise` is not part of the plan id.
- **Transient stops resume by themselves.** A lost VPN or API server ended a campaign with
  `kubectl_failed` after about 40 minutes of retries, and another ended with `client_lost`; each
  needed a person to rerun it. Under `--supervise` the runner waits until the target answers
  (`kubectl get --raw /version`, or `docker version`) and reruns the same approved command, up to
  `--max-resumes` times, and gives up with `target_unreachable` after `--max-wait-hours` (default 4)
  without an answer. A failed baseline, a refused plan, `resume_mismatch`, the same unexpected
  error twice in a row and an attempt killed by a signal (out of memory, or `kill`) stay final.
  A target that does not answer at the start is a setup problem (context, CLI, network): the
  supervisor stops at once with `target_unreachable` instead of waiting.
- **One runner per folder.** Two runners started on the same folder by mistake stopped each
  other's AIPerf in the shared client pod and wrote the same state files. A live run now holds
  `OUT/.run_campaign.lock` (process id, host, plan id); a second one is refused with
  `already_running`. The supervisor holds the lock between attempts. The claim is an OS file
  lock (`flock`): it is released when its process ends, so a crashed runner, a reboot or a
  reused process id never blocks a rerun, and two runners started at once cannot both win.
  A lock file written on another host (a shared folder) is never taken over.
- **Restart to change code.** A running campaign keeps the script version it started with. Stop
  it with `kill PID` (for a supervised run, the supervisor's PID: it stops its attempt, frees the
  folder and reports `stopped`) and rerun the same command: finished runs stay, a run cut off mid-benchmark
  is measured again (its AIPerf, still running in the client pod, is stopped first: one load
  generator at a time), and a NIMService labelled with this campaign is reused, not redeployed.
- **The client pod.** The runner removes the client pod only if it created it, and records that
  in `campaign_state.json` so a resumed run still removes it. A client pod that already existed
  (or one created by a campaign started before that record existed) is left running; ask the
  user before deleting it.
- **Keep the client alive for the whole campaign.** Its command must be `sleep infinity`, never a
  fixed sleep: a 6-hour sleep ended in the middle of the first runtime campaign. The runner checks
  the client before each smoke test and benchmark; when it has stopped, the runner removes the
  candidate being measured, leaves it pending (not failed) and ends with `client_lost`. Delete the
  finished client pod (ask first if the campaign did not create it), then rerun the same command:
  finished runs are kept and only the interrupted runs are measured again.
- **A dropped exec stream.** The API server reset `kubectl exec` streams several times a day, often
  just as AIPerf finished. The runner therefore starts AIPerf detached in the client pod and polls
  for its exit code and console output, so a dropped stream never loses or repeats a run.
- **A terminating client still reads as Running.** A campaign that ends removes the client it
  created; deletion takes a while, and a campaign started right after must not reuse that pod.
  The runner treats a pod with a deletion timestamp as gone and waits for it before creating one.
- **Rerunning repairs gaps.** A rerun measures again any run that failed twice in a measured
  candidate (it is redeployed for that), and re-checks the stop gates instead of keeping the last
  run's stop condition.
- **A kubectl error is not an answer.** Reads are retried for about a minute; only NotFound means
  gone. If the API server stays unreachable the campaign stops with `kubectl_failed`, leaves the
  candidate running (listed in `left_running`) and a rerun picks it up.
- **The baseline comes first and must succeed.** If the untuned NIM is not measured, the campaign
  stops there: nothing else could be compared. A failed, stopped or partly measured candidate is
  left out of the comparison, so it can never be recommended. A load where requests failed
  (overload, common for an untuned NIM at the top load) is listed in `overloaded_runs` and is not
  "missing": the case stays in the comparison, which reports that run as `run_had_request_errors`.
- **A run counts only when every request succeeded.** A run with failed requests is not counted
  and is measured again on a rerun.
- **Approve the exact plan.** `--dry-run` prints `plan_id`, a hash of the campaign file and of
  every local file it deploys or sends (base and client manifests, dataset), and of the options
  that decide what runs: `--only`, `--max-candidates`, `--max-hours`, `--max-consecutive-failures`,
  `--ready-timeout`. A live run needs `--approved PLAN_ID` and the same options as the dry run;
  if any of them changed after the review, it is refused (`not_approved`).
  The run reads each file once, so the bytes it hashed are the bytes it deploys. Refused before
  any GPU time too: wrong field types, `sla.search` values that are not whole numbers with
  `1 <= start <= max` and `0 < resolution_pct < 100`, an `env_from_host` entry that is not a
  variable name (`NAME=value` is `literal_secret`), an invalid
  `engagement_pattern` regex, a `docker.ssh` value that is not `user@host` or starts with `-`, `docker.extra_run_args`
  that set what the runner owns (`--gpus`, `--rm`, `--network`, `--name`, `--label`, `-e`, `--device`, `--cap-add`, `--privileged`, also in the attached form
  `-eNAME=x`) or carry a credential (`literal_secret`), and
  `docker.sudo` with `env_from_host` (`sudo` resets the environment, so the NIM would start without
  its key): with `sudo`, put secrets in `docker.env_file`.
- **Containers carry their settings.** Each Docker candidate is labelled with a hash of its exact
  `docker run` line; a labelled container from an older run with other settings is recreated, never
  measured. AIPerf's process id is kept per campaign, so two campaigns sharing a client never stop
  each other's runs.
- **Secrets by reference only.** A candidate `env` entry, `docker.env` entry or argument that
  looks like a credential (`*_KEY`, `*_TOKEN`, `--api-key X`) is refused (`literal_secret`): it
  would sit in the NIMService spec or on a `docker run` command line. Use a `valueFrom` secret in
  the base manifest, `docker.env_from_host` or `docker.env_file`. Everything the runner writes
  (results, logs, state, its output) also passes a scrubber, before and after JSON encoding, that
  masks the values of
  credential-named variables in its environment, known token shapes and secret flags.
- **A rerun only resumes the same campaign.** Each candidate's fingerprint (its settings, the
  workload and the deploy spec) is kept with its results; if it changed, the rerun stops with
  `resume_mismatch` instead of mixing old and new results. Use a new folder for a changed campaign.
- **Unexpected errors.** `kubectl exec` output can end mid-character; the runner decodes it
  leniently. Any other unexpected error ends with a `crashed` JSON result (never a traceback)
  that lists what is still running in `left_running`, including a candidate or client that could
  not be removed; rerun the same command to resume. A failed
  AIPerf attempt's log is kept as `aiperf.attempt1.log` next to the retry.
- **Progress.** `campaign.log` shows each candidate, readiness, every run and the search result.
  `campaign_state.json` is written once the client is ready, then after every engagement check,
  load and candidate.

## The result file

`scripts/write_recommended.py campaign.json --out .` writes `final/recommended_config.json` from the
final campaign (the untuned NIM and the winner, back to back). The winner is the case
`compare_aiperf.py` recommends; it is promoted only when it is `better` than the untuned NIM on the
target metric or tokens/s, never `worse` on the target metric, fully measured, engaged, and
accuracy-checked when `needs_accuracy_check`. Otherwise `baseline_won` is true and `args` is `[]`. `env` always describes what was measured: the
shared base env (`docker.env`; on the NIM Operator the whole `spec.env` that was deployed) plus the
winner's own `env`; for a baseline win that is the base env alone, so settings such as
`NIM_MAX_MODEL_LEN` are not dropped. `baseline_won` with a non-empty `env` still means no tuned
change. Secrets stay names in `env_from_host`, never values. Image, env and secret names come from what was deployed (`docker` block, or the saved
`ID/deploy.json` on the NIM Operator). `gpu_name` comes from `campaign.json` (null with a warning when absent). It is checked against `recommended-config.schema.json`
before it is written, and refuses with a fix when the model, profile or image digest is unknown
(`--allow-unpinned-image` writes a null digest).

For Docker, every measured container must support the configured repository's digest. Mixed
evidence (some containers have a matching digest and others do not) is refused with
`image_digest_unavailable`, even with `--allow-unpinned-image`. That flag still permits a null
digest when none of the measured images has a matching pullable digest; it never copies a pin
from only part of the measurement.

The runner records each candidate's deployed settings (`gpus`, `replicas`, `args`, `env` and, for
Docker, `image`, `docker.env`, `env_from_host`, `env_file`) as `measured` in `campaign_state.json`.
The writer refuses with `campaign_changed` when `campaign.json` differs from that record (it names
the settings), and with `measured_config_unrecorded` when the record is missing. Restore the file,
or measure again in a new `--out` folder; the result is never written from edited settings.

A `docker.env_file` is refused (`env_file_unrecorded`): the writer never reads secret values, so it
cannot know which settings or secrets the file gave the measured NIM, and the result could differ
from what was measured. Move the non-secret settings into `docker.env` and the secret names into
`docker.env_from_host`, then measure again. With `docker.sudo` the names cannot be passed by
`env_from_host`; if the file holds only secrets (such as `HF_TOKEN`), pass
`--env-file-secrets-only`: the result is written with a warning that the file's contents are not
recorded and the deploy must get those secrets another way.

`recommended-config.schema.json` here is the producer's canonical copy. nim-deploy (MR !26) holds the
consumer copy, named tune-result there. Once both are merged, add a test that the two
files are equal.
