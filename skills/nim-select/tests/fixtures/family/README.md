# Family goldens

The whole `select.json` that `nimselect.py select` writes for five requests on the 8 x H100 NVL host
of `../env-host.json`, from the NGC answers recorded in `../ngc` (reduced to the fields the scripts
read; the descriptions are cut to their first sentence):

| file | request | what it shows |
|---|---|---|
| `select-embedding-native.json` | `select nvidia/nemotron-embed --engine-model-name nvidia/Nemotron-3.5-Embed-1B-BF16 --precision fp16` | a native NeMo Retriever 2.x image: NGC publishes no metadata, so `metadata: not_published`, verdict `unknown`, `profile_mode: automatic`, no profile |
| `select-embedding-1x.json` | `select nvidia/llama-nemotron-embed-300m-v2` | a 1.x embedding NIM: 11 profiles that differ by precision, `profile_mode: pinned`, End of Support |
| `select-rerank-1x.json` | `select nvidia/llama-nemotron-rerank-500m-v2` | a 1.x reranking NIM, as above |
| `select-bionemo-openfold2.json` | `select openfold/openfold2` | BioNeMo: one GPU-agnostic profile, the GPU is not on its tested list, `unknown`, `profile_mode: automatic`, `profile_scope: single` |
| `select-vlm.json` | `select nvidia/nemotron-nano-12b-v2-vl` | a vision-language NIM on vLLM: `tunable: false`, pull needs a login |

`tests/test_families.py::test_select_goldens_are_regenerated_from_recorded_answers` rebuilds each
file and compares it byte for byte, so a change of the hand-off shows there first. nim-deploy keeps
byte-equal copies under the same names; the equality tests skip when that skill is not installed.
`family-detection.json` (one folder up) is the names golden the four skills that detect a family
read; it is the same file in each.

The NGC records in `../ngc` were read from the public NGC API on 2026-12-07: `nemotron-embed`
(tags 2.5.0 and older), `nemotron-rerank`, `openfold2` 2.7.0, `boltz2` 1.10.0 and 1.8.0,
`llama-nemotron-embed-300m-v2` 1.13.0, `llama-nemotron-rerank-500m-v2` 1.10.0,
`nemotron-nano-12b-v2-vl` 1.6.0 and `cosmos-reason2-2b` (a record with no `canGuestPull`). A NIM
whose metadata NGC does not publish has no metadata file: the fake answers 404 for it, as NGC does.
