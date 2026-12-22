## Description: <br>
Check NVIDIA NIM compatibility before pulling by listing compatible models or selecting an image and profile using published metadata and host or Kubernetes capacity evidence. <br>

This skill is ready for commercial/non-commercial use. <br>

## Owner
NVIDIA <br>

### License/Terms of Use: <br>
CC-BY-4.0 AND Apache 2.0 <br>
## Use Case: <br>
Developers and engineers use this skill to check NVIDIA NIM compatibility with GPU hosts or Kubernetes capacity, list compatible models, and select versioned images and profiles before downloading. Selection does not pull or deploy; confirmed selections can be handed off to nim-deploy or nim-tune. <br>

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
**Output Type(s):** [Analysis, Compatibility lists, Image and profile selections, JSON files, Deployment or tuning handoffs] <br>
**Output Format:** [JSON command results and natural-language reports; optional private JSON result files] <br>
**Output Parameters:** [1D] <br>
**Other Properties Related to Output:** [Commands print one JSON object; result files require --out. Reports preserve script verdicts, distinguish unknown from confirmed compatibility, and identify fixed image versions when available. Handoffs require user confirmation; selection does not pull, run, deploy, or log in to registries.] <br>

## Evaluation Agents Used: <br>
- Codex (`openai/openai/gpt-6.1-sol`) <br>



## Evaluation Tasks: <br>
38 evaluation tasks (32 positive, 6 negative) <br>

## Evaluation Metrics Used: <br>
### Measured dimensions

- **Security:** Whether the skill is safe to use; scored entirely from `security`.
- **Correctness:** Whether the answer is correct; scored entirely from `accuracy`.
- **Discoverability:** Whether the right skill was loaded when needed; scored entirely from `skill_execution`. This dimension is not applicable to the no-skill baseline because no skill is installed to discover.
- **Effectiveness:** Whether the skill helped complete the task; the equal-weight mean of `goal_accuracy` and `behavior_check`.
- **Efficiency:** Whether the workflow avoided wasted tool calls and token usage; 50% `skill_efficiency` and 50% `token_efficiency`. Positive-case routing is scored under Discoverability, not Efficiency. N/A sources are omitted, remaining weights are renormalized, and the dimension is marked partial.
- **Overall:** The benchmark's overall score is displayed in Results at a Glance; the report does not specify its numerical aggregation formula. The overall verdict is PASS only when every configured dimension passes for at least one supported agent; lift does not override this gate.

### Underlying signals

- **`security` (Security):** Checks unsafe operations, secret leakage, and unauthorized access.
- **`accuracy` (Accuracy):** Checks final-answer correctness against the reference answer.
- **`skill_execution` (Skill Execution):** Checks whether the expected skill was selected, decoys were avoided, and the workflow executed.
- **`goal_accuracy` (Goal Accuracy):** Checks whether the user's goal was achieved.
- **`behavior_check` (Behavior Check):** Checks whether expected workflow behavior was followed.
- **`skill_efficiency` (Tool Productivity):** Measures tool-call productivity; this is the legacy wire identifier, not a routing score.
- **`token_efficiency` (Token Efficiency):** Uses actual uncached prompt plus completion usage, `(prompt - cached) + completion`, and supplies 50% of Efficiency.

### Comparisons, token accounting, and thresholds

Baseline means the same task attempted without the target skill. Uplift is the difference between displayed skill-assisted and baseline scores, in percentage points. Shared-source comparisons use identical signals and weights in both conditions and do not replace full dimension scores or change the publication verdict. Only Token Efficiency is comparable for the Efficiency comparison in this run.

Token Usage reports prompt plus completion tokens, including cached prompt reads without adding cached tokens twice. Delta is with-skill minus without-skill usage; Change is `100 * (with - without) / without`, with negative values indicating fewer tokens. Coverage records observed cases and is not estimated.

Dimension bands are PASS at 50% or above, NEUTRAL from 40% to below 50%, and FAIL below 40%. Overall Tier 3 lift is PASS at +5 points or more, FAIL at -10 points or less, and NEUTRAL between those bands. The 50% per-task attempt pass threshold is a separate gate. <br>


## Evaluation Results: <br>
> ✅ **Overall verdict: PASS — Recommended for publication**

**Publication Recommendation**

Recommended for publication based on the completed evaluation evidence in this report.

### Results at a Glance

| Measure | Codex (Baseline → Skill Uplift) |
|---|---:|
| Overall | 87.4% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 73.7% → 93.4% (+19.7 points) |
| Correctness | 57.9% → 94.7% (+36.8 points) |
| Discoverability | 84.7% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 40.1% → 84.1% (+44.0 points) |
| Efficiency | 80.2% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 75.9% → 85.2% (+9.3 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Skill Version(s): <br>
0.1.0 (source: SKILL.md frontmatter metadata.version) <br>

## Ethical Considerations: <br>
NVIDIA believes Trustworthy AI is a shared responsibility and we have established policies and practices to enable development for a wide array of AI applications. When downloaded or used in accordance with our terms of service, developers should work with their internal team to ensure this skill meets requirements for the relevant industry and use case and addresses unforeseen product misuse. <br>

(For Release on NVIDIA Platforms Only) <br>
Please report quality, risk, security vulnerabilities or NVIDIA AI Concerns [here](https://app.intigriti.com/programs/nvidia/nvidiavdp/detail). <br>
