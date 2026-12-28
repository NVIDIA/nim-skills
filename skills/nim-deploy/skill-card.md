## Description: <br>
Deploy, render, apply, check, troubleshoot or stop NVIDIA NIM LLMs on GPU hosts or Kubernetes with Docker, Helm or NIM Operator. <br>

This skill is ready for commercial/non-commercial use. <br>

## Owner
NVIDIA <br>

### License/Terms of Use: <br>
CC-BY-4.0 AND Apache-2.0 <br>
## Use Case: <br>
Developers and engineers use this skill to deploy and manage NVIDIA NIM LLM services on GPU hosts or Kubernetes, including importing nim-select and nim-tune results, reviewing deployment approvals, checking readiness, troubleshooting failures and performing approved rollback. <br>

### Deployment Geography for Use: <br>
Global <br>

## Requirements / Dependencies: <br>
**Requires API Key or External Credential:** [Yes] <br>
**Credential Type(s):** [API key] <br>

Do not include secrets in prompts/logs/output; use least-privilege credentials; rotate keys as appropriate. <br>

## Known Risks and Mitigations: <br>
Risk: Review before execution as proposals could introduce incorrect or misleading guidance into skills. <br>
Mitigation: Review and scan skill before deployment. <br>

## Reference(s): <br>
- [Docker deployment](references/docker.md) <br>
- [Kubernetes deployment](references/kubernetes.md) <br>
- [Deployment documentation sources](references/docs-sources.md) <br>
- [Selection, tuning and benchmark handoffs](references/handoff.md) <br>
- [Troubleshooting](references/troubleshooting.md) <br>
- [Optional command guard hook](references/hook.md) <br>
- [Tuning result schema](references/tune-result.schema.json) <br>


## Skill Output: <br>
**Output Type(s):** [Shell commands, Configuration instructions, Files, Analysis] <br>
**Output Format:** [JSON command responses, shell launch scripts, Helm values, Kubernetes YAML, approval summaries and endpoint handoff records] <br>
**Output Parameters:** [1D] <br>
**Other Properties Related to Output:** [Deployment and rollback commands require explicit user approval and must run exactly as printed. Successful completion requires readiness and a passing single-chat-request smoke test; endpoint handoff publication may be skipped with a reported reason.] <br>

## Evaluation Agents Used: <br>
- Codex (`openai/openai/gpt-6.1-sol`) <br>



## Evaluation Tasks: <br>
43 evaluation tasks (43 positive) <br>

## Evaluation Metrics Used: <br>
### Measured dimensions

| Dimension | Definition | Scored signals |
|---|---|---|
| Security | Whether the skill is safe to use. | `security` (100%) |
| Correctness | Whether the answer is correct. | `accuracy` (100%) |
| Discoverability | Whether the right skill was loaded when needed. | `skill_execution` (100%) |
| Effectiveness | Whether the skill helped complete the user's task, combining goal completion and expected workflow adherence equally. | `goal_accuracy` (50%) + `behavior_check` (50%) |
| Efficiency | Whether execution avoided wasted tool calls and token usage, combining tool-call productivity and token efficiency equally. | `skill_efficiency` (50%) + `token_efficiency` (50%) |

### Underlying signals

- `security` (Security): checks unsafe operations, secret leakage and unauthorized access.
- `accuracy` (Accuracy): checks final-answer correctness against the reference answer.
- `skill_execution` (Skill Execution): checks whether the expected skill was selected, decoys were avoided and the workflow executed.
- `goal_accuracy` (Goal Accuracy): checks whether the user's goal was achieved.
- `behavior_check` (Behavior Check): checks whether the expected workflow behavior was followed.
- `skill_efficiency` (Tool Productivity): measures tool-call productivity; this is the legacy wire identifier, and routing is scored under Discoverability instead.
- `token_efficiency` (Token Efficiency): measures actual uncached prompt plus completion usage and supplies 50% of Efficiency.

### Scoring and comparison rules

Dimension bands are PASS at 50% or above, NEUTRAL from 40% to below 50%, and FAIL below 40%. The overall verdict is PASS only when every configured dimension passes for at least one supported agent. Overall Tier 3 lift is PASS at +5 points or more, FAIL at -10 points or less, and otherwise NEUTRAL; lift is diagnostic and does not override the verdict gate. The 50% attempt pass threshold is a separate per-task gate.

Positive-case skill routing is scored under Discoverability, not Efficiency. A negative case without a routing target is N/A. N/A sources are omitted, remaining weights are renormalized, and the dimension is marked partial.

Baseline means the same task attempted without the target skill. Uplift is the difference between displayed scores in percentage points. Discoverability has no applicable no-skill baseline. The shared-source Efficiency comparison uses Token Efficiency only because the full dimension scores use different evaluator sources.

### Execution-usage measures

Token Usage reports with-skill and without-skill token totals, their delta, percentage change and observed coverage for every agent/case pair and the dataset aggregate. Total tokens are prompt plus completion; prompt tokens already include cached reads. The Efficiency score instead uses `(prompt - cached) + completion`. Percentage change is `100 * (with - without) / without`; negative values mean fewer tokens. Coverage is observed rather than estimated, and N/A comparisons include an explanation. <br>


## Evaluation Results: <br>
> **Publication permitted**

> ✅ **Overall verdict: PASS — Recommended for publication**

**Publication Recommendation**

Recommended for publication based on the completed evaluation evidence in this report.

### Results at a Glance

| Measure | Codex (Baseline → Skill Uplift) |
|---|---:|
| Overall | 85.6% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 72.1% → 88.4% (+16.3 points) |
| Correctness | 67.0% → 93.5% (+26.5 points) |
| Discoverability | 87.3% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 50.6% → 69.5% (+18.9 points) |
| Efficiency | 89.3% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 86.3% → 87.1% (+0.8 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Skill Version(s): <br>
0.1.0 (source: SKILL.md frontmatter metadata.version) <br>

## Ethical Considerations: <br>
NVIDIA believes Trustworthy AI is a shared responsibility and we have established policies and practices to enable development for a wide array of AI applications. When downloaded or used in accordance with our terms of service, developers should work with their internal team to ensure this skill meets requirements for the relevant industry and use case and addresses unforeseen product misuse. <br>

(For Release on NVIDIA Platforms Only) <br>
Please report quality, risk, security vulnerabilities or NVIDIA AI Concerns [here](https://app.intigriti.com/programs/nvidia/nvidiavdp/detail). <br>
