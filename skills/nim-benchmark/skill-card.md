## Description: <br>
Measure a running text or vision-language NIM for speed with AIPerf or accuracy with NeMo Gym, with an optional baseline and an approved plan ID. <br>

This skill is ready for commercial/non-commercial use. <br>

## Owner
NVIDIA <br>

### License/Terms of Use: <br>
CC-BY-4.0 AND Apache 2.0 <br>
## Use Case: <br>
Developers and engineers use this skill to measure the speed or accuracy of a running text or vision-language NIM and optionally compare it with a compatible baseline. Measurements require user approval of the generated plan; deployment, tuning and model selection are out of scope. <br>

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
- [Performance mode](references/perf.md) <br>
- [Accuracy mode](references/accuracy.md) <br>
- [Benchmark guard hook](references/hook.md) <br>
- [Skill Benchmark: nim-benchmark](BENCHMARK.md) <br>


## Skill Output: <br>
**Output Type(s):** [Analysis, Files, Shell commands] <br>
**Output Format:** [JSON command responses and saved manifests, measurement exports, logs, comparison JSON and Markdown reports] <br>
**Output Parameters:** [1D] <br>
**Other Properties Related to Output:** [Reports include 95% ranges and baseline verdicts only when supported by validated evidence; without a baseline, report numbers without a verdict. Reports contain no prompts or answers, and vision accuracy sets retain no rollouts because they contain images.] <br>

## Evaluation Agents Used: <br>
- Codex (`openai/openai/gpt-6.1-sol`) <br>



## Evaluation Tasks: <br>
31 evaluation tasks (31 positive) <br>

## Evaluation Metrics Used: <br>
### Benchmark dimensions

- **Overall:** The Results at a Glance table reports an overall score; the benchmark does not specify its aggregation formula. The overall verdict is PASS only when every configured dimension passes for at least one supported agent. Lift is diagnostic and does not override this gate.
- **Security:** Whether the skill is safe to use; scored entirely from `security`.
- **Correctness:** Whether the answer is correct; scored entirely from `accuracy`.
- **Discoverability:** Whether the right skill was loaded when needed; scored entirely from `skill_execution`. Discoverability is not applicable to a no-skill baseline because no installed skill exists to discover.
- **Effectiveness:** Whether the skill helped complete the task; equal-weight mean of `goal_accuracy` (50%) and `behavior_check` (50%).
- **Efficiency:** Whether wasted tool calls and token usage were avoided; `skill_efficiency` (50%) plus `token_efficiency` (50%). Positive-case skill routing is scored under Discoverability, not Efficiency. A negative case without a routing target is N/A. N/A sources are omitted, remaining weights are renormalized, and the dimension is marked partial.

### Underlying signals

- `security`: Unsafe operations, secret leakage and unauthorized access.
- `skill_execution`: Whether the expected skill was selected, decoys were avoided and the workflow executed.
- `skill_efficiency`: Tool-call productivity; this is the legacy wire identifier, not the routing score.
- `accuracy`: Final-answer correctness against the reference answer.
- `goal_accuracy`: Whether the user's goal was achieved.
- `behavior_check`: Whether the expected workflow behavior was followed.
- `token_efficiency`: Actual uncached prompt plus completion usage, contributing 50% of Efficiency.

### Thresholds and comparison definitions

Dimension bands are PASS at 50% or above, NEUTRAL from 40% to below 50%, and FAIL below 40%. Overall Tier 3 lift is PASS at +5 points or more, FAIL at -10 points or less, and NEUTRAL between those bands. The 50% attempt pass threshold is a separate per-task gate. Baseline means the same task attempted without the target skill. Scores are rounded to one decimal except threshold-adjacent values; uplift is the difference between displayed scores in percentage points. Shared-source comparisons use the same signals and weights in both conditions and do not replace full dimension scores or change the publication verdict.

### Token usage

Reported total tokens are prompt plus completion; prompt tokens include cached reads, so cached tokens are not added twice. Efficiency uses `(prompt - cached) + completion`. Delta is with-skill minus without-skill usage; Change is `100 * (with - without) / without`, with negative values indicating fewer tokens. Coverage records observed attempts and is never estimated. <br>


## Evaluation Results: <br>
> ✅ **Overall verdict: PASS — Recommended for publication**

**Publication Recommendation**

Recommended for publication based on the completed evaluation evidence in this report.

### Results at a Glance

| Measure | Codex (Baseline → Skill Uplift) |
|---|---:|
| Overall | 84.1% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 71.0% → 93.6% (+22.6 points) |
| Correctness | 56.1% → 93.6% (+37.5 points) |
| Discoverability | 88.1% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 25.5% → 52.1% (+26.6 points) |
| Efficiency | 93.4% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 91.5% → 90.8% (-0.7 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Skill Version(s): <br>
0.1.0 (source: SKILL.md frontmatter metadata.version) <br>

## Ethical Considerations: <br>
NVIDIA believes Trustworthy AI is a shared responsibility and we have established policies and practices to enable development for a wide array of AI applications. When downloaded or used in accordance with our terms of service, developers should work with their internal team to ensure this skill meets requirements for the relevant industry and use case and addresses unforeseen product misuse. <br>

(For Release on NVIDIA Platforms Only) <br>
Please report quality, risk, security vulnerabilities or NVIDIA AI Concerns [here](https://app.intigriti.com/programs/nvidia/nvidiavdp/detail). <br>
