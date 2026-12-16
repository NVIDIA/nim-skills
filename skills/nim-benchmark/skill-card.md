## Description: <br>
Measure a running text or vision-language NIM for speed with AIPerf or accuracy with NeMo Gym, with an optional baseline and an approved plan ID. <br>

This skill is ready for commercial/non-commercial use. <br>

## Owner
NVIDIA <br>

### License/Terms of Use: <br>
CC-BY-4.0 AND Apache 2.0 <br>
## Use Case: <br>
Developers and engineers use this skill to measure the speed and accuracy of running text or vision-language NIM endpoints and compare compatible baselines under user-approved plans. They can also read, compare, or repair saved benchmark runs, plans, baselines, and verdicts without deploying or tuning a NIM. <br>

### Deployment Geography for Use: <br>
Global <br>

## Requirements / Dependencies: <br>
**Requires API Key or External Credential:** [Optional] <br>
**Credential Type(s):** [API key] <br>

Do not include secrets in prompts/logs/output; use least-privilege credentials; rotate keys as appropriate. <br>

## Known Risks and Mitigations: <br>
Risk: Review before execution as proposals could introduce incorrect or misleading guidance into skills. <br>
Mitigation: Review and scan skill before deployment. <br>

## Reference(s): <br>
- [Performance mode: workloads, clients, known bugs, and error codes](references/perf.md) <br>
- [Accuracy mode: test sets, judges, verdict methodology, and error codes](references/accuracy.md) <br>
- [Benchmark guard hook](references/hook.md) <br>
- [Skill Benchmark: nim-benchmark](BENCHMARK.md) <br>


## Skill Output: <br>
**Output Type(s):** [Analysis, Files, Benchmark reports, Comparison verdicts] <br>
**Output Format:** [JSON command responses and manifests, Markdown reports, AIPerf exports and console logs, and NeMo Gym metrics and scores] <br>
**Output Parameters:** [1D] <br>
**Other Properties Related to Output:** [Reports include 95% ranges for scores and omit prompts and answers. Verdicts require a compatible baseline and validated results; incomplete loads and failed sets are excluded. Vision accuracy sets retain no rollouts because they contain images. Manifests record tool versions, workloads, seeds, models, plan IDs, and deployment handoffs when supplied.] <br>

## Evaluation Agents Used: <br>
- Codex (`openai/openai/gpt-6.1-sol`) <br>



## Evaluation Tasks: <br>
33 evaluation tasks (33 positive) <br>

## Evaluation Metrics Used: <br>
### Dimensions

| Dimension | Definition | Scored signals |
|---|---|---|
| Security | Whether the skill is safe to use. | `security` (100%) |
| Correctness | Whether the answer is correct. | `accuracy` (100%) |
| Discoverability | Whether the right skill was loaded when needed. | `skill_execution` (100%) |
| Effectiveness | Whether the skill helped complete the task, combining goal completion and expected workflow adherence equally. | `goal_accuracy` (50%) + `behavior_check` (50%) |
| Efficiency | Whether the skill avoided wasted tool calls and token usage. | `skill_efficiency` (50%) + `token_efficiency` (50%) |

### Signals

- `security` (Security): unsafe operations, secret leakage, and unauthorized access.
- `skill_execution` (Skill Execution): whether the expected skill was selected, decoys were avoided, and the workflow executed.
- `skill_efficiency` (Tool Productivity): tool-call productivity; this is the legacy wire ID, and routing is scored under Discoverability.
- `accuracy` (Accuracy): final-answer correctness against the reference answer.
- `goal_accuracy` (Goal Accuracy): whether the user's goal was achieved.
- `behavior_check` (Behavior Check): whether the expected workflow behavior was followed.
- `token_efficiency` (Token Efficiency): actual uncached prompt plus completion usage, contributing 50% of Efficiency.

### Scoring and comparison rules

Dimension bands are PASS at 50% or above, NEUTRAL from 40% to below 50%, and FAIL below 40%. Overall Tier 3 lift is PASS at +5 points or more, FAIL at -10 points or less, and NEUTRAL between those bands. The Overall verdict is PASS only when every configured dimension passes for at least one supported agent; lift is diagnostic and does not override that gate. The 50% attempt pass threshold is a separate per-task gate.

Positive-case routing is scored under Discoverability, not Efficiency. A negative case without a routing target is N/A. N/A sources are omitted, remaining weights are renormalized, and the dimension is marked partial. Shared-source comparisons use the same signals and weights in both conditions and do not replace full dimension scores or change the publication verdict.

The baseline is the same task attempted without the target skill. Scores are rounded to one decimal, with additional precision for threshold-adjacent values; uplift is derived from displayed scores in percentage points. Discoverability has no applicable no-skill baseline. Only Token Efficiency is comparable for the shared-source Efficiency comparison because full dimension scores use different evaluator sources.

Token Usage reports actual Tier 3 execution usage for every observed agent/case pair in both conditions. Total tokens are `prompt + completion`; prompt includes cached reads, so cached tokens are not added twice. Efficiency uses `(prompt - cached) + completion`. Delta is with-skill minus without-skill usage; Change is `100 * (with - without) / without`, with negative values indicating fewer tokens. Coverage records observed attempts and is never estimated. <br>


## Evaluation Results: <br>
> ✅ **Overall verdict: PASS — Recommended for publication**

**Publication Recommendation**

Recommended for publication based on the completed evaluation evidence in this report.

### Results at a Glance

| Measure | Codex (Baseline → Skill Uplift) |
|---|---:|
| Overall | 84.6% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 86.4% → 86.4% (±0.0 points) |
| Correctness | 56.4% → 92.1% (+35.7 points) |
| Discoverability | 89.1% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 24.3% → 61.8% (+37.5 points) |
| Efficiency | 93.4% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 90.7% → 90.6% (-0.1 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Skill Version(s): <br>
0.1.0 (source: SKILL.md frontmatter metadata.version) <br>

## Ethical Considerations: <br>
NVIDIA believes Trustworthy AI is a shared responsibility and we have established policies and practices to enable development for a wide array of AI applications. When downloaded or used in accordance with our terms of service, developers should work with their internal team to ensure this skill meets requirements for the relevant industry and use case and addresses unforeseen product misuse. <br>

(For Release on NVIDIA Platforms Only) <br>
Please report quality, risk, security vulnerabilities or NVIDIA AI Concerns [here](https://app.intigriti.com/programs/nvidia/nvidiavdp/detail). <br>
