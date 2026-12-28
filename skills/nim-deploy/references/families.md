# NIM families: embedding, reranking, BioNeMo, vision-language, other

Read this for a NIM that is not a plain chat LLM: a NeMo Retriever embedding or reranking NIM, a
BioNeMo NIM, a vision-language NIM, a speech or vision NIM, a select file whose `family` is not
`llm`, or a smoke result that says `SMOKE NOT RUN`. One table, `scripts/families.py`, holds every
family fact; the scripts read it, so what the summary shows is what the script does. Names of NIMs
below are examples seen on NGC on 2026-12-07: run `nim-select resolve` before relying on one.

## The family and where it comes from
`family` is one of `llm`, `vlm`, `embedding`, `reranking`, `bionemo`, `other`. The run takes it, in
this order, from: the user (`set RUN family=...`), the select file, the image label
`com.nvidia.nim.type` (`embedding`, `ranking`, `bionemo`, `vlm`; a vision-language image says `llm`,
so a label never overrides a vision-language name), the image name (markers such as `embed`,
`rerank`, `openfold`, `boltz`, `-vl`; a `model` such as `nvcr.io/nim/nvidia/nemotron-embed:2.5` is
read the same way, without its registry and tag), else `llm`. A select file whose `family_source`
is `default` only says that nim-select found no marker: it is kept as information and is not the
family of the run, so the image label and name still decide. A family that nim-select was told
(`user`) or found (`name`, `backend`, `checkpoint`) is used. The approval summary prints the
family and its source. When the source is `default`, say: "Family not detected from the name; tell
me if it reads images, or is an embedding, reranking or BioNeMo NIM." A vision-language NIM often
has a chat name (`gemma-4`, `qwen3.5`): when its model card says it reads images, set
`family=vlm`. A model-free image is `llm` or `vlm` only, never named by its labels.

| family | API | ready | smoke | credentials | `-u` | cache in the container | published on |
|---|---|---|---|---|---|---|---|
| `llm` | chat | `/v1/health/ready`, then `/v1/models` | one chat request | `NGC_API_KEY` | `"$(id -u):0"` | `/opt/nim/.cache` | every interface (as before) |
| `vlm` | chat | same | text, image and a text-only twin | `NGC_API_KEY` | same | same | same |
| `embedding`, `reranking` 2.x (native) | `/v1/embeddings`, `/v1/ranking` | same | the family request | one of `HF_TOKEN`, `NGC_API_KEY`, unless `weights_dir` | `"$(id -u)"` | `/opt/cache` and `/model` | `127.0.0.1` |
| `embedding`, `reranking` 1.x | same | same | same | `NGC_API_KEY` | `"$(id -u):0"` | `/opt/nim/.cache` | `127.0.0.1` |
| `bionemo` | REST, per NIM | `/v1/health/ready` only | the row's request, else none | the row's | none (image user) | `/opt/nim/.cache`, private folder | `127.0.0.1` |
| `other` | any | `/v1/health/ready` only | none | optional `NGC_API_KEY` | `"$(id -u):0"` | `/opt/nim/.cache` | `127.0.0.1` |

A catalog LLM and every model-free run render exactly what they always did. Ready is HTTP 200 on the
health route and nothing else: the body differs by family (`"ready": true`, `"status": "ready"`) and
Docker's health column is never evidence. A non-LLM API has no authentication, so it is published on
`127.0.0.1` unless `bind_address=0.0.0.0` is set, and the summary then says "published on every
interface: this API has no authentication".

## NeMo Retriever 2.x (native): `nemotron-embed`, `nemotron-rerank`
- The image holds no model and has no profile list: nothing is pinned (`profile_mode: automatic`) and
  `model_profile` is refused at validate with `profile_not_supported`. Ask the user which model to
  serve and set `engine_model_name` (for example `nvidia/Nemotron-3.5-Embed-1B-BF16`) and, if given,
  `precision` (`fp16` was run). Without it the NIM default runs and may download a larger model; the
  summary says so.
- Two mounts: the cache at `/opt/cache` and, with `weights_dir`, the model folder read-only at
  `/model`. The embedding NIM reads its files from `DIR/embed/`, the reranking NIM from `DIR/`
  itself; `validate` warns when the expected sub-folder is missing and refuses a folder that is not
  there (`retriever_weights_missing`) or holds no file (`retriever_weights_empty`). A root
  `config.json` is not required. With `weights_dir` no credential is asked.
- Without `weights_dir` the NIM refuses to start unless `HF_TOKEN` or `NGC_API_KEY` is set, even for
  a public model ("MODEL_PATH ... is not populated and downloading ... requires HF_TOKEN or
  NGC_API_KEY"; triage rule `retriever-weights-credential`). The script passes ONE name, the first
  that is set, by name. `NGC_API_KEY` alone also sets `NIM_ENGINE_MODEL_DOWNLOAD_PROVIDER=ngc`, because
  the NIM downloads from Hugging Face unless told otherwise (its public configuration page); a
  `download_provider` or `env` entry of the user is kept. Never ask for a value: the user exports it
  in the shell that runs the script.
- No key and no model files: download the public model files with the user's own tool into a folder
  (`DIR/embed` for the embedding NIM, `DIR` for the reranking NIM; each checked for one model), then
  set `weights_dir`. The mount is read-only; if a start fails writing beside the model files, report
  the first error line and ask.
- Ready took about 1 to 2 minutes with local weights; the budget is 30 minutes for a first
  download. The served id is the Hugging Face id: `verify.py` reads it from `/v1/models`.
- Smoke: `POST /v1/embeddings` with `input_type` query, or `POST /v1/ranking` with a query and three
  passages. A 404 or 405 is `wrong_route` (the family may be wrong). `GET /v1/metadata` has no
  profile field here: after a select hand-off `profile_check` is `not_applicable` (a hand-built run has none).

## NeMo Retriever 1.x (Triton images such as `llama-nemotron-embed-300m-v2`)
They list profiles, key on `NGC_API_KEY`, and cache at `/opt/nim/.cache` as the LLM images do. Their
rows are taken from the NIM's public page and were not run by the skill authors: the summary says so.
The protocol (native or Triton) comes from the image label, else the repository name, else a guess
that the summary prints.

## BioNeMo
A NIM's row is keyed by its NGC repository. Rows (the first start of each row was or was not run):

| NIM | key | shm, ulimits | smoke request | budget |
|---|---|---|---|---|
| `openfold/openfold2` | optional `NGC_API_KEY` | 16g | one authored sequence to `predict-structure-from-msa-and-template` (run live on image 2.5.0: HTTP 200 with a structure in 0.9 to 1.6 s) | 45 min, provisional |
| `mit/boltz2` | `NGC_API_KEY` | 16g; `output_dir` mounts at `/opt/nim/output` | one authored sequence to `/biology/mit/boltz2/predict` (public page, not run) | 60 min |
| `nvidia/genmol` | `NGC_API_KEY` | 2g, `memlock=-1`, `stack=67108864` | `/generate` with one authored masked fragment (public page, not run) | 30 min |
| any other | optional `NGC_API_KEY` | 16g | none: the result is `health_only` | 60 min |

- No `-u`: OpenFold2 failed under a host user with `Permission denied: '/opt/nim/workspace'`, so
  `run_as_host_user` is not applied unless the user insists (the summary then warns). Triage rule
  `bio-workspace-permission`.
- The cache folder is private and per run: `~/.cache/nim/bionemo/<run id>`, made with `mkdir -p`.
  `cache_mode=world_writable` makes the final folder writable by every local user (`mkdir -m 0777
  -p`, an approval line and a warning); nothing proves a NIM needs it. Never `chmod` an existing
  folder.
- The OpenFold2 budget is provisional: the page says under 3 minutes, and image 2.5.0 was ready in 83
  seconds with its weights already in the cache folder; a cold download of the weights was not timed.
  If ready takes long and no error appears, check `nvidia-smi` for another job and the host driver
  (the list below; triage rule `first-start-still-building`). A wait is `ceil(minutes x 60 / 480)`
  calls of `verify.py ready`: 6 for 45 minutes. Do not stop at the third: polling is not a failure retry, so keep going while `startup_budget_left_min` is above 0.
- OpenFold2 takes `NGC_API_KEY` as an optional key: it is passed by name only when it is set in the
  shell that runs the script, and a start without it stays allowed. Image 2.7.0 downloaded its
  weights without a key; image 2.5.0 with an empty cache folder and no key exited after about 5
  seconds with `Error downloading manifest: Authentication Error` (on a later start of the same
  case the text was `... requires an API key, but none was found`; triage rule `ngc-weights-auth`:
  export `NGC_API_KEY` by name, or mount a cache folder that already holds the weights with
  `cache_dir`). With the weights in the cache folder, 2.5.0 was ready in 83 seconds.
- `/v1/models` is optional here: ready is HTTP 200 on the health route; the smoke result names the
  NIM short name (`openfold2`) as its model. Other NIMs' flags known from public pages are not wired:
  MolMIM's key `NGC_CLI_API_KEY`, Evo 2's two GPUs and `NIM_VARIANT`, DiffDock's ulimits.

### Before you start a BioNeMo NIM
- Read the NIM's Prerequisites page and compare its minimum driver with the host driver (the
  environment file of nim-select has `driver_version`; `nvidia-smi` shows it). Say the result.
- Tell the user before applying, and say what was seen: OpenFold2 image 2.7.0 on a host driver of
  580.126 built 3 of its 5 per-model processors in about 2 minutes and then logged nothing for hours,
  with the GPU 100 percent busy and its memory flat, also on a second and on an idle GPU. Its page
  names a minimum driver of 590.44.01 (also for 2.5.0 and 2.6.0). The cause is not confirmed. Image
  2.5.0 on the same host was ready in 83 seconds, so an older tag can work.
- The health path is `/v1/health/ready` only. `/v2/health/ready` answered 500: never use it.
- Every BioNeMo start logs an INFO record "TagsBasedProfileSelector not able to find the profile: No
  matching profiles were found" and then "ManifestProfileSelector compatible profile selected". It is
  not an error, and triage ignores INFO records for `profile-not-found`.
- A start that stops logging after the `processor built` lines, with the GPU busy and its memory
  flat, is not a slow start once about 15 minutes have passed on an idle GPU: check the driver first.

## Vision-language
Smoke sends three requests: text, an image (a generated 64 by 64 PNG) and a text-only twin. It
passes when all three answer 200 and the image request's prompt tokens are more than the twin's
(`smoke_level: image`). When the family was told (user, select file, checkpoint) a failed image
request is `image_input_failed`; a text-only profile answers 400 "At most 0 image(s)". When the family
was only guessed from the name, the text request decides and the result carries "IMAGE INPUT NOT
VERIFIED". `--text-only` skips the image check, records `smoke_level: request` and says "IMAGE INPUT
NOT VERIFIED: only the text request was sent." Helm and the Operator stay available.

## Verify and smoke
- `verify.py ready` and `smoke` take `--kind` (`llm`, `vlm`, `embedding`, `reranking`, `bionemo`,
  `other`); with `--run` the run's family is used. `smoke --dry-run` prints the planned requests
  (method, path, the shape of the body, the size of an image, the timeout) and sends nothing; show it
  when the user wants to see what would be sent.
- `smoke --request-file FILE` sends one request of the user's: `{"path": "/route", "body": {...},
  "timeout_s": 120}`. The file is read once; a link or a file over 1 MiB is refused; the path may hold
  letters, digits and `. _ -` only; no string value may look like a credential (key names are not
  tested); `timeout_s` is at most 420. Its content is never printed or stored, only its basename and
  checksum; a refused answer shows the status, the content type and the names of the error fields.
  Bad file: `request_file_invalid`.
- Health only: when no request is known and no file is given, the result is `ok` with
  `smoke_level: health_only`, `verified: false`, `next: ask_user`. Say: "SMOKE NOT RUN: no documented
  cheap request is known for this NIM, so ready only proves that it answers its health route. It is
  not tested. Record it as ready but not tested? Give a request with --request-file to test one." Run
  `record` only after the user says yes. Never claim the NIM was tested.
- The smoke result keeps counts, a dimension and names, never an answer body.

## Kubernetes
Helm is refused for these families (`helm_chart_not_supported`) and the NIM Operator too
(`family_target_unsupported`), already by `nimdeploy.py new` (before it asks for any input of that
target) and again by the renderer: the nim-llm chart values do not fit them, and a native retriever needs
the `/model` mount that path does not render. Docker is the verified path. `other` is refused only
when the family came from the user, the select file or a label; a guess from the name gives a
warning. Say what is missing: a `/model` mount and the NIM's own manifest.

## The nim CLI runner
The script of `runner=nimcli` is `nim run MODEL -p PORT --gpus G -d`, with `--profile` or `-e` only when
set. It has no bind address, `-u`, `--shm-size`, `--restart`, weights mount or `NIM_ENGINE_*` variable,
and `-p PORT` publishes on every interface. These APIs have no authentication, so `nimdeploy.py new`
refuses this runner for an embedding, reranking, BioNeMo or told-`other` NIM
(`family_runner_unsupported`), and the renderer refuses it again after a `set`. Use the docker runner,
or say `family=llm` (or `vlm`) if the family was guessed wrongly. A vision-language NIM, or an `other`
NIM guessed from its name, is not refused: its summary says "every interface", ignores `bind_address`
as the script does, and says that the runner passes no `-u`, `--shm-size` or `--restart`.

## The approval summary
`family_spec` shows the family and its source, the protocol, the served model (or "NIM default (not
pinned)"), the user flag, the mounts, the credentials by name and which one the script passes, the
startup budget, the target, shm, ulimits, restart, where it is published, where the weights come
from, and `warnings`. Show it and every warning line before the token. For a native retriever say:
"Family: embedding (from the image name). Model: MODEL (you chose it; the image does not contain
one). Profile: none to pin; this NIM chooses its own build. Credentials by name: HF_TOKEN or
NGC_API_KEY (one is enough; NGC_API_KEY alone also selects the NGC download), not needed when you give
a weights folder. Published on 127.0.0.1 only. Smoke: POST /v1/embeddings with input_type query. A
first start can take up to 30 minutes."

## Endpoint keys
`nimdeploy.py record` writes these keys into `endpoint.json`, next to the base keys: every run gets
`family`, `family_source`, `profile_mode`, `verified`, `gpus`, `api`, `request_path`,
`health_path`, `smoke_level`, `smoke_checks`, `startup_seconds`, `nim_name`, `modalities` and
`runtime_env` (five allowlisted names with their values); an embedding NIM also `dimension` and
`input_type_required`. `model` is the served id that answered, or the short name for BioNeMo and
`other`. `verified` is false after a `health_only` smoke, and `smoke_level` says `health_only`.

## Tuning
nim-tune tunes vLLM-backed text LLM NIMs only. An embedding, reranking, BioNeMo or vision-language
NIM cannot be tuned with it: say so in one sentence. Offer this skill to run it (settings such as
precision, `NIM_ENGINE_PRECISION`, are set when it is deployed; ask the NIM's own docs for others) and
nim-benchmark to measure it.
