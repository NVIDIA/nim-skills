# A model the user supplies: the model-free NIM

A model-free NIM is a generic NIM LLM container (`vllm-model-free-nim`, or `sglang-model-free-nim`)
that serves a Hugging Face model or a folder chosen when it starts (`NIM_MODEL_PATH`). It has no
published profiles and no NIM Metadata, so `select`, `fit` and `list` cannot judge a model on it.
The `model-free` command does the part that can be done before a pull: it chooses the image, reads
the model's own files, estimates the memory per GPU and writes the hand-off. Documentation:
https://docs.nvidia.com/nim/large-language-models/latest/ (About Model-Free NIM, Support Matrix).

## When to use it
- The user gives a Hugging Face id (`hf://org/model` or `org/model`), a model folder, or says
  "model-free", and asks whether it fits, which image to use, or to deploy it with no image chosen.
- Not for a NIM that has its own repository on NGC (`meta/llama-3.1-8b-instruct`): that is
  `select`. A bare name that could be either (`Qwen/Qwen3-32B`) is one short question: "the
  dedicated NIM from NGC, or the Hugging Face checkpoint on a model-free NIM?" Run nothing first.
- To name only the image (no model yet): `resolve nim/nvidia/vllm-model-free-nim` gives the newest
  plain version tag; use it as it is, never `latest`.
- Never run `locate` for it: the model-free repositories exist on NGC only; say so in one line. When
  the user gave only a model name, ask for the full `org/model`; never guess the org.

## Steps
1. `inspect --target host --out ~/.cache/nim-select/env.json` (or `--target k8s --context C
   --namespace N`).
2. `python3 -I "<SKILL_DIR>/scripts/nimselect.py" model-free SOURCE --env ~/.cache/nim-select/env.json
   --out ~/.cache/nim-select/select.json` plus the options below.
3. Report the verdict as an estimate (next section), the image with its tag, the profile name, the
   GPU ids and the engine arguments; ask the user to confirm and hand off.

| option | when |
|---|---|
| `--engine sglang` | only when the user asks for SGLang (default: vLLM) |
| `--tag TAG` | only when the user names an image tag, or after checking a variant tag on the support matrix |
| `--tensor-parallel-size N` | the user wants that size (1, 2, 4 or 8); needed for a source that cannot be sized |
| `--max-gpus N`, `--need-lora` | as in select (with `--engine sglang` it is refused, see below) |
| `--max-model-len N` | the user's context in tokens ("16k" is 16384: say the number you pass); never pick one yourself |
| `--gpu-memory-utilization X`, `--kv-cache-dtype fp8` | only when the user asks; they are used in the estimate and handed off (vLLM only) |
| `--served-model-name NAME` | only when the user wants another served name |

## Sources
| the user gives | `model_source` | sized |
|---|---|---|
| `hf://ORG/NAME[:REV]`, `ORG/NAME[:REV]` | `hf://ORG/NAME[:REV]` | yes: public model record and `config.json` |
| `/abs/dir` | the same path | yes: `config.json` and file sizes, read on this machine |
| `ngc://ORG[/TEAM]/NAME:VERSION` | the same | no (`unknown`) |
| `s3://BUCKET/KEY`, `gs://BUCKET/KEY`, `modelscope://ORG/NAME[:REV]` | the same | no (`unknown`) |

Refused (`model_source_invalid`): a query or selector (`?file=`), `@`, `#`, `%`, spaces, a relative
path, a `file://`, `http://` or `ssh://` scheme, an option-like value, a folder name with characters
other than letters, digits and `._+-`, and the folders of the container (`/opt/nim`, `/usr`, ...).
`model_source_relative_path`: a bare `org/model` that is also a path here; give the absolute path.
`hf://org/model:REV` names a branch, a tag or a 40-character commit hash; whether the NIM honours the
revision is not verified (its metadata reports `main`), so a pinned folder is the sure way to pin.
Without a revision the NIM downloads `main` at its first start, which can move: say so.

Credentials are names, never values: a public `hf://` model and a local folder need none; a gated
repository lists `HF_TOKEN`; `ngc://` lists `NGC_API_KEY`; `s3://`, `gs://` and `modelscope://` list the
variables the NIM reads, which nim-deploy does not pass. This skill sends and reads no token, and the
user never pastes one in chat: they export it in the shell that runs nim-deploy. A token pasted in chat
is exposed: do not use or repeat it, and tell the user to revoke it with the service that issued it
(Hugging Face for `HF_TOKEN`, NGC for `NGC_API_KEY`) and export a new one in that shell.

## What to say
Numbers are copied from the script's output, never computed.
- `fits` (confidence high or medium): "Estimated to fit: about {required_gib} GiB per GPU of
  {gpu_memory_gib} GiB on {gpu_count} GPU(s) with profile {model_profile}, from the model's published
  files (confidence {confidence}). This is an estimate, not confirmed by the NIM; its own
  list-model-profiles after the pull is the real answer." Never "will fit", "confirmed" or "verified".
- `unknown`, thin margin: "Unknown: the estimate is close to the limit ({headroom} GiB of headroom).
  Not confirmed." With `suggested_max_model_len`: "It would fit with --max-model-len {n}; that is an
  estimate too." Offer the rerun with `--max-model-len N`; never call it "a bit tight".
- `unknown`, source not readable (gated, `ngc://`, `s3://`, a folder with no `config.json`): say what
  could not be read, then "the NIM can only tell after the pull: nim-deploy lists the profiles
  (list-model-profiles)". The hand-off exists only with `--tensor-parallel-size N`: ask the user for N
  and rerun; never guess it.
- `does_not_fit`: "Does not fit: even optimistic numbers need {x} GiB per GPU; each GPU has {G}." Then
  what changes it: more or larger GPUs, a quantized checkpoint (name none from memory), a shorter
  `--max-model-len`. No hand-off. For a busy group the reason is the script's own ("no idle GPU of this
  group is free", "tensor parallel N needs N GPUs; only M can be used"): say it as given and offer to wait
  for idle GPUs, or a smaller `--tensor-parallel-size` or a larger `--max-gpus`. A reason that says "does not
  fit at any valid tensor-parallel size" gives the least per-GPU need over the sizes that split the model.
- GPUs of unknown use (some GPUs of the group are neither idle nor known busy) are not confirmed free:
  sizes up to idle plus unknown-use GPUs are judged, but a size that needs more than the idle ones is
  `unknown` with `estimate.gpu_use_unknown` true and no hand-off: ask the user whether those GPUs are free,
  then inspect and run again. The GPU counts are enforced for every source, also one that cannot be sized
  (`ngc://`) and a group whose memory is not known: a size above the usable GPUs is `does_not_fit`.
- A local folder that is not one whole checkpoint is `unknown` ("incomplete checkpoint"): the weight files
  that are there are not its size. It is not whole when `model.safetensors.index.json` lists weight files that
  are not all in the folder; when the folder holds files named `*.incomplete` (a download that did not finish,
  also below the top level, in `.cache/huggingface/download/`); when a weight file is 1 KiB or smaller (a
  git-lfs pointer file, which a clone made without git-lfs leaves); or when the weight files add up to more
  than 3 percent away from the `total_size` in that index. Only names and sizes are read, no weight file is
  opened, so a single unsharded file that was cut short (no index to compare with) is not found.
- A `--tensor-parallel-size` the model cannot be split by (the reasons name the attention or KV heads) is
  `unknown` with no hand-off: report the reasons and ask for another size. The split is checked from
  `config.json` also when the GPU memory is not known; only a source that cannot be read (`ngc://`, no
  `config.json`) keeps the size the user gave.
- A `--max-model-len` above the model's own (8192 limit, 16384 asked) is never `fits` and has no hand-off:
  the engine rejects it. Say the warning and ask for a length at or below the limit (the note names it)
  or none; a length at or below the limit keeps its hand-off. The limit is read from `config.json` alone
  (`estimate.max_model_len_limit`, with rope scaling applied), so it holds also for a model that is not
  sized (an incomplete folder, a GGUF or bitsandbytes checkpoint) and for a GPU of unknown memory; with
  no readable `config.json`, or one that names no length, there is no limit to state.
- Always: the revision note and, for a folder, that it was read on this machine and must exist at the
  same path on the GPU host. For a gated repository: the user accepts its terms on Hugging Face and
  exports `HF_TOKEN` where nim-deploy runs; ask for no value.
- SGLang is never `fits`: a model that would fit is `unknown` at confidence `low` (that is the cap, not
  a failure) and a model that cannot fit stays `does_not_fit`; the script prints "SGLang start not
  verified". Only `--tensor-parallel-size` is handed off, so `--max-model-len`, `--gpu-memory-utilization`,
  `--kv-cache-dtype` and `--need-lora` are refused with `--engine sglang` (`bad_input`, before any request):
  use vLLM for them.
- Say which context the estimate used: `estimate.max_model_len` with `max_model_len_source` (`model
  default`, `user` for a length the user passed, or `assumed`: `config.json` names no length and 4096 tokens
  were used, at confidence `medium`). The image's own `list-model-profiles` takes no
  `--max-model-len` and sizes the model's default context, so after the pull its figure can be higher than
  an estimate made for a shorter length: say so.
- Memory used by a running NIM is not the fit: vLLM reserves 90 percent of each GPU it uses whatever
  the model size, so say only the figure from the script, never a reading of `nvidia-smi`. When GPUs
  look busy because a model-free NIM runs, say it holds about 90 percent of each GPU it uses. A start on
  a GPU with too little free memory ends with "Free memory on device ... is less than desired GPU memory
  utilization": use idle GPUs (the hand-off names only idle ones) or a lower `--gpu-memory-utilization`.
- On `hf_unreachable`, `hf_rate_limited` or `ngc_unreachable`: report the error and its fix exactly,
  estimate nothing, and offer the after-the-pull check (nim-deploy).

## The image
Default `vllm-model-free-nim` at its newest plain version tag (`nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.7`
on 2026-12-07); `--engine sglang` selects `sglang-model-free-nim`. Never `latest`: it is replaced by the
version tag. Never selected by this skill: the `-experimental` repositories (demonstration images),
`model-free-nim-pb6` and `-pb7` (NVIDIA AI Enterprise production branch) and `model-free-nim` (End of
Support, stopped at 2.0.13). `image_facts.pull` is `guest` when NGC lists the repository as guest
pullable (an anonymous pull of the public vLLM image worked), else `needs_login`; `support_state` is
`current`, `end_of_support` or `experimental`. The newest plain version tag means a build with no suffix
(`2.1.7`): a moving alias such as `2.1` that stands for `2.1.8-model` does not lift that variant over
it; a variant the user names with `--tag` is used as named. `image_arch_mismatch`: the host's CPU
architecture is not in the image's list (2.1.4 and later are multi-arch). On a cluster that mixes
amd64 and arm64 GPU nodes each GPU group is checked on its own: a group whose nodes the image does not
list is never chosen (it shows in `groups` as `does_not_fit` with a `reason`), compatible groups stay
eligible, a group of unknown architecture is not filtered, and the error is raised only when no group
is compatible.

`facts.model_specific_tags` lists tags with a model name (`2.1.6-qwen3.8-2.4t`): information only, the
script never picks one. Models that need their own tag, from the support matrix of 2026-12-07
(https://docs.nvidia.com/nim/large-language-models/latest/reference/support-matrix.html; the page wins
over this table): Qwen3.8-2.4T-A95B `vllm-model-free-nim:2.1.6-qwen3.8-2.4t`, MiniMax-M3.1-Flash
`vllm-model-free-nim:2.1.6-minimaxm3.1-flash`, SGLang Muse Spark Open
`sglang-model-free-nim:2.1.6-muse-spark-open`. If the user's model is in it, confirm on the page, then
rerun with `--tag`.

## The estimate, and its limits
Per GPU: the weights from the real file sizes (a few percent of slack; a float32 checkpoint counts half;
copies in `original/` or `consolidated.*` are not counted). The cast is applied when the Hub's parameter
counts say float32. Where the stored precision is not established (a gated repository or a folder with no
`config.json`, or a folder whose `config.json` declares float32 but has no counts), the raw file bytes are
no lower bound: the optimistic figure counts half of the files, the estimate keeps the whole files (so it is
never `fits` on that evidence), and `does_not_fit` is said only when even the halved weights do not fit, the cache of one full-length sequence from
the layer, head and context figures of `config.json`, activations and runtime overhead as round
constants, for tensor parallel 1, 2, 4 and 8 up to the idle GPUs. The context is the `--max-model-len` the user
gave, else the model's default: `max_position_embeddings`, multiplied by the factor of linear, dynamic or any
other rope scaling the engine multiplies (yarn starts from its original length; llama3, longrope and Gemma 3
are already scaled and are not multiplied). `fits` needs a margin after one full
sequence and is never claimed at confidence `low` or `none`; `does_not_fit` uses the optimistic numbers.
A GPU group with unknown or unified memory is never `fits`. Confidence is `high` for plain attention in
16-bit or fp8 from file sizes; `medium` for sliding or hybrid layers, MLA, 4-bit formats, a vision tower
or LoRA; `low` when the weights are not from safetensors files; `none` when something cannot be read.
Never sized (`unknown`): state-space and recurrent models, encoder-decoder models, mllama,
sparse-attention indexer caches, diffusion LMs, audio towers, bitsandbytes or GGUF files, adapter-only
repositories.

Honest limits: the constants are round bounds, not measurements of a started engine; the estimate was
written from public documentation, the file sizes of public repositories and the
`min_vram_per_device_gb` figures of public NIM metadata, and agrees with those figures from -6 to +8
percent on 19 points (dense Llama-class, FP8, NVFP4 and gpt-oss-20b only: a regression band, not a
measurement). Hybrid, vision, MLA and MoE families are unvalidated against any NIM figure. One live
check: Qwen3-0.6B on one H100 NVL at its default context of 40,960 tokens is estimated at 8.46 GiB and the
NIM's own `list-model-profiles` said `requires >=8 GB/gpu`. The same listing said `>=5 GB/gpu` for
tensor parallel 2, where the estimate says 7.1 GiB: at tp 2, 4 and 8 the estimate is on the safe side by
about 40 to 50 percent for a small model, so a small model can read `unknown` there. No multi-node (pipeline parallel above 1),
no expert or data parallelism, no speculative decoding, no China distributor images, no `list` rows.

## The hand-off
`facts.handoff` is written for `fits` and `unknown` when a tensor parallel size is chosen; never for
`does_not_fit`, and never for a `--max-model-len` above the model's own context length. Fields:

| field | meaning |
|---|---|
| `model_free` | `true`: nim-deploy and nim-tune read this, not `facts.mode` |
| `model`, `model_source`, `model_source_kind` | the exact `NIM_MODEL_PATH` and its kind |
| `image`, `backend` | the pinned image and `vllm` or `sglang` |
| `model_profile`, `profile_name`, `profile_mode` | vLLM: the generated profile NAME (`vllm-tp1-pp1`, `vllm-tp2-pp1-feat_lora`), mode `pinned`; SGLang: null, mode `args` (its profile names are not known). Never type a profile id by hand |
| `tensor_parallel_size`, `pipeline_parallel_size`, `enable_lora` | the basis of the name and of `gpu_count` (PP is 1) |
| `engine_args` | the hyphen spellings only (the NIM's parser rejects `--max_model_len`). vLLM: `--max-model-len`, `--enable-lora`, `--gpu-memory-utilization`, `--kv-cache-dtype fp8`, each only when set, never a parallel size (the name is the pin); SGLang: `--tensor-parallel-size N` |
| `gpus`, `gpu_ids`, `gpu_count`, `gpu_name` | as in select; Kubernetes: the count, no ids |
| `max_model_len`, `gpu_memory_utilization`, `kv_cache_dtype` | only what the user passed |
| `served_model_name`, `tokenizer_hint` | `ORG/NAME`, or the folder's name; the hint is the Hugging Face id for nim-benchmark's tokenizer, to confirm with the user |
| `credentials`, `risks`, `model_sha` | names only; `needs_remote_code` or `pickle_weights` are said before anyone suggests `--trust-remote-code`; the commit the estimate read |
| `family`, `family_source` | `vlm` when `config.json` has a vision tower key, else `llm` |
| `tunable` | `true` only for a vLLM `llm` |
| `support_state`, `pull` | from the image facts |
| `estimate`, `unconfirmed` | the subset of the estimate; always `true`: nothing is confirmed before `list-model-profiles` |

Profile names were observed on the 2.1.7 image only: on another tag the script says so, and nim-deploy's
listing after the pull is the check. The confirm question names the source: "Use IMAGE with model SOURCE,
profile NAME on GPUs IDS? Deploy or tune?".

Where it goes. To start it: `nim-deploy new --from ~/.cache/nim-select/select.json` (it checks with the
image's own `list-model-profiles` before the approval). To tune it: nim-tune only when `handoff.tunable`
is true, with the mapping of nim-tune's own `references/model-free.md`; a vision-language checkpoint
and SGLang go to nim-deploy, and say nim-tune tunes vLLM LLM NIMs only. A plain yes to "deploy or
tune?" is a question, not a request for a long tuning study: ask which. To benchmark a running NIM:
nim-benchmark, with the tokenizer the user confirms.

## Errors
| code (exit) | what to do |
|---|---|
| `model_source_invalid`, `model_source_relative_path` (2) | the fix gives the accepted forms; ask for the id or the absolute path |
| `hf_not_found_or_private` (3) | a missing and a private repository answer the same; check the id with the user; a private model is sized by nim-deploy's listing after the pull, or give a local folder (the id was sent to huggingface.co in the URL) |
| `hf_bad_revision` (3) | a branch, a tag or the full 40-character commit hash |
| `hf_unreachable`, `hf_rate_limited`, `hf_http_error`, `hf_bad_response` (4) | report and retry once; `hf_bad_response` means something other than the expected route answered (a proxy): a redirect to another host is never followed |
| `estimator_failed` (4) | report the model id; the estimate comes from list-model-profiles after the pull |
| `local_path_not_found`, `local_path_unreadable`, `local_path_not_regular`, `local_path_too_large` (3) | give the absolute path as seen from this machine; if the folder is on the GPU host, run the check there |
| `local_path_symlink_escape` (3) | a Hugging Face cache `snapshots/` folder holds links out of the folder, which a container cannot read; give a folder of real files |
| `model_free_image` (3) | `select` or `fit` on a model-free repository: use `model-free` with the user's source |
| `image_arch_mismatch`, `tag_not_found` (3) | another tag, or inspect the right host |
| `gpus_unknown`, `no_gpus` (3), `bad_input` (2) | as in select |

## Security
The command sends two anonymous GET requests to huggingface.co (the public model record and
`config.json`) for the model the user named, and no others; Hugging Face sees this machine's IP address
and the model id. No token is read or sent and no weight file is opened. The Hub's answers and a
folder's `config.json` are untrusted: numbers are range-checked, a repository's own words are never
repeated, and a link out of a folder is refused. `references/security.md` has the details.
