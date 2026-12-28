# Embedding, reranking and BioNeMo NIMs

<!--
SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
SPDX-License-Identifier: CC-BY-4.0 AND Apache-2.0
-->

Read this when the NIM serves no chat: a NeMo Retriever embedding or reranking NIM, a BioNeMo
NIM, or a NIM of another kind. The script sends such a NIM the one request its documentation
shows, never a chat request. The records are in `scripts/family_features.json`; every one names
its sources, and a check with no source is not sent.

## Kind

`run` and `features` decide a kind, in this order, and print it as `target.kind` and
`target.kind_how` (also the `Kind:` line of `report.md`):

| `kind_how` | from | notes |
|---|---|---|
| `user` | `--kind llm\|vlm\|embedding\|reranking\|bionemo\|other` | wins over everything; another kind than the record's is `kind_conflict` (exit 2), except between `llm` and `vlm` |
| `record` | the record the image or the served id matches, in `model_features.json` (LLM, VLM) or `family_features.json` | a model-free image is `llm`, or `vlm` by record, and is never named |
| `name` | the repository of the image, then the served id: `embed`, `rerank`, `openfold`, `boltz`, `genmol`, `vl` ... | a name table, the same words in every skill of this repository; a served id that names a kind with no chat gives way to a probe that lists a chat POST, see below |
| `probe` | `GET /openapi.json` routes, or an `available_models` list in `/v1/models` | read when nothing above decided, or when only the served id named a kind with no chat; a negative guard, see below |
| `default` | nothing says otherwise: `llm` | the first chat request that answers HTTP 404 or 405 is `wrong_route`, and no other chat check is sent |

A kind the name only suggests (no record) does not conflict with `--kind`: `--kind llm` on an
embedding-named NIM sends chat requests, so pass it only when sure.

The name of the image's repository is the NIM's own name. A served id is free text that the
person who started the NIM chose, and a word in it such as `generator`, `predict` or `image`
can name a kind by chance. So when only the served id names `embedding`, `reranking`,
`bionemo` or `other`, `GET /openapi.json` is read once, and a POST of `/v1/chat/completions`
there overrules the name: the kind is `llm` (`default`) and the chat checks run. A name of
the image, `--kind` and a record are never overruled, and neither is a served id that names a
chat kind (`vl`, `vision`). Without that document (a hosted API, the offline `features`
command, or a 404) the name decides as before.

A probe keeps chat checks from being sent and plans `health` and `models` only, with no record:
it never makes a check of the kind apply, and `--kind` confirms the kind and runs its checks. A
NIM whose routes include a POST of `/v1/chat/completions` is not named by the other routes it
lists; a chat path with no POST (GET only, or an empty path item) does not hide an advertised
POST of `/v1/embeddings` or `/v1/ranking`. The kind is read from every route of the document (the saved list is cut to 200 routes, but the
routes that decide the kind are kept first). An empty `/v1/models` list (`no_models`),
several base models (`model_ambiguous`) and a 404 of `/v1/models` wait for that probe when no
kind is named: a probe that shows BioNeMo, which needs no served id, ends in `models`
`not_applicable` (several base models with kind `other`: `pass`); for any other kind the error
or the failure stays. A 401, a 403 or a lost connection never waits: it is a real access problem.

A hosted API URL (`https://integrate.api.nvidia.com`) with a kind that serves no chat is
`bad_input`: the routes of these kinds there are not verified. Ask "Is this an embedding,
reranking or BioNeMo NIM?" when the kind cannot be read and the user knows.

Kind `other` (speech, vision, document and generation NIMs the table names, or `--kind other`)
plans `health` and `models` only; every other check is `not_this_kind`, and no request of the
NIM's own API is sent.

## What a plan looks like

For `embedding`, `reranking` and `bionemo` the plan is `health`, `models`, the kind's checks,
`concurrency`, then the chat checks, which are `not_applicable` with `not_chat_nim` (never
failed). A check of the kind that runs has the plan reason `family_check`: a record documents
its request. A check that belongs to another kind (`rank_order` on an embedding NIM) is
`bad_input`. `--checks` takes the ids of the kind and `--extended` adds only three `not_applicable` rows
(`not_chat_nim`) for the extended chat checks.

| kind | checks | sends |
|---|---|---|
| embedding | `embed_query`, `embed_passage`, `embed_dimension`, `embed_batch`, `concurrency` | `POST /v1/embeddings` |
| reranking | `rank_order`, `rank_batch`, `concurrency` | `POST /v1/ranking` |
| bionemo | `bio_predict` (and `concurrency`, which is `bio_long_running`) | the one documented route of the record |
| other | none | nothing |

Without a record for the NIM the generic record of an embedding or reranking kind is used
(`record` is `embedding-generic` or `reranking-generic`). A BioNeMo NIM has no generic record: a
request for one NIM is not a request for another, so `bio_predict` is `not_applicable` with
`no_family_record`, and only `health` and `models` run. Ask the user for the page that documents
one prediction request of that NIM.

## Embedding

`POST /v1/embeddings` with the fields `model`, `input`, `input_type`, `truncate` (and, from the
record, nothing else). `model` is the served id read from `/v1/models`.

| check | sends | passes when |
|---|---|---|
| `embed_query` | the documented request: two short texts, `input_type` query | HTTP 200, one item per input, each a non-empty list of finite numbers that are not all zero, one length |
| `embed_passage` | three authored triples: a query, the passage that answers it, an unrelated passage; query as `query`, passages as `passage` | one vector length throughout, and the query is closer (cosine) to the passage that answers it in at least 2 of 3 triples; the margins are in the details |
| `embed_dimension` | one short query | the vector has the dimension the record documents for the served id |
| `embed_batch` | three texts in one request, then each text alone | three items, `index` 0, 1, 2 when it is there, one length, and each vector of the batch is the vector of its own text sent alone (cosine at least 0.99, and nearer to it than to the other two texts): this is what shows the order, as `index` is optional |
| `concurrency` | four copies of the documented request at once (`--concurrency`, at most 8) | all four answer as above |

`embed_passage` is a behavior check with large contrast, not a quality score: it says the
passage vectors and the query vector are about one space, not that the NIM retrieves well. It
also sends the first query as a passage; the same vector for both input types is the warning
`input_type_ignored` (not a failure: some models embed both alike). `embed_dimension` is
`not_applicable` (`not_documented`) for a served id the record gives no dimension for, and so
for the generic record. Nothing probes the size of a batch the NIM accepts.

## Reranking

`POST /v1/ranking` with `model`, `query` (`{"text": ...}`), `passages` (`[{"text": ...}]`) and
`truncate`. The client sorts the answer by `logit`: the docs show a sorted list and no order is
guaranteed. Logits can be negative and are not probabilities.

| check | sends | passes when |
|---|---|---|
| `rank_order` | the documented request, then two more authored sets with a larger contrast | every answer is a ranking of its passages (each index once, finite logits), and the passage that answers the query has the highest logit in at least 2 of 3 sets |
| `rank_batch` | one query with eight passages | eight rankings, every index once |
| `concurrency` | four copies of the documented request at once | all four answer as above |

Like `embed_passage`, `rank_order` is a sanity check of the behavior; ranking quality on your
documents is `nim-benchmark`'s job.

## BioNeMo

Every BioNeMo NIM has its own route and body, so each record holds one documented request, the
route, a timeout and what the answer must hold (`expect`). The NIM takes no `model` field and
the model list is not the OpenAI one: `models` is kept as evidence and not judged
(`not_applicable`), `--model` is not sent (it only helps to find the record), and
`target.served_id` is empty. `health` judges `/v1/health/ready`; a `/v1/health/live` that
answers 404 is a warning, as OpenFold2's pages list the ready route only.

| NIM (image) | route | request | answer must hold | timeout | records say |
|---|---|---|---|---|---|
| OpenFold2 (`nim/openfold/openfold2`) | `/biology/openfold/openfold2/predict-structure-from-msa-and-template` | one sequence, `selected_models` 1, no alignments | `of2_nim_handled_error_message` is `no-handled-error`; `structures_in_ranked_order` has a first item with a structure text | 300 s | from the NIM's page; run on image 2.5.0 (HTTP 200 with a structure) |
| Boltz-2 (`nim/mit/boltz2`) | `/biology/mit/boltz2/predict` | one protein polymer, short run | `structures` has a structure text; `confidence_scores` has a finite number | 420 s | from the NIM's page; not run |
| GenMol (`nim/nvidia/genmol`) | `/generate` | a template with a mask, 10 molecules | `status` is `success`; `molecules` has a `smiles` text | 120 s | from the NIM's page; not run |

Run on a GPU, OpenFold2 2.5.0 answered `/v1/health/live`, `/v1/health/ready` (200 `ready`),
`/v1/models` (one id, `openfold2`) and the sequence-only prediction; `GET /v2/health/ready`
answered 500 there, so a check uses the v1 path only. A smoke check of that container with
`--image` passed `health` and `bio_predict` (2 pass, 10 not applicable). With no `--image` a
BioNeMo NIM behind a URL has no record, so `bio_predict` is `no_family_record`.

`bio_predict` sends that request once and never retries it. A body with `status` `failed` or a
non-empty `error` is `prediction_failed` even with HTTP 200; a missing documented field is
`prediction_empty`; no answer in the timeout is `prediction_timeout` (`--timeout` raises it).
The request is an authored example (a made-up sequence or template), and the evidence file
keeps only its SHA-256, its size and its field names. For a record taken from the NIM's page
only, every result carries the warning that the request was not run by the authors of this
skill, and a failure says the request itself may be wrong. A prediction can take minutes, so
`concurrency` is `not_applicable` (`bio_long_running`): load is `nim-benchmark`'s job.

NIMs with no record yet (their checks are `no_family_record`): DiffDock, MolMIM, Evo 2,
OpenFold3, ProteinMPNN, RFdiffusion, AlphaFold 2 and the MSA search NIM. Their requests need a
protein and a ligand file, or are not documented as one short request;
`references/model-features.md` has a row for the first four.

## Reasons

A failed check names one of these (the reasons any request can give, such as
`endpoint_unreachable`, `timeout` and `unauthorized`, are in `references/checks.md`):

| code | status | check | when |
|---|---|---|---|
| `wrong_route` | fail | any request | HTTP 404 or 405 on the route of the kind: the NIM does not serve it, so the kind may be wrong. Never retried; the checks after it are not sent (`not_run`) |
| `empty_embedding` | fail | embedding checks | an embedding that is empty, not a list of numbers, has a null in it or is all zeros |
| `dimension_mismatch` | fail | `embed_dimension`, `embed_passage` | another length than the documented dimension, or query and passage vectors of different lengths |
| `batch_mismatch` | fail | embedding checks, `rank_batch` | the number, the `index` order or the length of the items differs from the request; for `embed_batch` also a batch vector that is not the vector of its text sent alone (the batch is out of order, the texts share one vector, or the batch changes the vectors by more than a cosine of 0.99 allows) |
| `retrieval_sanity_failed` | fail | `embed_passage` | the passage that answers the query was closer in fewer than 2 of 3 triples |
| `ranking_invalid` | fail | rerank checks | a repeated, missing or out of range index, a wrong count or a logit that is not a finite number |
| `ranking_order_wrong` | fail | `rank_order` | the passage that answers the query was first in fewer than 2 of 3 sets |
| `prediction_failed` | fail | `bio_predict` | HTTP 200 with a failure marker |
| `prediction_empty` | fail | `bio_predict` | a documented field is missing or empty |
| `prediction_timeout` | fail | `bio_predict` | no answer in the record's timeout |
| `not_chat_nim` | not_applicable | chat checks | the kind serves no chat |
| `not_this_kind` | not_applicable | any | the check does not belong to this kind (also `models` of a NIM with no OpenAI model list) |
| `no_family_record` | not_applicable | `bio_predict` | no record documents a request for this NIM |
| `bio_long_running` | not_applicable | `concurrency` of a BioNeMo NIM | a prediction can take minutes |

`input_type_ignored` is a warning, not a result. `kind_conflict` (exit 2) stops a run whose
`--kind` contradicts the record before any POST.

## Limits

- A pass means the documented request got the documented answer, once, on this endpoint. It says
  nothing about retrieval quality, the scientific value of a prediction, other languages, long
  inputs or load (`nim-benchmark`).
- The size of a batch, truncation, reduced dimensions, error answers, images in a retriever
  request and video are not tested: no record documents them as one safe request.
- The NIM Operator, Helm and a Kubernetes port-forward are as for any NIM (`references/access.md`).
- Sources are public NIM documentation pages with the quote that backs each value. The
  NeMo Retriever pages are cited unversioned (their versioned pages did not answer an
  anonymous read); the dated records were read on 2026-12-07. The embedding and reranking records for
  `nemotron-embed` and `nemotron-rerank` were run against a real NIM of version 2.5 before they
  were written; the rest were read from the pages.
- Never send the request of one NIM to another: a record names its NIM, and the generic records
  are for the NeMo Retriever API only.
