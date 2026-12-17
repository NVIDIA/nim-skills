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

# NIM Operator Deployment

> Use the NVIDIA NIM Operator to manage the NIM LLM and VLM lifecycle on Kubernetes, including deployment, scaling, model caching, and health monitoring.

The [NVIDIA NIM Operator](https://github.com/NVIDIA/k8s-nim-operator) is a Kubernetes operator that manages the lifecycle of NIMs in Kubernetes environments, including deployment, scaling, model caching, and health monitoring.

Deploy NIM LLM and VLM with the NVIDIA NIM Operator through these Kubernetes-native custom resources:

* **NIMCache** — Manages model artifact caching on persistent storage, so models are downloaded during the initial cache population and reused across pod restarts and scaling events.
* **NIMService** — Manages the NIM deployment lifecycle, including pod creation, health probes, service exposure, and GPU resource scheduling.

Using the NIM Operator simplifies NIM deployment on Kubernetes by handling common concerns such as image pull secrets, NGC authentication, persistent storage provisioning, and probe configuration.

For operator source code and issue tracking, refer to the [NIM Operator GitHub repository](https://github.com/NVIDIA/k8s-nim-operator).

## Prerequisites

Before you start, complete the following prerequisites:

1. Provision a Kubernetes 1.26 or later cluster with `kubectl` access.
2. Install the [NVIDIA GPU Operator](https://docs.nvidia.com/datacenter/cloud-native/gpu-operator/latest/index.html) in the cluster.
3. Install a persistent storage provisioner in the cluster for model caching.
4. Obtain an NGC API key for pulling NIM container images and downloading model artifacts.
5. Install NVIDIA NIM Operator version 3.0.2 or later. Refer to the [NVIDIA NIM Operator installation guide](https://docs.nvidia.com/nim-operator/latest/install.html#installing-nvidia-nim-operator).

## Create a Namespace

Create a dedicated [Kubernetes namespace](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/) for NIM. A namespace is a logical partition within a cluster. It isolates resources such as pods, services, and secrets from other workloads. Creating a dedicated namespace for NIM keeps resources organized and helps avoid naming conflicts with other applications in the cluster.

```bash
kubectl create ns nim-service
```

## Create Secrets

To create the secrets for image pulls and model downloads, complete the following steps:

1. Create an image pull secret for NGC container registry access:

   ```bash
   export NGC_API_KEY=${YOUR_NGC_API_KEY}

   kubectl create secret -n nim-service docker-registry ngc-secret \
     --docker-server=nvcr.io \
     --docker-username='$oauthtoken' \
     --docker-password=${NGC_API_KEY}
   ```

2. Create a secret with the NGC API key for model downloads:

   ```bash
   kubectl create secret -n nim-service generic ngc-api-secret \
     --from-literal=NGC_API_KEY=${NGC_API_KEY}
   ```

## Cache Model Artifacts

To create a `NIMCache` and wait for the model artifacts to be cached, complete the following steps. Caching avoids re-downloading the model every time a pod starts.

If the cluster reaches NGC through a corporate proxy or an endpoint whose certificate a private certificate authority (CA) signed, include the settings from [Trust Custom CA Certificates](#nim-operator-custom-ca) when you create the NIMCache.

1. Create a `NIMCache` custom resource to pre-download model artifacts to persistent storage:

   ```yaml
   kubectl create -n nim-service -f - <<'EOF'
   apiVersion: apps.nvidia.com/v1alpha1
   kind: NIMCache
   metadata:
     name: meta-llama3-8b-instruct
   spec:
     source:
       ngc:
         modelPuller: <NIM_LLM_MODEL_SPECIFIC_IMAGE>:2.1.7
         pullSecret: ngc-secret
         authSecret: ngc-api-secret
         model:
           engine: "vllm"
           tensorParallelism: "1"
     storage:
       pvc:
         create: true
         size: "80Gi"
         volumeAccessMode: ReadWriteOnce
   EOF
   ```

   > **Note**
   >
   > Set `engine` to `vllm` for a vLLM image or `sglang` for an SGLang image. The Operator selects profiles whose `llm_engine` tag matches this value. Leave `engine` empty if you set `model.profiles` explicitly.

2. Monitor the caching progress:

   ```bash
   kubectl get nimcache -n nim-service -w
   ```

3. Wait until the `NIMCache` status shows `Ready` before you continue.

### Create a NIMService

After the cache is ready, create a NIMService custom resource to deploy the NIM service:

```yaml
kubectl create -n nim-service -f - <<'EOF'
apiVersion: apps.nvidia.com/v1alpha1
kind: NIMService
metadata:
  name: meta-llama3-8b-instruct
spec:
  image:
    repository: <NIM_LLM_MODEL_SPECIFIC_IMAGE>
    tag: "2.1.7"
    pullPolicy: IfNotPresent
    pullSecrets:
      - ngc-secret
  authSecret: ngc-api-secret
  storage:
    nimCache:
      name: meta-llama3-8b-instruct
      profile: ''
  resources:
    limits:
      nvidia.com/gpu: 1
  expose:
    service:
      type: ClusterIP
      port: 8000
EOF
```

## Verify the Deployment

To verify that the NIMService and pod are ready, complete the following steps:

1. Check the NIMService status:

   ```bash
   kubectl get nimservice -n nim-service
   ```

2. Check that the pod is running:

   ```bash
   kubectl get pods -n nim-service
   ```

3. After the NIMService is ready, test inference with port forwarding:

   ```bash
   kubectl port-forward -n nim-service svc/meta-llama3-8b-instruct 8000:8000
   ```

4. Query the `/v1/models` endpoint to discover the model name to use in inference requests:

   ```bash
   curl -s http://localhost:8000/v1/models
   ```

5. Send a chat completion request using the model name returned by `/v1/models`:

   ```bash
   curl -s http://localhost:8000/v1/chat/completions \
     -H "Content-Type: application/json" \
     -d '{
       "model": "meta/llama-3.1-8b-instruct",
       "messages": [{"role": "user", "content": "Hello!"}],
       "max_tokens": 64
     }'
   ```

## Configure the NIMService

Set NIM environment variables in the NIMService `env` field. If the NIMService omits
`spec.multiNode`, pass backend arguments in `spec.args`. The Operator passes `spec.args` to
the NIM container as Kubernetes arguments. They take precedence as CLI arguments and preserve
any `NIM_PASSTHROUGH_ARGS` value that the image provides. For a multi-node NIMService, the
current LeaderWorkerSet configuration does not pass `spec.args` to the leader or worker NIM
containers, so omit this field.

For the full list of supported environment variables, refer to [Environment Variables](/nim/large-language-models/reference/environment-variables).
For available API endpoints (inference and management), refer to the [API Reference](/nim/large-language-models/reference/api-reference).

The following examples are *independent options*. Each snippet shows a standalone configuration that you can add to your NIMService spec. Apply only the options that are relevant to your deployment. They are not sequential steps.

#### Backend Arguments

If your NIMService omits `spec.multiNode`, use `spec.args` for additional backend arguments.
Specify each option and its value as separate list items. Use argument names and values
that the backend version in the image supports. Both images accept canonical NIM flags such
as `--tensor-parallel-size` and `--enable-prefix-caching` and translate them to the engine's
native flags. The engine fails to start if it encounters an unrecognized flag. The following
examples show arguments for each engine:

#### vLLM

```yaml
spec:
  args:
    - "--enable-prefix-caching"
    - "--max-num-batched-tokens"
    - "8192"
```

#### SGLang

SGLang enables prefix caching (radix cache) by default. This example sets the size of each prefill chunk:

```yaml
spec:
  args:
    - "--chunked-prefill-size"
    - "8192"
```

Setting `NIM_PASSTHROUGH_ARGS` in `spec.env` to only your custom arguments replaces the
value that the image supplies. If `NIM_STRICT_ARG_PROCESSING=true`, the NIM exits when a
direct argument conflicts with a value that the image supplies through `NIM_PASSTHROUGH_ARGS`.
For the environment-only fallback and information about where settings come from, refer to
[Advanced Configuration](/nim/large-language-models/reference/advanced-configuration).

#### Model Profile

Select a specific model profile by setting `spec.storage.nimCache.profile`:

```yaml
spec:
  storage:
    nimCache:
      name: meta-llama3-8b-instruct
      profile: 'vllm-fp8-tp1-pp1'
```

On an SGLang image, use an `sglang-` profile description, such as `sglang-fp8-tp1-pp1`, or its hash. Profile names vary by model. List them by running `list-model-profiles` in the image or by running `kubectl describe nimcache` before you set `profile`.

#### Log Level

The operator sets `NIM_JSONL_LOGGING=1` and `NIM_LOG_LEVEL=INFO` by default. Override the log level:

```yaml
spec:
  env:
    - name: NIM_LOG_LEVEL
      value: "DEBUG"
```

For logging configuration details, refer to [Logging and Observability](/nim/large-language-models/reference/logging-and-observability).

## Trust Custom CA Certificates

If the NIM connects to an endpoint that uses a certificate signed by a private CA, such as a corporate proxy or internal registry, supply the CA certificates through `spec.proxy.certConfigMap`. Set this field on the NIMService and the NIMCache. The NIMCache uses it to download the model.

1. Create a ConfigMap with the PEM-encoded CA certificates. Give each key a `.crt` or `.pem` extension. The Operator ignores keys with other extensions.

   ```bash
   kubectl create configmap custom-ca -n nim-service --from-file=corporate-ca.crt
   ```

2. Add the following to the `spec` of the NIMCache:

   ```yaml
   spec:
     proxy:
       certConfigMap: custom-ca
     env:
       - name: SSL_CERT_FILE
         value: /etc/ssl/certs/ca-certificates.crt
       - name: REQUESTS_CA_BUNDLE
         value: /etc/ssl/certs/ca-certificates.crt
   ```

   The two entries in `env` direct Python-based downloads to the trust store that contains your certificates.

   Add these settings when you create the NIMCache. The Operator reads them only when it creates the caching Job. If an existing NIMCache has yet to reach `Ready`, delete its Job so the Operator creates a new one with these settings:

   ```bash
   kubectl delete job -n nim-service meta-llama3-8b-instruct-job
   ```

3. Add the following to the `spec` of the NIMService:

   ```yaml
   spec:
     proxy:
       certConfigMap: custom-ca
   ```

4. If the cluster reaches external endpoints through an HTTP proxy, set the proxy in the same `spec.proxy` block of both resources:

   ```yaml
   spec:
     proxy:
       certConfigMap: custom-ca
       httpProxy: http://proxy.example.com:3128
       httpsProxy: http://proxy.example.com:3128
       noProxy: localhost,127.0.0.1,.svc,.cluster.local
   ```

   The NIM sends HTTP requests to itself, so include `localhost` and `127.0.0.1` in `noProxy`.
   Also include cluster domains and internal hosts that must bypass the proxy. When you set
   `spec.proxy`, the Operator uses its fields to set the proxy environment variables and
   overrides proxy variables in `spec.env`.

5. After the pod starts, confirm that the NIM trusts an endpoint that your CA signs:

   ```bash
   kubectl exec -n nim-service deploy/meta-llama3-8b-instruct -- \
     openssl s_client -connect <HOST>:443 -servername <HOST> -verify_return_error </dev/null
   ```

   If OpenSSL trusts the certificate chain, the output includes `Verify return code: 0 (ok)`.
   The `openssl s_client` command does not read the proxy environment variables. If the NIM
   reaches `<HOST>` through an HTTP proxy, add `-proxy <PROXY_HOST>:<PROXY_PORT>`. Use the
   host and port from `httpsProxy` and omit the `http://` prefix.

For each pod, the Operator adds an init container that runs as root (UID 0), builds a trust
store with your certificates, and mounts it at `/etc/ssl` in the NIM container. The NIM
container uses this trust store regardless of its `spec.userID` and `spec.groupID` values.

An admission webhook or another tool can also mount a CA certificate at
`/usr/local/share/ca-certificates/` in the NIM container. If the NIM container runs as root
(`spec.userID: 0`), it adds that certificate to the trust store and preserves the existing
certificates. A non-root NIM container cannot update the trust store and logs the warning in
[Startup Warning About Skipping the CA Certificate Update](#nim-operator-ca-refresh-warning).

On OpenShift, the Operator runs these pods under the `anyuid` security context constraint (SCC). If you set `spec.proxy`, the NIMCache Job uses `anyuid` even if you omit `certConfigMap`. If your security policy prohibits a root init container or the `anyuid` SCC, refer to [Use a Derived Image Instead of `spec.proxy`](#nim-operator-custom-ca-derived-image).

For more information, refer to [Proxy Support](https://docs.nvidia.com/nim-operator/latest/air-gap.html#proxy-support) in the NVIDIA NIM Operator documentation.

### Use a Derived Image Instead of `spec.proxy`

If your security policy does not allow the root init container or the `anyuid` SCC, add the certificates to the image instead:

1. Build a derived NIM image that copies your certificates to `/usr/local/share/ca-certificates/` and runs `update-ca-certificates` as root. Use the derived image as the NIMCache `modelPuller` image and the NIMService image.
2. Do not set `spec.proxy` on either resource. Set the following in `spec.env` of both the NIMCache and the NIMService instead:

   ```yaml
   spec:
     env:
       - name: SSL_CERT_FILE
         value: /etc/ssl/certs/ca-certificates.crt
       - name: REQUESTS_CA_BUNDLE
         value: /etc/ssl/certs/ca-certificates.crt
       - name: NIM_SDK_USE_NATIVE_TLS
         value: "1"
   ```

   Set `NIM_SDK_USE_NATIVE_TLS=1` to use the system trust store for model downloads. The Operator
   sets this value automatically only if you set `spec.proxy`. If you use an HTTP proxy, add
   `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`, and the lowercase forms of all three to the same
   `env` lists.

## Monitor and Autoscale the Deployment

NIM LLM and VLM exposes the backend's native Prometheus metrics at `/v1/metrics`. Use these metrics for autoscaling, alerting, and capacity planning in operator deployments.

> **Note**
>
> vLLM and SGLang expose different metric names. Query `/v1/metrics` on your deployment to find the exact names that your image exposes.

To collect metrics and scale operator-managed deployments, complete the following steps:

1. For metrics, scrape configuration, and dashboard setup, refer to [Logging and Observability](/nim/large-language-models/reference/logging-and-observability). For metric definitions, refer to the [vLLM production metrics documentation](https://docs.vllm.ai/en/stable/usage/metrics/) or the [SGLang production metrics documentation](https://docs.sglang.io/references/production_metrics.html).

2. Optional: Create a Prometheus `ServiceMonitor` for automatic metric scraping. The operator hardcodes the metrics endpoint path to `/v1/metrics`:

   ```yaml
   spec:
     metrics:
       enabled: true
       serviceMonitor:
         additionalLabels: {}
   ```

3. Optional: Enable horizontal pod autoscaling (HPA) based on custom Prometheus metrics. Standard CPU and memory metrics are not useful for scaling NIM. Use inference-specific metrics instead. The following example shows HPA configuration in a NIMService spec:

   ```yaml
   spec:
     scale:
       enabled: true
       hpa:
         minReplicas: 1
         maxReplicas: 4
         metrics:
           - type: Pods
             pods:
               metric:
                 name: vllm:num_requests_waiting
               target:
                 type: AverageValue
                 averageValue: "10"
   ```

   > **Note**
   >
   > The `vllm:num_requests_waiting` metric name is backend-native and applies to the vLLM backend. On an SGLang image, the waiting-queue metric name differs. Query the deployment's `/v1/metrics` endpoint to find the correct metric name for your backend before configuring the HPA.

   This requires the [Prometheus Adapter](https://github.com/kubernetes-sigs/prometheus-adapter) to be installed and configured to expose the backend's metrics as Kubernetes custom metrics.

## Troubleshooting

Use the following troubleshooting sections to diagnose common deployment issues on NVIDIA NIM Operator.

> **Note**
>
> The examples below use the resource names from this guide (for example, `meta-llama3-8b-instruct`). Replace them with the names of your own NIMCache and NIMService resources.

### NIMCache Stuck in Pending or NotReady State

If `NIMCache` remains in `Pending` or `NotReady`, complete the following steps to isolate the issue:

1. Verify the storage class is available and can provision volumes:

   ```bash
   kubectl get storageclass
   ```

2. Check the PVC status:

   ```bash
   kubectl get pvc -n nim-service
   ```

3. Check the job that downloads model artifacts. The NIMCache controller creates a Kubernetes Job named `<nimcache-name>-job`. Inspect the job status and its pod logs:

   ```bash
   kubectl get jobs -n nim-service
   kubectl logs -n nim-service -l job-name=meta-llama3-8b-instruct-job
   ```

   > **Note**
   >
   > If the job fails, it retries up to five times, which is the default `backoffLimit`. Check for authentication errors, network issues, or insufficient disk space in the job pod logs.

4. Confirm the NGC API key secret is correct and the image pull secret has access to the NIM container image.

5. Check the NIMCache status conditions for details:

   ```bash
   kubectl describe nimcache -n nim-service meta-llama3-8b-instruct
   ```

### NIMService Pod Fails to Start

If the `NIMService` pod fails to start, complete the following steps to isolate the issue:

1. Check pod events:

   ```bash
   kubectl describe pod -n nim-service -l app=meta-llama3-8b-instruct
   ```

2. Check pod logs:

   ```bash
   kubectl logs -n nim-service -l app=meta-llama3-8b-instruct
   ```

3. Verify GPU resources are available:

   ```bash
   kubectl get nodes -o json | jq '.items[].status.allocatable["nvidia.com/gpu"]'
   ```

4. Confirm the NIMCache is in `Ready` state before deploying the NIMService. The NIM pod mounts the cache PVC at `/model-store` and fails if the model artifacts are not present.

5. If you use a specific model profile through `spec.storage.nimCache.profile`, verify that the profile name matches one available in the cached model manifest.

### Startup Warning About Skipping the CA Certificate Update

The NIM container logs the following warning at startup when a certificate in `/usr/local/share/ca-certificates/` is not in its trust store and the container cannot write to `/etc/ssl/certs`:

```text
WARNING: custom CA certs are mounted but /etc/ssl/certs is read-only; skipping update-ca-certificates. Mount a writable /etc/ssl/certs (or pre-bake the CA into the image) if the custom roots must be trusted. Not in the trust bundle: /usr/local/share/ca-certificates/<CA_FILE>.crt
```

The NIM does not trust the files listed after `Not in the trust bundle`. Its trust store
already includes the certificates that ship with the image and the certificates that you provide
through `spec.proxy.certConfigMap`. To avoid this warning, supply certificates through
`spec.proxy.certConfigMap` as described in [Trust Custom CA Certificates](#nim-operator-custom-ca), or add them to a
derived image as described in [Use a Derived Image Instead of `spec.proxy`](#nim-operator-custom-ca-derived-image).

### Health Probes Fail

The nginx proxy in the NIM container serves the health endpoints. `/v1/health/live` responds immediately, even during model loading, while `/v1/health/ready` only returns `200` after the model is fully loaded. By default, both endpoints use the NIM service port (`NIM_SERVER_PORT`, which defaults to 8000). If `NIM_HEALTH_PORT` is set, the health endpoints move to that dedicated port instead.

The operator configures a startup probe on `/v1/health/ready` with a default `failureThreshold` of 120 and a `periodSeconds` of 10, giving the model up to 20 minutes to load before the pod is killed. If readiness or startup probes are failing, complete the following steps:

1. For large models that take longer to load, increase the startup probe failure threshold in the NIMService spec:

   ```yaml
   spec:
     startupProbe:
       enabled: true
       probe:
         httpGet:
           path: /v1/health/ready
           port: 8000
         initialDelaySeconds: 30
         periodSeconds: 10
         failureThreshold: 240
   ```

2. Check that `spec.expose.service.port` matches the port used by the NIM container (default 8000). The operator sets `NIM_SERVER_PORT` automatically from this value.

### NIM Operator Pod Not Running

If the NIMService or NIMCache resources are not being reconciled, verify the operator itself is healthy:

```bash
kubectl get pods -n nim-operator
kubectl logs -n nim-operator -l app.kubernetes.io/name=k8s-nim-operator
```

## Next Steps

Refer to the following resources for more information:

* [NVIDIA NIM Operator Documentation](https://docs.nvidia.com/nim-operator/latest/index.html) — operator installation, NIMService CRD, and managing NIM on Kubernetes.
* [NVIDIA NIM Operator GitHub Repository](https://github.com/NVIDIA/k8s-nim-operator) — source code, issues, and contributing.
* [NVIDIA GPU Operator Documentation](https://docs.nvidia.com/datacenter/cloud-native/gpu-operator/latest/index.html) — GPU enablement and device configuration in the cluster.
* [Environment Variables](/nim/large-language-models/reference/environment-variables) — all NIM configuration options.
* [API Reference](/nim/large-language-models/reference/api-reference) — inference and management endpoints.
* [Logging and Observability](/nim/large-language-models/reference/logging-and-observability) — structured logging, metrics, and tracing.
* [Advanced Configuration](/nim/large-language-models/reference/advanced-configuration) — server-level options, TLS, and other runtime settings.