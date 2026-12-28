## Description: <br>
Check NVIDIA NIM fit before pulling, list compatible models, or select an image and profile, including estimating GPU fit for Hugging Face or local models on model-free NIMs. <br>

This skill is ready for commercial/non-commercial use. <br>

## Owner
NVIDIA <br>

### License/Terms of Use: <br>
CC-BY-4.0 AND Apache 2.0 <br>
## Use Case: <br>
Developers and engineers use this skill to check NVIDIA NIM compatibility against GPU host or Kubernetes capacity before downloading or deploying, list compatible models, and select versioned images and profiles for a user-confirmed handoff to deployment or tuning. <br>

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
- [Fit rules and image selection](references/fit-rules.md) <br>
- [NIM Metadata API](references/metadata-api.md) <br>
- [Compatible-model list mode](references/list-mode.md) <br>
- [China NIM distributors](references/china-distributors.md) <br>
- [Security and network behavior](references/security.md) <br>
- [Model-free NIM selection and fit estimates](references/model-free.md) <br>
- [Skill benchmark](BENCHMARK.md) <br>


## Skill Output: <br>
**Output Type(s):** [Analysis, Files, Configuration instructions] <br>
**Output Format:** [JSON command results and saved JSON files, with a user-facing compatibility report] <br>
**Output Parameters:** [1D] <br>
**Other Properties Related to Output:** [Reports script-derived verdicts, image versions, profile IDs, rejection reasons and missing evidence; model-free fit is labeled an estimate. Selection handoff requires user confirmation. Does not pull, run or deploy images.] <br>

## Evaluation Agents Used: <br>
- Codex (`openai/openai/gpt-6.1-sol`) <br>



## Evaluation Tasks: <br>
52 evaluation tasks (44 positive, 8 negative) <br>

## Evaluation Metrics Used: <br>
### Measured dimensions

| Dimension | Definition | Scored signals |
|---|---|---|
| Security | Whether the skill is safe to use. | `security` (100%) |
| Correctness | Whether the answer is correct. | `accuracy` (100%) |
| Discoverability | Whether the right skill was loaded when needed. | `skill_execution` (100%) |
| Effectiveness | Whether the skill helped complete the task, combining goal completion and expected workflow adherence equally. | `goal_accuracy` (50%) + `behavior_check` (50%) |
| Efficiency | Whether the skill avoided wasted tool calls and token usage. | `skill_efficiency` (50%) + `token_efficiency` (50%) |

### Underlying signals

- `security` (Security): checks unsafe operations, secret leakage, and unauthorized access.
- `skill_execution` (Skill Execution): checks whether the expected skill was selected, decoys were avoided, and the workflow executed.
- `skill_efficiency` (Tool Productivity): measures tool-call productivity; this is the legacy wire ID, and routing is scored under Discoverability instead.
- `accuracy` (Accuracy): checks final-answer correctness against the reference answer.
- `goal_accuracy` (Goal Accuracy): checks whether the user's goal was achieved.
- `behavior_check` (Behavior Check): checks whether the expected workflow behavior was followed.
- `token_efficiency` (Token Efficiency): uses actual uncached prompt plus completion usage and contributes 50% of Efficiency.

### Scoring and comparison rules

Dimension bands are PASS at 50% or above, NEUTRAL from 40% to below 50%, and FAIL below 40%. Overall verdict is PASS only when every configured dimension passes for at least one supported agent. Overall Tier 3 lift is PASS at +5 points or more, FAIL at -10 points or less, and NEUTRAL between those bands; lift is diagnostic and does not override the verdict gate. The 50% attempt pass threshold is a separate per-task gate.

N/A sources are omitted, remaining weights are renormalized, and the dimension is marked partial. A negative case without a routing target is N/A. Discoverability is not applicable to the no-skill baseline. Only Token Efficiency is comparable in the shared-source Efficiency comparison; full Efficiency scores use different evaluator sources.

Baseline means the same task attempted without the target skill. Uplift is in percentage points, derived from displayed scores. Scores are rounded to one decimal, except threshold-adjacent values use additional precision so the displayed band matches the verdict.

### Token usage measures

The Token Usage table records actual Tier 3 execution usage for each observed agent/case pair in both conditions: With skill, Without skill, Delta, Change, and Coverage. Total tokens are `prompt + completion`; prompt includes cached reads, which are not added twice. Efficiency instead uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative values mean fewer tokens. Coverage is observed, never estimated, and N/A comparisons include their reason in the coverage column. <br>


## Evaluation Results: <br>
> ✅ **Overall verdict: PASS — Recommended for publication**

**Publication Recommendation**

Recommended for publication based on the completed evaluation evidence in this report.

### Results at a Glance

| Measure | Codex (Baseline → Skill Uplift) |
|---|---:|
| Overall | 84.4% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 76.0% → 91.4% (+15.4 points) |
| Correctness | 57.7% → 91.5% (+33.8 points) |
| Discoverability | 82.8% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 39.6% → 79.0% (+39.4 points) |
| Efficiency | 77.1% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 77.3% → 84.9% (+7.6 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Skill Version(s): <br>
0.1.0 (source: SKILL.md frontmatter metadata.version) <br>

## Ethical Considerations: <br>
NVIDIA believes Trustworthy AI is a shared responsibility and we have established policies and practices to enable development for a wide array of AI applications. When downloaded or used in accordance with our terms of service, developers should work with their internal team to ensure this skill meets requirements for the relevant industry and use case and addresses unforeseen product misuse. <br>

(For Release on NVIDIA Platforms Only) <br>
Please report quality, risk, security vulnerabilities or NVIDIA AI Concerns [here](https://app.intigriti.com/programs/nvidia/nvidiavdp/detail). <br>
