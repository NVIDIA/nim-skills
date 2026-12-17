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

# Advanced Configuration

> Use the NIM LLM and VLM layered configuration system, including CLI arguments, environment variables, runtime config files, and model profile tags, with defined priority and provenance.

NIM LLM and VLM uses a layered configuration system that resolves values from multiple sources — CLI arguments, environment variables, runtime config files, and model profile tags — with well-defined priorities and provenance tracking. This page describes how the configuration system works and how to use it for advanced deployment scenarios.

For basic settings such as model path, cache, and logging, refer to [Environment Variables](/nim/large-language-models/reference/environment-variables). Argument names and behavior can vary by backend and version. Use the arguments supported by the version in your image. Refer to the [vLLM CLI documentation](https://docs.vllm.ai/en/stable/cli/serve/) or the [SGLang server argument documentation](https://docs.sglang.io/advanced_features/server_arguments.html).

Each container image includes one inference engine, vLLM or SGLang. NIM
translates its canonical arguments into the corresponding flags for that engine.
Examples that use native flags identify the backend. To check the engine and
the resolved arguments for your image, use `--dry-run`.

## Model-Free NIM Examples

Before you run the model-free NIM examples on this page, set the image repository. Refer to the [Model-Free NIM](/nim/large-language-models/reference/support-matrix#model-free-nim-support) section of the support matrix. For example:

```bash
export NIM_LLM_MODEL_FREE_IMAGE="nvcr.io/nim/nvidia/vllm-model-free-nim"
```

## Configuration Priority

Configuration values are resolved from multiple sources with the following priority (highest to lowest):

| Priority    | Source                | Description                                                                                       |
| ----------- | --------------------- | ------------------------------------------------------------------------------------------------- |
| 1 (highest) | CLI Arguments         | Arguments passed directly to the container, such as `docker run <image> --tensor-parallel-size 4` |
| 2           | Passthrough Arguments | `NIM_PASSTHROUGH_ARGS` environment variable, parsed as CLI-style arguments                        |
| 3           | Environment Variables | NIM-specific `NIM_*` variables that map to active-backend arguments                               |
| 4           | Runtime Config        | `runtime_config.json` in the model workspace                                                      |
| 5           | Profile Tags          | Values from selected profile metadata, including `tp`, `pp`, and `nim_json_args`                  |
| 6           | Internal Values       | Programmatically derived values and memory guardrails                                             |
| 7 (lowest)  | NIM Defaults          | Built-in defaults applied only when no other source sets the field                                |

Higher-priority sources *overwrite* lower-priority sources. If the same parameter is set in multiple sources, the highest-priority value wins.

NIM merges JSON objects across configuration sources. For example, if `runtime_config.json` and the command line both set a backend option that takes a JSON object, such as vLLM's `--compilation-config`, NIM recursively merges the two objects.

For keys that appear in both objects, the value from the higher-priority source takes precedence. NIM preserves keys that appear in only one object. In strict mode, NIM exits if the same key has different values. It can still merge keys whose values do not conflict.

## Configuration Sources

NIM resolves configuration values from the following sources.

### CLI Arguments

Pass backend arguments directly to the container if your deployment interface supports them. Direct arguments have CLI priority and preserve any `NIM_PASSTHROUGH_ARGS` value provided by the image. When the first container argument is an option, NIM uses `nim-serve` as the default action. The following example uses canonical NIM arguments, which both vLLM and SGLang images accept. NIM translates each argument into the corresponding flag for the active backend.

```bash
docker run --gpus=all \
  -e NIM_MODEL_PATH=hf://meta-llama/Llama-3.1-8B-Instruct \
  -p 8000:8000 \
  ${NIM_LLM_MODEL_FREE_IMAGE}:2.1.7 \
  --tensor-parallel-size 4 \
  --enable-prefix-caching \
  --gpu-memory-utilization 0.9
```

For example, `--tensor-parallel-size` becomes `--tp-size` and `--gpu-memory-utilization` becomes `--mem-fraction-static` on SGLang.

NIM registers its canonical boolean parameters with paired forms on both backends:

* `--enable-prefix-caching` sets the value to `True`
* `--no-enable-prefix-caching` sets the value to `False`

Native boolean flags follow the backend's argument definitions. Many vLLM
flags support paired positive and negative forms. For SGLang-native flags,
use the documented spelling rather than adding a `--no-` prefix.

Direct container arguments take precedence over `NIM_PASSTHROUGH_ARGS`. In strict mode, NIM exits if the two sources set conflicting values. NIM can still merge JSON objects whose keys do not conflict, as described in Configuration Priority above. If direct arguments repeat or conflict, as with `--enable-prefix-caching` followed by `--no-enable-prefix-caching`, the last occurrence takes precedence.

### Passthrough Arguments (`NIM_PASSTHROUGH_ARGS`)

If your deployment interface cannot pass container arguments, set `NIM_PASSTHROUGH_ARGS` in the environment. NIM parses the value with `shlex.split()` and applies it at passthrough priority.

> **Warning**
>
> Some model-specific NIM images set `NIM_PASSTHROUGH_ARGS` to validated backend defaults that the container can require at startup. When you set a variable with the same name in Docker or Kubernetes, the new value replaces the image's value. Setting `NIM_PASSTHROUGH_ARGS` to only your custom arguments can remove required defaults and prevent NIM from starting.

Pass arguments directly through your deployment interface.

* For Docker, place the arguments after the image reference.
* For a Kubernetes Pod, use the container `args` field.
* For the NIM Helm chart, use `customArgs`.
* For a NIMService that does not set `spec.multiNode`, use `spec.args`. The current LeaderWorkerSet implementation does not pass `spec.args` to the leader or worker containers in a multi-node NIMService.

When an environment variable is the only available interface, first pull the
exact image tag or digest and check whether the image already defines
`NIM_PASSTHROUGH_ARGS`:

```bash
NIM_IMAGE="<exact-image-tag-or-digest>"
docker pull "${NIM_IMAGE}"
docker image inspect "${NIM_IMAGE}" \
  --format '{{range .Config.Env}}{{println .}}{{end}}' | \
  grep '^NIM_PASSTHROUGH_ARGS='
```

If the command prints a value, copy everything after the first `=` and append
your custom arguments. The following example uses vLLM arguments. If the image
provides `--block-size 32` and you want to add `--max-num-seqs 16`, the
complete value is:

```text
--block-size 32 --max-num-seqs 16
```

For an SGLang image, use SGLang flags such as `--max-running-requests 16`. A flag specific to one backend prevents an image for the other backend from starting if you pass it in `NIM_PASSTHROUGH_ARGS`.

If the command prints nothing, the image does not define the variable, and the
complete value consists of your custom arguments. If the image defines the
variable and you cannot retrieve its value, leave it unchanged. Append custom
arguments last so that they take precedence when an option repeats.
For Kubernetes or Helm, put the complete value in the manifest or values file
before deployment. A Pod specification cannot extend the image's value by
referencing `$(NIM_PASSTHROUGH_ARGS)` in an `env` entry with the same name.

When the combined value repeats an option that accepts one value, NIM uses the
last occurrence. If an option such as vLLM's `--compilation-config` takes a JSON
object, merge the objects before including the option a single time. NIM merges JSON
objects across configuration sources. Within one `NIM_PASSTHROUGH_ARGS` value,
parsing keeps only the last occurrence, so strict mode cannot detect duplicates.

NIM parses passthrough arguments with `shlex.split()`. Preserve shell-style
quoting for JSON arguments. Use argument names and values that the backend
version in your image supports.

#### Custom Middleware (vLLM Backend Only)

Operator-supplied middleware is supported only on vLLM images. For request
correlation on either backend, use the `X-Request-Id` header as described in
[Logging and Observability](/nim/large-language-models/reference/logging-and-observability).

vLLM accepts repeated `--middleware` options. NIM preserves each occurrence
within one configuration source in argument order. When multiple sources
supply middleware lists, NIM uses the list from the highest-priority source.

vLLM installs each class with `app.add_middleware()`. Starlette prepends each class to the middleware stack, so the class from the last `--middleware` argument is outermost.

NIM passes your middleware classes before its own redirect and request ID middleware. NIM's middleware stays outermost, so your class receives the rewritten `/v1/...` path and can read any caller-supplied `X-Request-Id` after NIM records it. Repeat the flag to register multiple classes.

The import path must be a plain ASGI middleware class. Do not use `VLLM_PLUGINS` to replace FastAPI's middleware list, which can drop Prometheus `http_request_*` series.

Dynamo deployments do not support `--middleware` with `NIM_DYNAMO_SINGLE`, `NIM_DYNAMO_WORKER`, or `NIM_DYNAMO_FRONTEND`, including DynamoGraphDeployment. NIM removes the flag before starting `dynamo.vllm`. The frontend cannot install operator-provided ASGI classes.

For example, set a Kubernetes container's `args` field:

```yaml
args:
  - "--middleware"
  - "mypkg.logging.CallIDMiddleware"
  - "--async-scheduling"
```

### NIM Environment Variables

NIM defines a small set of environment variables that map to backend arguments. These provide a stable, NIM-specific interface for commonly used parameters.

For an argument that does not have a dedicated NIM environment variable, pass it directly to the container. Use `NIM_PASSTHROUGH_ARGS` only when direct container arguments are unavailable.

NIM converts each variable to the flag shown for its backend.

| NIM Environment Variable     | Type | Default | vLLM Argument                                                     | SGLang Argument                                            |
| ---------------------------- | ---- | ------- | ----------------------------------------------------------------- | ---------------------------------------------------------- |
| `NIM_TENSOR_PARALLEL_SIZE`   | int  | `1`     | `--tensor-parallel-size`                                          | `--tp-size`                                                |
| `NIM_PIPELINE_PARALLEL_SIZE` | int  | `1`     | `--pipeline-parallel-size`                                        | `--pp-size`                                                |
| `NIM_EXPERT_PARALLEL_SIZE`   | int  | `1`     | Emits `--enable-expert-parallel` when value > `1`; omitted at `1` | `--ep-size <N>` when value > `1`; omitted at `1`           |
| `NIM_DATA_PARALLEL_SIZE`     | int  | `1`     | `--data-parallel-size`                                            | `--attn-dp-size <N>` when value > `1`; omitted at `1`      |
| `NIM_MAX_MODEL_LEN`          | int  | auto    | `--max-model-len`                                                 | `--context-length`                                         |
| `NIM_TRUST_CUSTOM_CODE`      | bool | `false` | `--trust-remote-code`                                             | `--trust-remote-code`                                      |
| `NIM_DISABLE_CUDA_GRAPH`     | bool | `false` | `--enforce-eager`                                                 | `--disable-decode-cuda-graph --disable-prefill-cuda-graph` |

#### Parallelism Semantics

Tensor parallelism (TP) splits model computation across GPUs. Expert parallelism (EP) distributes mixture-of-experts (MoE) experts across GPUs. Data parallelism (DP) distributes request batches across replicas. On vLLM, each DP replica has its own TP GPU group. With `NIM_EXPERT_PARALLEL_SIZE > 1`, NIM requires `EP = TP * DP` and derives DP from EP and TP if DP is unset.

On SGLang, setting `NIM_DATA_PARALLEL_SIZE=N` with `N > 1` adds `--attn-dp-size N`. This enables DP for attention within the existing TP GPU group without creating full model replicas or multiplying the GPU count by DP. SGLang validates the topology for the selected model and communication backend. NIM does not derive DP from EP.

For example, a supported SGLang MoE topology with `TP=8`, `EP=8`, `DP=8`, and pipeline parallelism set to `1` uses eight GPUs. Each GPU handles an attention group, and the experts are distributed across the same eight GPUs. For topology examples and requirements, refer to [DP, DPA and SGLang DP Router](https://docs.sglang.io/docs/advanced_features/dp_dpa_smg_guide) and [Expert Parallelism](https://docs.sglang.io/docs/advanced_features/expert_parallelism).

### NVFP4 Emulation

By default, you can select NVFP4 model profiles only on Blackwell GPUs (compute capability 10.0 or higher), which have native FP4 tensor cores. With either vLLM or SGLang, set `NIM_ALLOW_NVFP4_EMULATION=1` to enable NVFP4 profiles on earlier GPUs such as Ampere and Hopper (compute capability 8.0–9.x). The Marlin weight-only kernel dequantizes FP4 weights to BF16.

| NIM Environment Variable    | Description                                                                                                                                                     | Default   |
| --------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------- |
| `NIM_ALLOW_NVFP4_EMULATION` | Enables NVFP4 profiles on pre-Blackwell GPUs (Ampere, Ada, and Hopper, with compute capability 8.0–9.x) with vLLM or SGLang using Marlin weight-only emulation. | `0` (off) |

> **Note**
>
> * Marlin emulates only the weights, which it dequantizes from FP4 to BF16 in the kernel. This can be slower than using a native precision on the same GPU.
> * **TensorRT-LLM** profiles remain available only on Blackwell GPUs because they do not support emulation.
> * The setting takes effect only on hosts where **every** detected GPU has compute capability 8.0–9.x. If any GPU is outside that range, such as Volta or Turing (below 8.0) or Blackwell (10.0 or higher), NVFP4 profiles remain selectable only on Blackwell for that host. This rule also applies to hosts with mixed GPUs, such as Blackwell and Ampere or Hopper.
> * On A100 (compute capability 8.0), dense (non-MoE) NVFP4 profiles run correctly. Some backend versions might lack FP4 mixture-of-experts (MoE) kernels.

### Runtime Config

You can place a `runtime_config.json` file in the model workspace directory. NIM reads it automatically if it is present:

```json
{
  "tensor_parallel_size": 2,
  "enable_prefix_caching": true,
  "max_model_len": 8192
}
```

NIM passes unknown keys directly to the backend. Use keys that are valid arguments for the engine in your image.

#### Embedded Passthrough Arguments

The file also accepts a reserved `NIM_PASSTHROUGH_ARGS` key that holds a command-line
argument string. NIM parses the string using the same rules as the
`NIM_PASSTHROUGH_ARGS` environment variable. Known arguments use their registered
types, canonical NIM Boolean arguments accept `--flag` and `--no-flag`, and native
arguments follow the backend parser. NIM drops denied arguments and logs a warning.

```json
{
  "NIM_PASSTHROUGH_ARGS": "--max-model-len 8192 --enable-prefix-caching"
}
```

The embedded string and the flat keys have the same runtime configuration
priority. The following rules govern how they interact.

* **Explicit keys win.** If the file sets a parameter in the embedded string
  and as a flat key, the flat key takes precedence.
* **Strictness differs by form.** When NIM can build the backend's list of
  known arguments, strict passthrough parsing treats an unrecognized flag in
  the embedded string as a fatal error, as the backend does on the command
  line. If the backend is unavailable or NIM cannot build its parser in the
  environment, NIM retains unrecognized flags for passthrough. NIM always
  passes unrecognized flat keys through to the backend.

To negate a boolean argument with a flat key, set `"flag": false` or use the
equivalent `"no-flag": true` form. NIM renders known arguments according to
the backend's parser, including negative spellings where supported. For
unknown boolean keys, vLLM receives `--no-<flag>` and SGLang omits the flag.
Validate native argument names against the engine in your image.

### Profile Tags

Model profiles include metadata tags that configure parallelism. These values are extracted automatically when a profile is selected:

| Profile Tag | NIM Parameter            |
| ----------- | ------------------------ |
| `tp`        | `tensor_parallel_size`   |
| `pp`        | `pipeline_parallel_size` |

For example, a profile named `vllm-fp8-tp2-pp1` (vLLM image) or `sglang-fp8-tp2-pp1` (SGLang image) sets `tensor_parallel_size=2` and `pipeline_parallel_size=1` at profile priority.

### Profile Environment Variables (`nim_json_env`)

The `nim_json_env` tag defines backend environment variables as a JSON object
encoded as a string. Each variable value must also be a string.

```yaml
tags:
  llm_engine: vllm
  nim_json_env: '{"VLLM_USE_DIRECT_DCP_A2A":"0"}'
```

NIM applies the selected profile's variables before launching the backend.
vLLM, SGLang, and other backends use this mechanism. Each engine defines its
own variable names and accepted values. NIM applies the variables only at
launch, after profile listing, selection, and model download.

Environment variable precedence is independent of engine arguments.
`NIM_ENV_OVERRIDES` takes precedence over the profile's `nim_json_env`, which
takes precedence over the inherited environment. Dockerfile `ENV` and
`docker run -e` both set inherited values. To override a profile, use
`NIM_ENV_OVERRIDES`.

```bash
export NIM_ENV_OVERRIDES='{"VLLM_USE_DIRECT_DCP_A2A":"1"}'
```

At INFO level, NIM logs each assigned variable's name, the sources that supplied
it, the source that took precedence, and whether the assignment replaced an
inherited value. NIM omits the values from the log.

Both settings accept JSON objects whose names and values are valid environment
variable strings. NIM uses values literally, without shell expansion, and keeps
the last value for repeated keys. If a setting is missing or contains `{}`,
NIM makes no assignments. Malformed input causes an error when NIM applies the
selected profile and does not affect which profiles are eligible for selection.

The assignments affect environment lookups at runtime and child processes
that start afterward. To set values that the backend or NIM caches earlier
during import or initialization, set those variables in the container
environment. Each Ray node applies its selected profile before starting its
local daemon. Existing remote processes keep their configuration.

The exact tag value, including JSON whitespace, affects the profile ID. NIM
omits the tag from friendly names. Keep existing strings to preserve IDs. If
you change a profile, validate it and update any pins that use the hash.
Generated profiles that differ only in environment variables need distinct
naming tags, such as different `profile` values. The nimlib generator also
accepts YAML mappings and serializes them as sorted, compact JSON. Tuned
recipe YAML requires the string form above.

This feature requires a nim-llm image that supports profile environment
variables and **nimlib 0.26.1 or later**. Older images can include the tag in
friendly names and metadata, which can change pins based on profile names
without applying the variables. Verify both components before publishing
these profiles.

### Profile Engine Arguments (`nim_json_args`)

A profile can define engine arguments in its manifest with the reserved `nim_json_args` tag. The tag value is a string containing a JSON object with flat keys. Use canonical engine argument keys such as `max_model_len`. The manifest generator rejects `NIM_*` environment variable names in this tag, although `runtime_config.json` accepts them. Use backend-native keys only if the engine in the image supports them. The following example uses a vLLM profile.

```yaml
tags:
  tp: '2'
  profile: throughput
  nim_json_args: '{"moe_backend": "flashinfer", "kv_cache_dtype": "fp8", "compilation_config": {"level": 3}}'
  nim_description: 'Turbo-certified H100 throughput profile'
```

Read the arguments from the manifest at `/opt/nim/etc/default/model_manifest.yaml` without downloading the profile's workspace files. The `list-model-profiles` command prints each profile's generated name. That name excludes reserved `nim_*` tags so that JSON data does not make the name difficult to read.

Key behavior:

* Values apply at profile priority, so `runtime_config.json`, `NIM_PASSTHROUGH_ARGS`, environment variables, and CLI arguments all override them.
* NIM converts known parameters to their registered types and passes unknown keys through to the backend. The backend receives JSON objects and arrays as JSON strings.
* NIM ignores keys that can carry secrets, such as `api_key` and `ssl_*`. This also applies to CLI arguments and `NIM_PASSTHROUGH_ARGS`.
* If the tag is malformed, NIM logs a warning and uses the profile's other tags.
* Dedicated structural tags, such as `tp` and `pp`, take precedence over the same keys inside `nim_json_args`.
* Speculative decoding keys follow different rules. Refer to the section on speculative decoding in `nim_json_args` below.

The `nim_description` tag holds a human-readable note about the profile. NIM prints it at startup and in `--dry-run` output and excludes it from configuration parsing.

#### Reuse Settings from a Built-In Recipe

Some model-free images include built-in tuned recipes that define optimized profiles.
You can inspect a recipe and apply selected engine settings to a generic profile even when your checkpoint does not match.
This does not establish that the settings are compatible with, or measured on, your checkpoint and hardware.
For matching behavior, refer to [Optimized Profiles in Model-Free NIM](/nim/large-language-models/deployment/model-profiles-and-selection#model-free-optimized-profile-matching).

1. Find the recipe in the image you plan to deploy. Use the path from the startup match or closest-match log, or list the available files:

   ```bash
   docker run --rm --entrypoint sh ${NIM_LLM_IMAGE} -c \
     'find /opt/nim/etc/tuned -type f -name "*.yaml" -print'
   ```

   If no recipe files are present, the image has no built-in recipe settings to copy.
   Use a recipe for the image's inference engine (`vllm` or `sglang`).

2. Read the chosen file, replacing the placeholder with its path inside the container:

   ```bash
   docker run --rm --entrypoint cat ${NIM_LLM_IMAGE} \
     "/opt/nim/etc/tuned/<engine>/<recipe-file>.yaml"
   ```

   In the desired `profiles` entry, inspect `tags.nim_json_args` for engine arguments, `tags.tp` and `tags.pp` for parallelism, and `tags.nim_json_env` for environment assignments, when present.
   The `match` block defines recognition criteria; `nim_description`, `nim_optimized`, and `priority` are metadata, not engine arguments.

3. Apply the settings you need through supported container arguments or NIM environment variables.
   For example, a vLLM `max_num_batched_tokens` value maps to `--max-num-batched-tokens`, and `enable_prefix_caching: true` maps to `--enable-prefix-caching`.
   Set parallelism with `NIM_TENSOR_PARALLEL_SIZE` and `NIM_PIPELINE_PARALLEL_SIZE`, and pass required environment assignments with Docker's `-e` option.
   These are individual overrides, not a way to select an absent optimized profile.

Use the CLI argument and configuration-priority guidance above to apply overrides, and the [dry-run report](#dry-run) to check the resolved settings.
For speculative decoding, leave `NIM_SPECDEC_ENABLE` unset to let the selected profile decide, set it to `1` to force it on when a configuration exists, or set it to `0` to force it off.
`NIM_SPECDEC_ARGS` overrides the configuration only when speculative decoding is active; it does not enable speculative decoding by itself.
For details, refer to [Speculative Decoding](/nim/large-language-models/advanced-use-cases/speculative-decoding).

#### Speculative Decoding in `nim_json_args`

A profile can use the same two forms for speculative decoding in `nim_json_args`
that `runtime_config.json` supports. Use either a `nim_specdec` envelope or flat
`speculative_*` keys. Both backends accept the `nim_specdec` envelope, the
`draft_uri` key, and the `NIM_SPECDEC_ENABLE` setting. Keys inside the envelope
use the engine's native names.

#### vLLM

```yaml
tags:
  nim_json_args: '{"nim_specdec": {"speculative_config": "{\"method\": \"eagle3\", \"model\": \"eagle3_draft\", \"num_speculative_tokens\": 3}", "draft_uri": "ngc://<org>/<team>/<draft-model>:<tag>", "max_model_len": 8192}}'
```

#### SGLang

```yaml
tags:
  nim_json_args: '{"nim_specdec": {"speculative_algorithm": "EAGLE3", "speculative_draft_model_path": "eagle3_draft", "speculative_num_steps": 3, "speculative_eagle_topk": 1, "speculative_num_draft_tokens": 4, "draft_uri": "ngc://<org>/<team>/<draft-model>:<tag>"}}'
```

NIM handles these keys through the same
[`NIM_SPECDEC_ENABLE`](/nim/large-language-models/advanced-use-cases/speculative-decoding) setting that
governs speculative decoding in `runtime_config.json`.

* With `NIM_SPECDEC_ENABLE` unset, a profile with a speculative decoding
  configuration in its tag enables speculative decoding by default.
* `NIM_SPECDEC_ENABLE=0` disables speculative decoding for both tag-based and
  file-based configurations.
* `draft_uri` identifies the EAGLE3 draft model. NIM downloads it through the
  normal path and excludes `draft_uri` from the backend arguments.
* Keys inside the `nim_specdec` envelope, including settings such as
  `max_model_len`, apply only when speculative decoding is enabled. NIM removes
  values from the previous speculative configuration before resolving a new one.

From lowest to highest, precedence is the tag's flat keys, the tag's envelope,
the file's flat keys, the file's envelope, and then `NIM_SPECDEC_ARGS`. Thus,
the workspace `runtime_config.json` can override the entire speculative
decoding configuration supplied by the tag.

When a profile supplies arguments in both `runtime_config.json` and
`nim_json_args`, the file takes precedence. Unknown boolean keys set to `false`
render as `--no-<flag>` on vLLM and are omitted on SGLang. Use supported argument
names to avoid startup failures or silently omitted settings.

### NIM Defaults

The following default values are applied only if no other source sets the field:

| Parameter                | Default |
| ------------------------ | ------- |
| `tensor_parallel_size`   | `1`     |
| `pipeline_parallel_size` | `1`     |

## Override Warnings and Strict Mode

NIM reports configuration overrides with warnings, and strict mode changes that behavior.

### Override Detection

When a higher-priority source overwrites a value from a lower-priority source, NIM logs a warning:

```text
WARNING: Config override: 'tensor_parallel_size' changed from 2 (RUNTIME) to 8 (CLI)
```

### Strict Mode

Set `NIM_STRICT_ARG_PROCESSING=true` to treat override warnings as errors:

```bash
export NIM_STRICT_ARG_PROCESSING=true
```

In strict mode, the container exits with an error if any configuration override is detected between non-default sources. This setting is useful in the following cases:

* **CI/CD pipelines**, where you want to catch configuration conflicts.
* **Production deployments**, where configuration should be deterministic.

This behavior also applies when a direct container argument conflicts with an image-provided `NIM_PASSTHROUGH_ARGS` value. With strict mode enabled, add arguments that do not overlap. To override an image-provided value with a direct argument, leave strict mode disabled for that deployment.

Example:

```bash
export NIM_STRICT_ARG_PROCESSING=true
export NIM_TENSOR_PARALLEL_SIZE=2

docker run ... nim-serve --tensor-parallel-size 4
```

Result:

```text
ERROR: Config override detected in strict mode: 'tensor_parallel_size' changed from 2 (ENV) to 4 (CLI).
Set NIM_STRICT_ARG_PROCESSING=false to allow intentional overrides.
```

### Dry Run

Use `--dry-run` to print the fully resolved configuration and the resulting backend arguments without starting the server:

```bash
docker run --gpus=all \
  -e NIM_MODEL_PATH=hf://meta-llama/Llama-3.1-8B-Instruct \
  -e NIM_TENSOR_PARALLEL_SIZE=2 \
  ${NIM_LLM_MODEL_FREE_IMAGE}:2.1.7 \
  --max-model-len 4096 \
  --dry-run
```

The output lists the source of each parameter and the final backend arguments. Image-provided passthrough values have the source `PASSTHROUGH`, and direct container arguments have the source `CLI`.

## Denied Arguments

Certain backend CLI arguments are blocked in NIM containers because the nginx proxy or other system components manage them. If you pass a denied argument, NIM logs a warning and ignores it. The Backend column shows which backend denies each argument.

| Denied Argument                           | Backend | Reason                                                           | NIM Alternative                      |
| ----------------------------------------- | ------- | ---------------------------------------------------------------- | ------------------------------------ |
| `--host`                                  | Both    | Networking is managed by nginx                                   | —                                    |
| `--port`                                  | Both    | Port is managed by NIM                                           | `NIM_SERVER_PORT` (external)         |
| `--ssl-keyfile`, `--ssl-keyfile-password` | Both    | SSL/TLS is managed by nginx                                      | `NIM_SSL_MODE`, `NIM_SSL_KEY_PATH`   |
| `--ssl-certfile`                          | Both    | SSL/TLS is managed by nginx                                      | `NIM_SSL_MODE`, `NIM_SSL_CERTS_PATH` |
| `--ssl-ca-certs`                          | Both    | SSL/TLS is managed by nginx                                      | `NIM_SSL_CA_CERTS_PATH`              |
| `--ssl-cert-reqs`                         | Both    | SSL/TLS is managed by nginx                                      | `NIM_SSL_MODE=MTLS`                  |
| `--api-key`, `--admin-api-key`            | Both    | Authentication should be managed externally                      | —                                    |
| `--log-level`                             | Both    | Logging is managed by NIM                                        | `NIM_LOG_LEVEL`                      |
| `--root-path`                             | vLLM    | API routing is managed by nginx                                  | —                                    |
| `--uvicorn-log-level`                     | vLLM    | Logging is managed by NIM                                        | `NIM_LOG_LEVEL`                      |
| `--logging-config`                        | vLLM    | Logging is managed by NIM                                        | `NIM_LOG_LEVEL`, `NIM_JSONL_LOGGING` |
| `--allowed-origins`                       | vLLM    | CORS is managed by nginx                                         | `NIM_CORS_ALLOW_ORIGINS`             |
| `--allowed-methods`                       | vLLM    | CORS is managed by nginx                                         | `NIM_CORS_ALLOW_METHODS`             |
| `--allowed-headers`                       | vLLM    | CORS is managed by nginx                                         | `NIM_CORS_ALLOW_HEADERS`             |
| `--enable-custom-logit-processor`         | SGLang  | Custom logit processors are disabled in NIM for security reasons | —                                    |

## Validation and Error Handling

NIM validates configuration at multiple stages and handles errors differently depending on where validation occurs.

### Where Validation Occurs

| Stage               | Validated Item                         | Error Behavior                                                                                                           |
| ------------------- | -------------------------------------- | ------------------------------------------------------------------------------------------------------------------------ |
| **CLI Parsing**     | Argument format and type conversion    | NIM logs a warning and skips invalid values. An unknown flag is a fatal error when strict passthrough parsing is active. |
| **Env Parsing**     | Type conversion                        | Warning logged, invalid value skipped                                                                                    |
| **Runtime Config**  | JSON syntax, type conversion           | Warning logged, invalid key skipped                                                                                      |
| **Config Merge**    | Override detection                     | Warning (or error in strict mode)                                                                                        |
| **Backend Startup** | Argument validity, model compatibility | The backend exits with an error                                                                                          |

### Invalid Parameter Handling

* **Invalid NIM parameters**: Logged as warnings; the container continues with the remaining valid values.
* **Unknown parameters**: With lenient parsing, NIM passes these parameters to the backend for validation.
* **Invalid backend parameters**: The backend validates and reports errors at startup.

### Example Error Messages

The following examples show representative error messages:

```text
# NIM-side type error (warning, non-fatal)
WARNING: Failed to parse CLI arg '--tensor-parallel-size' with value 'abc': invalid literal for int()

# Fatal validation error at startup
ValueError: tensor_parallel_size must be a positive integer
```

## Provenance Tracking

NIM records where each resolved configuration value came from. At startup, it logs a structured `nim_config_resolved` event:

```json
{
  "event": "nim_config_resolved",
  "backend": "vllm",
  "backend_version": "<version>",
  "config": {
    "tensor_parallel_size": {
      "value": 4,
      "source": "CLI",
      "previous": {
        "value": 2,
        "source": "PASSTHROUGH"
      }
    },
    "enable_prefix_caching": {
      "value": true,
      "source": "RUNTIME"
    }
  }
}
```

`backend` is `vllm` or `sglang`, depending on the engine in the image. `backend_version` is the version of that engine.

When one source overrides another, `previous` identifies the value and source
that were replaced. Run the container with `--dry-run` to inspect the full
provenance report without starting the backend server.

## GPU Memory Management

After selecting a profile, NIM can log memory warnings and reduce internally supplied memory fractions. NIM preserves explicitly configured fractions and leaves unset fractions at the engine default.

### GPU Memory Clamping

When an internal source supplies `gpu_memory_utilization`, NIM can reduce it on memory-constrained hardware. On vLLM, this fraction (`--gpu-memory-utilization`) limits how much GPU memory the engine can use. The following caps apply to internally supplied values.

| Condition                               | Cap                 | Reason                                                      |
| --------------------------------------- | ------------------- | ----------------------------------------------------------- |
| vGPU guest (partitioned GPU)            | 0.75                | GPU memory is shared or partitioned across virtual machines |
| UMA device (DGX Spark, GH200)           | 0.75                | CPU and GPU share the same physical memory                  |
| Busy GPU (other processes using memory) | `free_ratio - 0.05` | Prevents contention with other workloads                    |

The clamped value is applied at a low internal priority, so explicit settings from a profile, runtime configuration, environment variables, or CLI arguments take precedence. The clamping floor is 0.10.

On SGLang, `NIM_KVCACHE_PERCENT` maps to `--mem-fraction-static`, which
reserves memory for model weights and the KV cache. Activations, CUDA graphs,
and other runtime allocations use memory outside that fraction. Both backends
use the same clamping rules. You might need to adjust a value when switching
engines. Refer to [GPU Memory Troubleshooting](/nim/large-language-models/troubleshooting/memory).

When no configuration source sets a memory fraction, NIM leaves it unset for
vLLM and SGLang. The engine then uses its native default. NIM sends explicit
values, including `0.92`, to the backend's memory fraction flag. Set an
explicit value through `NIM_KVCACHE_PERCENT`, a profile, `runtime_config.json`,
`NIM_PASSTHROUGH_ARGS`, or a CLI argument.

### Post-Selection Memory Warning

After selecting a profile and resolving all configuration, NIM estimates the total VRAM required for the model (weights, KV cache, activations, and overhead) and compares it to available GPU memory. If the estimate exceeds available memory, NIM logs an advisory warning:

```text
WARNING: Estimated VRAM (45.2 GB) exceeds available GPU memory (39.6 GB).
Consider reducing context length with --max-model-len=4096 (estimated 30.1 GB).
```

This warning is advisory only. NIM proceeds with startup regardless. The suggested `--max-model-len` value, if provided, indicates a context length that would fit within available memory.

To apply the suggestion, pass `--max-model-len` as a CLI argument:

```bash
docker run --gpus=all \
  -e NIM_MODEL_PATH=hf://meta-llama/Llama-3.1-8B-Instruct \
  -p 8000:8000 \
  ${NIM_LLM_MODEL_FREE_IMAGE}:2.1.7 \
  --max-model-len 4096
```

## SSL/TLS Configuration

NIM terminates TLS at the nginx proxy layer. Native backend SSL arguments such as `--ssl-keyfile` and `--ssl-certfile` are denied on both vLLM and SGLang. Use the NIM SSL variables instead. Refer to [Architecture](/nim/large-language-models/reference/architecture) for more information about the proxy layer.

| Variable                | Description                                  | Default    |
| ----------------------- | -------------------------------------------- | ---------- |
| `NIM_SSL_MODE`          | SSL mode: `DISABLED`, `TLS`, or `MTLS`       | `DISABLED` |
| `NIM_SSL_KEY_PATH`      | Path to TLS private key                      | —          |
| `NIM_SSL_CERTS_PATH`    | Path to TLS certificate                      | —          |
| `NIM_SSL_CA_CERTS_PATH` | Path to CA certificate (required for `MTLS`) | —          |

Use one of the following `NIM_SSL_MODE` values to enable SSL:

* **TLS mode**: Server presents a certificate; client certificate is not required. To activate, set `NIM_SSL_MODE=TLS`. Requires `NIM_SSL_CERTS_PATH` and `NIM_SSL_KEY_PATH`.
* **Mutual TLS mode**: Both server and client present certificates. To activate, set `NIM_SSL_MODE=MTLS`. Requires `NIM_SSL_CERTS_PATH`, `NIM_SSL_KEY_PATH`, and `NIM_SSL_CA_CERTS_PATH`.

The following example configures NIM to use `TLS` mode:

```bash
docker run --gpus=all \
  -e NIM_MODEL_PATH=hf://meta-llama/Llama-3.1-8B-Instruct \
  -e NIM_SSL_MODE=TLS \
  -e NIM_SSL_KEY_PATH=/certs/server.key \
  -e NIM_SSL_CERTS_PATH=/certs/server.crt \
  -v /path/to/certs:/certs:ro \
  -p 8000:8000 \
  ${NIM_LLM_MODEL_FREE_IMAGE}:2.1.7
```

## CORS Configuration

CORS is handled by the nginx proxy. The following variables control CORS headers:

| Variable                  | Description                        | Default                                                                     |
| ------------------------- | ---------------------------------- | --------------------------------------------------------------------------- |
| `NIM_CORS_ALLOW_ORIGINS`  | Allowed origins                    | `*`                                                                         |
| `NIM_CORS_ALLOW_METHODS`  | Allowed HTTP methods               | `GET, POST, PUT, DELETE, PATCH, OPTIONS`                                    |
| `NIM_CORS_ALLOW_HEADERS`  | Allowed request headers            | `Content-Type, Authorization, X-Request-Id, X-Session-Id, X-Correlation-Id` |
| `NIM_CORS_EXPOSE_HEADERS` | Headers exposed to the browser     | `X-Request-Id`                                                              |
| `NIM_CORS_MAX_AGE`        | Preflight cache duration (seconds) | `3600`                                                                      |

> **Note**
>
> On the vLLM backend, `--allowed-origins`, `--allowed-methods`, and `--allowed-headers` are denied because CORS is managed at the nginx layer. On both backends, configure CORS only through the `NIM_CORS_*` environment variables.

## Examples

The following examples show how configuration precedence, override warnings, and passthrough arguments work in practice.

### CLI Overrides an Environment Variable

The following example shows how a direct CLI argument overrides an environment variable:

```bash
export NIM_TENSOR_PARALLEL_SIZE=2

docker run --gpus=all \
  -e NIM_MODEL_PATH=hf://meta-llama/Llama-3.1-8B-Instruct \
  -e NIM_TENSOR_PARALLEL_SIZE \
  -p 8000:8000 \
  ${NIM_LLM_MODEL_FREE_IMAGE}:2.1.7 \
  nim-serve --tensor-parallel-size 4
```

This resolves `tensor_parallel_size` to `4`, because the CLI value overrides the environment variable value.

NIM logs the following warning:

```text
WARNING: Config override: 'tensor_parallel_size' changed from 2 (ENV) to 4 (CLI)
```

### Full Priority Chain

The following example shows how `tensor_parallel_size` resolves when every source sets a value:

```text
runtime_config.json:        {"tensor_parallel_size": 1, "enable_prefix_caching": true}
Environment:                NIM_TENSOR_PARALLEL_SIZE=2
NIM_PASSTHROUGH_ARGS:       --tensor-parallel-size 3
CLI:                        nim-serve --tensor-parallel-size 4 --no-enable-prefix-caching
```

The resolved values are:

* `tensor_parallel_size = 4` (CLI overrides passthrough overrides env overrides runtime)
* `enable_prefix_caching = False` (CLI `--no-` overrides runtime `true`)

### Kubernetes with Container Arguments

The following Kubernetes example passes canonical NIM arguments through the container's `args` field. Enter each option and each value as a separate list item. Leave `NIM_PASSTHROUGH_ARGS` unset in the Pod specification to preserve any value supplied by the image.

```yaml
apiVersion: apps/v1
kind: Deployment
spec:
  template:
    spec:
      containers:
        - name: nim-llm
          image: <NIM_LLM_MODEL_FREE_IMAGE>:2.1.7
          args:
            - "--enable-prefix-caching"
            - "--max-model-len"
            - "8192"
          env:
            - name: NGC_API_KEY
              valueFrom:
                secretKeyRef:
                  name: ngc-secret
                  key: api-key
            - name: NIM_MODEL_PATH
              value: "ngc://nim/meta/llama-3.1-8b-instruct"
            - name: NIM_CACHE_PATH
              value: "/opt/nim/.cache"
          ports:
            - containerPort: 8000
          livenessProbe:
            httpGet:
              path: /v1/health/live
              port: 8000
          readinessProbe:
            httpGet:
              path: /v1/health/ready
              port: 8000
```

### Enabling TLS

The following example enables TLS for a container deployment:

```bash
docker run --gpus=all \
  -e NIM_MODEL_PATH=hf://meta-llama/Llama-3.1-8B-Instruct \
  -e NIM_SSL_MODE=TLS \
  -e NIM_SSL_KEY_PATH=/certs/server.key \
  -e NIM_SSL_CERTS_PATH=/certs/server.crt \
  -v /path/to/certs:/certs:ro \
  -p 8000:8000 \
  ${NIM_LLM_MODEL_FREE_IMAGE}:2.1.7
```

After the container starts, you can validate the TLS configuration with a command such as the following:

```bash
curl --cacert /path/to/certs/ca.crt \
  https://localhost:8000/v1/health/ready
```

## Related Topics

The following pages cover logging and startup failures that often appear with advanced configuration:

* [Logging and Observability](/nim/large-language-models/reference/logging-and-observability) for log levels and request-id middleware
* [Troubleshooting](/nim/large-language-models/troubleshooting/index) for GPU memory and startup failures