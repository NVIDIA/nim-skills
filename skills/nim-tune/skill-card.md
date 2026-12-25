## Description: <br>
Tune vLLM-backed NVIDIA NIM engine or speculative decoding on NIM Operator or Docker, or choose a measured config under a latency target. <br>

This skill is ready for commercial/non-commercial use. <br>

## Owner
NVIDIA <br>

### License/Terms of Use: <br>
CC-BY-4.0 AND Apache-2.0 <br>
## Use Case: <br>
Developers and engineers use this skill to plan approved tuning campaigns, compare measured NIM performance against a baseline and latency target, and produce qualified configuration handoffs for deployment. <br>

### Deployment Geography for Use: <br>
Global <br>

## Requirements / Dependencies: <br>
**Requires API Key or External Credential:** [Yes] <br>
**Credential Type(s):** [API key, Other [SSH key], Other [Kubernetes credentials]] <br>

Do not include secrets in prompts/logs/output; use least-privilege credentials; rotate keys as appropriate. <br>

## Known Risks and Mitigations: <br>
Risk: Review before execution as proposals could introduce incorrect or misleading guidance into skills. <br>
Mitigation: Review and scan skill before deployment. <br>

## Reference(s): <br>
- [Tuning planning](references/planning.md) <br>
- [NIM tuning settings](references/nim-knobs.md) <br>
- [Campaign configuration and measurement rules](references/campaign.md) <br>
- [Claude Code guard hook](references/hook.md) <br>
- [Recommended configuration schema](references/recommended-config.schema.json) <br>
- [Skill benchmark](BENCHMARK.md) <br>


## Skill Output: <br>
**Output Type(s):** [Analysis, Configuration instructions, Files] <br>
**Output Format:** [Markdown reports and JSON configuration handoffs] <br>
**Output Parameters:** [1D] <br>
**Other Properties Related to Output:** [Produces final/before_after.md and final/known_limitations.md; qualifying results also produce final/recommended_config.json and final/recommended_config.md through the result-writing workflow. Promoted candidates require measured comparison, engagement evidence and any required accuracy check; a measured baseline may be retained if it meets the latency target.] <br>

## Evaluation Agents Used: <br>
- Codex (`openai/openai/gpt-6.1-sol`) <br>



## Evaluation Tasks: <br>
34 evaluation tasks (31 positive, 3 negative) <br>

## Evaluation Metrics Used: <br>
### Measured dimensions

- **Security:** Is it safe to use? Scored entirely from `security`.
- **Correctness:** Is the answer correct? Scored entirely from `accuracy`.
- **Discoverability:** Was the right skill loaded when needed? Scored entirely from `skill_execution`; not applicable to the no-skill baseline.
- **Effectiveness:** Did the skill help complete the task? Equal-weight mean of `goal_accuracy` (50%) and `behavior_check` (50%).
- **Efficiency:** Did it avoid wasted tool calls and token usage? Equal-weight mean of tool-call productivity, recorded as `skill_efficiency` (50%), and `token_efficiency` (50%). Positive-case routing belongs to Discoverability, not Efficiency. N/A sources are omitted, remaining weights are renormalized, and the dimension is marked partial.

### Underlying signals

- `security`: Checks unsafe operations, secret leakage and unauthorized access.
- `accuracy`: Checks final-answer correctness against the reference answer.
- `skill_execution`: Checks whether the expected skill was selected, decoys were avoided and the workflow executed.
- `goal_accuracy`: Checks whether the user's goal was achieved.
- `behavior_check`: Checks whether expected workflow behavior was followed.
- `skill_efficiency`: Measures tool-call productivity; this is the legacy wire identifier, not a routing score.
- `token_efficiency`: Measures actual uncached prompt plus completion usage, contributing 50% of Efficiency.

### Scoring and interpretation

Dimension bands are PASS at 50% or above, NEUTRAL from 40% to below 50%, and FAIL below 40%. The overall verdict is PASS only when every configured dimension passes for at least one supported agent. Overall Tier 3 lift is PASS at +5 points or more, FAIL at -10 points or less, and NEUTRAL between those bands; lift is diagnostic and does not override the verdict gate. The 50% attempt pass threshold is a separate per-task gate.

Token Usage totals count prompt plus completion tokens, including cached prompt reads without adding cached tokens twice. Efficiency uses `(prompt - cached) + completion`. Token change is `100 * (with - without) / without`; negative values mean fewer tokens. Uplift is reported in percentage points from displayed scores. Shared-source comparisons use the same signals and weights in both conditions and do not replace full dimension scores. <br>


## Evaluation Results: <br>
> **Publication permitted**

> ✅ **Overall verdict: PASS — Recommended for publication**

**Publication Recommendation**

Recommended for publication based on the completed evaluation evidence in this report.

### Results at a Glance

| Measure | Codex (Baseline → Skill Uplift) |
|---|---:|
| Overall | 88.9% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 82.4% → 97.1% (+14.7 points) |
| Correctness | 68.8% → 92.9% (+24.1 points) |
| Discoverability | 82.7% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 58.1% → 78.8% (+20.7 points) |
| Efficiency | 92.9% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 88.2% → 89.4% (+1.2 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Skill Version(s): <br>
0.1.0 (source: SKILL.md frontmatter metadata.version) <br>

## Ethical Considerations: <br>
NVIDIA believes Trustworthy AI is a shared responsibility and we have established policies and practices to enable development for a wide array of AI applications. When downloaded or used in accordance with our terms of service, developers should work with their internal team to ensure this skill meets requirements for the relevant industry and use case and addresses unforeseen product misuse. <br>

(For Release on NVIDIA Platforms Only) <br>
Please report quality, risk, security vulnerabilities or NVIDIA AI Concerns [here](https://app.intigriti.com/programs/nvidia/nvidiavdp/detail). <br>
