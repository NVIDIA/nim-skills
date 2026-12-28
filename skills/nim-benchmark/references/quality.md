# Native quality suites

<!--
SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
SPDX-License-Identifier: CC-BY-4.0 AND Apache-2.0
-->

Read this for `scripts/nimbench.py accuracy --family F` with an embedding, reranking,
vision-language or BioNeMo NIM, or `--sets` with a native suite name. The data was authored for this
repository (or is made by code from a seed) and is released under CC-BY-4.0 AND Apache-2.0. No
third-party dataset is used and nothing is downloaded.

## What they are, and what they are not
The suites check that a change did not break the NIM, with authored easy items. They do not measure
quality. A healthy model in bf16 and the same model in a lower precision both score near 100. They run from
this machine with plain HTTP requests: no Docker, no Gym image, no judge model, no AIPerf.

Say this under every native result (the report prints it):
- "This check catches gross breaks only. With N items even a perfect run cannot rule out a drop of
  about 300/N points, and a drop of ten points is usually not seen. It does not measure retrieval
  quality, other languages, long texts or your domain, and it does not see a change of precision."
- Each score is shown with its chance level and one statement: "The range is above chance." or
  "The range includes chance: this check could not tell the NIM from a random one." (or below). A
  statement, not a verdict.
- The items are English and alike in style: a model that embeds by template would be flattered.

## The suites
| suite | family | items | data | reward |
|---|---|---|---|---|
| `embed_pairs` | embedding | 32 | triplets (anchor, paraphrase, unrelated), all with input type `passage` | 1 when the paraphrase is closer to the anchor (cosine) than the unrelated text |
| `embed_retrieval` | embedding | 40 | country facts written in the code: a query (three phrasings), the passage that answers it, and the same country's currency passage as a hard negative; 80 passages | 1 when the query's own passage ranks first (ties count against) |
| `rerank_top1` | reranking | 40 | per query 5 passages: the answer, the same country's currency passage, three other countries' passages, in a fixed order | 1 when the answer has the highest logit (read by `index`, never by list position) |
| `vlm_synthetic` | vlm | 100 | pictures made by code: how many squares of a colour (50), a 4-digit number drawn with a pixel font (50) | 1 when the last whole number of the reply equals the answer |
| `bio_golden` | bionemo | 6 requests | the three bodies of the NIM's request pool, repeated | 1 when every structure gate holds for the request |

- Items are a pure function of the suite version and the item number, so two runs make the same
  items and the same `items_hash`. Versions: `qc-data-1`, `qc-vlm-1`, `qc-bio-1`. A changed item set is a
  new version; two versions are never compared (`baseline_mismatch` names `suite_version`).
- `--items N` makes a suite smaller (the first N items; up to 512 for `vlm_synthetic`, 100 requests for
  `bio_golden`); a different N is a different items hash.
- The retrieval and rerank requests use `truncate END`. Embedding texts go in requests of at most 32.
- A reasoning model may need `--max-tokens` above the default 64 for `vlm_synthetic`; more than 5%
  of replies cut off by the limit is `answers_truncated`, in the image arm and in the blank-image
  control arm alike: a cut-off control gives no lift.

## Chance levels
| suite | chance | why |
|---|---|---|
| `embed_pairs` | 50% | two cosines, one right |
| `embed_retrieval` | 1.25% | one passage of 80 |
| `rerank_top1` | 20% | one of five |
| `vlm_synthetic` | about 8% | counting 1 in 6, digits near 0 |
| `bio_golden` | none | the structure gates are not a guess |

Chance is computed from the design of the items. It is printed next to the score; it is never a floor.

## The vision suite and its control arm
`vlm_synthetic` sends each question twice: with the image, and with a blank white image of the same
size. The control score and the lift (score minus control, over the same items, seeded bootstrap
range) are printed. A lift range that includes zero reads "the answers do not depend on the image":
a healthy small model can guess 40% of the counting questions, and without the control nothing would say
whether the image reaches the model. Counting and digits are also reported separately. The suite
shows that a NIM turns the pixels of trivial pictures into the right text. It does not show OCR on
documents or science figures: that is the Gym vision tier with a judge. Generated images and
replies are never saved.

## BioNeMo
`bio_golden` checks the shape of the NIM's own answer, for one NIM per run (`openfold2`, `boltz2`,
`genmol`).
- OpenFold2: the handled-error field is `no-handled-error`; structures are present and ranked by
  descending confidence; the top structure has as many CA atoms as residues; one pLDDT per residue,
  each in 0 to 100.
- Boltz-2: a structure in the format asked; as many CA atoms as residues; finite confidence scores.
- GenMol: status `success`; molecules present, no more than asked, each with a SMILES text.
- Recorded values (OpenFold2 mean pLDDT and confidence, Boltz-2 confidence score, GenMol share
  returned) are printed as min, mean and max and labelled "recorded, not a score". They are the NIM's
  own confidence, not accuracy: no reference structure ships, and no SMILES chemistry check runs.
- The OpenFold2 request has no MSA, which the NIM's docs say can give less accurate structures. Never
  compare it with a run that had one.
- Verdict, against a baseline of the same NIM and the same request set only: `pass` when every gate held
  on both sides and every recorded mean is within its tolerance (3 pLDDT points; 0.05 for values from 0 to
  1; the tolerances are starting points, not measured), else `fail`. With no baseline: no verdict.

## Statistics
- A binary score has a Wilson 95% range. A graded value (reciprocal rank, pairwise share, lift) has a
  seeded percentile bootstrap (2,000 resamples, seed 7, items resampled), because a normal range has
  no width when every item scores the same.
- With a baseline both sides answer the same items; the paired difference and its range decide as in
  `references/accuracy.md`, with a margin of 5 points (not 1) and `--margin` to change it.
  Under 30 paired items the verdict is always `inconclusive`. A `pass` needs 100 paired items; below
  that the verdict is `inconclusive` with "under 100 items: a perfect run cannot rule out a drop of
  300/N points". A `fail` needs no more items than the paired rule gives.
- With no baseline the report gives numbers, ranges and chance levels, never a verdict. `--floor N`
  (percent) is optional: `pass` when the whole range is at or above N, `fail` when below, else
  `inconclusive`. No default floor exists: none has a run on a real NIM behind it.

With a baseline a `pass` needs 100 paired items, and `--items` only makes a suite smaller, so `embed_pairs`
(32 items), `embed_retrieval` and `rerank_top1` (40 items each) can never return `pass`: not at the default
size, not at any size, and not for a NIM compared with itself. They return `fail` (the whole range of the
difference is below minus the margin, so only a large drop shows) or `inconclusive`. The report prints
"inconclusive (not proven)" with the reason "under 100 items": say "not proven", never "no drop".
`vlm_synthetic` has 100 items by default (up to 512), so it can return `pass`. `bio_golden` has its own
rule, above. `--floor N` on a run with no baseline is the other way to a `pass`. So the suites are
gross-break detectors, and the report says so.

## Validity gates
Before any score, the answers must be well formed. A failed gate fails the set as
`quality_gate_failed`; it is not a low score. The gates are saved in `accuracy/SET/gates.json`.

| suite | gates |
|---|---|
| embedding | every request answered 200 with JSON; as many vectors as inputs, with each index 0..n-1 once when the answer carries indexes; one dimension across all requests; finite numbers; no vector of all zeros (`nonzero`: it has no direction for a cosine; a nonzero vector with some zero components is valid) |
| reranking | every request answered 200 with JSON; the rankings are a permutation of the passage indexes; finite logits |
| vision | every request answered 200 with JSON; a choice with a text `message.content` in every reply (a choice with none is not a wrong answer: it fails the gate `answered`; an empty string is an answer) |
| BioNeMo | not a set failure: a failed structure gate gives that request reward 0 |

HTTP 400 or 422 on every request is `loadgen_payload_rejected` (the NIM refused the request; only the
status and the field names are shown). Run `nim-smoke-check` against the NIM for a one-request check
of its documented shape.

## What is saved
`scores.json` (the rewards, the range, the chance level, secondary values with their own ranges, the
items hash, the suite version) and `gates.json`. Never a response, a vector, a ranking, an image or
a structure.
