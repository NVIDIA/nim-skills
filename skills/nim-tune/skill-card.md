## Description: <br>
Tune vLLM-backed NVIDIA NIM engine settings or speculative decoding on NIM Operator or Docker, compare measured AIPerf results against a latency target, and write qualified configuration handoffs. <br>

This skill is ready for commercial/non-commercial use. <br>

## Owner
NVIDIA <br>

### License/Terms of Use: <br>
CC-BY-4.0 AND Apache 2.0 <br>
## Use Case: <br>
Developers and engineers use this skill to plan approved, GPU-budgeted NIM tuning campaigns, compare baseline and candidate measurements, and produce measured configuration handoffs for nim-deploy. It also supports reporting on completed campaigns or pasted measurements and declining recommendations that lack qualifying evidence. <br>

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
- [NIM tuning knobs](references/nim-knobs.md) <br>
- [Campaign configuration and measurement rules](references/campaign.md) <br>
- [Claude Code guard hook](references/hook.md) <br>
- [Recommended configuration schema](references/recommended-config.schema.json) <br>
- [Skill benchmark](BENCHMARK.md) <br>


## Skill Output: <br>
**Output Type(s):** [Analysis, Files, Configuration instructions] <br>
**Output Format:** [Markdown reports and JSON configuration files] <br>
**Output Parameters:** [1D] <br>
**Other Properties Related to Output:** [Writes final/before_after.md, final/known_limitations.md, and, when qualification succeeds, final/recommended_config.json and final/recommended_config.md. Configuration handoffs require measured evidence and latency-target compliance. Promoted candidates must also pass repeat and engagement gates and applicable accuracy checks. If no candidate qualifies, a measured baseline that meets the latency target can be retained without setting-engagement evidence. Reports omit raw prompts, responses, and credential literals.] <br>

## Evaluation Agents Used: <br>
- Codex (`openai/openai/gpt-6.1-sol`) <br>



## Evaluation Tasks: <br>
33 evaluation tasks (30 positive, 3 negative) <br>

## Evaluation Metrics Used: <br>
### Benchmark dimensions

- **Security:** asks whether the skill is safe to use; scored from `security` (100%).
- **Correctness:** asks whether the answer is correct; scored from `accuracy` (100%).
- **Discoverability:** asks whether the right skill was loaded when needed; scored from `skill_execution` (100%). It is not applicable to the no-skill baseline because there is no installed skill to discover.
- **Effectiveness:** asks whether the skill helped complete the task; the equal-weight mean of `goal_accuracy` (50%) and `behavior_check` (50%).
- **Efficiency:** asks whether the run avoided wasted tool calls and token usage; scored from tool-call productivity, `skill_efficiency` (50%), and `token_efficiency` (50%). Positive-case routing belongs to Discoverability, not Efficiency. A negative case without a routing target is N/A. N/A sources are omitted, remaining weights are renormalized, and the dimension is marked partial.
- **Overall:** the verdict is PASS only when every configured dimension passes for at least one supported agent. Overall Tier 3 lift is diagnostic and does not override this gate; its bands are PASS at +5 points or more, FAIL at -10 points or less, and NEUTRAL between those bands.

### Signals measured in this run

- `security` (Security): unsafe operations, secret leakage, and unauthorized access.
- `skill_execution` (Skill Execution): whether the expected skill was selected, decoys were avoided, and the workflow executed.
- `skill_efficiency` (Tool Productivity): tool-call productivity; this is the legacy wire identifier, not a routing score.
- `accuracy` (Accuracy): final-answer correctness against the reference answer.
- `goal_accuracy` (Goal Accuracy): whether the user's goal was achieved.
- `behavior_check` (Behavior Check): whether the expected workflow behavior was followed.
- `token_efficiency` (Token Efficiency): actual uncached prompt plus completion usage, accounting for 50% of Efficiency.

### Thresholds and comparisons

Dimension bands are PASS at 50% or above, NEUTRAL from 40% to below 50%, and FAIL below 40%. The 50% attempt pass threshold is a separate per-task gate. Baseline means the same task attempted without the target skill. Scores are rounded to one decimal, with extra precision near thresholds; uplift is computed from displayed scores in percentage points. Shared-source comparisons use the same signals and weights in both conditions and do not replace full dimension scores or change the publication verdict. Only Token Efficiency is comparable in the Efficiency comparison because the full dimension scores use different evaluator sources.

### Token usage

Tier 3 token totals include cached prompt reads: total tokens are `prompt + completion`, without adding cached tokens twice. Efficiency uses `(prompt - cached) + completion`. Delta is with-skill minus without-skill usage; Change is `100 * (with - without) / without`, with negative values indicating fewer tokens. Coverage records observed agent/case pairs and attempts in both conditions and is never estimated; N/A comparisons state their reason in the coverage column. <br>


## Evaluation Results: <br>
> ✅ **Overall verdict: PASS — Recommended for publication**

**Publication Recommendation**

Recommended for publication based on the completed evaluation evidence in this report.

### Results at a Glance

| Measure | Codex (Baseline → Skill Uplift) |
|---|---:|
| Overall | 89.0% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 86.4% → 97.0% (+10.6 points) |
| Correctness | 65.5% → 93.3% (+27.8 points) |
| Discoverability | 92.0% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 40.6% → 71.2% (+30.6 points) |
| Efficiency | 91.3% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 90.1% → 89.8% (-0.3 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Skill Version(s): <br>
0.1.0 (source: SKILL.md metadata.version) <br>

## Ethical Considerations: <br>
NVIDIA believes Trustworthy AI is a shared responsibility and we have established policies and practices to enable development for a wide array of AI applications. When downloaded or used in accordance with our terms of service, developers should work with their internal team to ensure this skill meets requirements for the relevant industry and use case and addresses unforeseen product misuse. <br>

(For Release on NVIDIA Platforms Only) <br>
Please report quality, risk, security vulnerabilities or NVIDIA AI Concerns [here](https://app.intigriti.com/programs/nvidia/nvidiavdp/detail). <br>
