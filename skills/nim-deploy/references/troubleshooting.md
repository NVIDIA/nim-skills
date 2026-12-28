# Troubleshooting

Read this in `diagnose`, after `verify.py triage` printed matches (or none), and before any retry.
`scripts/log-triage.json` holds the patterns; `triage` prints the matching `id`, `meaning`, `fix`
and the log line. Show them to the user, then ask which fix to take. Change an input only with
`nimdeploy.py set RUN key=value` after `diagnose` > `render`; the old approval does not carry over.

| id | log sign | meaning | fix |
|---|---|---|---|
| `cuda-oom` | `CUDA out of memory`, `OutOfMemoryError`, `No available memory for the cache blocks` | model, KV cache or activations do not fit | lower the context length (`NIM_MAX_MODEL_LEN`, `--max-model-len`), lower GPU memory use, pick a smaller or quantized profile, or add GPUs (tensor parallel) |
| `ngc-401` | `401 Unauthorized`, `Invalid NGC_API_KEY` | NGC rejected the credentials for the image or the model | the user exports a valid `NGC_API_KEY` (never in a file) and logs in to `nvcr.io`; on Kubernetes recreate the pull secret and the key secret |
| `no-gpu` | `could not select device driver ... [[gpu]]`, `No CUDA GPUs are available`, `unknown or invalid runtime name: nvidia` | the container cannot see a GPU | the user installs the NVIDIA Container Toolkit and configures the docker runtime; check with an `nvidia-smi` container |
| `profile-not-found` | `No compatible profile`, `NIM_MODEL_PROFILE ... not valid` | no profile fits the GPUs, or the named profile is not in this image | stop and ask; list profiles (`references/docker.md`). A profile from nim-select is never dropped: select again for this image. Else, with the user, choose a compatible one or change the GPU count |
| `port-in-use` | `Address already in use`, `port is already allocated` | the host port is taken | ask for a free port; the owner shows with `ss -ltnp` or `docker ps --filter publish=PORT` |
| `hf-token` | `GatedRepoError`, `Cannot access gated repo`, `Invalid user token` | the Hugging Face model is gated or the token is missing | the user provides a token with access, exported (docker, `pass_hf_token=true`) or in a secret (`hf_token_secret`); never in a rendered file |
| `image-pull-backoff` | `ImagePullBackOff`, `ErrImagePull`, `manifest unknown` | the image cannot be pulled: wrong tag or missing pull secret | check the tag exists, check the namespace has an `nvcr.io` pull secret and the manifest references it |
| `insufficient-gpu` | `Insufficient nvidia.com/gpu` | no node has enough free GPUs | lower `gpus`, `tp` or `replicas`, or ask the user to free GPUs (`kubectl describe nodes --context CTX`) |
| `shm-too-small` | `Bus error`, `unable to allocate shared memory`, `/dev/shm` too small | shared memory too small for NCCL or the data loader | docker: `shm_size=16g` or more; Kubernetes: memory-backed `/dev/shm` |
| `hf-model-access` | `Authentication error: The requested operation requires authentication`, `Error generating profile from repo_ids` | a model-free start: the Hugging Face repository was not found, or it is gated or private (Hugging Face answers the same for both) | check the id on huggingface.co; if gated, accept its terms on the account that owns the token, set `pass_hf_token=true` (`hf_token_secret` on Kubernetes) and have the user export `HF_TOKEN`; never in a file, a command or the chat |
| `unsupported-architecture` | `Model architectures [...] are not supported` | the engine in the image does not know the architecture | a newer image tag or another model; `--trust-remote-code` only with the user's explicit yes |
| `kv-cache-too-small` | `larger than the KV cache`, `estimated maximum model length is` | the context length does not fit the KV cache | `--max-model-len N` (N from the message), more GPU memory use (`--gpu-memory-utilization`, at most 0.95), or more GPUs |
| `cache-permission` | `PermissionError: [Errno 13]` under `/opt/nim` or the cache (not `Permission denied: '/opt/nim/workspace...'`: that is `bio-workspace-permission`) | the NIM cannot write its cache folder | keep `run_as_host_user=true` and use a cache folder the user owns (never open it to everyone); Kubernetes: `fsGroup 0` |
| `disk-full` | `No space left on device`, `Errno 28`, `Evicted` | the disk or volume is full | free space or enlarge `cache_size`; bf16 weights need about 2 bytes per parameter plus 20 percent |
| `tp-gpu-mismatch` | `World size (N) is larger than the number of available GPUs` | the tensor parallel size is above the GPUs the container sees | set the profile to a size at most the GPUs named: `nimdeploy.py set RUN gpus=N` |
| `gpu-memory-busy` | `Free memory on device cuda:0 (X/Y GiB) on startup is less than desired GPU memory utilization` | another process, often a running NIM (about 90 percent of each GPU), holds GPU memory | use idle GPUs or lower `--gpu-memory-utilization` |
| `model-path-missing` | `Error downloading manifest: No such file or directory`, `config.json` missing | the local model folder or its `config.json` is not in the container | check `model_path`; a Hugging Face cache snapshot is links that leave the folder: copy it with real files (`cp -L`) |
| `model-source-creds` | `NoCredentialsError`, `Unable to locate credentials` | the source needs credentials that were not passed | use `hf://`, `ngc://` or a local folder |
| `engine-arg-unrecognized` | `error: unrecognized arguments: ...` (exit 2) | an `extra_args` entry the engine does not accept: underscore or capital spelling, a typo, or a flag this version lacks | write it in lower case with hyphens and the full flag name, then set `extra_args` and render again |
| `stale-cache-manifest` | `Not falling back to the cached manifest ... generated for another model or backend` | the cache folder was filled by another model or engine | use an empty cache folder no other model shares (`cache_dir`); never clear a folder another run uses |
| `retriever-weights-credential` | `MODEL_PATH ... is not populated and downloading ... requires HF_TOKEN or NGC_API_KEY` | a native NeMo Retriever NIM has an empty model folder and no credential reached it | the user exports `HF_TOKEN` or `NGC_API_KEY` in the shell that runs the script (by name only), or mounts a folder that holds the model files (`weights_dir`; `references/families.md`) |
| `bio-workspace-permission` | `PermissionError: [Errno 13] Permission denied: '/opt/nim/workspace'` | a BioNeMo image runs as its own user and was started as another one (or a chat NIM could not write there) | choose by family: BioNeMo, leave `run_as_host_user` unset; other, set `run_as_host_user=false` (unset keeps its `-u` default); then render and approve again; chat NIM (`llm`, `vlm`), keep `run_as_host_user=true` and use a cache folder the user owns; do not change the permissions of the image's folders |
| `first-start-still-building` | `registered N alphafold2 pTM models` (only when no error rule matched) | the first start is still preparing its per-model kernels: slow, not a failure | no error yet: check `nvidia-smi` for another job on the GPU and keep waiting inside the budget |

## Other signs
- Readiness stays 503 for a long time: large models load slowly. Docker: wait and read the log.
  Operator: raise `startup_failure_threshold` (default 120 x 10 s = 20 minutes; a model-free run
  derives it from `startup_timeout_min`). A model-free first start is waited out in chunks
  (`references/model-free.md`); a container that has exited ends the wait at once, one that Docker
  is still restarting does not.
- `profile` mismatch on SGLang vs vLLM images: the profile name starts with the engine
  (`vllm-...`, `sglang-...`).
- Smoke test returns 404 for the model: use the id from `GET /v1/models` (`--model ID`).

## Rules
Look at the triage output and this page before a retry. Three visits to a state is the limit for failure retries; after
that stop and show the user every error so far. Readiness polling is not a retry: while
`startup_budget_left_min` is above 0, keep running `verify.py ready` (a BioNeMo or model-free start). A run with a
startup budget waits in chunks, so `wait_ready` and `diagnose` have a higher limit there that starts again at each
apply (`references/model-free.md`).
