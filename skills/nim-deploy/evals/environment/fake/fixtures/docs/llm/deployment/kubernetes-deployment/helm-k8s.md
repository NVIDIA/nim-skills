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

# Helm and Kubernetes

> Deploy NIM LLM and VLM on Kubernetes with the NIM Helm chart. Fetch the chart, set values, install a release, and verify that the service is ready.

Deploy NIM LLM and VLM on Kubernetes with the NIM Helm chart. Use this page to fetch the chart, set the values that a typical deployment needs, install a release, and verify that the service is ready.

## Prerequisites

Before you start, complete the following prerequisites:

1. Provision a Kubernetes v1.26 or later cluster with GPU-capable nodes. Use a supported Kubernetes release and the latest available patch version.
2. Configure `kubectl` access to the target cluster.
3. Install Helm 3.0.0 or later.
4. Obtain an NGC API key for accessing the NIM Helm chart. You also need an NGC API key for NIM container images or model artifacts that do not support keyless access, such as PB, pre-2.0.10 FB, private, or gated assets.
5. Identify a storage class that supports persistent volumes for model caching.
6. Optional: Install the LeaderWorkerSet CRD and controller in the cluster for multi-node deployments.

> **Note**
>
> To provision Kubernetes with NVIDIA Cloud Native Stack (CNS), refer to [Using the Ansible Playbooks](https://github.com/NVIDIA/cloud-native-stack/blob/master/playbooks/readme.md#using-the-ansible-playbooks).

## Fetch the Helm Chart

To fetch and extract the Helm chart, complete the following steps:

1. Open the NGC Catalog and select the [nim-llm Helm chart](https://catalog.ngc.nvidia.com/orgs/nim/helm-charts/nim-llm) to pick a version. In most cases, you should select the latest version.
2. Fetch and extract the chart:

   ```shell
   export HELM_CHART_VERSION="<version_number>"
   helm fetch "https://helm.ngc.nvidia.com/nim/charts/nim-llm-${HELM_CHART_VERSION}.tgz" \
     --username='$oauthtoken' \
     --password="${NGC_API_KEY}"
   tar -xzf "nim-llm-${HELM_CHART_VERSION}.tgz"
   ```

## Configure Helm Values

To inspect defaults and set the values that a NIM deployment needs, complete the following steps:

1. Inspect chart documentation and defaults:

   ```shell
   helm show readme nim-llm/
   helm show values nim-llm/
   ```

2. Set the following Helm values as needed for your cluster and model:

   * `image.repository`: NIM container image to deploy.
   * `image.tag`: NIM container image tag.
   * `model.ngcAPISecret` and `imagePullSecrets`: optional credentials used for images and model artifacts that require an NGC API key.
   * `persistence`: storage settings for model cache.
   * `resources`: GPU limits based on model requirements.
   * `customArgs`: backend arguments passed directly to the NIM container.
   * `env`: optional advanced runtime configuration.
   * `statefulSet.enabled` / `deployment.strategy`: use Deployment mode with an update strategy such as `Recreate` when spare GPU capacity is limited during upgrades. Refer to [Set the Deployment Update Strategy](#helm-k8s-deployment-strategy).

3. Optionally, pass backend arguments with `customArgs`. The chart preserves any `NIM_PASSTHROUGH_ARGS` value that the image provides, and the custom arguments take precedence as CLI arguments. Specify each option and its value as separate list items. Choose arguments for the inference engine in your image:

   #### vLLM

   ```yaml
   customArgs:
     - "--enable-prefix-caching"
     - "--max-num-batched-tokens"
     - "8192"
   ```

   #### SGLang

   SGLang enables prefix caching by default. This example sets the size of each prefill chunk:

   ```yaml
   customArgs:
     - "--chunked-prefill-size"
     - "8192"
   ```

   When `multiNode.enabled=true`, the chart passes `customArgs` to the leader container, which launches the backend. Worker containers do not receive them.

   Argument names and supported values must match the backend version in the image. If `NIM_STRICT_ARG_PROCESSING=true`, the NIM exits when a custom argument conflicts with an image-provided passthrough value.

   Do not set `NIM_PASSTHROUGH_ARGS` under `env` to only your custom arguments. Kubernetes replaces any value supplied by the image instead of appending to it. If an environment variable is the only available interface, supply the complete combined value as described in [Advanced Configuration](/nim/large-language-models/reference/advanced-configuration).

4. Optional: Review cache and temporary directories. Several environment variables are derived from `model.nimCache` (default: `/model-store`) at deploy time:

   | Environment Variable | Derived Value                | Purpose                                                                               |
   | -------------------- | ---------------------------- | ------------------------------------------------------------------------------------- |
   | `NIM_CACHE_PATH`     | `<nimCache>`                 | Primary model cache                                                                   |
   | `HF_HOME`            | `<nimCache>/huggingface/hub` | Hugging Face cache                                                                    |
   | `OUTLINES_CACHE_DIR` | `<nimCache>/outlines`        | [Outlines](https://github.com/dottxt-ai/outlines) grammar cache for structured output |

   These variables are set automatically in both single-node and multi-node deployments. If you change `model.nimCache`, confirm that the underlying volume mount is writable and has sufficient space for all cache subdirectories.

   To override `OUTLINES_CACHE_DIR` independently, add it to the `env` section in `values.yaml`:

   ```yaml
   env:
     - name: OUTLINES_CACHE_DIR
       value: /custom/path/outlines
   ```

## Deploy a Minimal Helm Release

To deploy the minimal Helm example for an eligible public-catalog NIM image and tag that supports keyless access, complete the following steps:

1. Create `values.yaml` with a minimal configuration:

   ```shell
   cat <<'EOF' > values.yaml
   image:
     repository: <NIM_LLM_MODEL_SPECIFIC_IMAGE>
     tag: "2.1.7"
   model:
     ngcAPISecret: ""
   persistence:
     enabled: true
     storageClass: "nfs-client"
     accessMode: ReadWriteMany
     size: 50Gi
   resources:
     limits:
       nvidia.com/gpu: 1
   imagePullSecrets: []
   EOF
   ```

   > **Note**
   >
   > Set `persistence.storageClass` to a StorageClass that is available in your Kubernetes cluster.

   > **Tip**
   >
   > Adjust `persistence.size` based on your model size and expected cache usage.

2. Install the release:

   ```shell
   helm install my-nim nim-llm/ -f values.yaml
   ```

These values are intentionally minimal and work as a starting point in most clusters.

## Add NGC Credentials When Required

If your image, tag, or model artifact requires an NGC API key, create the secrets before installing the chart. To add NGC credentials, complete the following steps:

1. Export your NGC API key:

   ```shell
   export NGC_API_KEY=<your_ngc_api_key>
   ```

2. Create the image pull secret:

   ```shell
   kubectl create secret docker-registry ngc-secret \
     --docker-server=nvcr.io \
     --docker-username='$oauthtoken' \
     --docker-password="${NGC_API_KEY}"
   ```

3. Create the NGC API key secret:

   ```shell
   kubectl create secret generic nvidia-nim-secrets \
     --from-literal=NGC_API_KEY="${NGC_API_KEY}"
   ```

4. Update the credential values in `values.yaml`:

   ```yaml
   model:
     ngcAPISecret: "nvidia-nim-secrets"
   imagePullSecrets:
     - name: "ngc-secret"
   ```

## Enable LoRA with Helm

Optional: To enable LoRA adapters with Helm, complete the following steps:

1. Create a dedicated PVC for the LoRA adapters:

   ```shell
   cat <<'EOF' > nvidia-nim-lora-pvc.yaml
   apiVersion: v1
   kind: PersistentVolumeClaim
   metadata:
     name: nvidia-nim-lora-pvc
   spec:
     accessModes:
       - ReadWriteMany
     storageClassName: nfs-client
     resources:
       requests:
         storage: 10Gi
   EOF

   kubectl apply -f nvidia-nim-lora-pvc.yaml
   ```

2. Add LoRA adapters to the PVC under `/loras`. For each adapter, create one directory that contains the adapter artifacts:

   ```text
   /loras/
     adapter_name/
       adapter_config.json
       adapter_model.safetensors   # or adapter_model.bin
   ```

   > **Note**
   >
   > NIM loads adapters from `NIM_PEFT_SOURCE` (`/loras` in this example). If the PVC is empty, no LoRA adapters are available at runtime.

3. Update `values.yaml`:

   ```yaml
   env:
     - name: NIM_PEFT_SOURCE
       value: /loras
   extraVolumes:
     lora-adapter:
       persistentVolumeClaim:
         claimName: nvidia-nim-lora-pvc
   extraVolumeMounts:
     lora-adapter:
       mountPath: /loras
   ```

4. Apply the updated values:

   ```shell
   helm upgrade my-nim nim-llm/ -f values.yaml
   ```

For detailed LoRA configuration and runtime behavior, refer to [Fine-Tuning with LoRA](/nim/large-language-models/advanced-use-cases/finetune-lora).

## Configure the Startup Probe

The chart's startup probe checks `/v1/health/ready`. The default
`periodSeconds: 30` and `failureThreshold: 120` allow approximately one hour
for startup, plus the initial delay. Increase this window for large models
to cover both the first download and model loading. Readiness and liveness
probes start after the startup probe succeeds.

## Configure Container Security Context

The `containerSecurityContext` Helm value sets the Kubernetes
[container-level security context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/#set-the-security-context-for-a-container)
for the NIM container. It is applied in both single-node and multi-node (LeaderWorkerSet) deployments.

Unlike `podSecurityContext`, the container-level security context supports the
`capabilities` field, which is required for certain multi-node configurations.

### LeaderWorkerSet Requirement

When you set `multiNode.enabled=true`, the chart creates LeaderWorkerSet
resources. Install the LeaderWorkerSet CRD and controller before installing the
NIM Helm chart. LeaderWorkerSet requires Kubernetes v1.26 or later.

### NVL72 Multi-Node Deployments

GB200 and GB300 NVL72 systems use IMEX (Inter-Memory Exchange) channels for
cross-node NVLink communication.
The containers must have the following Linux capabilities:

```yaml
containerSecurityContext:
  capabilities:
    add:
      - SYS_PTRACE
      - IPC_LOCK
```

* **`SYS_PTRACE`**: Required for CUDA IPC and IMEX channel operations across GPUs.
* **`IPC_LOCK`**: Required for pinning memory used by GPUDirect RDMA.

To add these capabilities with Helm, complete one of the following steps:

* Pass the capabilities on the Helm command line:

  ```shell
  helm install my-nim nim-llm/ -f values.yaml \
    --set 'containerSecurityContext.capabilities.add[0]=SYS_PTRACE' \
    --set 'containerSecurityContext.capabilities.add[1]=IPC_LOCK'
  ```

* Add them to your `values.yaml` instead:

  ```yaml
  containerSecurityContext:
    capabilities:
      add:
        - SYS_PTRACE
        - IPC_LOCK
  ```

## Set the Deployment Update Strategy

By default, the chart deploys a StatefulSet (`statefulSet.enabled: true`).
When you set `statefulSet.enabled: false`, the chart creates a Deployment instead.
In Deployment mode, you can use `deployment.strategy` to control the Kubernetes
[Deployment update strategy](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#strategy).

To use `type: Recreate` when the cluster cannot spare an extra GPU pod during
upgrades (the default `RollingUpdate` strategy needs room for a new pod before
the old one terminates), add the following values:

```yaml
statefulSet:
  enabled: false
deployment:
  strategy:
    type: Recreate
```

The chart applies this setting only in Deployment mode, when `statefulSet.enabled` is `false`.

## Assign a Pod Priority Class

Use the `priorityClassName` Helm value to assign a Kubernetes
[PriorityClass](https://kubernetes.io/docs/concepts/scheduling-eviction/pod-priority-preemption/)
to NIM pods. Without a priority class, pods are treated as lowest priority in
the cluster and can be preempted by other workloads.

The chart applies this setting to pods in single-node deployments and to leader and worker pods in multi-node (LeaderWorkerSet) deployments.

To assign a PriorityClass, complete the following steps:

1. Create a PriorityClass if it does not already exist in the cluster:

   ```shell
   kubectl apply -f - <<'EOF'
   apiVersion: scheduling.k8s.io/v1
   kind: PriorityClass
   metadata:
     name: high-priority
   value: 1000000
   globalDefault: false
   description: "High priority class for NIM inference pods."
   EOF
   ```

2. Set `priorityClassName` in your values file:

   ```yaml
   priorityClassName: "high-priority"
   ```

## Verify the Deployment

To verify that the pods and service are ready, complete the following steps:

1. Check that the pods are running:

   ```shell
   kubectl get pods -l app.kubernetes.io/instance=my-nim
   ```

2. Check that the service is available:

   ```shell
   kubectl get svc -l app.kubernetes.io/instance=my-nim
   ```

3. Port-forward the service for local testing:

   ```shell
   kubectl port-forward svc/my-nim-nim-llm 8000:8000
   ```

4. Call the readiness endpoint to confirm that the service is ready:

   ```shell
   curl -sS http://127.0.0.1:8000/v1/health/ready
   ```

A healthy deployment returns an HTTP 200 response from the readiness endpoint.

## Next Steps

After the Helm release is running, continue with the following topics:

* [NIM Operator Deployment](/nim/large-language-models/deployment/kubernetes-deployment/nim-operator-deployment) to manage NIM with Kubernetes custom resources
* [KServe](/nim/large-language-models/deployment/kubernetes-deployment/kserve) to deploy NIM as a KServe InferenceService
* [Fine-Tuning with LoRA](/nim/large-language-models/advanced-use-cases/finetune-lora) for LoRA runtime behavior
* [Environment Variables](/nim/large-language-models/reference/environment-variables) for the full configuration reference