# Performance mode

<!--
SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
SPDX-License-Identifier: CC-BY-4.0 AND Apache-2.0
-->

Read this for `scripts/nimbench.py perf`: what it sends, where AIPerf runs, what can go wrong.
The numbers below are for a text model. An embedding, reranking, vision-language or BioNeMo NIM has
its own loads and metrics: read `references/families.md`, and pass `--family`.

## What a run does
For every load (concurrency) and every repeat, the script starts AIPerf 0.13.0 once, against the
endpoint, with a fixed seed, and reads the export file `profile_export_aiperf.json` it wrote.

| setting | value |
|---|---|
| input and output tokens | `--isl 1024`, `--osl 256`, output length fixed (`ignore_eos`) |
| loads | `--loads 8,32,128` |
| repeats | `--repeats 3`; fewer is refused |
| requests per run | 10 per concurrent slot, at least 40 |
| seed | 100 x load + repeat, so every run is repeatable and different from the others |
| cache salt | a new random value per run, so no run reuses another run's cached prompts |
| images | none for a text model; `--images-per-request N` for a VLM (default 1 with `--family vlm`) |
| family | `--family llm` (default), `vlm`, `embedding`, `reranking`, `bionemo`: the family decides the endpoint type, loads and numbers |

## Endpoint checks in Kubernetes
With `--client kubernetes --namespace NS --pod POD`, endpoint checks run through
`kubectl exec` in that client pod. Use a URL the pod can reach, such as an in-cluster Service
name. The host only needs access to the Kubernetes API. The pod needs `python3` and AIPerf.
Baseline endpoint checks and the model lists saved in both manifests use the same pod.
`--api-key-env` and `--baseline-api-key-env` name variables inside the pod for these checks,
just as they do for AIPerf; their values are not copied from the host.
The key is sent only to the endpoint URL itself: a redirect is followed without it, so it never
reaches another origin or a plain `http` URL.

`check` and the preconditions first look at the pod: it must exist (`client_pod_not_found`), be
`Running` (`client_pod_not_running`, with the phase) and `aiperf --version` must run in it
(`client_missing`: aiperf not installed, kubectl exec refused, or aiperf failing). With this client the `aiperf` fact is the
pod's result and `aiperf_in` says so; it is not about this machine. A request that fails inside the
pod is reported with its type and a short reason (`URLError: Name or service not known`); a pod
that cannot run python3 is `client_missing`, never a bad URL.

For a check without load, use the same client flags:

```bash
python3 scripts/nimbench.py check --endpoint http://my-nim.nim:8000/v1 \
  --model qwen/qwen3.5-122b-a10b --client kubernetes \
  --namespace nim --pod bench-client
```

Local and Docker clients keep host-side endpoint checks. Accuracy mode uses Docker;
its endpoint, baseline and judge URLs must remain reachable from that setup.

## Vision-language models
`--images-per-request N` sends N synthetic images with every request. `--image-width` and
`--image-height` default to 512, `--image-format` to `jpeg`. The images are random noise that AIPerf
makes on the fly (`--image-source noise`), a new one per request, so a server's image cache cannot
make a repeated image look fast.

- Image size and count change the result a lot: encoding the image dominates TTFT, and every image adds
  prompt tokens. Always say them with the numbers; two runs with different images are refused.
- Images use more memory per request. If the default loads 8, 32 and 128 fail on a VLM, lower them
  with `--loads`.
- Noise images measure speed, not quality. Use accuracy mode for what the model sees correctly.
- `--isl` still counts the text tokens only.

## Where AIPerf runs
| `--client` | what it does | needs |
|---|---|---|
| `docker` (default) | `docker run` of `--client-image` (default `python:3.12-slim`) with AIPerf 0.13.0 installed at start, on the Docker bridge network, results in the run folder | Docker on this host and an endpoint reachable from its bridge network. Ask before using `--allow-host-network` |
| `local` | runs `aiperf` on this host | `pip install aiperf==0.13.0` |
| `kubernetes` | `kubectl exec` into the pod you name with `--namespace` and `--pod`; AIPerf writes under `/tmp/nim-benchmark/<run folder hash>/` in the pod, so the baseline endpoint has its own folder; the script reads the export back | a running pod that has `aiperf` (and so `python3`); it never creates or deletes a pod |

For an endpoint that needs a key, `--api-key-env NAME` passes the name. The key is read where AIPerf
runs: from this host's environment for `docker` and `local`, from the pod's environment for
`kubernetes`. The value of `NAME` is masked in every file and log the skill writes.

For keyed runs, the client validates the workload using AIPerf's normal flag parser. It then reads
the key inside the Python process and passes it to the benchmark runner without putting the value
in process arguments or writing a credential file. Before asking for plan approval, local and
Kubernetes clients check that the AIPerf launcher can use its Python installation. The check
takes no credential argument and sends no load. Docker installs the pinned version when it
starts the approved run. For a keyed run, a custom Docker client image needs `python3` on
`PATH` pointing to Python 3.11 through 3.13 with pip installed. The client uses that same
Python installation for the keyed profile.

## Clean runs
- Before each run the script deletes the old `profile_export_aiperf.json`, in the run folder and in
  the pod, so a run that writes no export is refused instead of reusing an older one.
- On a timeout the script stops everything the run started: the Docker container, the local process
  group, or the `aiperf` of this run in the pod (a Python helper, so the pod needs no `pkill`). The helper signals the selected process and
  its workers, then waits up to five seconds to confirm they exited. If they remain alive, the
  error says so; stop it by hand. The script keeps that warning even if cleanup also fails,
  and starts no further repeat, load, or baseline benchmark until the client is stopped.

## What counts
- Local and Kubernetes clients must report AIPerf 0.13.0 before the plan is accepted. The export must report the same version.
- A failed raw-artifact cleanup fails the attempt; fix access to the named run folder or pod before retrying.
- A startup failure names the client executable and permissions to check. It never points to a missing or stale log. Output-file errors name the folder or client export access to repair.
- A failed pod export read reports its exit status and names the pod and export access to restore. It is not evidence that AIPerf wrote no export; that message is reserved for a confirmed missing file.
- A run counts only when the export file passes every check: a supported `schema_version` (1.x), a
  finished run, all requested requests answered, no failed request and the five metrics present.
- A run with failed requests is repeated once, then not counted (`run_had_request_errors`).
- The plan's `total_requests` counts the measured requests only. Warm-up requests (BioNeMo) and the
  one retry of a run with failed requests come on top; the report's workload line gives the measured
  requests, the warm-up requests and the most that can be sent if every run is retried. Say so when
  you ask for approval.
- A load needs every planned repeat counted (`--repeats`, at least 3). Otherwise it is listed as
  incomplete and gets no verdict, so both sides are always compared on the same number of repeats.
- A speed verdict needs at least one of the family's deciding metrics in both summaries
  (chat: `ttft_p99`, `itl_p99`, `otps_avg`; retrievers: `e2e_p99`, `ips_avg`; BioNeMo: `e2e_p50`,
  `rps_avg`). A load that shares none reads `not_comparable`, the report names the missing metrics,
  and the run ends as `baseline_mismatch`: report without a verdict. A baseline summary that is not a
  summary of loads is `bad_input`.
- AIPerf's raw per-request files (`inputs.json`, `profile_export.jsonl`) hold prompts and answers.
  The script deletes them after each run, also on a timeout, in the run folder and in the pod.

## Known AIPerf problems (0.13.0)
| problem | how the skill handles it |
|---|---|
| Repeated prompts inflate TTFT and throughput on servers with prefix caching | a new seed and a new cache salt per run |
| Throughput divided by the wrong time window in some runs | compare runs of one tool version only; the manifest records it |
| It can exit 0 with a short export, or exit 1 on a valid run | the exit code is never used |
| The server may reject `cache_salt` | the script drops it, says so in the manifest, and goes on |

## Model-free NIM
A model-free NIM (a generic vLLM or SGLang NIM that serves a Hugging Face model or a local folder
chosen when it starts) is an OpenAI-compatible endpoint, so `check` and `perf` work as for any NIM.
Three things differ.

- **The served name.** Copy it from `check`, never from the start command. It is the Hugging Face
  id without `hf://` (`hf://org/model` is served as `org/model`), the container path when the
  NIM started from a mounted folder (for example `/models/acme-7b`), or the value of
  `NIM_SERVED_MODEL_NAME` when the owner set one. `--model` takes any of them. `check` needs
  `--model`: when the name is unknown pass a placeholder such as `unknown`, expect
  `model_not_served` (exit 3), and read the names in `facts.served_models`. The placeholder is
  only a probe; never use it, or a guess, in a plan. If `check` cannot reach the endpoint
  (`endpoint_unreachable`), report its error and ask; never guess a name.
- **The tokenizer.** `--tokenizer` is a Hugging Face id that matches the model, for example
  `org/model`. Never `hf://org/model`: `hf://` is a model source for the NIM, not a tokenizer id,
  and the script refuses it (`bad_input`; a `:revision` suffix cannot be pinned by the plan). A
  value that is empty, starts with `-`, or has a scheme (`hf:org/model` too) is refused
  (`bad_input`). A folder path (`/`, `./`, `../` or `~` first) has no id. The Kubernetes client
  cannot see a path on this host or inside its pod, and the Docker client cannot see the host:
  `tokenizer_not_reachable`; nothing in the pod is checked, so use the Hugging Face id there.
  Ask for the Hugging Face id of the base model (the tokenizer of a fine-tune is usually the
  base model's), or use `--client local`, where the folder must be an absolute path that exists
  (`tokenizer_not_found` otherwise, also for `./`, `../` and `~`: AIPerf runs in the run folder
  and the shell does not expand a quoted `~`); the path is passed to `aiperf --tokenizer`. Whether AIPerf accepts a tokenizer folder, or a pinned tokenizer
  revision, is not verified. A tokenizer that differs from the served model changes the token
  counts, so say which one was used.
- **What the report cannot see.** The report knows the endpoint and the served name. It does
  not know the engine arguments (tensor parallel size, context length, memory share) or the
  profile that the NIM started with. A comparison between a model-free NIM and a model-specific
  NIM of the same model is allowed (`--baseline-model` names the other served name), but the
  report cannot show that it is like-for-like: the engine arguments, the profile and the default
  context may differ, and their equivalence is unverified. Say so next to the numbers. Ask the
  user for the settings of both NIMs before you state a specific difference, and name only the
  differences the user gave you.

This skill never restarts a NIM or changes its arguments. To measure another setting, the user
changes it with `nim-deploy`, and the benchmark runs again.

## Errors
Get permission before installing or upgrading dependencies on the host or in a pod. The user can also make the repair themselves. Once the client is ready, run a fresh `--dry-run` and ask separately for approval of its plan ID before sending load.

| code | exit | fix |
|---|---|---|
| `endpoint_unreachable`, `model_not_served` | 3 | check the URL, the port, the network path and the served names |
| `docker_missing`, `client_missing` | 3 | offer to install Docker, `kubectl`, or `pip install aiperf==0.13.0`; with `--client kubernetes` the message says which pod, whether it is unreadable, has no python3 or has no aiperf |
| `client_version_mismatch` | 3 | offer to install `aiperf==0.13.0` on this host for `--client local`, or inside the selected pod for `--client kubernetes`; once fixed, run `--dry-run` again |
| `client_pod_not_found` | 3 | check `--namespace` and `--pod` (`kubectl get pod -n NS`) |
| `client_pod_not_running` | 3 | wait for the pod to be Running, or name one that is |
| `tool_failed` | 4 | follow `errors[].fix`: stop an unstopped client before rerunning, restore folder or pod access after cleanup failures, or investigate a client timeout; read the saved log when the fix names one |
| `run_had_request_errors` | 0 | the run is not counted; lower the load or ask the endpoint owner |
| `bad_handoff` | 2 | `--from` names a file that is not a nim-deploy `endpoint.json`; pass `facts.endpoint_file` from `nimdeploy.py record RUN --result ok` |
| `handoff_not_verified` | 3 | the deploy run did not pass its checks; finish nim-deploy's verify step first |
| `handoff_mismatch` | 3 | `--endpoint` or `--model` disagrees with the `--from` file; ask the user which one they mean |
| `handoff_endpoint_required` | 2 | `--from` with `--api-key-env` requires the trusted URL for that key in `--endpoint` |
| `handoff_unreachable_from_pod` | 3 | a deployment on this machine (a port-forward, or a local Docker NIM on `localhost`) cannot be reached from a client pod; use `--client local`, or drop `--from` and give the in-cluster Service URL |
| `docker_endpoint_unreachable` | 3 | Docker bridge networking cannot reach a host loopback address; use `--client local`, give a reachable endpoint, or ask the user to authorize `--allow-host-network` before planning |
| `bad_input`, `literal_secret` | 2 | fix the flag the message names; a key goes in a variable; a tokenizer with a scheme (`hf://org/model`) takes the plain id (`org/model`) |
| `tokenizer_not_reachable` | 2 | `--tokenizer` is a host folder and the Docker or Kubernetes client cannot see it: use the Hugging Face id of the base model, or `--client local` |
| `tokenizer_not_found` | 2 | with `--client local`, the tokenizer folder is not an absolute path or does not exist: give the absolute path or use the Hugging Face id |
| `family_required`, `family_option_mismatch`, `family_unknown_nim`, `request_file_invalid` | 2 | `references/families.md`: say `--family`, drop the option of another family, name a BioNeMo NIM or give a request file |
| `family_client_unsupported` | 3 | a BioNeMo load is sent from this machine: omit `--client` |
| `loadgen_payload_rejected`, `loadgen_bad_response` | 4 | the BioNeMo NIM refused every request, or answered 200 with a body that breaks its documented shape; see `references/families.md` |
| `not_approved` | 5 | run `--dry-run` again, show the plan, use the plan id the user approves |
| `baseline_mismatch` | 5 | run the baseline again with this setup, or report without a verdict |
