# Docs to read on every run

Read this in the `docs` step, after render and before validate. Fetch the pages listed for the
run's target with `curl -sL URL` (or your web fetch tool; if that is denied, use `curl`), read
only the facts named here, then record them:

`python3 "<SKILL_DIR>/scripts/nimdeploy.py" docs-check RUN --url URL --url URL --doc-version V --note "port=...; env=..."`

`--doc-version` is the version the pages state (for example `2.1.4`, or `2.1.x`). `--note` holds the
facts you took, so the approval summary can show them. If a page names a port or an override
variable that differs from the run's `container_port`, pass it with
`nimdeploy.py set RUN container_port=N --source docs`. Never rely on remembered values: the
`references/*.md` facts were fetched on the dates noted there and can be old.

If a page cannot be fetched, say so and ask the user. Only after the user agrees, record
`nimdeploy.py docs-check RUN --offline --reason TEXT`; the summary then says DOCS NOT CHECKED.
A docs check is valid for 60 minutes and is cleared when the image changes.

## docker (NIM LLM)
Base: `https://docs.nvidia.com/nim/large-language-models/latest/`
| page | extract |
|---|---|
| `get-started/quickstart.html` | the run example: required env vars, cache path, shm, GPU flag, port, health paths, the docs version |
| `reference/architecture.html` | the API port and its override variable, the health port, probe paths |
| `reference/environment-variables.html` | every `NIM_*` variable the run needs or may set (checklist below) and its default |
| `reference/advanced-configuration.html` | the priority order, the `NIM_*` to engine-flag mapping, the `NIM_PASSTHROUGH_ARGS` rules |
| `deployment/model-free-nim.html` | only for a model-free image: `NIM_MODEL_PATH` sources and credentials |

### Environment variables to confirm
Check each row against the pages above and put what you took into `--note`. The rows come from the
2.1.4 docs and can change in a newer version. Set a value only when the user asks for it or the docs
say the image needs it. Secrets are passed by name only, never as values.

| variable | what it does (docs 2.1.4) | how this skill sets it |
|---|---|---|
| `NGC_API_KEY` | needed only for production-branch (`-pb`) models, NIMs older than 2.0.10 and gated artifacts; the quickstart leaves it out when keyless access works | by name: `-e NGC_API_KEY` on Docker, the `ngc_secret` Secret on Kubernetes |
| `HF_TOKEN` | private or gated `hf://` models | by name: `pass_hf_token=true` on Docker, `hf_token_secret` on Kubernetes |
| `NIM_CACHE_PATH` | model cache inside the container, default `/opt/nim/.cache` | the host `cache_dir` is mounted there; it must be writable by group 0 |
| `NIM_SERVER_PORT` | external API port, default 8000 | read into `container_port` |
| `NIM_HEALTH_PORT` | port of the health endpoints, default `NIM_SERVER_PORT` | not set by this skill; `verify.py ready` checks the API port, so note a separate health port |
| `NIM_MODEL_PROFILE` | model profile, chosen from the GPU by default | `model_profile` (a model-free NIM: the generated name, for example `vllm-tp1-pp1`) |
| `NIM_MODEL_PATH` | model source (`hf://`, `ngc://`, `modelscope://`, a local folder) for a model-free image | `model_path` |
| `NIM_SERVED_MODEL_NAME` | the name shown by `/v1/models` | `served_model_name` |
| `NIM_MAX_MODEL_LEN`, `NIM_TENSOR_PARALLEL_SIZE`, `NIM_PIPELINE_PARALLEL_SIZE`, `NIM_KVCACHE_PERCENT` | context length, parallelism and GPU memory share; the profile sets the defaults | `nimdeploy.py set RUN env.NAME=value`; for a pinned run the profile name sets the parallel sizes, so the two parallel-size variables are set only for a run pinned by arguments (Kubernetes, `references/model-free.md`) |
| `HF_HOME` | Hugging Face cache folder inside the container | never through `env` (refused for a model-free run): the host `cache_dir` is the cache |
| `NIM_PASSTHROUGH_ARGS` | extra engine flags; setting it replaces the image's own value instead of adding to it | never through `env`: Helm `customArgs`, Operator `spec.args` |

Priority, highest first: container arguments, `NIM_PASSTHROUGH_ARGS`, `NIM_*` variables,
`runtime_config.json`, profile tags, internal values, defaults. `NIM_HTTP_API_PORT` is not on the
2.1.4 environment page; some images set it, so keep reading the port from the image (`container_port`).

## docker (NeMo Retriever embedding)
Read this for an embedding NIM (family `embedding`), and record what you took in `--note`.
Base: `https://docs.nvidia.com/nim/nemo-retriever/embedding/latest/`
| page | extract |
|---|---|
| `getting-started.html` | the run example: the mounts (cache, model folder), shm, the user, the port, the health route and the docs version |
| `environment-variables.html` | every `NIM_*` variable the NIM reads (checklist below) |
| `optimization.html` | that the 2.x NIM has no profiles to pin, and the precision it runs |
| `use-the-api-openai.html` | `POST /v1/embeddings` and its `input_type`, `GET /v1/models`, `GET /v1/metadata`, the health routes |

### Environment variables to confirm (NeMo Retriever 2.x)
| variable | what it does | how this skill sets it |
|---|---|---|
| `NIM_ENGINE_MODEL_NAME` | the model the NIM serves (its Hugging Face id); the image holds none | `engine_model_name` |
| `NIM_ENGINE_PRECISION` | the precision the engine runs (only `fp16` was run by the skill authors) | `precision` |
| `NIM_ENGINE_MODEL_DOWNLOAD_PROVIDER` | where the weights come from when the model folder is empty | `download_provider` (`hf` or `ngc`); without it the script sets `ngc` only when `NGC_API_KEY` is the credential it passes, and a user choice is kept |
| `NIM_ENGINE_COUNT`, `NIM_ENGINE_DEVICES` | how many engines run and on which devices | not set by this skill; one container gets the GPUs of `gpus` |
| `NIM_SERVER_SERVED_MODEL_NAME` | the id shown by `/v1/models` | not set by this skill |

## docker (NeMo Retriever reranking)
Read this for a reranking NIM (family `reranking`), and record what you took in `--note`.
Base: `https://docs.nvidia.com/nim/nemo-retriever/reranking/latest/`
| page | extract |
|---|---|
| `getting-started.html` | the run example: the mounts, shm, the user, the port, the health route and the docs version |
| `environment-variables.html` | every `NIM_*` variable the NIM reads; the checklist above (`NIM_ENGINE_MODEL_NAME`, `NIM_ENGINE_PRECISION`, `NIM_ENGINE_MODEL_DOWNLOAD_PROVIDER`, `NIM_ENGINE_COUNT`, `NIM_ENGINE_DEVICES`, `NIM_SERVER_SERVED_MODEL_NAME`) is the same |
| `optimization.html` | that the 2.x NIM has no profiles to pin |
| `use-the-api-openai.html` | `POST /v1/ranking` (a query, passages, the `logit` of each), `GET /v1/models`, the health routes |

## docker (NeMo Retriever 1.x)
Read this for an older embedding or reranking image that lists profiles (for example `llama-nemotron-embed-300m-v2`).
| page | extract |
|---|---|
| `https://archive.docs.nvidia.com/nim/nemo-retriever/text-embedding/1.10.0/getting-started.html` | the run example, `NIM_MODEL_PROFILE`, the cache at `/opt/nim/.cache`, the key, the health route |

## docker (BioNeMo)
Read this for a BioNeMo NIM (family `bionemo`): protein, molecule or genome NIMs with a REST API of their own.
Index: `https://docs.nvidia.com/nim/bionemo/llms.txt`; then, for the NIM at hand, its `get-started` and `endpoints` (or `example-requests`) pages named there.
| page | extract |
|---|---|
| the NIM's `get-started` page | the run command flags (shm, ulimits, user), the key variable it needs, the cache folder, the health route and the supported GPUs |
| the NIM's `endpoints` or `example-requests` page | the request path and one minimal body, and how a failure is reported (a body field, not only the HTTP status) |

### Environment variables to confirm (BioNeMo)
| variable | what it does | how this skill sets it |
|---|---|---|
| `NIM_OUTPUT_PATH` | where the NIM writes results (Boltz-2) | rendered with `/opt/nim/output` when `output_dir` is set |
| `NIM_HTTP_API_PORT` | the API port | read from the image into `container_port` |
| `NIM_VARIANT` | the model variant (Evo 2) | not wired: ask the NIM's docs |
| `NIM_MODEL_PROFILE` | the profile (Boltz-2) | `model_profile`, only if the user copied one |

## docker (VLM)
Read the NIM LLM pages above and, for a vision-language NIM (family `vlm`), also:
| page | extract |
|---|---|
| `https://docs.nvidia.com/nim/vision-language-models/latest/get-started/quickstart.html` | the `image_url` content part of a chat request and the image limits (the page may say it is no longer updated) |

## model-free NIM (every target)
Read these pages as well when the image name contains `model-free`, and record what you took in `--note`.
Base: `https://docs.nvidia.com/nim/large-language-models/latest/`
| page | extract |
|---|---|
| `deployment/model-free-nim.html` | the `NIM_MODEL_PATH` sources and the credentials each needs, the generated profile names, the arguments the image takes, the docs version |
| `deployment/model-download.html` | the `hf://ORG/NAME[:REVISION]` and `ngc://` source syntax and what each source reads |

## helm (nim-llm chart)
| page | extract |
|---|---|
| `https://docs.nvidia.com/nim/large-language-models/latest/deployment/kubernetes-deployment/helm-k8s.html` | chart values (image, model, persistence, resources, customArgs, env), service name and port, the chart version |
| `https://docs.nvidia.com/nim/large-language-models/latest/reference/environment-variables.html` | env vars and the API port override |

## nim-operator
| page | extract |
|---|---|
| `https://docs.nvidia.com/nim-operator/latest/service.html` | NIMService fields (`image`, `authSecret`, `storage.nimCache`, `expose`, probes), apiVersion, the Operator version |
| `https://docs.nvidia.com/nim-operator/latest/cache.html` | NIMCache fields (`source.ngc`, `model` filters, `storage.pvc`) |
| `https://docs.nvidia.com/nim/large-language-models/latest/deployment/kubernetes-deployment/nim-operator-deployment.html` | the LLM example, probe defaults, the minimum Operator version |
