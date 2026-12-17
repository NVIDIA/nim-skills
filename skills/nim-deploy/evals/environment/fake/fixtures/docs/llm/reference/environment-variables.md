> This page is for version 2.1.7 (Latest) (default).
> For other versions, use one of these documentation indexes:
> - 2.1.7 (Latest) (default): https://docs.nvidia.com/nim/large-language-models/2.1.7/llms.txt
> - 2.1.6: https://docs.nvidia.com/nim/large-language-models/2.1.6/llms.txt
> - 2.1.5-pb7: https://docs.nvidia.com/nim/large-language-models/2.1.5-pb7/llms.txt
> - 2.1.5: https://docs.nvidia.com/nim/large-language-models/2.1.5/llms.txt
> - 2.1.4: https://docs.nvidia.com/nim/large-language-models/2.1.4/llms.txt
> - 2.0.13: https://docs.nvidia.com/nim/large-language-models/2.0.13/llms.txt
> - 2.0.12: https://docs.nvidia.com/nim/large-language-models/2.0.12/llms.txt
> - 2.0.11: https://docs.nvidia.com/nim/large-language-models/2.0.11/llms.txt
> - 2.0.10: https://docs.nvidia.com/nim/large-language-models/2.0.10/llms.txt
> - 2.0.4-pb6: https://docs.nvidia.com/nim/large-language-models/2.0.4-pb6/llms.txt
> - Archive: https://docs.nvidia.com/nim/large-language-models/archive/llms.txt

> For clean Markdown of any page, append .md to the page URL.
> For a complete documentation index, see https://docs.nvidia.com/nim/large-language-models/llms.txt.

# Environment Variables

> Set NIM LLM and VLM environment variables for caching, logging, model profiles, credentials, and other runtime behavior when you start the container.

NIM environment variables provide a common configuration interface for vLLM and
SGLang images. Refer to the relevant feature guides for backend-specific
behavior. Use arguments supported by the engine in your image when you set
`NIM_PASSTHROUGH_ARGS` or `NIM_SPECDEC_ARGS`. Pass environment variables with
the `-e` flag when you run the container.

```bash
docker run -d --rm --gpus all \
  -p 8000:8000 \
  -v "$LOCAL_NIM_CACHE:/opt/nim/.cache" \
  -e NIM_MODEL_PATH=hf://meta-llama/Llama-3.1-8B-Instruct \
  -e NIM_SERVER_PORT=8000 \
  -e NIM_LOG_LEVEL=INFO \
  -e NGC_API_KEY \
  -e HF_TOKEN \
  <image>
```

## General Environment Variables

The following variables apply to typical container deployments. Later sections document model selection, adapters, writable paths, authentication, TLS, CORS, and advanced runtime toggles.

### Logging

The following variables control log format and verbosity:

#### `NIM_LOG_LEVEL`

Controls the verbosity of NIM log output.
Accepts standard Python logging levels:
`DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`.

* **Default:** `None` (uses application default)
* **Type:** string
* **Example:** `NIM_LOG_LEVEL=DEBUG`

#### `NIM_JSONL_LOGGING`

Enables structured JSON Lines (JSONL) log output.

* **Default:** `False`
* **Type:** boolean
* **Example:** `NIM_JSONL_LOGGING=true`

For usage details and examples, refer to [Logging and Observability](/nim/large-language-models/reference/logging-and-observability).

### Server

The following variables control server and health-check ports:

#### `NIM_SERVER_PORT`

Port for the external-facing HTTP API server.

* **Default:** `None` (uses container default)
* **Type:** integer
* **Example:** `NIM_SERVER_PORT=9000`

#### `NIM_HEALTH_PORT`

Port for the proxy health endpoints (`/v1/health/live` and
`/v1/health/ready`).

* **Default:** `None` (defaults to `NIM_SERVER_PORT`)
* **Type:** integer
* **Example:** `NIM_HEALTH_PORT=8001`

### Model Cache

The following variable controls the model cache location inside the container:

#### `NIM_CACHE_PATH`

Directory path for the model and artifact cache inside the NIM container.

* **Default:** `/opt/nim/.cache`
* **Type:** string
* **Example:** `NIM_CACHE_PATH=/mnt/models/.cache`

The following variable controls the timeout in seconds for the model cache discovery:

#### `NIM_CACHE_PROBE_TIMEOUT`

Deadline in seconds for the initial artifact-cache reachability probe at startup.
If `NIM_CACHE_PATH` is on an unreachable NFS/CIFS/FUSE mount, the container
exits within this deadline instead of hanging until the OS TCP timeout.

* **Default:** `60`
* **Example:** `NIM_CACHE_PROBE_TIMEOUT=120`
* **Type:** `integer`

### Harmony Tokenizer

`TIKTOKEN_ENCODINGS_BASE` selects external Harmony vocabulary files for GPT-OSS.
Leave it unset in images using `oss-harmony`, which embeds the vocabularies.
In images using `openai-harmony`, retain the image's nonempty path and bundled
files. For the image-specific requirements, refer to
[Harmony Vocabularies for GPT-OSS](/nim/large-language-models/deployment/air-gap-deployment#harmony-vocabularies-for-gpt-oss).

## Model Configuration

The following variables control model selection, model loading, and related runtime behavior:

### `NIM_MODEL_PROFILE`

Selects which model profile to use. Profiles define a validated
combination of the inference engine in the image (vLLM or SGLang), model
variant, precision, and parallelism settings for a given GPU configuration.
Refer to [Model Profiles and Selection](/nim/large-language-models/deployment/model-profiles-and-selection) for the naming format
`<backend>-<precision>-tp<N>-pp<M>`. Run `list-model-profiles` inside the
container to list the profiles and IDs available for that image.

* **Default:** auto-selected based on detected GPU hardware
* **Example:** `NIM_MODEL_PROFILE=07cd4f2bddd7a14ca84bab0a32602889fd0ae0eb76dc2eb0fc32594d065011a4`
* **Type:** `string`

### `NIM_MODEL_PATH`

Model source URI or local filesystem path. Accepts `hf://`, `ngc://`,
and `modelscope://` prefixes for remote repositories, or a local directory path.
When set, a runtime manifest is generated from this URI instead of using the
baked-in container manifest, and written to
`$NIM_WRITABLE_ROOT/generated_configs/model_manifest.yaml`.

* **Default:** `None` (uses baked-in manifest and `NIM_MODEL_PROFILE`)
* **Type:** string
* **Example:** `NIM_MODEL_PATH=hf://meta-llama/Llama-3.1-8B-Instruct`

### `NIM_SERVED_MODEL_NAME`

Overrides the served model name returned in API responses.
When set, the `/v1/models` endpoint and response metadata use
this name instead of the default model identifier.

* **Default:** `None` (uses the model's own identifier)
* **Type:** string
* **Example:** `NIM_SERVED_MODEL_NAME=my-llama`

### `NIM_MAX_MODEL_LEN`

Overrides the maximum sequence length (context window) for the model.
Values larger than the model's trained maximum may cause errors.

* **Default:** `None` (uses model's default from config)
* **Type:** positive integer
* **Example:** `NIM_MAX_MODEL_LEN=4096`

### `NIM_TENSOR_PARALLEL_SIZE`

Overrides the tensor parallelism degree. Splits model layers across
the specified number of GPUs for inference.

* **Default:** `None` (auto-detected from profile)
* **Type:** positive integer
* **Example:** `NIM_TENSOR_PARALLEL_SIZE=2`

### `NIM_PIPELINE_PARALLEL_SIZE`

Overrides the pipeline parallelism degree. Distributes model stages
across the specified number of GPUs for inference.

* **Default:** `None` (auto-detected from profile)
* **Type:** positive integer
* **Example:** `NIM_PIPELINE_PARALLEL_SIZE=2`

### `NIM_NUM_COMPUTE_NODES`

Total number of compute nodes for multi-node inference. In multi-node
deployments, set this on both the leader and worker nodes to the total
node count (leader + workers).

* **Default:** `None` (single-node operation)
* **Example:** `NIM_NUM_COMPUTE_NODES=2`
* **Type:** `integer`

### `NIM_REPOSITORY_OVERRIDE`

Redirects model downloads to an external repository while preserving the
NIM manifest semantics. The container still uses the baked-in manifest for
profile selection, but fetches model files from the overridden source.

* **Default:** `None` (downloads from the URI specified in the manifest)
* **Example:** `NIM_REPOSITORY_OVERRIDE=s3://my-bucket/models`
* **Type:** `string`

### `NIM_DISABLE_MODEL_DOWNLOAD`

Skips model download during container startup. Useful in multi-node
deployments where worker nodes use a pre-staged shared filesystem and only
the leader node needs to download.

* **Default:** `False`
* **Example:** `NIM_DISABLE_MODEL_DOWNLOAD=true`
* **Type:** `boolean`

### `NIM_DISABLE_WORKSPACE_HASH_CHECK`

Skips the workspace hash check that detects tampered model files before
download. Use this setting only for debugging outside production. NIM logs
a `SECURITY` warning when it skips the check.

* **Default:** `False`
* **Example:** `NIM_DISABLE_WORKSPACE_HASH_CHECK=true`
* **Type:** `boolean`

### `NIM_TRUST_CUSTOM_CODE`

Allows dynamic module loading for custom model code.
Required for models that ship custom tokenizer or modeling files.

* **Default:** `False`
* **Type:** boolean
* **Example:** `NIM_TRUST_CUSTOM_CODE=true`

### Startup Banner Model Name

The startup banner prints the model name before NIM loads the rest of the
server configuration. NIM resolves the name in the following order.

1. `NIM_SERVED_MODEL_NAME`, used as the primary source value.
2. `NIM_MODEL_PATH`, converted to the same user-facing form used for a derived
   served model name.
3. The model name in the baked manifest.

NIM removes control characters and collapses whitespace to fit the model
name on one terminal line. If none of the sources provides a name, the banner
omits the `Model:` line.

## LoRA and PEFT

The following variables control LoRA and PEFT adapter discovery and refresh behavior:

### `NIM_PEFT_SOURCE`

URI for the LoRA adapter source (local path or NGC URI).

* **Default:** `None` (LoRA disabled)
* **Type:** string
* **Example:** `NIM_PEFT_SOURCE=/adapters`

### `NIM_PEFT_REFRESH_INTERVAL`

Polling interval in seconds for the dynamic LoRA watcher.
When set, NIM periodically checks the PEFT source for new
or removed adapters.

* **Default:** `None` (dynamic reloading disabled)
* **Type:** positive integer
* **Example:** `NIM_PEFT_REFRESH_INTERVAL=30`

### `NIM_PEFT_API_TIMEOUT_SECS`

Timeout in seconds for dynamic LoRA adapter API calls.

* **Default:** `30.0`
* **Type:** positive float
* **Example:** `NIM_PEFT_API_TIMEOUT_SECS=60`

## Writable Paths

By default, the container writes under `/opt/nim`. These variables redirect
writes so that you can mount `/opt/nim` as read-only, including when you set
Kubernetes `securityContext.readOnlyRootFilesystem: true` or use an
equivalent policy.

The container entrypoint resolves these settings before Python starts. Set
them as container environment variables.

### `NIM_WRITABLE_ROOT`

Base directory for runtime writes. It contains nginx state, scratch space
(`TMPDIR`), GPU and library caches derived from `$HOME`, the generated
middleware configuration, and the manifest generated for `NIM_MODEL_PATH`.
Set this variable to relocate all of these paths.

To run with a read-only `/opt/nim`, set both `NIM_WRITABLE_ROOT` and a
writable `NIM_CACHE_PATH`. `NIM_CACHE_PATH` is configured independently.
On a model-specific NIM without `NIM_MODEL_PATH`, leave
`NIM_MANIFEST_PATH` unset so that the loader reads the manifest bundled in
the image.

* **Default:** `/opt/nim`
* **Example:** `NIM_WRITABLE_ROOT=/mnt/rw`
* **Type:** `string`

### `NIM_NGINX_DIR`

Directory for nginx runtime state. It contains the generated `nginx.conf`,
`nginx.pid`, the five `*_temp` directories, generated configuration
snippets, and access and error logs. This variable overrides
`NIM_WRITABLE_ROOT` for nginx. Use it to store nginx state on a tmpfs while
keeping caches on a persistent volume.

* **Default:** `${NIM_WRITABLE_ROOT}/nginx`
* **Example:** `NIM_NGINX_DIR=/run/nginx`
* **Type:** `string`

### `NIM_MIDDLEWARE_CONFIG_PATH`

Path to the generated middleware configuration. NIM writes this file at
startup and reads it to serve `/v1/metadata`. This variable overrides
`NIM_WRITABLE_ROOT` for the file.

* **Default:** `${NIM_WRITABLE_ROOT}/generated_configs/middleware_config.json`
* **Example:** `NIM_MIDDLEWARE_CONFIG_PATH=/mnt/rw/middleware.json`
* **Type:** `string`

NIM writes the nginx access and error logs under `NIM_NGINX_DIR`. To redirect
them individually, set `NIM_NGINX_ACCESS_LOG` (default
`${NIM_NGINX_DIR}/access.log`) and `NIM_NGINX_ERROR_LOG` (default
`${NIM_NGINX_DIR}/error.log`).

When you enable payload capture, the `path` key in `NIM_CAPTURE_ARGS`
defaults to `${NIM_WRITABLE_ROOT}/captures/requests.jsonl`. Refer to
[Payload Capture](/nim/large-language-models/advanced-use-cases/payload-capture).

> **Warning**
>
> Setting `readOnlyRootFilesystem: true` makes `/etc/passwd` read-only, so
> the entrypoint cannot add an arbitrary UID assigned by an OpenShift SCC. Some
> libraries used during serving call `getpwuid()` to find a cache directory.
> The import fails with `KeyError: 'getpwuid(): uid not found: <uid>'` if the UID
> has no entry. The lookup occurs before the library uses any cache path.
>
> If your platform assigns arbitrary UIDs through an OpenShift SCC, either set
> `runAsUser` to match the image's `nim` user or leave
> `readOnlyRootFilesystem` unset and mount only `/opt/nim` as read-only.
> Mounting only `/opt/nim` as read-only lets the entrypoint update
> `/etc/passwd`.
>
> A Kubernetes `emptyDir` cannot make `/etc/passwd` writable. The volume
> mounts as a directory, and the container runtime rejects a directory mount
> over an existing file. The container fails to start.
>
> `update-ca-certificates` also needs a writable `/etc/ssl/certs`. If the
> entire root file system is read-only, the entrypoint skips the refresh and
> logs a warning, so it does not load mounted custom root CAs. Bundle the CAs in
> the image or mount `/etc/ssl/certs` as writable.

> **Info**
>
> Mount the volumes for `$HOME` and `$TMPDIR` with `exec` enabled. Triton
> and vLLM compile kernels at runtime and load the shared objects from
> `$HOME/.triton` and `$HOME/.cache/vllm` with `dlopen()`. TorchInductor
> builds and loads its objects from `$TMPDIR`. On a `noexec` mount,
> `mmap(PROT_EXEC)` fails, and the model cannot load.
>
> Both paths derive from `NIM_WRITABLE_ROOT` by default. If you keep those
> defaults, only the volume for `NIM_WRITABLE_ROOT` needs `exec`.
>
> Bind mounts and Kubernetes `emptyDir` volumes allow execution by default.
> For Docker tmpfs mounts, pass `--tmpfs /mnt/rw:rw,exec` explicitly. If your
> platform applies `noexec` to mounted volumes for security hardening, remove
> it from the volume that requires `exec`.
>
> `/tmp`, `/run`, and `/var/tmp` can keep `noexec`. NIM sets
> `TMPDIR` under `NIM_WRITABLE_ROOT`, so nothing needs to execute from
> `/tmp`.
>
> The entrypoint checks the mount at startup. If the check fails, the
> entrypoint exits with an error that names the mount. To bypass the check, set
> `NIM_SKIP_EXEC_CHECK=1`. If you bypass the check, a worker can fail later
> with `OSError: ... failed to map segment from shared object`. The worker loads the shared objects from `$TMPDIR`, so correct that mount. Changing `TORCHINDUCTOR_CACHE_DIR` does not fix the
> error.

## Authentication

The following variables provide credentials for authenticated model downloads:

### `NGC_API_KEY`

API key for authenticated model downloads from NGC (NVIDIA GPU Cloud).
Only required when downloading production branch (PB) models from `ngc://` repositories.

* **Default:** `None`
* **Example:** `NGC_API_KEY=nvapi-...`
* **Type:** `string`

### `NGC_CLI_API_KEY`

Backward-compatible NGC credential source. When both `NGC_CLI_API_KEY`
and `NGC_API_KEY` are set, `NGC_CLI_API_KEY` takes precedence.

* **Default:** `None`
* **Example:** `NGC_CLI_API_KEY=nvapi-...`
* **Type:** `string`

### `HF_TOKEN`

Authentication token for Hugging Face Hub. Required for downloading
private or gated models from `hf://` repositories.

* **Default:** `None`
* **Example:** `HF_TOKEN=hf_...`
* **Type:** `string`

### `MODELSCOPE_API_TOKEN`

Authentication token for ModelScope. Required for authenticated
downloads from `modelscope://` repositories and to avoid rate limiting.

* **Default:** `None`
* **Example:** `MODELSCOPE_API_TOKEN=...`
* **Type:** `string`

## SSL and TLS

**Inbound TLS** secures client connections to the NIM inference API at the
nginx proxy. **Outbound TLS** secures connections from the NIM container when
it downloads model artifacts from NGC, Hugging Face, or a corporate registry
such as JFrog Artifactory.

> **Info**
>
> The `NIM_SSL_*` variables configure inbound TLS. To trust a corporate
> certificate authority (CA) for outbound connections, refer to
> [Outbound TLS (Model Downloads)](#outbound-tls-model-downloads).

### Inbound TLS (NIM API)

The following variables control TLS termination at the nginx proxy layer:

#### `NIM_SSL_MODE`

Controls TLS termination at the nginx proxy.

* `DISABLED` -- plain HTTP (default)

* `TLS` -- server-side TLS; requires `NIM_SSL_KEY_PATH` and `NIM_SSL_CERTS_PATH`

* `MTLS` -- mutual TLS; additionally requires `NIM_SSL_CA_CERTS_PATH`

* **Default:** `DISABLED`

* **Example:** `NIM_SSL_MODE=TLS`

* **Type:** `string`

#### `NIM_SSL_KEY_PATH`

Path to the SSL private key file. Required when `NIM_SSL_MODE` is
`TLS` or `MTLS`.

* **Default:** `None`
* **Example:** `NIM_SSL_KEY_PATH=/etc/ssl/private/server.key`
* **Type:** `string`

#### `NIM_SSL_CERTS_PATH`

Path to the SSL certificate file. Required when `NIM_SSL_MODE` is
`TLS` or `MTLS`.

* **Default:** `None`
* **Example:** `NIM_SSL_CERTS_PATH=/etc/ssl/certs/server.crt`
* **Type:** `string`

#### `NIM_SSL_CA_CERTS_PATH`

Path to the CA certificate file for client verification. Required when
`NIM_SSL_MODE` is `MTLS`.

* **Default:** `None`
* **Example:** `NIM_SSL_CA_CERTS_PATH=/etc/ssl/certs/ca.crt`
* **Type:** `string`

### Outbound TLS (Model Downloads)

If the NIM container downloads models over a connection that uses a
certificate signed by a private or corporate CA, provide the CA certificate
to the container. Two common scenarios follow.

* **Corporate registry with a private CA.** An internal CA signs the TLS
  certificate for a registry such as JFrog Artifactory. The container
  connects to the registry directly.
* **TLS-inspecting proxy.** A corporate proxy decrypts and re-encrypts HTTPS
  traffic using a corporate CA.

In either case, set `SSL_CERT_FILE` to a CA bundle that includes the
corporate CA so that the container can verify outbound TLS connections.
`SSL_CERT_FILE` works with or without `HTTPS_PROXY`.

#### `REQUESTS_CA_BUNDLE`

Sets the CA bundle for the Python `requests` library. Some internal
components, such as proxy validation in nimlib, use this library. Set
`REQUESTS_CA_BUNDLE` so that these components trust the corporate CA. If
you are unsure which component handles a connection, set both
`SSL_CERT_FILE` and `REQUESTS_CA_BUNDLE` to the same combined bundle.

* **Default:** `None`
* **Example:** `REQUESTS_CA_BUNDLE=/etc/ssl/certs/custom-ca-bundle.pem`
* **Type:** `string`

#### `SSL_CERT_FILE`

Path to a PEM-format CA certificate or bundle inside the container.
OpenSSL and the model download pipeline (nim_sdk, reqwest, and native-tls)
use this file to verify server certificates for outbound HTTPS connections.
You can set this variable with or without `HTTPS_PROXY`.

> **Warning**
>
> Setting `SSL_CERT_FILE` replaces the container's default trust store.
> If the file contains only your corporate CA, the container no longer
> trusts public CAs, and connections to public endpoints such as
> `api.ngc.nvidia.com` fail. To reach public endpoints, use a combined
> bundle that includes the default CAs and your corporate CA.

* **Default:** `None` (uses `/etc/ssl/certs/ca-certificates.crt`)
* **Example:** `SSL_CERT_FILE=/etc/ssl/certs/custom-ca-bundle.pem`
* **Type:** `string`

**Create a Combined CA Bundle on the Host**

To add your corporate CA without losing trust in public CAs, append your corporate
CA certificate to the container's default bundle. You only need to do this one time.

```bash
# Extract the default CA bundle from the container
docker run --rm --entrypoint bash \
  ${NIM_LLM_MODEL_SPECIFIC_IMAGE}:2.1.7 \
  -c 'cat /etc/ssl/certs/ca-certificates.crt' > combined-ca-bundle.pem

# Append your corporate CA
cat /path/to/corporate-ca.pem >> combined-ca-bundle.pem
```

For related air-gap steps, refer to [Air-Gap Deployment: CA Certificate Injection](/nim/large-language-models/deployment/air-gap-deployment#ca-certificate-injection).

## CORS

These variables configure Cross-Origin Resource Sharing (CORS) policy at the
nginx proxy layer.

### `NIM_CORS_ALLOW_ORIGINS`

Comma-separated list of allowed request origins, or `*` for any origin.

* **Default:** `*`
* **Example:** `NIM_CORS_ALLOW_ORIGINS=https://example.com`
* **Type:** `string`

### `NIM_CORS_ALLOW_METHODS`

Allowed HTTP methods for CORS requests.

* **Default:** `GET, POST, PUT, DELETE, PATCH, OPTIONS`
* **Example:** `NIM_CORS_ALLOW_METHODS=GET, POST, OPTIONS`
* **Type:** `string`

### `NIM_CORS_ALLOW_HEADERS`

Allowed request headers for CORS requests.

* **Default:** `Content-Type, Authorization, X-Request-Id, X-Session-Id, X-Correlation-Id`
* **Example:** `NIM_CORS_ALLOW_HEADERS=Content-Type, Authorization`
* **Type:** `string`

### `NIM_CORS_EXPOSE_HEADERS`

Response headers that are exposed to the browser in CORS responses.

* **Default:** `X-Request-Id`
* **Example:** `NIM_CORS_EXPOSE_HEADERS=X-Request-Id, X-Correlation-Id`
* **Type:** `string`

### `NIM_CORS_MAX_AGE`

Duration in seconds that browsers may cache CORS preflight responses.

* **Default:** `3600`
* **Example:** `NIM_CORS_MAX_AGE=7200`
* **Type:** `string`

## AWS SageMaker

The following variable controls Bring Your Own Container (BYOC) compatibility
for SageMaker. When this mode is active, NIM listens on port 8080 and exposes
the endpoints that SageMaker real-time inference requires. `GET /ping` checks
health, and `POST /invocations` handles inference requests.

### `NIM_SAGEMAKER_MODE`

Controls AWS SageMaker real-time inference compatibility mode.

* `1` enables SageMaker mode. NIM listens on port 8080, exposes
  `GET /ping` for health checks, and proxies inference requests from
  `POST /invocations` to `/v1/chat/completions`.

* `0` disables SageMaker mode, even if the container starts with a leading
  `serve` argument or SageMaker environment variables.

* *(unset)* — Auto-detect: SageMaker mode is enabled when the container entrypoint
  receives `serve` as its first argument, or a nonempty value for any of
  `SAGEMAKER_MULTI_MODEL`, `SAGEMAKER_REGION`, or `SAGEMAKER_BIND_TO_PORT`
  is present in the environment. This includes local `docker run image serve`;
  use `nim-serve` for ordinary startup.

* **Default:** *(unset)* — auto-detect from leading `serve` or SageMaker environment signals

* **Example:** `NIM_SAGEMAKER_MODE=1`

* **Type:** `string`

## Advanced

The following variables control advanced argument handling and runtime behavior:

### `NIM_PASSTHROUGH_ARGS`

Passes a complete string of backend CLI arguments at passthrough priority.
Prefer direct container arguments, which preserve an image-provided value and
resolve at higher CLI priority. Container runtimes replace, rather than merge,
an image environment variable when a deployment sets the same name. If this
environment variable is the only available interface, preserve any value from
the exact image, append custom arguments last, and supply the complete combined
value. Argument names and supported values must match the backend version in
the image.
The same name is also accepted as a reserved key inside `runtime_config.json`,
where the string is parsed with the same rules but resolves at runtime-config
priority; explicit flat keys in the same file take precedence over it.

* **Default:** `None`
* **Type:** string
* **Example:** For a vLLM image that supplies `--block-size 32`, append `--max-num-seqs 16` by setting `NIM_PASSTHROUGH_ARGS="--block-size 32 --max-num-seqs 16"`.

### `NIM_ENV_OVERRIDES`

JSON string-to-string overrides of `nim_json_env` for backend variables.
Precedence: inherited environment \< profile \< this map.
Applied after profile selection, before the backend launches.

* **Default:** `None`
* **Type:** string (JSON object)
* **Example:** `NIM_ENV_OVERRIDES='{"VLLM_USE_DIRECT_DCP_A2A":"1"}'`

### `NIM_STRICT_ARG_PROCESSING`

Enables strict configuration processing. When true,
conflicting configuration overrides (e.g., CLI overwriting
an environment variable) raise errors instead of warnings.

* **Default:** `False`
* **Type:** boolean
* **Example:** `NIM_STRICT_ARG_PROCESSING=true`

### `NIM_DISABLE_CUDA_GRAPH`

Disables CUDA graph optimization. May reduce GPU memory usage at the
cost of inference throughput.

* **Default:** `False`
* **Type:** boolean
* **Example:** `NIM_DISABLE_CUDA_GRAPH=true`

### `NIM_STARTUP_WARMUP`

Sends one small chat request through the backend before readiness reports
ready. Some models compile GPU kernels on their first real request rather
than during backend warmup; without this, the first client request pays
that cost and can hit client timeouts. When enabled, readiness stays 503
until the request returns, fails, or `NIM_STARTUP_WARMUP_TIMEOUT_SECS`
elapses. Set to `1`, `true` or `yes` to enable.

* **Default:** `False`
* **Type:** boolean
* **Example:** `NIM_STARTUP_WARMUP=1`

### `NIM_STARTUP_WARMUP_TIMEOUT_SECS`

Upper bound on the startup warmup request (`NIM_STARTUP_WARMUP`).
Readiness reports ready once it elapses even if the request has not
returned.

* **Default:** `900`
* **Type:** positive integer (seconds)
* **Example:** `NIM_STARTUP_WARMUP_TIMEOUT_SECS=300`

## Speculative Decoding

You can enable or disable speculative decoding (NGRAM, MTP, or EAGLE3) at
runtime. The selected profile determines the default. A profile that includes a
speculative decoding
config in its `runtime_config.json` serves with speculative decoding, and a
profile that does not ship a spec config serves without it. `NIM_SPECDEC_ENABLE` overrides that default globally
(`1` enables speculative decoding when a configuration exists and logs a
warning otherwise, `0` disables it for every profile, and `NIM_SPECDEC_ARGS`
can independently override
the config). Either way the same profile serves both modes. Refer to the
[Speculative Decoding guide](/nim/large-language-models/advanced-use-cases/speculative-decoding) for
recipes, bring-your-own-draft instructions, and benchmarking.

Explicit CLI `--speculative-*` arguments and `NIM_PASSTHROUGH_ARGS`
take precedence over `NIM_SPECDEC_ARGS`, which takes precedence over the
profile's speculative decoding configuration. NIM downloads the EAGLE3 draft
model through the same path as the checkpoint, with support for NGC, HF, S3,
GCS, air-gapped deployments, and caching. Set `draft_uri` in the
speculative decoding configuration or use `NIM_DRAFT_MODEL_PATH` with
Model-Free NIM. If both are set, `NIM_DRAFT_MODEL_PATH` takes precedence.

### `NIM_SPECDEC_ENABLE`

Speculative-decoding override. SpecDec is a runtime toggle, not a profile
dimension: the spec config lives in `runtime_config.json` (the single source
of truth) and is gated at launch, so one profile serves both spec-on and
spec-off without a dedicated profile. Tri-state:

* **unset** (default): the selected profile decides. A profile whose
  `runtime_config.json` carries a spec config (a `nim_specdec` envelope or
  flat `speculative_*` keys) serves WITH speculative decoding; a profile
  without one serves without it.

* `1`: force spec on for profiles that carry (or receive, via
  `NIM_SPECDEC_ARGS`) a spec config. A profile with no spec config logs a
  warning and serves without spec -- it never crashes.

* `0`: force spec off for every profile; any spec config is stripped from
  `runtime_config.json` before launch.

* **Default:** unset (the profile decides)

* **Type:** boolean (tri-state: unset / `1` / `0`)

* **Example:** `NIM_SPECDEC_ENABLE=0`

### `NIM_SPECDEC_ARGS`

Model-level speculative-decoding config, a JSON object of `runtime_config.json`
keys for the active backend. Consumed only when speculative decoding resolves ON
(the profile's default, or forced by `NIM_SPECDEC_ENABLE=1`); its keys are
merged into the workspace `runtime_config.json` (overriding any profile-shipped
spec block). On its own it does not activate spec for a profile that ships no
spec config -- pair it with `NIM_SPECDEC_ENABLE=1` for the model-free path.
vLLM uses `speculative_config` (a JSON string); SGLang uses
`speculative_algorithm` plus the `speculative_*` flags. An EAGLE3 entry may carry
a NIM-internal `draft_uri` (any `NIM_MODEL_PATH` scheme) that is materialized
through the unified download path and never passed to the backend.

* **Default:** `None`
* **Type:** string (JSON object)
* **Example (vLLM):** `NIM_SPECDEC_ARGS='{"speculative_config": "{...}", "draft_uri": "ngc://org/d:1"}'`
* **Example (SGLang):** `NIM_SPECDEC_ARGS='{"speculative_algorithm": "NGRAM"}'`

### `NIM_DRAFT_MODEL_PATH`

Source URI or local path for a speculative *draft* model (e.g. an EAGLE3 head).
Accepts the same schemes as `NIM_MODEL_PATH` (`hf://`, `ngc://`, `s3://`,
`gs://`, `modelscope://`) or an absolute local directory. When set and the
assembled speculative config references a draft by a bare name (eagle/eagle3/
draft_model/medusa/standalone), NIM downloads/materializes it into that subdir of
the served workspace and rewrites the draft reference to the absolute path. The
speculative config itself (method, num tokens, algorithm, ...) is supplied
separately via CLI args or `NIM_PASSTHROUGH_ARGS`; reference the draft by a bare
subdir name (e.g. `draft`) there and NIM materializes it at `<workspace>/<name>`.

* **Default:** `None` (no draft download)
* **Type:** string
* **Example:** `NIM_DRAFT_MODEL_PATH=hf://lmsys/SGLang-EAGLE3-Llama-3.1-8B-Instruct-SpecForge`

## Payload Capture

Payload capture records inference requests in JSONL that AIPerf can replay. NIM disables
payload capture by default. When enabled, it records prompts verbatim, which can expose
personally identifiable information. Refer to the
[Payload Capture guide](/nim/large-language-models/advanced-use-cases/payload-capture) for formats, examples,
and commands for replaying requests.

### `NIM_CAPTURE_ENABLE`

Opt-in payload capture. When enabled, a NIM-owned ASGI middleware writes each
inference request payload as AIPerf-replayable JSONL (see
`nim_llm/features/payload_capture_middleware.py`). DISABLED BY DEFAULT because it
captures exact prompts, which may include PII/secrets/customer data -- unlike
`NIM_SPECDEC_ENABLE`, no profile ever turns it on. This is the toggle,
`NIM_CAPTURE_ARGS` carries the (optional) tuning.

* **Default:** `False`
* **Type:** boolean
* **Example:** `NIM_CAPTURE_ENABLE=1`

### `NIM_CAPTURE_ARGS`

Capture configuration as a JSON object, consumed only when `NIM_CAPTURE_ENABLE=1`.
All keys are optional; the middleware validates them and falls back to the default
on a bad value (and disables capture if the JSON itself is invalid). Keys:

* `path` (str, default `$NIM_WRITABLE_ROOT/captures/requests.jsonl`, i.e.
  `/opt/nim/captures/requests.jsonl` unless the writable root is relocated):
  destination JSONL, must be writable by the container user (mount a writable dir).

* `format` (`mooncake_payload` default | `raw_payload`): both record the ACTUAL
  request payload (never hashed/synthetic prompts). `mooncake_payload` writes
  `{"timestamp": <ms>, "payload": <request>}`; `raw_payload` writes the request
  JSON object. Replay with `--custom-dataset-type mooncake_trace` / `raw_payload`.

* `max_request_bytes` (int, default `1048576`): larger requests are forwarded
  unchanged but not recorded (warned), since a truncated payload is not replayable.

* `sample_rate` (float in \[0,1], default `1.0`): probability a matching request is
  written; `1.0` = all, `0.1` = \~10%, `0.0` = none. Trims I/O under high QPS.

* `endpoint_pattern` (regex, default `^/v1/(chat/completions|completions)$`):
  only matching request paths are captured.

* `max_queue_bytes` (int, default `1073741824` = 1 GiB): in-memory ceiling for the
  off-loop writer queue (bytes of buffered request body). Captures are serialized and
  written on a background thread; on overload the newest record is dropped with a
  WARNING (the request path is never blocked). Set >= `max_request_bytes`.

* **Default:** `None` (built-in defaults apply)

* **Type:** string (JSON object)

* **Example:** `NIM_CAPTURE_ARGS='{"format": "raw_payload", "path": "/captures/t.jsonl"}'`

## Related Topics

The following pages provide more detail on related configuration:

* [Architecture](/nim/large-language-models/reference/architecture) for how these variables map to the proxy, backend, and health ports
* [Logging and Observability](/nim/large-language-models/reference/logging-and-observability) for log format, metrics scrape, and tracing headers
* [Advanced Configuration](/nim/large-language-models/reference/advanced-configuration) for configuration priority and passthrough arguments