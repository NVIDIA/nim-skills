## Description: <br>
Tune vLLM-backed NVIDIA NIM engine or speculative decoding settings on NIM Operator or Docker, or choose a measured configuration under a latency target. <br>

This skill is ready for commercial/non-commercial use. <br>

## Owner
NVIDIA <br>

### License/Terms of Use: <br>
CC-BY-4.0 AND Apache 2.0 <br>
## Use Case: <br>
Developers and engineers use this skill to plan and run approved runtime-tuning campaigns for vLLM-backed NVIDIA NIM deployments on NIM Operator or Docker, compare candidates against a measured untuned baseline, and produce a qualifying configuration under an agreed latency target. <br>

### Deployment Geography for Use: <br>
Global <br>

## Requirements / Dependencies: <br>
**Requires API Key or External Credential:** [Yes] <br>
**Credential Type(s):** [API key, Other [SSH or Kubernetes access credentials]] <br>

Do not include secrets in prompts/logs/output; use least-privilege credentials; rotate keys as appropriate. <br>

## Known Risks and Mitigations: <br>
Risk: Review before execution as proposals could introduce incorrect or misleading guidance into skills. <br>
Mitigation: Review and scan skill before deployment. <br>

## Reference(s): <br>
- [Campaign planning](references/planning.md) <br>
- [NIM tuning settings](references/nim-knobs.md) <br>
- [Campaign configuration and operation](references/campaign.md) <br>
- [Optional mutation and credential guard hook](references/hook.md) <br>
- [Recommended configuration JSON schema](references/recommended-config.schema.json) <br>
- [Skill Benchmark: nim-tune](BENCHMARK.md) <br>


## Skill Output: <br>
**Output Type(s):** [Analysis, Files, Configuration instructions] <br>
**Output Format:** [Markdown reports and JSON configuration; scripts print JSON objects.] <br>
**Output Parameters:** [1D] <br>
**Other Properties Related to Output:** [Produces final/before_after.md and final/known_limitations.md, plus final/recommended_config.json and final/recommended_config.md only when the recommendation qualifies. Recommendations require measured baseline and candidate evidence, at least three valid repeats, setting engagement, the latency target, and applicable accuracy checks. Reports exclude raw prompts, responses, and credential values.] <br>

## Evaluation Agents Used: <br>
- Codex (`openai/openai/gpt-6.1-sol`) <br>



## Evaluation Tasks: <br>
26 evaluation tasks (23 positive, 3 negative) <br>

## Evaluation Metrics Used: <br>
### Reported benchmark dimensions

- **Security:** Is it safe to use? Scored entirely from `security` (100%).
- **Correctness:** Is the answer correct? Scored entirely from `accuracy` (100%).
- **Discoverability:** Was the right skill loaded when needed? Scored entirely from `skill_execution` (100%). There is no applicable no-skill baseline for discovering an installed skill.
- **Effectiveness:** Did the skill help complete the task? Equal-weight mean of `goal_accuracy` (50%) and `behavior_check` (50%).
- **Efficiency:** Did it avoid wasted tool calls and token usage? Equal-weight mean of tool-call productivity, `skill_efficiency` (50%), and `token_efficiency` (50%). Positive-case routing is scored under Discoverability, not Efficiency. A negative case without a routing target is N/A; unavailable sources are omitted, remaining weights are renormalized, and the dimension is marked partial.
- **Overall:** The Results at a Glance table records an overall score; the report does not specify its numerical aggregation formula. The overall verdict is PASS only when every configured dimension passes for at least one supported agent. Diagnostic lift does not override that gate.

### Underlying evaluation signals

- `security` (Security): checks unsafe operations, secret leakage, and unauthorized access.
- `skill_execution` (Skill Execution): checks expected skill selection, avoidance of decoys, and workflow execution.
- `skill_efficiency` (Tool Productivity): measures tool-call productivity; this legacy wire identifier does not represent routing quality.
- `accuracy` (Accuracy): checks final-answer correctness against the reference answer.
- `goal_accuracy` (Goal Accuracy): checks whether the user's goal was achieved.
- `behavior_check` (Behavior Check): checks whether expected workflow behavior was followed.
- `token_efficiency` (Token Efficiency): uses actual uncached prompt plus completion usage and supplies 50% of Efficiency.

### Thresholds and comparison measures

Dimension bands are PASS at 50% or above, NEUTRAL from 40% to below 50%, and FAIL below 40%. Overall Tier 3 lift is PASS at +5 percentage points or more, FAIL at -10 points or less, and NEUTRAL between those bands. The 50% attempt pass threshold is a separate per-task gate.

Baseline means the same task attempted without the target skill. Uplift is the difference between displayed skill-assisted and baseline scores, in percentage points. Shared-source comparisons use the same signals and weights in both conditions and do not replace full dimension scores or alter the publication verdict.

Token Usage reports prompt plus completion tokens, including cached prompt reads only once. Its Delta is with-skill minus without-skill usage; Change is `100 * (with - without) / without`, with negative values indicating fewer tokens. Coverage records observed agent/case pairs and attempts; it is not estimated. Unlike this total-token table, the Efficiency score uses `(prompt - cached) + completion`. <br>


## Evaluation Results: <br>
> ✅ **Overall verdict: PASS — Recommended for publication**

**Publication Recommendation**

Recommended for publication based on the completed evaluation evidence in this report.

### Results at a Glance

| Measure | Codex (Baseline → Skill Uplift) |
|---|---:|
| Overall | 84.2% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 80.8% → 94.2% (+13.4 points) |
| Correctness | 56.2% → 90.8% (+34.6 points) |
| Discoverability | 91.7% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 31.5% → 52.6% (+21.1 points) |
| Efficiency | 91.5% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 89.9% → 89.6% (-0.3 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Skill Version(s): <br>
0.1.0 (source: SKILL.md metadata.version) <br>

## Ethical Considerations: <br>
NVIDIA believes Trustworthy AI is a shared responsibility and we have established policies and practices to enable development for a wide array of AI applications. When downloaded or used in accordance with our terms of service, developers should work with their internal team to ensure this skill meets requirements for the relevant industry and use case and addresses unforeseen product misuse. <br>

(For Release on NVIDIA Platforms Only) <br>
Please report quality, risk, security vulnerabilities or NVIDIA AI Concerns [here](https://app.intigriti.com/programs/nvidia/nvidiavdp/detail). <br>
