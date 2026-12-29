# Kubernetes targets: Helm chart nim-llm and NIM Operator

Read this when the target is `helm` or `nim-operator`, or a pod does not become ready. Every
cluster command uses the approved context. Namespaced commands also carry the approved namespace.
Chart values live in `values.yaml`.

## Prerequisites the user owns
Kubernetes 1.26 or later with GPU nodes and the NVIDIA GPU Operator. Persistent storage needs a
reachable StorageClass or compatible static volume. The Operator path needs NIM Operator 3.0.2 or later. Secrets are created by the user and passed to the run by
NAME only:
- an image pull secret for `nvcr.io` (`pull_secret`, type docker-registry);
- a generic secret holding `NGC_API_KEY` (`ngc_secret`);
- optionally a secret holding `HF_TOKEN` (`hf_token_secret`).
Ask the user for the secret names. Never ask for the key values.

## Helm chart `nim-llm` (v2.x)
Repository `https://helm.ngc.nvidia.com/nim`, chart `nim/nim-llm`. The renderer writes
`values.yaml` and one command: `helm upgrade --install NAME nim/nim-llm --kube-context CTX -n NS
-f values.yaml`.

| value | set from |
|---|---|
| `image.repository`, `image.tag` | `image` (an explicit tag is required) |
| `model.ngcAPISecret` | `ngc_secret` |
| `imagePullSecrets` | `pull_secret` |
| `resources.limits.nvidia.com/gpu` | `gpus` (a count, not `all`) |
| `nodeSelector` | `node_selector`: node labels that select the GPU's nodes (nim-select's inspection of the cluster, or labels the user verified) |
| `affinity` | `node_hostnames`: actual `kubernetes.io/hostname` label values, which can differ from node names; fallback when no placement key qualifies |
| `persistence` (`enabled`, `size`, `storageClass`) | `storage_mode`, `cache_size`, `storage_class` |
| `model.name` | `served_model_name`, else `model` |
| `model.modelPath`, `model.hfTokenSecret` | `model_path`, `hf_token_secret` (model-free) |
| `env` | `env`, and `NIM_MODEL_PROFILE` from `model_profile` |
| `customArgs` | `extra_args`: backend flags, one list item per option and value |
| `replicaCount` | `replicas` |

- `model.profile` only feeds multi-node; a single node reads `NIM_MODEL_PROFILE`.
- A StatefulSet is the default. With no spare GPU for a rolling update the user can pick a
  Deployment with `Recreate`; that is a values change, so set it through a new run.
- Never put `NIM_PASSTHROUGH_ARGS` in `env`: Kubernetes replaces the image value. Use `customArgs`.
- The service is `<release>-nim-llm` on port 8000.
- Use `--set helm_chart_version=V` with `nimdeploy.py new` to pin the chart used by both validation
  and apply. An unpinned repository can resolve to a newer chart by apply time.

## NIM Operator (`apps.nvidia.com/v1alpha1`)
The default persistent path writes two objects to `nimservice.yaml`:
- `NIMCache` caches the model on a PVC: `spec.source.ngc` with `modelPuller` (the image),
  `pullSecret`, `authSecret`, and a `model` filter (`engine` of `vllm` or `sglang`,
  `tensorParallelism`, or an explicit `profiles` list). Wait for status `Ready`.
- `NIMService` runs the pods: `spec.image`, `spec.authSecret`, `spec.storage.nimCache.name` (the
  NIMCache name) with `profile`, `spec.resources.limits`, `spec.expose.service`, `spec.env`, and
  `spec.args` for backend flags (each option and value its own item; unset when multi-node).
- The default startup probe is `/v1/health/ready` with `failureThreshold` 120 and `periodSeconds`
  10: 20 minutes. Large models need more; set `startup_failure_threshold` (for example 240).
  Readiness is `/v1/health/ready`, liveness `/v1/health/live`, both on port 8000.
- `spec.expose.service.port` must match the container port; the Operator sets `NIM_SERVER_PORT`
  from it. The service is named after the NIMService, port 8000.
- Without a NIMCache (`use_nimcache=false`, used for model-free images) the NIMService gets its own
  PVC.

## Model storage on Kubernetes

Persistent storage is the default. Pass `--set storage_class=NAME` to choose a class. When you
omit it, the approval summary identifies the effective default as `cluster default: NAME` if the
cluster exposes it. Validation reads `StorageClass.allowedTopologies` and checks it against the
selected GPU nodes for new claims. It also checks the node affinity of any known bound model PVs.
A topology that excludes all selected GPU nodes blocks validation. The approval summary calls
out missing evidence and any `Immediate` binding risk. Immediate provisioning can pick a volume
before the pod picks a GPU node. The storage driver's final placement may only be known after
binding. The approval command checks the current cluster facts again before authorizing apply.

For a temporary test or demo, start a fresh Kubernetes run with `--set storage_mode=ephemeral`.
The model cache lives on the pod's node and is deleted when the pod is removed. A replacement pod
must download the model again. Allow enough local disk for the weights and cache. Use persistent
storage for production workloads that need to keep model files across pod replacements.

- **NIM Operator 3.0.2 or later** adds `spec.storage.emptyDir` to the NIMService and uses no
  NIMCache or PVC in this mode. To cap the volume size, add `--set empty_dir_size_limit=80Gi`.
  See the [NIM Operator 3.0.2 release notes](https://docs.nvidia.com/nim-operator/3.0.2/release-notes.html#v3-0-2-features).
- **Helm `nim-llm` 2.x** sets `persistence.enabled: false` so the chart uses an `emptyDir` for
  model storage. This skill does not set a Helm `emptyDir` size limit.

## Reaching the endpoint
`nimdeploy.py status RUN` prints `facts.port_forward` in `wait_ready` and `verify`. Run it in the
background, then use `facts.next_command`. To use a real URL (Ingress, LoadBalancer) instead, ask
for it before approval and run `nimdeploy.py set RUN url=...` while the run is in plan or validate:
`set` is refused after approval. If the URL is only known later, pass it to the checks directly
(`verify.py ready --url URL --run RUN`, then `verify.py smoke --url URL --run RUN`).

## When a pod is not ready
Run `facts.next_command` in `diagnose` (`verify.py triage --k8s NS/POD --context CTX`); it reads
`kubectl logs` and `kubectl describe pod` and matches known failures
(`references/troubleshooting.md`). Pod name: `kubectl get pods --context CTX -n NS`. A NIMCache that
stays pending: check the storage class and the cache Job `<nimcache>-job`.
