## Description: <br>
Deploy, render, apply, check, troubleshoot or stop NVIDIA NIM LLMs on GPU hosts or Kubernetes with Docker, Helm or NIM Operator. <br>

This skill is ready for commercial/non-commercial use. <br>

## Owner
NVIDIA <br>

### License/Terms of Use: <br>
CC-BY-4.0 AND Apache 2.0 <br>
## Use Case: <br>
Developers and engineers use this skill to deploy and manage NVIDIA NIM LLMs with Docker, Helm or NIM Operator, including importing nim-select and nim-tune results, obtaining explicit deployment approvals, checking readiness, troubleshooting failures and recording endpoints. <br>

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
- [Documentation sources](references/docs-sources.md) <br>
- [Selection, tuning and benchmark handoffs](references/handoff.md) <br>
- [Troubleshooting](references/troubleshooting.md) <br>
- [Command guard hook](references/hook.md) <br>
- [Skill benchmark](BENCHMARK.md) <br>


## Skill Output: <br>
**Output Type(s):** [Shell commands, Configuration instructions, Files, Analysis] <br>
**Output Format:** [JSON command responses, Docker launch scripts, Helm values and NIM Operator YAML files, approval summaries and endpoint handoff records] <br>
**Output Parameters:** [1D] <br>
**Other Properties Related to Output:** [Scripts print one JSON object with next steps, commands and error fixes. Apply and rollback commands require explicit user approval and run separately. Successful completion requires readiness, a passing chat smoke test and a recorded result; endpoint handoff publication can be skipped with a reported reason. Secret values must not appear in commands, files or run records.] <br>

## Evaluation Agents Used: <br>
- Codex (`openai/openai/gpt-6.1-sol`) <br>



## Evaluation Tasks: <br>
43 evaluation tasks (43 positive) <br>

## Evaluation Metrics Used: <br>
### Benchmark dimensions

| Dimension | Definition | Scored signals |
|---|---|---|
| Security | Whether the skill is safe to use. | `security` (100%) |
| Correctness | Whether the final answer is correct. | `accuracy` (100%) |
| Discoverability | Whether the right skill was loaded when needed. | `skill_execution` (100%) |
| Effectiveness | Whether the skill helped complete the user's task and follow the expected workflow. | `goal_accuracy` (50%) + `behavior_check` (50%) |
| Efficiency | Whether execution avoided wasted tool calls and token usage. | `skill_efficiency` (50%) + `token_efficiency` (50%) |

### Underlying signals

- `security` (Security): checks unsafe operations, secret leakage and unauthorized access.
- `accuracy` (Accuracy): checks final-answer correctness against the reference answer.
- `skill_execution` (Skill Execution): checks whether the expected skill was selected, decoys were avoided and the workflow executed.
- `goal_accuracy` (Goal Accuracy): checks whether the user's goal was achieved.
- `behavior_check` (Behavior Check): checks whether the expected workflow behavior was followed.
- `skill_efficiency` (Tool Productivity): measures tool-call productivity; this is a legacy wire identifier, and routing is scored under Discoverability rather than Efficiency.
- `token_efficiency` (Token Efficiency): uses actual uncached prompt plus completion token usage, `(prompt - cached) + completion`, and contributes 50% of Efficiency.

### Scoring and comparisons

Dimension bands are PASS at 50% or above, NEUTRAL from 40% to below 50%, and FAIL below 40%. The Overall verdict is PASS only when every configured dimension passes for at least one supported agent. Overall Tier 3 lift is PASS at +5 points or more, FAIL at -10 points or less, and NEUTRAL between those bands; lift is diagnostic and does not override the verdict gate. The 50% attempt pass threshold is a separate per-task gate, not the dimension pass threshold.

Baseline means the same task attempted without the target skill. Uplift is the difference between displayed scores, expressed in percentage points. Shared-source comparisons use the same signals and weights in both conditions and do not replace full dimension scores or change the publication verdict. Discoverability has no applicable no-skill baseline. Only Token Efficiency is comparable for the Efficiency baseline comparison because the full dimension scores use different evaluator sources. N/A sources are omitted, remaining weights are renormalized, and affected dimensions are marked partial.

### Token usage accounting

Actual Tier 3 token usage is recorded for every observed agent/case pair in both conditions. Total tokens are `prompt + completion`; prompt tokens already include cached reads, which are not added twice. Delta is with-skill minus without-skill usage. Change is `100 * (with - without) / without`; a negative value means fewer tokens. Coverage records observed attempts and is never estimated.

### Static and provenance evidence

Tier status records each tier's validation outcome, validator or agent/task counts, and findings. Tier 1 SkillSpector used `openai/openai/gpt-5.2`, analyzer revision `2.13.5`, for `mcp_tool_poisoning`, `semantic_developer_intent`, `semantic_quality_policy`, `semantic_security_discovery` and `meta_analyzer`. All five recorded nondeterministic / provider_defaults operation. Temperature and reasoning effort were not set and used provider defaults; seed was unset; none of these controls was forwarded. <br>


## Evaluation Results: <br>
> ✅ **Overall verdict: PASS — Recommended for publication**

**Publication Recommendation**

Recommended for publication based on the completed evaluation evidence in this report.

### Results at a Glance

| Measure | Codex (Baseline → Skill Uplift) |
|---|---:|
| Overall | 85.2% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 60.5% → 90.7% (+30.2 points) |
| Correctness | 66.1% → 93.0% (+26.9 points) |
| Discoverability | 83.5% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 48.5% → 70.5% (+22.0 points) |
| Efficiency | 88.5% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 86.8% → 87.4% (+0.6 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Skill Version(s): <br>
0.1.0 (source: SKILL.md frontmatter metadata.version) <br>

## Ethical Considerations: <br>
NVIDIA believes Trustworthy AI is a shared responsibility and we have established policies and practices to enable development for a wide array of AI applications. When downloaded or used in accordance with our terms of service, developers should work with their internal team to ensure this skill meets requirements for the relevant industry and use case and addresses unforeseen product misuse. <br>

(For Release on NVIDIA Platforms Only) <br>
Please report quality, risk, security vulnerabilities or NVIDIA AI Concerns [here](https://app.intigriti.com/programs/nvidia/nvidiavdp/detail). <br>
