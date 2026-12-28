## Description: <br>
Measure a running text or vision-language NIM for speed with AIPerf or accuracy with NeMo Gym, with an optional baseline and an approved plan ID. <br>

This skill is ready for commercial/non-commercial use. <br>

## Owner
NVIDIA <br>

### License/Terms of Use: <br>
CC-BY-4.0 AND Apache-2.0 <br>
## Use Case: <br>
Developers and engineers use this skill to measure the latency, throughput, and accuracy of running text or vision-language NVIDIA NIM endpoints, optionally comparing against a baseline. It also supports reading, comparing, and repairing saved benchmark evidence; deployment and tuning are out of scope. <br>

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
- [Performance mode: workloads, clients, AIPerf limitations, and error codes](references/perf.md) <br>
- [Accuracy mode: test sets, vision judges, verdict mathematics, and error codes](references/accuracy.md) <br>
- [Benchmark guard hook](references/hook.md) <br>


## Skill Output: <br>
**Output Type(s):** [Analysis, Files, Shell commands] <br>
**Output Format:** [JSON command responses and saved manifests, benchmark exports, logs, scores, and comparisons, plus a Markdown report] <br>
**Output Parameters:** [1D] <br>
**Other Properties Related to Output:** [Execution requires approval of the dry-run plan ID. Reports include 95% ranges for scores and omit prompts and answers. Verdicts require a valid compatible baseline and counted results; incomplete loads and failed sets are excluded. The manifest records tool versions, workload settings, seeds, plan IDs, and deployment handoff details when supplied. API keys are passed by variable name rather than literal value.] <br>

## Evaluation Agents Used: <br>
- Codex (`openai/openai/gpt-6.1-sol`) <br>



## Evaluation Tasks: <br>
33 evaluation tasks (33 positive) <br>

## Evaluation Metrics Used: <br>
### Measured dimensions

- **Security:** Checks whether the skill is safe to use; scored entirely from `security`.
- **Correctness:** Checks final-answer correctness; scored entirely from `accuracy`.
- **Discoverability:** Checks whether the right skill was loaded when needed; scored entirely from `skill_execution`. The benchmark marks this dimension as not applicable to the no-skill baseline because no installed skill is available to discover.
- **Effectiveness:** Checks whether the skill helped complete the task; the equal-weight mean of `goal_accuracy` (50%) and `behavior_check` (50%).
- **Efficiency:** Checks avoidance of wasted tool calls and token usage; combines tool-call productivity through `skill_efficiency` (50%) with `token_efficiency` (50%). Routing is scored under Discoverability, not Efficiency. N/A sources are omitted, remaining weights are renormalized, and the dimension is marked partial. The shared-source baseline comparison is token-only and does not replace the full Efficiency dimension score.

### Underlying signals

- **`security` — Security:** Checks unsafe operations, secret leakage, and unauthorized access.
- **`accuracy` — Accuracy:** Checks final-answer correctness against the reference answer.
- **`skill_execution` — Skill Execution:** Checks whether the expected skill was selected, decoys were avoided, and the workflow executed.
- **`goal_accuracy` — Goal Accuracy:** Checks whether the user's goal was achieved.
- **`behavior_check` — Behavior Check:** Checks whether the expected workflow behavior was followed.
- **`skill_efficiency` — Tool Productivity:** Measures tool-call productivity; this is the backward-compatible wire identifier, not a routing metric.
- **`token_efficiency` — Token Efficiency:** Uses actual uncached prompt plus completion usage, calculated as `(prompt - cached) + completion`, and contributes 50% of Efficiency.

### Scoring and comparison rules

Dimension bands are PASS at 50% or above, NEUTRAL from 40% to below 50%, and FAIL below 40%. Overall verdict is PASS only when every configured dimension passes for at least one supported agent. Overall Tier 3 lift is diagnostic: PASS at +5 percentage points or more, FAIL at -10 points or less, and NEUTRAL between those bands; it does not override the dimension gate. The separate per-task attempt pass threshold is 50%.

Baseline means the same task attempted without the target skill. Scores are rounded to one decimal, with additional precision for threshold-adjacent values; uplift is derived from displayed scores and expressed in percentage points. Shared-source comparisons use the same signals and weights in both conditions and do not change the publication verdict.

### Execution-usage measures

The Token Usage table records actual Tier 3 tokens for every observed agent/case pair and both conditions, including aggregate rows. Total tokens are `prompt + completion`; prompt tokens include cached reads, so cached tokens are not added again. Delta compares with-skill usage against without-skill usage. Change is `100 * (with - without) / without`; negative values mean fewer tokens. Coverage records observed attempts for each condition and is never estimated; N/A comparisons include their reason in the coverage column. <br>


## Evaluation Results: <br>
> **Publication permitted**

> ✅ **Overall verdict: PASS — Recommended for publication**

**Publication Recommendation**

Recommended for publication based on the completed evaluation evidence in this report.

### Results at a Glance

| Measure | Codex (Baseline → Skill Uplift) |
|---|---:|
| Overall | 88.3% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 84.9% → 87.9% (+3.0 points) |
| Correctness | 58.2% → 92.7% (+34.5 points) |
| Discoverability | 86.2% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 43.3% → 83.5% (+40.2 points) |
| Efficiency | 91.0% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 87.2% → 89.9% (+2.7 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Skill Version(s): <br>
0.1.0 (source: SKILL.md frontmatter metadata.version) <br>

## Ethical Considerations: <br>
NVIDIA believes Trustworthy AI is a shared responsibility and we have established policies and practices to enable development for a wide array of AI applications. When downloaded or used in accordance with our terms of service, developers should work with their internal team to ensure this skill meets requirements for the relevant industry and use case and addresses unforeseen product misuse. <br>

(For Release on NVIDIA Platforms Only) <br>
Please report quality, risk, security vulnerabilities or NVIDIA AI Concerns [here](https://app.intigriti.com/programs/nvidia/nvidiavdp/detail). <br>
