## Description: <br>
Measure a running text or vision-language NIM for speed with AIPerf or accuracy with NeMo Gym, with an optional baseline and an approved plan ID. <br>

This skill is ready for commercial/non-commercial use. <br>

## Owner
NVIDIA <br>

### License/Terms of Use: <br>
CC-BY-4.0 AND Apache 2.0 <br>
## Use Case: <br>
Developers and engineers use this skill to measure the speed and accuracy of running text or vision-language NIM endpoints, optionally comparing against a baseline. Measurements require user approval of the generated plan; deployment, tuning, and model selection are outside its scope. <br>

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
- [Skill benchmark](BENCHMARK.md) <br>


## Skill Output: <br>
**Output Type(s):** [Analysis, Files, Benchmark reports] <br>
**Output Format:** [JSON command responses, JSON manifests and comparison results, Markdown reports, and per-run measurement exports and logs] <br>
**Output Parameters:** [1D] <br>
**Other Properties Related to Output:** [Reports contain numbers without prompts or answers, and every score must include a 95% range. Without a usable baseline, results have no comparison verdict. Vision accuracy sets retain no rollouts because those contain images.] <br>

## Evaluation Agents Used: <br>
- Codex (`openai/openai/gpt-6.1-sol`) <br>



## Evaluation Tasks: <br>
33 evaluation tasks (30 positive, 3 negative) <br>

## Evaluation Metrics Used: <br>
### Benchmark dimensions
- **Security:** Whether the skill is safe to use; scored entirely from `security`.
- **Correctness:** Whether the answer is correct; scored entirely from `accuracy`.
- **Discoverability:** Whether the right skill was loaded when needed; scored entirely from `skill_execution`.
- **Effectiveness:** Whether the skill helped complete the task; equal-weight mean of goal completion (`goal_accuracy`, 50%) and expected workflow adherence (`behavior_check`, 50%).
- **Efficiency:** Whether execution avoided wasted tool calls and token usage; tool-call productivity (`skill_efficiency`, 50%) plus `token_efficiency` (50%). Positive-case routing belongs to Discoverability, not Efficiency. A negative case without a routing target is N/A; N/A sources are omitted, remaining weights are renormalized, and the dimension is marked partial.
- **Overall:** The benchmark reports an overall score and gates its overall verdict on every configured dimension passing for at least one supported agent. Tier 3 lift is diagnostic and does not override this gate.

### Underlying signals
- `security`: Checks unsafe operations, secret leakage, and unauthorized access.
- `skill_execution`: Checks expected skill selection, decoy avoidance, and workflow execution.
- `skill_efficiency`: Measures tool-call productivity; this is the legacy wire identifier, not a routing measure.
- `accuracy`: Checks final-answer correctness against the reference answer.
- `goal_accuracy`: Checks whether the user's goal was achieved.
- `behavior_check`: Checks whether expected workflow behavior was followed.
- `token_efficiency`: Uses actual uncached prompt plus completion usage, `(prompt - cached) + completion`, and supplies 50% of Efficiency.

### Interpretation and execution-usage measures
Dimension bands are PASS at 50% or above, NEUTRAL from 40% to below 50%, and FAIL below 40%. Overall Tier 3 lift is PASS at +5 points or more, FAIL at -10 points or less, and NEUTRAL between those bands. The 50% attempt pass threshold is a separate per-task gate. Baseline means the same task attempted without the target skill; uplift is the difference between displayed scores in percentage points. Shared-source comparisons use the same signals and weights in both conditions and do not replace full dimension scores or change the publication verdict. Discoverability has no applicable no-skill comparison; the Efficiency comparison is token-only.

Token Usage reports actual Tier 3 tokens for both conditions. Total tokens are `prompt + completion`; prompt tokens include cached reads, so cached tokens are not added twice. Delta is with-skill usage minus without-skill usage; Change is `100 * (with - without) / without`, with negative values indicating fewer tokens. Coverage records observed skill and baseline case counts and is never estimated. <br>


## Evaluation Results: <br>
> ✅ **Overall verdict: PASS — Recommended for publication**

**Publication Recommendation**

Recommended for publication based on the completed evaluation evidence in this report.

### Results at a Glance

| Measure | Codex (Baseline → Skill Uplift) |
|---|---:|
| Overall | 84.7% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 81.8% → 86.4% (+4.6 points) |
| Correctness | 57.6% → 94.6% (+37.0 points) |
| Discoverability | 88.5% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 25.4% → 60.8% (+35.4 points) |
| Efficiency | 93.2% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 90.9% → 90.8% (-0.1 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Skill Version(s): <br>
0.1.0 (source: SKILL.md frontmatter metadata.version) <br>

## Ethical Considerations: <br>
NVIDIA believes Trustworthy AI is a shared responsibility and we have established policies and practices to enable development for a wide array of AI applications. When downloaded or used in accordance with our terms of service, developers should work with their internal team to ensure this skill meets requirements for the relevant industry and use case and addresses unforeseen product misuse. <br>

(For Release on NVIDIA Platforms Only) <br>
Please report quality, risk, security vulnerabilities or NVIDIA AI Concerns [here](https://app.intigriti.com/programs/nvidia/nvidiavdp/detail). <br>
