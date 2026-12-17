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

# NVIDIA NIM for LLM and VLM Documentation

> Learn how NVIDIA NIM for Large Language Models and Vision Language Models packages open source inference engines with curated weights and validated configurations in enterprise-ready containers.

[NVIDIA NIM for Large Language Models (LLM) and Vision Language Models (VLM)](https://developer.nvidia.com/nim)
(NIM LLM and VLM) is a production-ready way to run large language
models and vision language models with NVIDIA inference microservices (NIMs).
NIM LLM and VLM brings state-of-the-art LLM and VLM serving to enterprise
and developer workflows with validated containers, curated weights, and direct
alignment with upstream inference engines. It is designed for teams that do
not have the bandwidth to track the fast-moving model-serving ecosystem. Depending on the offering,
it can prioritize rapid access to newly released models, validated
best-in-class performance, or enterprise lifecycle
guarantees for long-term production deployments.

NIM LLM and VLM packages the open source inference engines
[vLLM](https://github.com/vllm-project/vllm) and
[SGLang](https://github.com/sgl-project/sglang) with NVIDIA optimizations.
Each container image includes one engine. NIM provides common interfaces for
deployment, configuration, and management. Inference features depend on the
model and engine in the image. For a list of open source acknowledgements,
refer to [Open Source Acknowledgements](/nim/large-language-models/resources/legal#oss-acknowledgements).

## Skip Ahead

Use the following resources to begin a deployment or check what the current
release supports:

#### [Get Started](/nim/large-language-models/get-started/index)

Set up your environment, pull the container, and run your first model.

#### [Support Matrix](/nim/large-language-models/reference/support-matrix)

Supported models, profiles, and hardware platforms for the latest release.

#### [NIM Metadata API](https://docs.nvidia.com/nim/metadata-api/about/overview)

Inspect published profiles and hardware requirements over HTTP before pulling
a container image, for NIM tags with available metadata.

#### [Troubleshooting](/nim/large-language-models/troubleshooting/index)

Diagnose common deployment issues, including GPU out-of-memory errors and CUDA
driver failures.

#### [Release Notes](/nim/large-language-models/about-nim-llm/release-notes)

New features, bug fixes, and known issues for the current release.

## Use Cases

NIM LLM and VLM enables organizations to reliably deploy generative
AI capabilities across a wide range of applications at scale, including the
following use cases:

#### Build Chatbots and Virtual Assistants

Deliver human-like language understanding and responsiveness in conversational
applications.

#### Generate and Summarize Content

Produce high-quality content or distill lengthy articles into concise summaries.

#### Analyze Sentiment

Understand user sentiments in real time to drive better business decisions.

#### Translate Languages

Remove language barriers with efficient and accurate translation services.

#### Understand Multimodal Inputs

Build applications that reason over images, audio, video, and text with supported
multimodal models. Refer to [Image, Audio, and Video Input](/nim/large-language-models/advanced-use-cases/multimodal-input) to learn which
inputs each engine supports and how support differs by backend.

The potential applications of NIM LLM and VLM are vast, spanning
across many industries.

## Core Concepts

Explore the core concepts to understand NIM LLM and VLM:

#### [NIM Offerings](/nim/large-language-models/about-nim-llm/nim-offerings)

How the NIM and NIM Certified offerings differ in publication speed, hardware
validation, and enterprise lifecycle guarantees.

#### [Enterprise-Grade Inference Software Stack](/nim/large-language-models/about-nim-llm/enterprise-grade)

The packaging that long-lived production deployments require, including curated
model weights, continuous CVE patching, OSRB compliance, FedRAMP-ready
production branches, and built-in health and observability APIs.

#### [Model-Specific NIMs](/nim/large-language-models/reference/support-matrix)

Containers that ship a model-specific manifest, curated weights, validated
quantization profiles, and tuned runtime configurations. Use these for standard,
widely-used models such as Llama 3.

#### [Model-Free NIMs](/nim/large-language-models/deployment/model-free-nim)

Containers that serve a model you configure at runtime from NGC, Hugging Face,
Amazon S3, Google Cloud Storage, or a local directory. Use these for
custom-trained models, day-zero model support, or to reduce container approvals
to a single image.

## Core Components

The NIM LLM and VLM container is designed for deployment simplicity,
startup reliability, and inference performance parity with upstream engines. The
architecture is organized into the following three primary components:

#### [Orchestration Layer (nim-llm)](/nim/large-language-models/reference/architecture)

The entry point that orchestrates startup, applies configuration from CLI flags,
environment variables, and runtime configs, and injects enterprise features such
as custom middleware and Low-Rank Adaptation (LoRA) adapters. It also starts the
thin proxy for health checks, inference routing, and TLS termination.

#### [Profile and Model Management (nimlib)](/nim/large-language-models/deployment/model-profiles-and-selection)

Handles model licensing, hardware-aware profile selection, model downloading,
and NIM-specific management API endpoints, for example, health and readiness
checks.

#### [Inference Engine (vLLM or SGLang)](/nim/large-language-models/reference/api-reference)

The core engine that executes model inference and provides native
OpenAI-compatible API endpoints.

Unlike the 1.x architecture that bundled multiple backends into a single
container, NIM LLM and VLM version 2.0 embraces a **one container,
one backend** philosophy for predictable behavior and direct access to upstream
features. If you are upgrading from 1.x, refer to the
[1.x to 2.0 Migration Guide](/nim/large-language-models/reference/1.x-migration-guide).