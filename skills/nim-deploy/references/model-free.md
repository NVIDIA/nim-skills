# Model-free NIM

Read this when the image name contains `model-free`, the model is `hf://...` or a folder, or a
select or tune file says `model_free`. A model-free NIM (`vllm-model-free-nim`,
`sglang-model-free-nim`) is one generic image. It has no model inside: it serves the checkpoint named
by `NIM_MODEL_PATH` (the run input `model_path`) and generates its profiles when it starts. The
model-free repository `model-free-nim` (no engine prefix) is End of Support (last tag 2.0.13) and
is refused with `model_free_end_of_support`. Docs: `deployment/model-free-nim.html` and
`deployment/model-download.html` under the NIM LLM docs (`references/docs-sources.md`).

## Inputs

| input | rule |
|---|---|
| `image` | an explicit tag, never `latest`; none chosen: nim-select `model-free` picks it, or ask "vLLM or SGLang model-free NIM?" |
| `model_path` | the source: `hf://ORG/NAME[:REVISION]`, `ngc://ORG[/TEAM]/NAME:VERSION`, or an absolute folder (Docker only). A bare `ORG/NAME`, a relative path, a query string (`?file=`), `@`, `%`, spaces and any credential are refused (`model_source_invalid`). `s3://`, `gs://` and `modelscope://` need variables this skill cannot pass by name: `model_source_credentials_unsupported` |
| `gpus` | no default for a model-free image: ask which GPUs. The profile must match them |
| `model_profile` | the pin: a generated profile NAME such as `vllm-tp1-pp1` (or an id copied from the listing) |
| `served_model_name` | default: `ORG/NAME` of the source, the folder name for a local folder; shown in the summary |
| `extra_args` | engine arguments after the image (below) |
| `pass_hf_token` | Docker: `yes` for a gated or private Hugging Face model; the user exports `HF_TOKEN` |
| `hf_token_secret` | Kubernetes: for such a model, the name of the Secret that holds `HF_TOKEN`; never `pass_hf_token` there |
| `startup_timeout_min` | 1 to 240: the budget for the first start (default 60 remote, 20 local) |
| `skip_fit_listing` | `yes` only after the user declined the listing check |
| `confirm_remote_code` | `yes` only with the user's explicit yes (below) |
| `family` | `llm` or `vlm`, from the hand-off (a `family_source` of `default` is not taken: the run reads as `llm` anyway); shown in the summary with where it came from |

A revision with no commit pinned (`main`) moves: the summary says "not pinned (main)".

## The pin: the generated profile name

The NIM generates its profiles per start, from the tensor parallel (TP), pipeline parallel (PP) and
LoRA tags: `vllm-tp<N>-pp<M>` and `vllm-tp<N>-pp<M>-feat_lora`, N in 1, 2, 4, 8 and M in 1, 2, 4 on
2.1.7. The names carry no precision and no hash. `NIM_MODEL_PROFILE=vllm-tp1-pp1` pins one, and
`/v1/metadata` reports the active `profile_name` and `profile_id` after the start: `verify.py ready`
prints it as `profile_check` (`confirmed`, `mismatch`, `not_confirmed`; `not_applicable` when no
profile is pinned). Pin the name nim-select or nim-tune handed off, or one copied from the listing.
With no file, the form `vllm-tp<N>-pp1` with N the GPUs named is the generated name (the listing
check says whether this image prints it: `profile_not_listed` otherwise). Never use a profile id
the script did not print; the name the script prints is fine.

- The profile NAME and the arguments must agree: an explicit `--tensor-parallel-size` overrides the
  profile, so a disagreement is refused (`parallel_size_mismatch`). TP x PP must equal the GPUs named
  (`gpus=all` with a pin is allowed with a warning). TP must be 1, 2, 4 or 8 and PP 1
  (`parallel_size_unsupported`).
- An argument and the env must agree too: `--tensor-parallel-size` in `extra_args` and
  `NIM_TENSOR_PARALLEL_SIZE` (likewise `--pipeline-parallel-size` and `NIM_PIPELINE_PARALLEL_SIZE`)
  with different values are refused (`parallel_size_mismatch`). Set the size once. On Kubernetes a
  run pinned by arguments alone (no `model_profile`) is rendered with the sizes as the env
  `NIM_TENSOR_PARALLEL_SIZE` and `NIM_PIPELINE_PARALLEL_SIZE`, and the size arguments are removed
  from `customArgs` or `spec.args`; the size is the one the summary shows. With a `model_profile`
  the render keeps the arguments and the env as given: the profile is the env `NIM_MODEL_PROFILE`,
  and a size in `extra_args` stays an argument.
- No profile and no TP argument (the user built the run alone): exactly one GPU implies TP 1; more
  GPUs are `engine_not_pinned`. Set `model_profile` or `extra_args='--tensor-parallel-size N'`.
- SGLang: names of its profiles are not verified, so a hand-off pins it by the arguments
  (`--tensor-parallel-size N`; on Kubernetes the env `NIM_TENSOR_PARALLEL_SIZE` and
  `NIM_PIPELINE_PARALLEL_SIZE`). The summary warns "SGLang start not verified".

## Engine arguments and env

Arguments go after the image. Write them the documented way, with hyphens: the NIM rejects the
underscore spelling (`--max_model_len` ends the container with exit 2), and its parser is case sensitive, so underscores and capitals in a long option are refused here.
Refused (`engine_arg_refused`): `--model` and a first token that is not an option, `--host`,
`--port`, `--served-model-name`, `--api-key`, `--hf-token`, `--ssl-*`, `--middleware`, any option with
`plugin` in its name, `--logits-processors`, `--worker-cls`, `--allowed-local-media-path`,
`--code-revision`, `--hf-overrides`, `--hf-config-path`, `--load-format`, `--config` (it reads a
file that would override every refusal), `--chat-template`, `--tokenizer`, `--tokenizer-mode`,
`--lora-modules`, `--speculative-config`, `--otlp-traces-endpoint`, `--kv-transfer-config`,
`--kv-events-config`, `--data-parallel-address`, `--master-addr`, `--headless`,
`--distributed-executor-backend`, `--root-path`. A shortened flag that is the start of one of these
(three characters or more) is refused too: write the full flag.

Documented set (not listed as unreviewed): `--tensor-parallel-size`, `--pipeline-parallel-size`, `--max-model-len`,
`--enable-lora`, `--gpu-memory-utilization`, `--kv-cache-dtype`, `--max-num-seqs`,
`--max-num-batched-tokens`, `--enable-prefix-caching`, `--enable-chunked-prefill`, `--dtype`,
`--quantization`, `--enable-auto-tool-choice`, `--tool-call-parser`, `--reasoning-parser`. Any other
flag is allowed and listed in the summary as "unreviewed engine argument: X" (never silent).

Env refused (`env_refused`): `NIM_PASSTHROUGH_ARGS`, `HF_ENDPOINT`, `HF_HUB_ENDPOINT`,
`AWS_ENDPOINT_URL`, `AWS_ENDPOINT_URL_S3`, `MODELSCOPE_ENDPOINT`, `REQUESTS_CA_BUNDLE`,
`SSL_CERT_FILE`, `SSL_CERT_DIR`, `CURL_CA_BUNDLE` (they can send a token to another host),
`PYTHONPATH`, `PYTHONSTARTUP`, `PYTHONHOME`, `LD_PRELOAD`, `LD_LIBRARY_PATH` (they load code),
`VLLM_PLUGINS`, `VLLM_ALLOW_RUNTIME_LORA_UPDATING`, `VLLM_USE_MODELSCOPE`, `HF_HOME`,
`HF_HUB_CACHE`, `TRANSFORMERS_CACHE`, `NIM_CACHE_PATH` (use `cache_dir`), `NIM_REPOSITORY_OVERRIDE`.
Proxy variables are accepted with a summary warning; any other name outside `NIM_MODEL_PATH`,
`NIM_SERVED_MODEL_NAME`, `NIM_MODEL_PROFILE`, `NIM_MAX_MODEL_LEN`, `NIM_LOG_LEVEL`,
`NIM_HTTP_API_PORT` is listed as `env_unreviewed`. Set each value once: `served_model_name`,
`model_path` and `model_profile` as inputs and again as env are `model_input_duplicate`; a context
length as argument and as `NIM_MAX_MODEL_LEN` with two values is too (the same value keeps the argument).

Code from the model repository: `--trust-remote-code` and `NIM_TRUST_CUSTOM_CODE=true` run that
code inside a container that holds `HF_TOKEN` when it is passed (and `NGC_API_KEY` for an `ngc://`
source). They are refused unless the user said yes in words (`confirm_remote_code=yes`), the source
is `hf://` pinned to a 40-character commit, and the summary shows its red-line warning. Offer a newer
image tag or another model first.

## A local folder

`model_path=/abs/folder` is mounted read-only at the same path, and the script stops before
`docker run` if the folder is gone. The folder must exist, hold `config.json`, and hold real files:

- The container can read everything under the folder: the summary says how many files and GB.
  `/`, the home folder itself, system folders, a few broad folders (`/var`, `/data`, `/opt`, ...)
  and credential folders (`~/.ssh`, `~/.aws`, `~/.kube`, `~/.cache/huggingface`, ...) are refused.
- When `model_path` is a link (for example `/data/models/current`), the script mounts the real
  folder the link pointed to when it was rendered, at the path as written, and the summary shows
  that mount, read from the approved script. If the link points elsewhere by the time of the
  summary, the mount stays the one the token approves and the note says where the link points now:
  render and validate again to mount the new folder.
- A link that leaves the folder is `local_model_symlink_escape`. A Hugging Face cache `snapshots/`
  folder is the usual case: its files are links into `../../blobs`, which are not there inside the
  container (`Error downloading manifest: No such file or directory`). Copy it with real files
  (`cp -L`, or `huggingface-cli download --local-dir DIR`) and use that folder.
- A pipe, socket or device in the folder is `local_model_not_regular`; more than 20,000 entries or
  12 levels is `local_model_too_large`. File content is never read or printed.
- Kubernetes has no host mounts: a local folder there is `local_model_unsupported_on_kubernetes`.

## The listing check (Docker)

Before the approval a model-free Docker run needs the NIM's own `list-model-profiles` on this host,
because only it knows whether the profile fits. `validate.py` says `fit_listing_required` and
`next: fit_listing` until the check is recorded. The flow:

1. `profiles.py command --run RUN` prints the exact command, what it does and a token. Show them to
   the user. It pulls the image when the host lacks it (11.4 GB to download, 28.5 GB on disk for the
   public vLLM image), starts a short container that uses the run's GPUs for about 20 seconds, and
   reaches the model source over the network. A registry other than `nvcr.io/nim/` is named.
2. The user sends the token. Only then run `profiles.py run --run RUN --token T`; never type the
   token yourself and never type the `docker run ... list-model-profiles` form (the guard denies it).
   A pull that takes longer than 480 seconds ends with `pull_in_progress`: run the same command again.
3. The result is recorded as `fit_check` (the raw listing is not stored) and shown in the summary:
   `compatible`; `low_memory` (the NIM's own `try --max-model-len=M` hint); `unparsed` (warning);
   `incompatible` blocks with `model_does_not_fit`; a pinned name the listing does not print blocks
   with `profile_not_listed`. A change of image, source, profile, arguments or GPUs makes the check
   stale (`not_checked`): run it again.
4. The user may decline: `nimdeploy.py set RUN skip_fit_listing=yes`; the summary says so. A listing
   the user ran by hand: `profiles.py check --run RUN --file F` (recorded as "supplied by the user").

What the listing is: it estimates at the model's default full context length (`--max-model-len` is
not applied to it), and it sorts profiles by the free memory of the GPUs it sees, so a busy GPU gives
`low_memory` or `incompatible`. The summary warns when it saw another number of GPUs than the run names.

Never read a running NIM's GPU memory as the fit: vLLM reserves about 90 percent of every GPU it uses
whatever the model size. When GPUs look busy because a model-free NIM runs, say it holds about 90
percent of each GPU it uses.

## Keys by name

| run | needs |
|---|---|
| catalog NIM | `NGC_API_KEY` |
| model-free `hf://` or local, Docker | no key (the public image pulls without a login, the Hub is read without one) |
| model-free `hf://` gated or private | `HF_TOKEN` (Docker: `pass_hf_token=yes`; Kubernetes: Secret `hf_token_secret`) |
| model-free `ngc://` | `NGC_API_KEY` |
| any model-free run on Kubernetes | the pull Secret `ngc_secret` stays |

The script writes `: "${NAME:?...}"` and `-e NAME` only for the names the run needs. Values never
go into a file, a command or the chat: the user exports them.

## First start and the wait

A first start downloads the weights into the cache folder, then builds the profiles: minutes for a
small model, much longer for a large one. The image defines no HEALTHCHECK, so Docker's health
column is not evidence; readiness is `GET /v1/health/ready` answering 200.

- `wait_ready` prints `verify.py ready ... --timeout S --interval 5` with S at most 480 seconds and
  `facts.tool_timeout_ms`: run it with that tool timeout, or in the background, and read the output
  when it exits. Exit 4 with `startup_budget_left_min` above 0 means keep waiting, not failure: run
  `facts.then_command` (the same command) again; `verify.py triage` is read-only in between.
- The budget is `startup_timeout_min` counted from the first `wait_ready` after the last apply. When
  it is spent `verify.py ready` stops and the next step is a question to the user.
- Every chunk enters `wait_ready` and ends in `diagnose`, so a run with a budget may enter each of
  them 30 times per apply (one per chunk plus 5 when the budget is above 200 minutes: 35 at 240).
  The count starts again at every apply, as the budget does: after a failed start, a corrected
  input (a longer `startup_timeout_min` too) and a new approval, the new start has the whole limit.
  `render` and `apply` keep their limit of three visits for the whole run, so a run has at most
  three applies. `facts.attempts` still counts the whole run.
- A container that has exited ends the wait at once: `facts.container` has the status, exit code
  and restarts. Run `verify.py triage --docker NAME`; do not retry without a changed input.
- A container that Docker is restarting (`restarting`) does not end the wait: a retry can come up,
  for example after a network blip during the download. A model-free run restarts a failed start
  at most 3 times (`on-failure:3`) and is `exited` once the last one fails. With `restart=always`,
  `unless-stopped` or `on-failure` without a limit the container is never `exited` by itself: only
  the `ready` timeout and the startup budget end that wait, and `verify.py triage --docker NAME`
  (read-only) shows the crash loop in the log.
- When the health check answers 200, `verify.py ready` reads `GET /v1/models` once: `facts.models`
  lists the served ids and `facts.max_model_len` is the context length of the first model listed,
  from the same answer. The length is left out when that entry has none or an invalid one (not an
  integer from 1 to 67,108,864); an answer with no model entry counts as not ready.
- On Kubernetes the Operator's startup probe is set from the budget (minutes x 6 probes of 10 s).
  The Helm chart's probes are not changed: a long first start on Helm can be killed by them, so a
  long first start is verified on Docker and the Operator only.

## From nim-select and nim-tune

`nimdeploy.py new --target docker --from select.json [--from recommended_config.json]` maps the
file: image, source, served name, the profile NAME, GPUs, `engine_args` as `extra_args`, `family`,
`pass_hf_token` (or a question for `hf_token_secret`), and on Kubernetes `cache_size` for a large
model. A tune result adds its tuned `args` after select's `engine_args`; a tuned argument that
repeats `--max-model-len`, `--gpu-memory-utilization` or `--kv-cache-dtype` with another value is
`handoff_disagree`. A hand-off with `profile_mode: args` (SGLang) pins by the arguments; the file is
refused unless its image, source, profile and GPU count pass the checks above. An image tag change
after the hand-off keeps the NAME and says to run the listing again.

## Triage

`verify.py triage` rule ids for a model-free run: `hf-model-access` (a missing repository and a
gated one look the same: check the id, accept the model's terms, pass the token), `hf-token`,
`unsupported-architecture`, `kv-cache-too-small` (set `--max-model-len N` from the message),
`tp-gpu-mismatch`, `gpu-memory-busy` (another process holds GPU memory: use idle GPUs or lower
`--gpu-memory-utilization`), `model-path-missing` (including the snapshot-links case),
`cache-permission`, `disk-full`, `model-source-creds`, `profile-not-found`.

## Errors

| code | exit | meaning and fix |
|---|---|---|
| `model_source_invalid` | 2 | the source breaks the grammar; use `hf://ORG/NAME[:REV]`, `ngc://...` or an absolute folder |
| `engine_arg_refused`, `env_refused` | 2 | a refused argument or variable (above) |
| `bad_input` (`model_free=no` on a model-free image) | 2 | leave `model_free` unset: the image repository decides, and the source, argument and env checks stay on |
| `model_input_duplicate` | 2 | one value given twice; set it once |
| `local_model_unsupported_on_kubernetes` | 2 | a folder on Helm or the Operator |
| `local_model_missing`, `local_model_no_config`, `local_model_symlink_escape`, `local_model_not_regular`, `local_model_too_large` | 3 | the folder problems above |
| `model_source_credentials_unsupported` | 3 | `s3://`, `gs://`, `modelscope://` |
| `model_free_end_of_support` | 3 | use `vllm-model-free-nim:<version>` |
| `engine_not_pinned`, `parallel_size_mismatch`, `parallel_size_unsupported` | 3 | the pin rules above |
| `fit_listing_required`, `listing_token_mismatch` | 3 | run `profiles.py command`, show it, use the user's token |
| `model_does_not_fit`, `profile_not_listed` | 3 | the NIM's own listing: other GPUs, a smaller context, a name it prints, or another model |
| `pull_in_progress` | 3 | repeat the same `profiles.py run` command |
| `listing_failed` | 4 | the listing container failed or timed out; check GPUs, network and keys, retry once, or skip it |

## Limits

No SGLang start and no Helm long start was run by this skill. The pin together with `--max-model-len`,
the pin together with `NIM_MAX_MODEL_LEN` and a `vllm-tp2-pp1` pin on two GPUs were started on image
2.1.7 and reported the pinned profile (by hand with `docker run`, not through this skill). The
estimate of nim-select is not the listing. A model-free NIM is not a tuned model-specific build:
compare a model-free run with a model-specific one inside the same family only, naming the engine
arguments.
