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

# About Model-Free NIM

> Run any supported model in NIM LLM and VLM without a model-specific container image by pointing the container at a Hugging Face or local model source.

Model-free NIM lets you run any supported model in NIM LLM and VLM without a model-specific container image.

By default, NIM containers ship with a built-in model manifest that defines which model to serve. In model-free mode, you point a generic NIM container at any supported model, such as a Hugging Face repository, an S3 bucket, or a local directory. NIM then generates a manifest at startup and serves that model.

## How It Works

When you start a model-free container, you supply a model location with `NIM_MODEL_PATH` or with the backend positional argument. NIM generates a runtime manifest for that source, selects a profile, and serves the model.

If you do not set a served name, NIM derives one from the model source by removing the URI scheme and any trailing `:<version>`, then replacing any `:` that remains. That derived name is the value to use in the `model` field of inference requests, and it is what `/v1/models` reports.

For air-gap redeployments, the first network-connected startup can save the generated manifest in
the NIM cache (`NIM_CACHE_PATH`). When you restart with the same cache, image, and model, NIM
reuses the manifest without any outbound network or authentication calls. For the full workflow,
refer to [Air-Gap Deployment](/nim/large-language-models/deployment/air-gap-deployment).

Some images also ship optimized profiles for specific checkpoints. NIM recognizes those checkpoints from the model's own `config.json` and adds the optimized profiles to the available choices. Automatic selection prefers these profiles within each memory category. For details, refer to [Optimized Profiles for Recognized Models](#model-free-nim-optimized-profiles).

Profile listing, URI schemes, and download behavior are documented in the configuration sections that follow. For profile selection details, refer to [Model Profiles and Selection](/nim/large-language-models/deployment/model-profiles-and-selection). For source-specific download steps, refer to [Model Download](/nim/large-language-models/deployment/model-download).

For models that require more than one node, refer to [Multi-Node Deployment](/nim/large-language-models/deployment/multi-node-deployment)
instead of the single-host examples on this page.

## Related Use Cases

Model-free NIM supports the following capabilities:

* **Flexible single-container deployments**: One container image can pass security review and serve any supported model.
* **Day-zero model support**: You can serve newly released models without waiting for a model-specific NIM container.
* **Custom and fine-tuned models**: You can serve your own models from any supported source.

## Limitations and Considerations

The following limits apply when you choose a model-free NIM container.

* **Unsupported architectures**: The backend in the container (vLLM or SGLang) must support the model architecture.
* **Remote URI first deploy**: A remote `NIM_MODEL_PATH` (for example, `ngc://` or `hf://`) requires network access and credentials on the first deployment so NIM can generate and cache the runtime manifest.

> **Note**
>
> Regardless of where the model is hosted, if its architecture is unsupported by the inference backend in your container (vLLM or SGLang), it is also unsupported by NIM.

## Configuring the Model-Free NIM Container Image

The latest model-free NIM container images are in the NGC Catalog:

* [SGLang Model-Free NIM](https://catalog.ngc.nvidia.com/orgs/nim/teams/nvidia/containers/sglang-model-free-nim)
* [vLLM Model-Free NIM](https://catalog.ngc.nvidia.com/orgs/nim/teams/nvidia/containers/vllm-model-free-nim)

Set `NIM_LLM_IMAGE` to the image name and tag from the catalog page. Model download commands use this value.

```bash
export NIM_LLM_IMAGE="nvcr.io/nim/nvidia/<nim-model-free-image-tag>:<version>"
```

## Configuring the Model

Supply the model path and name using **either** of these methods. If both are provided, the CLI positional argument takes precedence.

### NIM_MODEL_PATH Environment Variable

Use `NIM_MODEL_PATH` to point the container to the model at runtime:

```bash
docker run --gpus=all \
  -e NIM_MODEL_PATH=hf://meta-llama/Llama-3.1-8B-Instruct \
  -e HF_TOKEN=<yourtoken> \
  -p 8000:8000 \
  ${NIM_LLM_IMAGE}
```

### Model Path as a Container Argument

Pass the model path as the first positional argument to the container:

```bash
docker run --gpus=all \
  -e HF_TOKEN=<yourtoken> \
  -p 8000:8000 \
  ${NIM_LLM_IMAGE} \
  hf://meta-llama/Llama-3.1-8B-Instruct
```

### Default Model Name

If you omit the model name, NIM derives it from the model source. It removes the URI scheme
and any trailing `:<version>`, and then replaces each remaining colon with an underscore.
Use the resulting name in the `model` field of inference requests. The `/v1/models` endpoint
reports this name.

| Model Source                                   | Derived Model Name                 |
| ---------------------------------------------- | ---------------------------------- |
| `hf://meta-llama/Llama-3.1-8B-Instruct`        | `meta-llama/Llama-3.1-8B-Instruct` |
| `ngc://nim/meta/llama-3_1-8b-instruct:hf-0722` | `nim/meta/llama-3_1-8b-instruct`   |
| `s3://my-bucket/my-org/my-model`               | `my-bucket/my-org/my-model`        |
| `gs://my-bucket/my-org/my-model`               | `my-bucket/my-org/my-model`        |
| `/opt/nim/models/my-model`                     | `/opt/nim/models/my-model`         |
| `s3://my-bucket/team:v2/my-model`              | `my-bucket/team_v2/my-model`       |

The derived name is the same regardless of which inference backend the image uses.

> **Note**
>
> NIM replaces any remaining colons in derived names because some backends interpret a colon
> in the `model` field as a `base-model:lora-adapter` separator and would reject every
> request.
>
> NIM uses any name that you specify as is. If the backend reserves colons, specifying a name
> with a colon causes NIM to fail at startup with an error that identifies the invalid name.

### NIM_SERVED_MODEL_NAME Environment Variable

Use `NIM_SERVED_MODEL_NAME` to set the model name used in inference requests:

```bash
docker run --gpus=all \
  -e NIM_SERVED_MODEL_NAME=meta-llama/Llama-3.1-8B-Instruct \
  ...
```

### CLI Argument

Use the CLI argument `--served-model-name` to pass the model name used in inference requests.

```bash
docker run --gpus=all \
  ...
  --served-model-name "meta-llama/Llama-3.1-8B-Instruct"
```

## Run with a Downloaded Serving Recipe

Model-free NIM can use generic defaults, an automatically selected built-in
recipe, or a separately downloaded serving recipe. Use this workflow only when
the model-free NIM specifies an NGC collection that includes a separate recipe
for the model. Otherwise, use the standard launch commands on this page and any
model-specific startup settings.

Before starting, check the model entry under **Model-Free NIM** in the
[Support Matrix for NIMs](/nim/large-language-models/reference/support-matrix#model-free-nim-support). If the entry says to use a recipe from a
collection, follow the steps below to download the recipe and select it with
`NIM_CONFIG_FILE`.

1. Install and configure the [NGC CLI](https://docs.ngc.nvidia.com/cli/cmd.html).
   Run `ngc config set` and follow the prompts to configure your NGC account
   before downloading resources.

2. Open the model's NGC collection and find the recipe asset with type **Resource**.

   ![NGC collection contents showing the container asset and model recipe assets with type Resource.](/nim/large-language-models/_fern-files/_img/a409de6beb5190e14f1af760fea32d69c1113ea6ddae1f714d51a190263cde32.webp)

3. Click the link to the recipe.

4. Select the recipe version that the model guide specifies for your container image. Select
   **Download**, and then use the copy button to copy the download command.

5. Run the copied command in your terminal to download the recipes. The command
   has the following format:

   ```bash
   ngc registry resource download-version "<org>/<team>/<recipe-resource>:<recipe-version>"
   ```

6. Select the YAML file for your checkpoint, GPU, and topology. Set the image,
   model source, absolute host path to the downloaded file, and required GPU
   count using values from the model guide:

   ```bash
   export NIM_LLM_IMAGE="<container-image>:<matching-tag>"
   export NIM_MODEL_PATH="hf://<publisher>/<checkpoint>"
   export RECIPE="/absolute/path/to/downloaded/recipe.yaml"
   export GPU_COUNT="<required-gpu-count>"
   chmod 0644 "$RECIPE"
   ```

   The recipe must be readable by the container user. Downloading the recipe
   does not download the model weights. NIM downloads those from
   `NIM_MODEL_PATH` at startup.

7. Follow [Configuration](/nim/large-language-models/get-started/configuration) to configure `LOCAL_NIM_CACHE` and credentials for the
   model source. Set any additional options that the model guide requires, such as permissions
   for custom code, shared memory, or GPU interconnect settings. For deployments across multiple
   nodes, refer to [Multi-Node Deployment](/nim/large-language-models/deployment/multi-node-deployment).

   Mount the recipe read-only and set `NIM_CONFIG_FILE` to its path **inside
   the container**. The following command is a single-node launch template with
   Hugging Face credentials and a persistent cache:

   ```bash
   docker run --rm --gpus "$GPU_COUNT" --ipc=host --shm-size=32g \
     -e NIM_MODEL_PATH="$NIM_MODEL_PATH" \
     -e HF_TOKEN \
     -e NIM_CONFIG_FILE=/opt/nim/recipe.yaml \
     -v "$LOCAL_NIM_CACHE:/opt/nim/.cache" \
     -v "$RECIPE:/opt/nim/recipe.yaml:ro" \
     -p 8000:8000 \
     "$NIM_LLM_IMAGE" \
     nim-serve
   ```

8. In another terminal, wait for NIM to report that it is ready, and then query the served model name:

   ```bash
   curl -f http://localhost:8000/v1/health/ready
   curl -s http://localhost:8000/v1/models
   ```

   Repeat the readiness check until it returns HTTP 200. Use the `id` returned by `/v1/models`
   in inference requests. The recipe can set this served name.

## Supported Model Sources

The following table lists the model sources supported by model-free NIM, along with the required URI prefix and authentication method.

| Prefix            | Source                 | Example                                                    | Authentication                                                                                               |
| ----------------- | ---------------------- | ---------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------ |
| `hf://`           | Hugging Face Hub       | `hf://meta-llama/Llama-3.1-8B-Instruct`                    | `HF_TOKEN`                                                                                                   |
| `ngc://`          | NVIDIA NGC             | `ngc://nim/meta/llama-3.3-70b-instruct:hf`                 | `NGC_API_KEY`                                                                                                |
| `s3://`           | AWS S3 / S3-compatible | `s3://my-bucket/my-org/my-model`                           | `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` ([additional S3 variables](#s3-specific-environment-variables)) |
| `modelscope://`   | ModelScope Hub         | `modelscope://LLM-Research/Llama-3.2-1B-Instruct:d3e55134` | `MODELSCOPE_API_TOKEN`                                                                                       |
| `gs://`           | Google Cloud Storage   | `gs://my-bucket/my-org/my-model`                           | `GOOGLE_APPLICATION_CREDENTIALS` (or ADC)                                                                    |
| *(absolute path)* | Local directory        | `/mnt/models/my-llama`                                     | None                                                                                                         |

For details on downloading models from each source (including URI formats, proxy configuration, and cache management), refer to [Model Download](/nim/large-language-models/deployment/model-download).

## Configuring Deployment Options

Model-free NIM generates profiles for combinations of tensor parallelism (TP), pipeline parallelism (PP), and LoRA. Use one of the following methods to select a configuration. If you use both, backend CLI arguments take precedence.

### NIM_MODEL_PROFILE Environment Variable

Run `list-model-profiles` to see available profiles, then select one:

```bash
docker run --gpus=all \
  -e NIM_MODEL_PATH=hf://meta-llama/Llama-3.1-8B-Instruct \
  -e NIM_MODEL_PROFILE=<profile-id-or-description> \
  -e HF_TOKEN=<yourtoken> \
  -p 8000:8000 \
  ${NIM_LLM_IMAGE}
```

Generated descriptions take the form `<engine>-tp<N>-pp<M>[-feat_lora]-<hash>`. The image determines whether `<engine>` is `vllm` or `sglang`. Examples include `vllm-tp2-pp1-<hash>` and `sglang-tp2-pp1-<hash>`. Copy the exact ID or description from the `list-model-profiles` output.

### Container Arguments

Use NIM environment variables or canonical CLI flags to configure settings shared by both inference engines:

```bash
docker run --gpus=all \
  -e NIM_TENSOR_PARALLEL_SIZE=2 \
  -e HF_TOKEN=<yourtoken> \
  -p 8000:8000 \
  ${NIM_LLM_IMAGE} \
  hf://meta-llama/Llama-3.1-8B-Instruct
```

Alternatively, pass the canonical flag `--tensor-parallel-size 2` after the model path:

```bash
docker run --gpus=all \
  -e HF_TOKEN=<yourtoken> \
  -p 8000:8000 \
  ${NIM_LLM_IMAGE} \
  hf://meta-llama/Llama-3.1-8B-Instruct \
  --tensor-parallel-size 2
```

NIM translates canonical flags into the selected inference engine's arguments. Common settings include:

| Setting              | NIM Environment Variable     | Canonical Flag             |
| -------------------- | ---------------------------- | -------------------------- |
| Tensor parallelism   | `NIM_TENSOR_PARALLEL_SIZE`   | `--tensor-parallel-size`   |
| Pipeline parallelism | `NIM_PIPELINE_PARALLEL_SIZE` | `--pipeline-parallel-size` |

For LoRA profile selection, refer to [Fine-Tuning with LoRA](/nim/large-language-models/advanced-use-cases/finetune-lora). For backend-specific arguments and configuration precedence, refer to [Advanced Configuration](/nim/large-language-models/reference/advanced-configuration).

## Listing Profiles

Use the `list-model-profiles` command to view the profiles generated for a given model:

```bash
docker run --gpus=all \
  -e NIM_MODEL_PATH=hf://meta-llama/Llama-3.1-8B-Instruct \
  -e HF_TOKEN=<yourtoken> \
  ${NIM_LLM_IMAGE} \
  list-model-profiles
```

For more details on profile selection, refer to [Model Profiles and Selection](/nim/large-language-models/deployment/model-profiles-and-selection).

## Optimized Profiles for Recognized Models

Some model-free images include optimized profiles: serving configurations that NVIDIA measured on a specific checkpoint and hardware combination.
A built-in tuned recipe defines which checkpoints match and which optimized profiles become available.
These recipes are separate from the downloaded serving recipes selected with `NIM_CONFIG_FILE`.

When a checkpoint matches, NIM adds the optimized profiles to its generated manifest alongside the generic profiles.
Automatic selection prefers compatible optimized profiles within each memory category; no environment variable is needed to enable this behavior.
You can still select a generic profile explicitly with `NIM_MODEL_PROFILE`.

Matching uses the checkpoint's `config.json`, not its model name, repository name, or weights.
A fine-tune that changes only the weights retains the base model's match.
Changing the architecture, quantization, precision, context length, or another field constrained by the recipe can break the match.
For the exact matching rules, refer to [Optimized Profiles in Model-Free NIM](/nim/large-language-models/deployment/model-profiles-and-selection#model-free-optimized-profile-matching).
For fine-tunes served by a model-specific NIM, refer to [Serving a Fine-Tuned Checkpoint on a Model-Specific NIM](/nim/large-language-models/deployment/model-download#serve-fine-tuned-model-specific).

To identify optimized profiles, pin a profile, or confirm which profile NIM selected, follow the [profile inspection procedure](/nim/large-language-models/deployment/model-profiles-and-selection#model-free-nim-identify-optimized-profiles).
If you expected a match but received generic profiles, refer to [Troubleshoot Recipe Matching](/nim/large-language-models/deployment/model-profiles-and-selection#troubleshoot-recipe-matching).

### When No Recipe Matches

If no built-in recipe matches your checkpoint, NIM uses generic profiles.
`NIM_MODEL_PROFILE` cannot select an optimized profile that is absent from the generated manifest.
You can manually override engine settings; refer to [Reuse Settings from a Built-In Recipe](/nim/large-language-models/reference/advanced-configuration#reuse-built-in-recipe-settings).
Applying those settings does not make the checkpoint a recognized match.

## S3-Specific Environment Variables

The following environment variables authenticate and configure S3 and S3-compatible endpoints:

| Variable                             | Required               | Purpose                                                          |
| ------------------------------------ | ---------------------- | ---------------------------------------------------------------- |
| `AWS_ACCESS_KEY_ID`                  | Yes                    | AWS access key                                                   |
| `AWS_SECRET_ACCESS_KEY`              | Yes                    | AWS secret key                                                   |
| `AWS_REGION` or `AWS_DEFAULT_REGION` | Yes                    | AWS region (for example, `us-east-1`)                            |
| `AWS_ENDPOINT_URL`                   | Only for S3-compatible | Custom endpoint (for example, `http://localhost:9000` for MinIO) |
| `AWS_S3_USE_PATH_STYLE`              | Only for S3-compatible | Set to `true` for MinIO or path-style S3 endpoints               |

For complete authentication and configuration details for each source, refer to [Model Download](/nim/large-language-models/deployment/model-download).

## Air-Gap Deployments

How model-free NIM behaves in an air-gap environment depends on the type of `NIM_MODEL_PATH` value
you use.

### Local Path (`/abs/path/to/model`)

NIM generates the manifest from the local directory without using network access or credentials. For this air-gap workflow, confirm that the model directory is
pre-staged and mounted into the container.

### Remote URI (`ngc://`, `hf://`, `s3://`, and so on)

On the first deployment, NIM generates a runtime manifest from the URI and saves it in
`NIM_CACHE_PATH`. With the same cache volume, NIM can reuse the manifest on subsequent
restarts without contacting the network or authenticating, even in a strict air-gap environment.
No additional environment variables are required. For offline use, prepare the cache with the
same model and container image, and include every required model asset.

NIM skips regeneration only if `nim_runtime_manifest.key.json`, stored alongside the manifest,
identifies the same `NIM_MODEL_PATH` and the same container image. NIM first attempts to
regenerate the manifest if the model, image, or tuned recipes changed, an earlier generation
did not complete, or the cache predates the key. If the attempt fails, NIM falls back to the
cached manifest and logs a warning. If the key identifies a different `NIM_MODEL_PATH` or
backend, NIM does not use the cached manifest. Without network access, startup fails with an
error.

This enables the following workflow for air-gap redeployment:

1. **First deploy (network-connected):** Run the container with credentials and the remote URI.
   NIM downloads the model, generates the manifest, and saves a copy to `NIM_CACHE_PATH`.
2. **Transfer:** Ensure the NIM cache is on a PVC or persistent volume that survives pod restarts,
   or transfer the cache directory, including `nim_runtime_manifest.key.json`, to the air-gap
   environment.
3. **Redeploy (air-gapped):** Mount the same cache volume and use the same image and
   `NIM_MODEL_PATH`. NIM finds the cached manifest and skips regeneration without network
   access. Do not pass registry credentials.

> **Tip**
>
> Use a separate cache for each model and container image. Before changing either in an air-gapped deployment, prepare and transfer a matching cache on a network-connected host.
>
> NIM also reuses the cached manifest on network-connected restarts if the image and
> `NIM_MODEL_PATH` are unchanged. If the path uses a moving reference, such as a `:latest` tag
> or a Hugging Face branch, NIM continues to serve the files that the reference first resolved to.
> For reproducible deployments, pin `NIM_MODEL_PATH` to a fixed version. To force NIM to
> regenerate the manifest after a model update, delete `nim_runtime_manifest.yaml` or
> `nim_runtime_manifest.key.json` from the persistent cache directory before restarting.
> For example, delete the file from `LOCAL_NIM_CACHE` on the host if that directory is
> mounted to `/opt/nim/.cache`, the default `NIM_CACHE_PATH` inside the container.

For a complete walkthrough, refer to [Air-Gap Deployment](/nim/large-language-models/deployment/air-gap-deployment).

## Examples

Use the following examples to run model-free NIM with different model sources and profile selection methods. Each example lists the commands in order.

### Hugging Face Model with Profile Selection

Use this example to inspect available profiles for a Hugging Face model, select a profile, or override tensor parallelism.

1. Set the model path:

   ```bash
   export MODEL=hf://meta-llama/Llama-3.2-1B
   ```

2. List the available profiles:

   ```bash
   docker run --gpus=all \
     -v "$LOCAL_NIM_CACHE:/opt/nim/.cache" \
     -e HF_TOKEN \
     -e NIM_MODEL_PATH=$MODEL \
     ${NIM_LLM_IMAGE} \
     list-model-profiles
   ```

Example output:

```text
- Compatible with system and runnable:
  - c214460d2ad7a379660126062912d2aeecaa74a3ce14ab9966cd135de49a73f2 (vllm-tp1-pp1-0bdd169fb413e457cef3feda64108b085f73d16b6252a860e5e9ee85f533de73) [requires >=13 GB/gpu]
- With LoRA support:
  - 289b03eb8c26104f416dd0a1055004e31fd9e4b0f84fe2e59754a3ceb710976a (vllm-tp1-pp1-feat_lora-0bdd169fb413e457cef3feda64108b085f73d16b6252a860e5e9ee85f533de73) [requires >=13 GB/gpu]
```

> **Note**
>
> The example output is from a vLLM model-free image. An SGLang model-free image uses the `sglang-` prefix in profile descriptions, such as `sglang-tp1-pp1-...`.

3. Start NIM by using one of the following methods:

* Select a profile with `NIM_MODEL_PROFILE`, using an ID or description from your image's `list-model-profiles` output:

  ```bash
  docker run --gpus=all \
    -v "$LOCAL_NIM_CACHE:/opt/nim/.cache" \
    -e HF_TOKEN \
    -e NIM_MODEL_PROFILE=<profile-id-or-description> \
    -e NIM_MODEL_PATH=$MODEL \
    -p 8000:8000 \
    ${NIM_LLM_IMAGE}
  ```

* Override tensor parallelism with `NIM_TENSOR_PARALLEL_SIZE=2` or the canonical flag `--tensor-parallel-size 2`:

  ```bash
  docker run --gpus=all \
    -v "$LOCAL_NIM_CACHE:/opt/nim/.cache" \
    -e HF_TOKEN \
    -p 8000:8000 \
    ${NIM_LLM_IMAGE} \
    $MODEL --tensor-parallel-size 2
  ```

### Model Hosted in S3 Using Default Profile from Automatic Profile Selection

Use this example to serve a model from S3 and let NIM select the default compatible profile automatically.

1. Set the model path:

   ```bash
   export MODEL=s3://my-bucket/my-org/my-fine-tuned-model
   ```

2. Start NIM with the required S3 credentials:

   ```bash
   docker run --gpus=all \
     -v "$LOCAL_NIM_CACHE:/opt/nim/.cache" \
     -e NIM_MODEL_PATH=$MODEL \
     -e AWS_ACCESS_KEY_ID=<key> \
     -e AWS_SECRET_ACCESS_KEY=<secret> \
     -e AWS_REGION=us-east-1 \
     -p 8000:8000 \
     ${NIM_LLM_IMAGE}
   ```

### Local Model with TP=8 Profile Specified

Use this example to serve a local model and select a `TP=8` profile explicitly.

1. Set the model path:

   ```bash
   export MODEL=/mnt/models/my-120b-model
   ```

2. Start NIM with the selected profile:

   ```bash
   docker run --gpus=all \
     -v "$LOCAL_NIM_CACHE:/opt/nim/.cache" \
     -v /mnt/models:/mnt/models \
     -e NIM_MODEL_PROFILE=<tp8_profile> \
     -e NIM_MODEL_PATH=$MODEL \
     -p 8000:8000 \
     ${NIM_LLM_IMAGE}
   ```