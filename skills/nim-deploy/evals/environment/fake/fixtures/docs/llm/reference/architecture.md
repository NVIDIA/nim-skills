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

# Architecture

> Learn how NIM LLM and VLM orchestrates an inference engine inside a production container, including the proxy, health endpoints, model profiles, and request flow.

NIM LLM and VLM is an enterprise orchestration layer for an
open-source inference engine, [vLLM](https://docs.vllm.ai/en/latest/) or
[SGLang](https://docs.sglang.io/). Each container image bundles one engine, and
the image you pull determines the backend. NIM packages that engine into a
production-ready container with curated
[model profiles](/nim/large-language-models/deployment/model-profiles-and-selection), validated
configurations, and enterprise features such as health management,
[observability](/nim/large-language-models/reference/logging-and-observability), and security hardening.

The container runs the following two processes:

* **Inference backend (vLLM or SGLang)**: The engine bundled in the image loads the model, runs GPU inference, and exposes an OpenAI-compatible API.
* **Proxy**: A thin proxy on the external port provides immediate liveness, model-aware readiness, request routing, TLS termination, and CORS handling.

## Components

The following diagram shows the main components in the NIM container and how requests flow between them:

```mermaid
flowchart TB
    client([Client Application])

    subgraph container["NIM Container"]
        direction LR

        subgraph proxy["Proxy"]
            direction TB
            live["/v1/health/live"]
            ready["/v1/health/ready"]
            infer["/v1/chat/completions<br />/v1/completions<br />/v1/embeddings"]
            mgmt["/v1/models<br />/v1/metrics"]
        end

        subgraph backend["Inference Backend (vLLM or SGLang)"]
            engine["Inference Engine"]
        end

        ready -- "proxy_pass" --> engine
        infer -- "proxy_pass" --> engine
        mgmt -- "proxy_pass" --> engine
    end

    client -- "NIM_SERVER_PORT or NIM_HEALTH_PORT" --> proxy

    style container fill:#f0f4ff,stroke:#4a6fa5,stroke-width:2px
    style proxy fill:#e8f5e9,stroke:#2e7d32,stroke-width:1px
    style backend fill:#fff3e0,stroke:#e65100,stroke-width:1px
    style client fill:#e3f2fd,stroke:#1565c0,stroke-width:1px
```

This architecture adheres to the following key design principles:

* **OpenAI-compatible API**: The proxy provides a drop-in replacement for OpenAI endpoints, including streaming. Existing client code works without changes.
* **Production-ready health probes**: Separate liveness and readiness endpoints allow orchestrators to distinguish between a running container and one that
  is ready to serve inference. By default, these proxy health endpoints use `NIM_SERVER_PORT`. If you set `NIM_HEALTH_PORT`, they move to that dedicated listener instead.
* **Secure by default**: Only explicitly configured endpoints are exposed. All other paths return `404 Not Found`. TLS termination and CORS are configurable at the proxy layer.
* **Fail-fast supervision**: Both processes are monitored. If either exits, the container shuts down cleanly so the orchestrator can reschedule.

## Data Flow

The following diagram shows the typical lifecycle when deploying and using a NIM
container, from launch through inference.

```mermaid
sequenceDiagram
    participant User
    participant Orch as Orchestrator
    participant NIM as NIM Container

    User->>Orch: Deploy container
    Orch->>NIM: Start

    Orch->>NIM: GET /v1/health/ready
    NIM-->>Orch: 503 (model loading)

    Note over NIM: Model loaded

    Orch->>NIM: GET /v1/health/ready
    NIM-->>Orch: 200 OK

    User->>NIM: POST /v1/chat/completions
    NIM-->>User: Response
```

### Container Startup

When the container starts, it runs the following sequence:

1. **Start the proxy**: The proxy begins listening on `NIM_SERVER_PORT` (default 8000). By default, `/v1/health/live` and
   `/v1/health/ready` are also served on this port. If you set `NIM_HEALTH_PORT`, those health endpoints move to that dedicated listener.
2. **Select a model profile**: NIM detects the available GPU hardware and selects a [model profile](/nim/large-language-models/deployment/model-profiles-and-selection)
   that matches. Override the selection with `NIM_MODEL_PROFILE` if needed.
3. **Download the model**: Model files are fetched to the local cache (`NIM_CACHE_PATH`). If the model is already cached, this step is skipped.
4. **Launch the inference engine**: The backend listens on `NIM_BACKEND_PORT` (8001 by default) on the loopback interface inside the container.
   The startup log reports the engine and version (for example, `Starting vLLM v...` or `Starting SGLang v...`).
   NIM merges configuration from profile defaults, environment variables, and [passthrough arguments](/nim/large-language-models/reference/advanced-configuration).
5. **Report readiness**: After the model loads, nginx checks the backend `/health` endpoint, and `/v1/health/ready` begins returning `200 OK`.
   If you enable `NIM_STARTUP_WARMUP`, the readiness check waits until a short warmup chat request succeeds, fails, or times out.
   The orchestrator then routes traffic to the container.

NIM supervises both the inference engine and nginx. If either process exits
unexpectedly, the container shuts down so the orchestrator can reschedule it.
When NIM receives `SIGTERM`, for example from `docker stop`, it gracefully
stops the engine before shutting down the proxy.

### Inference

NIM proxies the inference engine's OpenAI-compatible API. The following table
summarizes how the main endpoints are routed:

| Route                  | Category   | Description                                                                                                        |
| ---------------------- | ---------- | ------------------------------------------------------------------------------------------------------------------ |
| `/v1/chat/completions` | Inference  | Multi-turn chat completions with message history.                                                                  |
| `/v1/completions`      | Inference  | Single-turn text completions.                                                                                      |
| `/v1/embeddings`       | Inference  | Vector embedding generation.                                                                                       |
| `/v1/models`           | Management | List models available for inference.                                                                               |
| `/v1/health/live`      | Health     | Liveness probe, served directly by the proxy on `NIM_SERVER_PORT` by default or `NIM_HEALTH_PORT` when configured. |
| `/v1/health/ready`     | Health     | Readiness probe, served by the proxy and backed by the backend `/health` check.                                    |
| All other paths        | --         | Rejected with `404 Not Found`.                                                                                     |

Refer to [API Reference](/nim/large-language-models/reference/api-reference) for the full list of supported endpoints,
request and response schemas, and usage examples.

## Port Configuration

NIM uses a two-port architecture by default. The external port (default 8000)
is where the proxy listens for inference and management traffic. The inference
backend listens on `NIM_BACKEND_PORT` (default 8001) and serves the engine's
native `/health` endpoint. If you set `NIM_HEALTH_PORT`, nginx exposes
`/v1/health/live` and `/v1/health/ready` on that additional port.

Override the external port with `NIM_SERVER_PORT` if port 8000 conflicts with
another service. Refer to [Environment Variables](/nim/large-language-models/reference/environment-variables) for the complete list of
configurable variables.

## Observability

NIM provides the following three observability surfaces:

* **Health probes**: `/v1/health/live` confirms that the container is running (no backend dependency). `/v1/health/ready` confirms that the model is loaded and serving inference.
* **Metrics**: Prometheus-compatible metrics are exposed at `/v1/metrics`, covering request latency, throughput, and GPU utilization.
* **Logging and tracing**: Configurable log levels, structured JSON Lines output, and distributed tracing header forwarding (`X-Request-Id` and `Traceparent`) are supported.

Refer to [Logging and Observability](/nim/large-language-models/reference/logging-and-observability) for configuration details, examples,
and Prometheus scrape configuration.

## Security

NIM supports TLS termination (including mutual TLS) and configurable CORS
policies at the proxy layer. Refer to [Advanced Configuration](/nim/large-language-models/reference/advanced-configuration) for TLS and
CORS behavior and examples, and to [Environment Variables](/nim/large-language-models/reference/environment-variables) for the full
set of SSL/TLS and CORS variables.

## Related Topics

Refer to the following pages for more detail on specific parts of the architecture:

* [API Reference](/nim/large-language-models/reference/api-reference): Inference and management API endpoint details,
  request and response schemas, and usage examples
* [Environment Variables](/nim/large-language-models/reference/environment-variables): Full list of all NIM environment variables
  including SSL/TLS, CORS, and proxy configuration
* [Model Profiles and Selection](/nim/large-language-models/deployment/model-profiles-and-selection): How model profiles are discovered,
  selected, and configured
* [Logging and Observability](/nim/large-language-models/reference/logging-and-observability): Log levels, structured logging, and
  metrics collection
* [Advanced Configuration](/nim/large-language-models/reference/advanced-configuration): Passthrough arguments, configuration
  priority, and advanced tuning
* [Quickstart](/nim/large-language-models/get-started/quickstart): Getting started with your first NIM deployment
* [Troubleshooting](/nim/large-language-models/troubleshooting/index): Common issues and diagnostic steps