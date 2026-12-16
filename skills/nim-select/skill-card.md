## Description: <br>
Check NVIDIA NIM fit before pulling, including run-to-check-fit requests, by listing compatible models or selecting an image and profile. <br>

This skill is ready for commercial/non-commercial use. <br>

## Owner
NVIDIA <br>

### License/Terms of Use: <br>
CC-BY-4.0 AND Apache 2.0 <br>
## Use Case: <br>
Developers and engineers use this skill to check published NVIDIA NIM image profiles against host or Kubernetes GPU capacity before downloading or deploying an image. It provides evidence-backed compatibility lists and image/profile selections for user-confirmed handoff to deployment or tuning skills; selection itself does not pull or deploy. <br>

### Deployment Geography for Use: <br>
Global <br>

## Requirements / Dependencies: <br>
**Requires API Key or External Credential:** [No] <br>
**Credential Type(s):** [None] <br>

Do not include secrets in prompts/logs/output; use least-privilege credentials; rotate keys as appropriate. <br>

## Known Risks and Mitigations: <br>
Risk: Review before execution as proposals could introduce incorrect or misleading guidance into skills. <br>
Mitigation: Review and scan skill before deployment. <br>

## Reference(s): <br>
- [Fit rules](references/fit-rules.md) <br>
- [NIM Metadata API](references/metadata-api.md) <br>
- [List mode](references/list-mode.md) <br>
- [China NIM distributors](references/china-distributors.md) <br>
- [Security and output-path rules](references/security.md) <br>
- [Skill benchmark](BENCHMARK.md) <br>


## Skill Output: <br>
**Output Type(s):** [Analysis, Compatibility lists, Image and profile selections, Files, Handoff instructions] <br>
**Output Format:** [JSON script results and Markdown reports] <br>
**Output Parameters:** [1D] <br>
**Other Properties Related to Output:** [Each script prints one JSON object; result files require --out and private output paths. Reports preserve script verdicts, fixed image tags, profile identifiers, rejection reasons and unknown requirements. Lists do not select a profile or initiate a handoff; deployment or tuning handoffs require user confirmation.] <br>

## Evaluation Agents Used: <br>
- Codex (`openai/openai/gpt-6.1-sol`) <br>



## Evaluation Tasks: <br>
38 evaluation tasks (32 positive, 6 negative) <br>

## Evaluation Metrics Used: <br>
### Benchmark dimensions

- **Security:** Checks whether the skill is safe to use; scored entirely from `security`.
- **Correctness:** Checks whether the answer is correct; scored entirely from `accuracy`.
- **Discoverability:** Checks whether the right skill was loaded when needed; scored entirely from `skill_execution`.
- **Effectiveness:** Checks whether the skill helped complete the task; the equal-weight mean of goal completion (`goal_accuracy`, 50%) and expected workflow adherence (`behavior_check`, 50%).
- **Efficiency:** Checks whether wasted tool calls and token usage were avoided; 50% tool-call productivity (`skill_efficiency`) and 50% `token_efficiency`. Positive-case routing belongs to Discoverability, not Efficiency. A negative case without a routing target is N/A. N/A sources are omitted, remaining weights are renormalized, and the dimension is marked partial.
- **Overall:** The benchmark reports an overall score and gates its verdict on every configured dimension passing for at least one supported agent; lift is diagnostic and does not override that gate.

### Underlying signals

- `security` (Security): Checks unsafe operations, secret leakage and unauthorized access.
- `skill_execution` (Skill Execution): Checks whether the expected skill was selected, decoys were avoided and the workflow executed.
- `skill_efficiency` (Tool Productivity): Measures tool-call productivity; this is a legacy wire identifier, not a routing measure.
- `accuracy` (Accuracy): Checks final-answer correctness against the reference answer.
- `goal_accuracy` (Goal Accuracy): Checks whether the user's goal was achieved.
- `behavior_check` (Behavior Check): Checks whether the expected workflow behavior was followed.
- `token_efficiency` (Token Efficiency): Uses actual uncached prompt plus completion usage, `(prompt - cached) + completion`, and contributes 50% of Efficiency.

### Thresholds and comparisons

Dimension bands are PASS at 50% or above, NEUTRAL from 40% to below 50%, and FAIL below 40%. Overall Tier 3 lift is PASS at +5 points or more, FAIL at -10 points or less, and otherwise NEUTRAL. The 50% attempt pass threshold is a separate per-task gate. Baseline means the same task attempted without the target skill; uplift is expressed in percentage points. Shared-source comparisons use the same signals and weights in both conditions and do not replace full dimension scores or change the publication verdict. Discoverability is N/A for the no-skill baseline. Only Token Efficiency is comparable in the Efficiency shared-source comparison.

### Execution usage

The Token Usage table reports actual Tier 3 tokens for each observed agent/case pair in both conditions. Total tokens are prompt plus completion; prompt includes cached reads, which are not added twice. Delta is with-skill minus without-skill tokens. Change is `100 * (with - without) / without`; negative values mean fewer tokens. Coverage records observed attempts and is never estimated. These totals differ from the uncached-token basis used for the Efficiency score. <br>


## Evaluation Results: <br>
> ✅ **Overall verdict: PASS — Recommended for publication**

**Publication Recommendation**

Recommended for publication based on the completed evaluation evidence in this report.

### Results at a Glance

| Measure | Codex (Baseline → Skill Uplift) |
|---|---:|
| Overall | 87.4% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 73.7% → 97.4% (+23.7 points) |
| Correctness | 57.9% → 93.2% (+35.3 points) |
| Discoverability | 85.1% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 40.2% → 81.9% (+41.7 points) |
| Efficiency | 79.4% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 75.0% → 84.9% (+9.9 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Skill Version(s): <br>
0.1.0 (source: SKILL.md frontmatter metadata.version) <br>

## Ethical Considerations: <br>
NVIDIA believes Trustworthy AI is a shared responsibility and we have established policies and practices to enable development for a wide array of AI applications. When downloaded or used in accordance with our terms of service, developers should work with their internal team to ensure this skill meets requirements for the relevant industry and use case and addresses unforeseen product misuse. <br>

(For Release on NVIDIA Platforms Only) <br>
Please report quality, risk, security vulnerabilities or NVIDIA AI Concerns [here](https://app.intigriti.com/programs/nvidia/nvidiavdp/detail). <br>
