# Skill Card

## Description

Tunes a running NVIDIA NIM's runtime settings on measured evidence: it measures the untuned NIM, plans one-setting candidates on the NIM's own profile (engine settings first, then speculative decoding on real text), and runs them as one reproducible campaign on the NIM Operator or on a Docker GPU host (`scripts/run_campaign.py`) that deploys each candidate, proves its settings engaged, benchmarks every load with AIPerf, optionally searches for the highest load within a latency target, and removes it. A change is promoted only when it meets the target and beats the untuned NIM outside the repeat spread, by at least 2%, or holds the target at a load where an untuned NIM that never meets it fails requests on every repeat. It reports TTFT and ITL before and after tuning.

This skill is for research and development use: tuning experiments on GPUs the user authorizes, not production rollouts.

## Owner

NVIDIA

## License/Terms of Use

CC-BY-4.0 AND Apache-2.0

## Use Case

Performance engineers and solution architects who need a NIM configuration for a model, GPU budget and workload, backed by measured before-and-after evidence.

## Deployment Geography for Use

Global.

### Requirements / Dependencies

Requires API Key or External Credential: Yes
Credential Type(s): NGC API key and registry pull credentials, and a Hugging Face token for gated models or tokenizers, read from the environment or existing Kubernetes secrets; a kubeconfig for Kubernetes targets.

Do not include secrets in prompts, logs or output; use least-privilege credentials; rotate keys as appropriate.

## Known Risks and Mitigations

Risk: a noisy or single-run difference is reported as a tuning gain.

Mitigation: `scripts/compare_aiperf.py` requires 3 repeats and calls a change better only when the repeat ranges do not overlap and the means differ by at least 2%.

Risk: benchmarks on a shared cluster disturb, or are disturbed by, other workloads.

Mitigation: the campaign is shown with `--dry-run` and approved before it runs; a live run requires the approved plan's id; it creates only NIMServices or containers (and a client and Docker network) labelled with the campaign, deletes only those, never creates secrets, refuses literal secrets, scrubs every file it writes, and records GPU occupancy at the start and end. A guard hook blocks direct kubectl, helm and docker changes.

Risk: a long campaign spends more GPU time than intended, or keeps retrying a broken configuration.

Mitigation: `--max-hours` and `--max-consecutive-failures` stop gates; a failed start is classified, and a configuration failure is never retried.

Risk: a fast configuration that breaks the latency target is recommended.

Mitigation: the pick is the most tokens/s per GPU among cases whose worst repeat meets the target; others are reported, not recommended.

Risk: a synthetic workload does not represent production traffic.

Mitigation: synthetic shapes are labelled as proxies with their limits; a captured trace is preferred when available.

## References

- AIPerf: https://github.com/ai-dynamo/aiperf
- NIM for LLMs advanced configuration: https://docs.nvidia.com/nim/large-language-models/latest/reference/advanced-configuration.html
- Knob guide and measured results: `references/nim-knobs.md`
- Campaign file: `references/campaign.md`
- Planning guide: `references/planning.md`
- Contract tests: `tests/`

## Skill Output

Output type(s): commands, files and analysis
Output format: `campaign_state.json`, AIPerf artifacts and a manifest per case, `final/before_after.md`, `final/recommended_config.md` and `final/known_limitations.md`

## Skill Version

0.1.0

## Ethical Considerations

A human approves every deployment. Measured, predicted and documented claims stay separately labelled, and null and negative results are reported alongside gains.
