## Description: <br>
Tune vLLM-backed NVIDIA NIM engine or speculative decoding settings on NIM Operator or Docker, or choose a measured configuration under a latency target. <br>

This skill is ready for commercial/non-commercial use. <br>

## Owner
NVIDIA <br>

### License/Terms of Use: <br>
CC-BY-4.0 AND Apache 2.0 <br>
## Use Case: <br>
Developers and engineers use this skill to plan and run approved, GPU-budgeted tuning campaigns for vLLM-backed NVIDIA NIM deployments on NIM Operator or Docker, compare candidates against a measured untuned baseline, and produce a reproducible configuration only when the latency and promotion gates are met. <br>

### Deployment Geography for Use: <br>
Global <br>

## Requirements / Dependencies: <br>
**Requires API Key or External Credential:** [Yes] <br>
**Credential Type(s):** [Other [Existing SSH or Kubernetes access], Other [`HF_TOKEN` when downloading gated Hugging Face drafts or tokenizers]] <br>

Do not include secrets in prompts/logs/output; use least-privilege credentials; rotate keys as appropriate. <br>

## Known Risks and Mitigations: <br>
Risk: Review before execution as proposals could introduce incorrect or misleading guidance into skills. <br>
Mitigation: Review and scan skill before deployment. <br>

## Reference(s): <br>
- [Tuning planning](references/planning.md) <br>
- [NIM settings, defaults, and pruning rules](references/nim-knobs.md) <br>
- [Campaign configuration and operation](references/campaign.md) <br>
- [Optional shell guard hook](references/hook.md) <br>
- [Recommended configuration schema](references/recommended-config.schema.json) <br>
- [Skill benchmark](BENCHMARK.md) <br>


## Skill Output: <br>
**Output Type(s):** [Analysis, Files, Configuration instructions] <br>
**Output Format:** [Markdown reports and JSON configuration files; scripts emit JSON status objects.] <br>
**Output Parameters:** [1D] <br>
**Other Properties Related to Output:** [Produces final/before_after.md and final/known_limitations.md; writes final/recommended_config.json and final/recommended_config.md only for a qualifying measured result. Recommendations require a measured baseline, at least three valid repeats per case and load, verified setting engagement, compliance with the latency target, and an accuracy check when required. Reports exclude raw prompts, responses, and credentials.] <br>

## Evaluation Agents Used: <br>
- Codex (`openai/openai/gpt-6.1-sol`) <br>



## Evaluation Tasks: <br>
25 evaluation tasks (22 positive, 3 negative) <br>

## Evaluation Metrics Used: <br>
### Reported dimensions

- **Security:** Whether the skill is safe to use; scored entirely from `security`.
- **Correctness:** Whether the answer is correct; scored entirely from `accuracy`.
- **Discoverability:** Whether the right skill was loaded when needed; scored entirely from `skill_execution`. Not applicable to the no-skill baseline because no installed skill can be discovered.
- **Effectiveness:** Whether the skill helped complete the task; equal-weight mean of `goal_accuracy` (50%) and `behavior_check` (50%).
- **Efficiency:** Whether the run avoided wasted tool calls and token usage; `skill_efficiency` (50%, tool-call productivity) plus `token_efficiency` (50%). Positive-case routing belongs to Discoverability, not Efficiency. A negative case without a routing target is N/A. N/A sources are omitted, remaining weights are renormalized, and the dimension is marked partial.
- **Overall:** The benchmark's overall score is displayed in Results at a Glance; its aggregation formula is not specified. The overall verdict is PASS only when every configured dimension passes for at least one supported agent.

### Underlying signals

- `security`: Checks unsafe operations, secret leakage, and unauthorized access.
- `accuracy`: Checks final-answer correctness against the reference answer.
- `skill_execution`: Checks expected-skill selection, decoy avoidance, and workflow execution.
- `goal_accuracy`: Checks whether the user's goal was achieved.
- `behavior_check`: Checks whether expected workflow behavior was followed.
- `skill_efficiency`: Measures tool-call productivity; this is a legacy wire identifier, not a routing score.
- `token_efficiency`: Measures actual uncached prompt plus completion usage, contributing 50% of Efficiency.

### Thresholds and comparison measures

Dimension bands are PASS at 50% or above, NEUTRAL from 40% to below 50%, and FAIL below 40%. Overall Tier 3 lift is PASS at +5 points or more, FAIL at -10 points or less, and NEUTRAL between those bands; lift is diagnostic and does not override the overall verdict gate. The 50% per-attempt pass threshold is separate from the dimension threshold. Baseline means the same task attempted without the target skill. Scores are rounded to one decimal, with additional precision near thresholds; uplift uses the displayed scores and is expressed in percentage points. Shared-source comparisons use the same signals and weights in both conditions and do not replace full dimension scores or change the publication verdict.

Token Usage reports observed usage for each agent/case pair and both conditions. Total tokens are prompt plus completion; cached reads are already included in prompt tokens and are not added twice. Efficiency instead uses `(prompt - cached) + completion`. Delta is with-skill minus without-skill usage; Change is `100 * (with - without) / without`, with negative values indicating fewer tokens. Coverage records observed runs and is never estimated. Tier Status records static-validation, semantic-deduplication, and live-evaluation outcomes and their validator, finding, agent, and task counts. <br>


## Evaluation Results: <br>
> ✅ **Overall verdict: PASS — Recommended for publication**

**Publication Recommendation**

Recommended for publication based on the completed evaluation evidence in this report.

### Results at a Glance

| Measure | Codex (Baseline → Skill Uplift) |
|---|---:|
| Overall | 85.6% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 74.0% → 100.0% (+26.0 points) |
| Correctness | 60.8% → 89.6% (+28.8 points) |
| Discoverability | 91.1% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 34.5% → 56.3% (+21.8 points) |
| Efficiency | 90.9% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 89.5% → 89.4% (-0.1 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Skill Version(s): <br>
0.1.0 (source: SKILL.md frontmatter metadata.version) <br>

## Ethical Considerations: <br>
NVIDIA believes Trustworthy AI is a shared responsibility and we have established policies and practices to enable development for a wide array of AI applications. When downloaded or used in accordance with our terms of service, developers should work with their internal team to ensure this skill meets requirements for the relevant industry and use case and addresses unforeseen product misuse. <br>

(For Release on NVIDIA Platforms Only) <br>
Please report quality, risk, security vulnerabilities or NVIDIA AI Concerns [here](https://app.intigriti.com/programs/nvidia/nvidiavdp/detail). <br>
