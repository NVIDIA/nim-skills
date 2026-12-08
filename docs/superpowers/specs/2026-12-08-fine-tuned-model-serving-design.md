# Serving and evaluating fine-tuned models

This proposal covers one Docker workflow for a static LoRA adapter or a local full
checkpoint. A user who has already fine-tuned a supported model can serve it in NIM,
check what the endpoint is serving, and compare performance and accuracy with the
original model.

## Proposed scope

- Start with a known NIM image and profile for each case. Support one static adapter
  or one local full checkpoint per deployment.
- For LoRA, use the base model served by the same NIM as the comparison target.
  For full checkpoints, use an existing base endpoint and its served model ID.
  If the user needs a baseline deployment, guide them through the existing
  `nim-deploy` flow with its own approval.
- Defer dynamic adapter updates, remote checkpoint sources, Kubernetes, and
  unattended baseline deployment.

## Approaches

1. **Extend the existing skills (recommended).** Keep image and profile selection
   in `nim-select`, artifact mounting and startup in `nim-deploy`, and comparison in
   `nim-benchmark`. Reuse their existing approvals. Document how to run the steps
   together and carry verified deployment details in the endpoint handoff from
   [PR #26](https://github.com/NVIDIA/nim-skills/pull/26).
2. **Add a workflow skill.** A single entry point could guide users through the same
   steps and manage both deployments. This would add a new skill and a second layer
   of workflow state. Revisit it if users need unattended orchestration.

## Deployment and verification

Accept an explicit artifact directory and expected served ID. Mount the artifact
read-only. Show the selected image, profile, mount, and served ID in the deployment
approval summary. Check the selected image's documented runtime settings before
building its launch command.

| Model type | Launch | Verify |
| --- | --- | --- |
| Static LoRA | Point `NIM_PEFT_SOURCE` at the mounted adapter directory and use a LoRA-capable profile. | Require the exact adapter and base IDs in `/v1/models`. Check the reported parent when available. Send a smoke request to the adapter ID and fail if the endpoint reports a different model. |
| Full checkpoint | Point `NIM_MODEL_PATH` at the mounted checkpoint. Use a documented compatible image and profile. | Require the exact served ID and a successful smoke request. Record the configured checkpoint identity separately from what the server confirms. |

Record the image, profile, served ID, and available artifact identity in the
handoff. A served ID alone cannot prove which checkpoint bytes are loaded. If the
runtime exposes no artifact identity, label the result as configured checkpoint
and verified served ID. Never fall back to the sole listed model when the expected
fine-tuned ID is missing.

Official runtime references are the [NVIDIA LoRA guide](https://docs.nvidia.com/nim/large-language-models/advanced-use-cases/finetune-lora)
and the [NVIDIA model download guide](https://docs.nvidia.com/nim/large-language-models/deployment/model-download).

## Comparison and acceptance

Use the candidate handoff and specify the baseline URL and served model explicitly.
For LoRA, use the same URL with the base model's ID. Keep the same accuracy examples
and workload settings for both sides. Record both model IDs and any known differences
in image, profile, or hardware. Keep the existing benchmark plan approval before load.

Demonstrate both cases on a supported NIM image. Each must deploy, verify its expected
served ID, and produce a speed and accuracy report against the base model. Add a
negative check where the base endpoint responds but the requested adapter is missing.
Record the actual image, profile, and fixture checkpoints used for the demonstrations.
