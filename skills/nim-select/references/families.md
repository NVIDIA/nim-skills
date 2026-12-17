# NIM families: embedding, reranking, BioNeMo and vision-language

`resolve`, `select` and `fit` say what kind of NIM they checked: `facts.family` (`llm`, `vlm`,
`embedding`, `reranking`, `bionemo`, `other`) and `facts.family_source` (`name`, `backend`, `user`,
`default`). The same words are in `facts.handoff`. The profile list, the memory and the next skill
differ by family; this page says how. Names of NIMs here are examples seen on NGC on 2026-12-07:
run `resolve` first, never rely on a name from this page.

## When to read this
- The user asks about a NeMo Retriever embedding or reranking NIM, a BioNeMo NIM (protein, molecule
  or genome models) or a vision-language NIM.
- `select` says `metadata: not_published`, `facts.family` is not `llm`, a warning says End of
  Support, or `facts.handoff.pull` is `needs_login`.

## How the family is decided
- From the names of the repository and its display name, by a fixed list of markers (`embed`,
  `rerank`, `evo`, `boltz`, `vl`, ...). The first marker wins in this order: not-text embedding
  (`nvclip`), reranking, embedding, BioNeMo, vision-language, other (speech, vision, generation,
  weather and planning). No marker: `llm`, source `default`.
- A vision-language NIM with an LLM-like name (a Gemma or Qwen NIM that reads images) is not seen
  by its name. When the model card says the model reads images, run again with `--family vlm`
  before the hand-off, or tell the user the script could not see it. Never decide it from memory
  when the card is not at hand: say "family not detected from the name; tell me if it reads
  images, or is an embedding, reranking or BioNeMo NIM".
- The user's `--family` wins (`family_source: user`). `other` only records the family; the profile
  check and the hand-off are those of an LLM, and nothing family specific is added.
- Model-free NIMs are decided by the `model-free` command from the checkpoint, not here.

## Options
`select` and `fit` take `--family FAMILY` (the user says the kind; `family_source: user`),
`--engine-model-name ORG/NAME` and `--precision WORD` (the no-profile state only; any other use is
`bad_input`, exit 2, and a bad value is refused before any request).

## What a profile means
| family | profiles | what select does |
|---|---|---|
| embedding, reranking, 1.x images | several builds of one model that differ by precision (fp16, fp8), some named for a GPU | checks them as for any NIM; the hand-off pins one (`profile_mode: pinned`, `profile_scope: precision`) |
| embedding, reranking, native 2.x images (for example `nemotron-embed`, `nemotron-rerank`) | none: NGC publishes no metadata, and the image picks its own kernels for the GPU | the no-profile state below |
| BioNeMo | usually one profile for every GPU, on one GPU per container: there is no tensor-parallel choice, and its tested-GPU list is the only hardware evidence | `unknown` when the GPU is not on that list, never "does not fit"; the hand-off pins nothing (`profile_mode: automatic`, `profile_scope: single`, `model_profile: null`) |
| vision-language | the same fields as an LLM, but no image, video or context limit | checked as an LLM; the hand-off is never offered to nim-tune |

The memory a retriever, BioNeMo or vision-language NIM needs is written on its public support
page, and the NIM Metadata API often does not carry it (of 23 retrieval and BioNeMo documents
read on 2026-12-07 none holds a memory figure; of 11 vision-language documents two do). Use the
value the script records (`min_vram_per_device_gb`) when it exists. `facts.support_page` names the
page. The verdict stays `unknown` where there is no memory figure; never invent a floor and never
quote a number from memory.

The pages (read on 2026-12-07; `facts.support_page` names the one for the NIM, and for a NIM that
is not in this list the page of its family, or null):
- `nvidia/nemotron-embed`, NeMo Retriever text embedding:
  https://docs.nvidia.com/nim/nemo-retriever/text-embedding/latest/support-matrix.html
- `nvidia/nemotron-rerank`, text reranking:
  https://docs.nvidia.com/nim/nemo-retriever/text-reranking/latest/support-matrix.html
- `openfold/openfold2`: https://docs.nvidia.com/nim/bionemo/openfold2/latest/support-matrix.html
- `mit/boltz2`: https://docs.nvidia.com/nim/bionemo/boltz2/latest/support-matrix.html
- `nvidia/genmol`: https://docs.nvidia.com/nim/bionemo/genmol/latest/support-matrix.html
- `arc/evo2-40b`: https://docs.nvidia.com/nim/bionemo/evo2/latest/prerequisites.html
- vision-language NIMs: https://docs.nvidia.com/nim/vision-language-models/latest/support-matrix.html

## The no-profile state
A NIM whose metadata NGC does not publish (HTTP 404 for every image checked) is not an error when
its family is embedding, reranking or BioNeMo. `select` and `fit` end with `ok: true`, `state:
unknown`, `facts.metadata: not_published`, `next: confirm_with_user`, exit 0, and the frozen note

    metadata not published; docs or first start are the test

The hand-off names the image, one GPU (the first idle GPU of the GPU type with the most memory; on
Kubernetes the count), `model_profile: null`, `profile_mode: automatic`, `tunable: false`, and
`engine_model_name` and `precision` when the user gave them. `confirm_with` is null: no profile
list is known to confirm. When no GPU is idle, `next` is `ask_user` and the hand-off names no GPU.
An LLM or vision-language NIM with no metadata keeps the `no_metadata` error and its fix.
`--backend`, `--need-lora`, `--max-gpus` and `--prefer accuracy` have no profile to act on here:
each one given is named in `facts.warnings` as not applied; tell the user. A CPU architecture the
image does not list (a Grace host, an amd64-only image) is `image_arch_mismatch`, exit 3, as for
a model-free image.

A native retriever image holds no model. Before `select`, ask which model it should serve and pass
`--engine-model-name ORG/NAME` (and `--precision fp16` or another word the user gives); nim-deploy
turns them into `NIM_ENGINE_MODEL_NAME` and `NIM_ENGINE_PRECISION`. Both options are refused for a
NIM that publishes profiles. Without them nim-deploy says the NIM default is not pinned.

## What to say
- No metadata: "Select found no published profile list for this NIM (metadata not published; docs
  or first start are the test). The NIM chooses its own build for the GPU, so nothing is pinned.
  The script has no memory figure for it: the verdict is unknown, not confirmed. The NIM's support
  page lists its memory; I did not quote it from memory."
- Confirm question, no profile: "Use IMAGE, no pinned profile (the NIM chooses its build), on GPU
  N?" and "No metadata was published, so nothing was screened."
- BioNeMo with one profile: "This NIM publishes one build for every GPU and runs on one GPU per
  container; there is no tensor-parallel choice. The only hardware evidence is its tested-GPU
  list. This GPU is not on it, which makes the verdict unknown, not 'does not fit'."
- Vision-language: "The profile records no image, video or context limit; the first request with
  your real images is the test. nim-tune does not tune vision-language NIMs; nim-deploy can start
  it."
- End of Support (`facts.handoff.support_state: end_of_support`): "NGC marks this NIM End of
  Support: NVIDIA no longer maintains it. I can hand it off if you want it; say so." Never call
  it supported, and name no replacement from memory.
- Not guest-pullable (`pull: needs_login`): "NGC lists this repository but offers no anonymous
  pull: the pull needs an NGC login. nim-deploy asks only for the NAME of the key variable, when
  it is needed." Never ask for or paste a key. `unknown` means no repository record was read.
- Report the pull and support signals as the script gives them; do not guess them from the name.

## Where the hand-off goes
- Every non-LLM family and every vision-language NIM has `tunable: false`; only a vLLM text LLM
  has `tunable: true`. A plain yes goes to nim-tune only when `tunable` is true (or absent and
  `backend` is `vllm`); otherwise it goes to nim-deploy.
- nim-tune tunes vLLM-backed text LLM NIMs only. An embedding, reranking, BioNeMo or
  vision-language NIM cannot be tuned with it: say so in one sentence. Offer nim-deploy to run it
  (settings such as precision, `NIM_ENGINE_PRECISION`, are set when it is deployed; ask the NIM's
  own docs for others) and nim-benchmark to measure it; offer a measured comparison of two
  deployments through the baseline option.
- The other `facts.handoff` keys of these families: `nim_name` (`ORG/NAME` of the repository),
  `support_state` (`current`, `end_of_support`, `experimental`) and `pull` (`guest`, `needs_login`,
  `unknown`). A tag that is not a version (`latest`) carries a warning (`latest` is not a
  version): say the profile cannot be pinned and ask the user before the hand-off (hard rule 5 of
  SKILL.md), as for any NIM. A CND image is never handed off as `latest`.

## Image choice
A family that publishes one GPU-agnostic profile (embedding, reranking and BioNeMo) takes the
newest image: an older image's profiles named for the user's GPU say nothing about the newer
build, which runs on any GPU. Report the version tag exactly as given. When only an older image
publishes metadata beside a newer one that does not (for example 2.4.1 beside an unpublished
2.5.0), select hands the older image off pinned (`profile_mode: pinned`) and the reason names the
newer one: say so, and ask before using an older build of a native retriever. (Boltz-2 1.10.0 was chosen
over 1.8.0 on an H100 NVL, although 1.8.0 lists a profile built for that GPU.)

## `list`
`list` shows LLM and vision-language NIMs only; a row has `family`. It counts embedding,
reranking, BioNeMo and other NIMs in `facts.skipped.non_llm` and says so in a note. Never invent
a list of embedding NIMs: run `resolve` and `select` for the NIM the user names. Listing them
by family is not built.
