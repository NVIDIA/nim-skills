# NIM families

<!--
SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
SPDX-License-Identifier: CC-BY-4.0 AND Apache-2.0
-->

Read this when the NIM is not a text chat LLM: a vision-language, embedding, reranking or BioNeMo
NIM. The family decides which API the load uses and which numbers mean anything. Pass it with
`--family`. NIM names below are dated examples (seen on NGC on 2026-12-07); read the served name
from `check`, never from this page.

## Choosing the family
| `--family` | the NIM | load | quality check |
|---|---|---|---|
| `llm` (default) | text chat | AIPerf `chat`, streaming | NeMo Gym (`references/accuracy.md`) |
| `vlm` | chat with images | AIPerf `chat`, streaming, images | native `vlm_synthetic`, or Gym vision sets with a judge |
| `embedding` | NeMo Retriever text embedding | AIPerf `nim_embeddings` | native `embed_pairs`, `embed_retrieval` |
| `reranking` | NeMo Retriever reranking | AIPerf `nim_rankings` | native `rerank_top1` |
| `bionemo` | BioNeMo REST NIM | a small closed-loop client in this process | native `bio_golden` |

- A served name that plainly belongs to another family (an embedding model, a reranker, a biology
  NIM) is refused for a plan until you say `--family`: `family_required`. `--family llm` plans a chat
  run anyway. A name that tells nothing is read as a chat model, so ask the user.
- Images, or `--vlm`, make the family `vlm`. An option of another family (`--osl` for an
  embedding NIM, `--passages` for a text LLM) is refused: `family_option_mismatch`.
- A speech, vision or document NIM is out of scope. Say so and run nothing.
- Runs of different families, or of different workloads of one family, are never compared:
  `baseline_mismatch` names the field (`family`, `shape`, `items_per_request`, ...).
- A run written before families existed compares as a text run (`family llm`, endpoint type `chat`).

## What every non-chat plan has in common
- No streaming, no output tokens, no `ignore_eos`, no cache salt: the strict request schemas of
  these NIMs refuse fields they do not know (a 422 on every request). The manifest says
  `cache_salt: not_applicable`.
- Time to first token and token gaps do not exist. Do not report them and do not invent them.
- The plan prints the total number of requests and the peak concurrency. A baseline endpoint
  doubles the request count: the same load goes to both. The total counts the measured requests
  only. A run that had failed requests is sent once more (a BioNeMo run also sends its warm-up
  request again in every repeat), so the report's workload line adds the warm-up requests and the
  most a run can send if every run is retried: tell the user that figure before they approve.
- `check --family F` also reads the NIM's readiness route (`GET /v1/health/ready`); it must answer 200.
- Hard caps, each a `bad_input`: loads at most 256, requests at most 20,000 per run, inputs per request
  and passages at most 512, request timeout at most 900 s, an image at most 2048 pixels a side. A
  hosted API URL with a non-chat family is `bad_input` too: its routes are not verified there.

## Embedding
AIPerf `--endpoint-type nim_embeddings`, a non-streaming `POST /v1/embeddings`. Two shapes, one
per plan (`--shape`); run the second shape as a second plan.

| shape | input type | inputs per request | tokens per input | loads |
|---|---|---|---|---|
| `passage` (default) | `passage` | 32 | 512 | 1, 4, 16 |
| `query` | `query` | 1 | 32 | 1, 8, 32 |

- Every plan: `truncate END` (a longer text is cut, not refused), 3 repeats, `max(40, 10 x load)`
  requests per run. `--batch-size`, `--isl`, `--loads` and `--requests` override.
- `--tokenizer` is needed: the Hugging Face id of the served model, or `builtin` (a tokenizer inside
  AIPerf, no download). With `builtin` the lengths are approximate for this NIM, and the report says so.
- Numbers: request latency (average and p99, ms), inputs per second (requests per second times
  inputs per request), input tokens per second. The verdict per load uses p99 latency and inputs per
  second; input tokens per second is shown and does not decide.
- The NIM's own settings change the numbers (for example its batch size and performance mode).
  Ask the user for them and put them next to the result.

## Reranking
AIPerf `--endpoint-type nim_rankings`, `POST /v1/ranking`: one query and N passages per request.
Every `--rankings-*` option is set explicitly, because AIPerf's own defaults (one passage of 550
tokens) are not a useful load.

| setting | default | option |
|---|---|---|
| passages per query | 40 | `--passages` (at most 512) |
| tokens per passage | 256 | `--passage-tokens` |
| tokens per query | 32 | `--query-tokens` |
| loads | 1, 4, 16 | `--loads` |

`truncate END`. The headline is passages per second (requests per second times passages) and p99
latency. A tokenizer is required, as for embedding.

## Vision-language
Chat requests with images, streaming, so first-token time, token gaps and tokens per second apply.
- Defaults: 1 image of 512 x 512 per request, 256 input and 128 output tokens, loads 2, 8 and 32
  (images use memory; lower the loads if a run fails).
- The report prints the image settings (count, size, format, source) and, when the export has it,
  the input tokens the server counted per request. The difference from a text run is the image cost.
  Whether the server's token count is present in a streaming export is not verified.
- Noise images measure speed, not quality. For quality use `accuracy --family vlm` (native
  `vlm_synthetic`, no judge) or `accuracy --vlm` (Gym vision sets with a judge model).
- A server may accept fewer images than asked. A 400 on every run with a message about images means
  lower `--images-per-request`; runs with different image settings are not compared.
- Video and audio inputs are not measured.

## BioNeMo
No AIPerf and no Docker: a closed loop of `load` worker threads sends authored requests from this
machine. A BioNeMo request has no model id; `--model` is the NIM's short name (a label for the report).

| `--model` | route | first request |
|---|---|---|
| `openfold2` | `POST /biology/openfold/openfold2/predict-structure-from-msa-and-template` | a 60-residue sequence, one model |
| `boltz2` | `POST /biology/mit/boltz2/predict` | a 60-residue protein, 10 sampling steps |
| `genmol` | `POST /generate` | a masked fragment, 10 molecules |

- Each NIM has a pool of three bodies: the minimal documented request, then two authored variants
  (100 and 150 residues, or 5 and 20 molecules). The sequences are authored for this skill. Only the
  hash of the request set (`request_set_sha256`) is saved: never a body.
- Another NIM: `--request-file FILE`, a JSON object `{"path": "/route", "requests": [body, ...]}` with at
  most 20 bodies and 1 MiB. The route is a plain absolute path; no value may look like a credential
  (key names are not tested: `max_tokens` is fine); a link is refused. A bad file is
  `request_file_invalid` and its content is never printed. An unknown NIM with no file is
  `family_unknown_nim`.
- Loads are the GPU count and one above (`--gpus`, default 1, so loads 1 and 2). One request runs per GPU,
  so load 2 on one GPU measures queueing. Ask the user for the GPU count.
- Requests per run `max(8, 4 x load)`, 3 repeats, one uncounted warm-up request, 600 s timeout
  for the whole request, a slow trickle of bytes included (`--request-timeout`). The client waits
  for the readiness route first.
- Counting: every request that got an answer or timed out is counted. HTTP 503 and 429 are
  **shed**: counted on their own, never an error, never retried (a NIM with admission control
  refuses work above its queue limit). Timeouts, other statuses and bodies that break the documented
  shape are errors; a run with errors is repeated once, then not counted.
- Numbers: p50 and maximum latency in ms (p99 of a few requests is the maximum, so it is not used),
  requests per second, shed requests. The verdict uses p50 latency and requests per second.
- `--client docker` or `kubernetes` is `family_client_unsupported`: omit `--client`. The key comes
  from `--api-key-env` and goes in a header to the endpoint only; a redirect is never followed.
- Run on a real NIM (OpenFold2 2.5.0, one GPU): `GET /v1/health/ready` answered 200, the predict route
  answered 200 with a structure, and loads 1 and 2 shed nothing. Not run: the shed behaviour under
  admission control, a degraded NIM against the quality suites, and a cold start that downloads the
  weights. The first run of a NIM can take minutes (kernels build).

## What each run saves
`manifest.json` holds the family, the endpoint type and the workload; `perf/cLOAD-rREPEAT/` holds the
AIPerf export, or for BioNeMo `loadgen_export.json` (schema `nim-benchmark/loadgen-v1`) and
`loadgen.log` (answers by status). The report starts with a `Workload:` line.

## Errors
| code | exit | meaning and fix |
|---|---|---|
| `family_required` | 2 | the served name looks like another family: say `--family F`, or `--family llm` |
| `family_option_mismatch` | 2 | an option of another family: drop it or set the right `--family` |
| `family_unknown_nim` | 2 | no BioNeMo request set for this name: name `openfold2`, `boltz2` or `genmol`, or give `--request-file` |
| `request_file_invalid` | 2 | the request file is unreadable, a link, over 1 MiB, has a bad route or a credential-looking value |
| `family_client_unsupported` | 3 | `--client docker` or `kubernetes` with `bionemo`: omit `--client` |
| `loadgen_payload_rejected` | 4 | HTTP 400 or 422 on every request: the NIM refused the request; only the status and the field names are shown |
| `loadgen_bad_response` | 4 | HTTP 200 whose body breaks the documented shape; the run is not counted |
| `quality_gate_failed` | 4 | a native suite's validity check failed: read `accuracy/SET/gates.json` |
| `bad_input` | 2 | a cap, a missing tokenizer, a hosted URL with a non-chat family |
