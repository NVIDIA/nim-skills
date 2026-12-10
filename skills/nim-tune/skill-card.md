## Description: <br>
Tune vLLM-backed NVIDIA NIM engine or speculative decoding settings on NIM Operator or Docker, or choose a measured configuration under a latency target. <br>

This skill is ready for commercial/non-commercial use. <br>

## Owner
NVIDIA <br>

### License/Terms of Use: <br>
CC-BY-4.0 AND Apache 2.0 <br>
## Use Case: <br>
Developers and engineers use this skill to plan and run approved tuning campaigns for vLLM-backed NVIDIA NIM deployments on NIM Operator or Docker, compare candidates against an untuned baseline, and produce a measured configuration that meets an agreed latency target. <br>

### Deployment Geography for Use: <br>
Global <br>

## Requirements / Dependencies: <br>
**Requires API Key or External Credential:** [Yes] <br>
**Credential Type(s):** [API key, Other [SSH or Kubernetes access]] <br>

Do not include secrets in prompts/logs/output; use least-privilege credentials; rotate keys as appropriate. <br>

## Known Risks and Mitigations: <br>
Risk: Review before execution as proposals could introduce incorrect or misleading guidance into skills. <br>
Mitigation: Review and scan skill before deployment. <br>

## Reference(s): <br>
- [Tuning planning](references/planning.md) <br>
- [NIM tuning settings](references/nim-knobs.md) <br>
- [Campaign configuration](references/campaign.md) <br>
- [Optional guard hook](references/hook.md) <br>
- [Recommended configuration schema](references/recommended-config.schema.json) <br>
- [Skill benchmark](BENCHMARK.md) <br>


## Skill Output: <br>
**Output Type(s):** [Analysis, Files, Configuration instructions] <br>
**Output Format:** [Markdown reports and JSON configuration files; scripts emit JSON objects.] <br>
**Output Parameters:** [1D] <br>
**Other Properties Related to Output:** [Produces final/before_after.md and final/known_limitations.md; qualifying results also produce final/recommended_config.json and final/recommended_config.md. Promotion requires measured baseline and candidate evidence with at least three valid repeats, setting engagement, a passing latency target, and an accuracy check when required. Credentials must be referenced rather than embedded, and raw prompts and responses must be excluded from reports.] <br>

## Evaluation Agents Used: <br>
- Codex (`openai/openai/gpt-6.1-sol`) <br>



## Evaluation Tasks: <br>
26 evaluation tasks (23 positive, 3 negative) <br>

## Evaluation Metrics Used: <br>
### Benchmark dimensions

- **Security:** Checks whether the skill is safe to use; scored entirely from `security`.
- **Correctness:** Checks whether the answer is correct; scored entirely from `accuracy`.
- **Discoverability:** Checks whether the right skill was loaded when needed; scored entirely from `skill_execution`.
- **Effectiveness:** Checks whether the skill helped complete the task; the equal-weight mean of `goal_accuracy` (50%) and `behavior_check` (50%).
- **Efficiency:** Checks avoidance of wasted tool calls and token usage; combines tool-call productivity, `skill_efficiency` (50%), with `token_efficiency` (50%). Positive-case routing is scored under Discoverability, not Efficiency. A negative case without a routing target is N/A; unavailable sources are omitted, remaining weights are renormalized, and the dimension is marked partial.
- **Overall verdict:** PASS requires every configured dimension to pass for at least one supported agent. Overall Tier 3 lift is diagnostic and does not override this gate.

### Underlying signals

- `security`: Checks unsafe operations, secret leakage, and unauthorized access.
- `skill_execution` (Skill Execution): Checks expected skill selection, avoidance of decoys, and workflow execution.
- `skill_efficiency` (Tool Productivity): Measures tool-call productivity; this is the legacy wire identifier, not a routing measure.
- `accuracy` (Accuracy): Checks final-answer correctness against the reference answer.
- `goal_accuracy` (Goal Accuracy): Checks whether the user's goal was achieved.
- `behavior_check` (Behavior Check): Checks whether expected workflow behavior was followed.
- `token_efficiency` (Token Efficiency): Uses actual uncached prompt plus completion usage, `(prompt - cached) + completion`, and contributes 50% of Efficiency.

### Thresholds and comparisons

Dimension bands are PASS at 50% or above, NEUTRAL from 40% to below 50%, and FAIL below 40%. Overall Tier 3 lift is PASS at +5 points or more, FAIL at -10 points or less, and NEUTRAL between those bands. The 50% attempt pass threshold is a separate per-task gate. Baseline means attempting the same task without the target skill; uplift is expressed in percentage points. Shared-source comparisons use identical signals and weights in both conditions and do not replace full dimension scores or change the publication verdict.

### Execution token usage

Token Usage reports prompt plus completion tokens, including cached reads without counting them twice. Delta is with-skill usage minus without-skill usage; Change is `100 * (with - without) / without`, so negative values mean fewer tokens. Coverage records observed agent/case pairs for each condition and is never estimated. This total-token accounting differs from the uncached-token accounting used by the Efficiency score. <br>


## Evaluation Results: <br>
> ✅ **Overall verdict: PASS — Recommended for publication**

**Publication Recommendation**

Recommended for publication based on the completed evaluation evidence in this report.

### Results at a Glance

| Measure | Codex (Baseline → Skill Uplift) |
|---|---:|
| Overall | 83.7% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 80.8% → 96.2% (+15.4 points) |
| Correctness | 55.4% → 89.2% (+33.8 points) |
| Discoverability | 88.3% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 32.0% → 55.3% (+23.3 points) |
| Efficiency | 89.7% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 90.1% → 89.7% (-0.4 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Skill Version(s): <br>
0.1.0 (source: SKILL.md metadata.version) <br>

## Ethical Considerations: <br>
NVIDIA believes Trustworthy AI is a shared responsibility and we have established policies and practices to enable development for a wide array of AI applications. When downloaded or used in accordance with our terms of service, developers should work with their internal team to ensure this skill meets requirements for the relevant industry and use case and addresses unforeseen product misuse. <br>

(For Release on NVIDIA Platforms Only) <br>
Please report quality, risk, security vulnerabilities or NVIDIA AI Concerns [here](https://app.intigriti.com/programs/nvidia/nvidiavdp/detail). <br>
