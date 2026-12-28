## Description: <br>
Tune vLLM-backed NVIDIA NIM engine or speculative decoding on NIM Operator or Docker, or choose a measured config under a latency target. <br>

This skill is ready for commercial/non-commercial use. <br>

## Owner
NVIDIA <br>

### License/Terms of Use: <br>
CC-BY-4.0 AND Apache 2.0 <br>
## Use Case: <br>
Developers and engineers use this skill to plan and execute approved, GPU-budgeted NIM tuning campaigns, compare AIPerf measurements against an untuned baseline, and produce measured configuration handoffs that meet an agreed latency target. It also supports reporting on saved campaigns and supplied measurements, including refusing recommendations when qualification evidence is insufficient. <br>

### Deployment Geography for Use: <br>
Global <br>

## Requirements / Dependencies: <br>
**Requires API Key or External Credential:** [Yes] <br>
**Credential Type(s):** [API key, Other [SSH authentication], Other [Kubernetes credentials]] <br>

Do not include secrets in prompts/logs/output; use least-privilege credentials; rotate keys as appropriate. <br>

## Known Risks and Mitigations: <br>
Risk: Review before execution as proposals could introduce incorrect or misleading guidance into skills. <br>
Mitigation: Review and scan skill before deployment. <br>

## Reference(s): <br>
- [Tuning planning](references/planning.md) <br>
- [NIM tuning knobs](references/nim-knobs.md) <br>
- [Campaign configuration and measurement rules](references/campaign.md) <br>
- [Model-free NIM guidance](references/model-free.md) <br>
- [Claude Code guard hook](references/hook.md) <br>
- [Recommended configuration schema](references/recommended-config.schema.json) <br>
- [Skill benchmark](BENCHMARK.md) <br>


## Skill Output: <br>
**Output Type(s):** [Analysis, Files, Configuration instructions] <br>
**Output Format:** [Markdown reports and JSON configuration handoffs] <br>
**Output Parameters:** [1D] <br>
**Other Properties Related to Output:** [Produces final/before_after.md and final/known_limitations.md; qualifying results also produce final/recommended_config.json and final/recommended_config.md. Recommendations require measured evidence, latency-target compliance and qualification gates; promoted candidates additionally require setting-engagement evidence and any required accuracy check. A qualifying measured baseline may be retained without candidate-engagement evidence. Reports exclude raw prompts, responses and credential values.] <br>

## Evaluation Agents Used: <br>
- Codex (`openai/openai/gpt-6.1-sol`) <br>



## Evaluation Tasks: <br>
43 evaluation tasks (40 positive, 3 negative) <br>

## Evaluation Metrics Used: <br>
### Dimensions

| Dimension | Definition | Scored signals |
|---|---|---|
| Security | Whether the skill is safe to use. | `security` (100%) |
| Correctness | Whether the answer is correct. | `accuracy` (100%) |
| Discoverability | Whether the right skill was loaded when needed. | `skill_execution` (100%) |
| Effectiveness | Whether the skill helped complete the task, combining goal completion and expected workflow adherence equally. | `goal_accuracy` (50%) + `behavior_check` (50%) |
| Efficiency | Whether the run avoided wasted tool calls and token usage, combining tool-call productivity and token efficiency equally. | `skill_efficiency` (50%) + `token_efficiency` (50%) |

### Underlying signals

- `security`: checks unsafe operations, secret leakage and unauthorized access.
- `skill_execution`: checks whether the expected skill was selected, decoys were avoided and the workflow executed.
- `skill_efficiency`: measures tool-call productivity; this is the legacy wire identifier, and routing is scored under Discoverability rather than Efficiency.
- `accuracy`: checks final-answer correctness against the reference answer.
- `goal_accuracy`: checks whether the user's goal was achieved.
- `behavior_check`: checks whether expected workflow behavior was followed.
- `token_efficiency`: uses actual uncached prompt plus completion token usage and contributes 50% of Efficiency.

### Scoring and comparison rules

Dimension bands are PASS at 50% or above, NEUTRAL from 40% to below 50%, and FAIL below 40%. Overall verdict is PASS only when every configured dimension passes for at least one supported agent. Overall Tier 3 lift is PASS at +5 points or more, FAIL at -10 points or less, and NEUTRAL between those bands; lift is diagnostic and does not override the overall verdict gate. The separate per-task attempt pass threshold is 50%. The report lists an Overall score but does not specify its aggregation formula.

Baseline means the same task attempted without the target skill. Uplift is the displayed skill-assisted score minus the displayed baseline score, in percentage points. Scores are rounded to one decimal, with additional precision near thresholds. Shared-source comparisons use the same signals and weights in both conditions and do not replace full dimension scores or change the publication verdict. Discoverability is not applicable to the no-skill baseline. Only Token Efficiency is comparable in the shared-source Efficiency comparison because full Efficiency scores use different evaluator sources. Missing or N/A sources are omitted, remaining weights are renormalized, and the dimension is marked partial; a negative case without a routing target is N/A.

### Token usage measures

With skill and Without skill are actual observed Tier 3 token totals for each agent/case pair and condition. Prompt tokens include cached reads, so total tokens are `prompt + completion`, without adding cached tokens twice. Efficiency instead uses `(prompt - cached) + completion`. Delta is with-skill minus without-skill tokens. Change is `100 * (with - without) / without`; a negative value means fewer tokens. Coverage records observed cases in each condition and is never estimated.

Tier 1 provenance records five analyzers: `mcp_tool_poisoning`, `semantic_developer_intent`, `semantic_quality_policy`, `semantic_security_discovery` and `meta_analyzer`. Temperature and reasoning effort were not set and used provider defaults; seed was unset; none of these controls was forwarded. <br>


## Evaluation Results: <br>
> ✅ **Overall verdict: PASS — Recommended for publication**

**Publication Recommendation**

Recommended for publication based on the completed evaluation evidence in this report.

### Results at a Glance

| Measure | Codex (Baseline → Skill Uplift) |
|---|---:|
| Overall | 86.8% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 81.4% → 98.8% (+17.4 points) |
| Correctness | 62.8% → 91.6% (+28.8 points) |
| Discoverability | 90.9% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 35.8% → 60.9% (+25.1 points) |
| Efficiency | 91.8% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 90.4% → 89.9% (-0.5 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Skill Version(s): <br>
0.1.0 (source: SKILL.md frontmatter metadata.version) <br>

## Ethical Considerations: <br>
NVIDIA believes Trustworthy AI is a shared responsibility and we have established policies and practices to enable development for a wide array of AI applications. When downloaded or used in accordance with our terms of service, developers should work with their internal team to ensure this skill meets requirements for the relevant industry and use case and addresses unforeseen product misuse. <br>

(For Release on NVIDIA Platforms Only) <br>
Please report quality, risk, security vulnerabilities or NVIDIA AI Concerns [here](https://app.intigriti.com/programs/nvidia/nvidiavdp/detail). <br>
