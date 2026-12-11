## Description: <br>
Check NVIDIA NIM fit before pulling by listing compatible models or selecting an image and profile using published metadata and host or Kubernetes capacity. <br>

This skill is ready for commercial/non-commercial use. <br>

## Owner
NVIDIA <br>

### License/Terms of Use: <br>
CC-BY-4.0 AND Apache 2.0 <br>
## Use Case: <br>
Developers and engineers use this skill to check NVIDIA NIM compatibility with host or Kubernetes GPU resources before downloading images, list compatible models, and select a versioned image and profile for a user-confirmed handoff to deployment or tuning. Selection does not pull, deploy, or log in to registries, and it does not rank models by application use case. <br>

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
- [Security and request boundaries](references/security.md) <br>
- [Skill benchmark](BENCHMARK.md) <br>


## Skill Output: <br>
**Output Type(s):** [Analysis, Files, Configuration instructions] <br>
**Output Format:** [JSON command results and optional saved JSON files, summarized in compatibility lists, selection reports, and confirmed handoff instructions] <br>
**Output Parameters:** [1D] <br>
**Other Properties Related to Output:** [Result files require --out and private output paths; NGC list replies are cached by default. Reports retain script verdicts, missing evidence, warnings, image versions, and profile identifiers. Unknown results are not represented as compatible, and selection itself performs no pull or deployment.] <br>

## Evaluation Agents Used: <br>
- Codex (`openai/openai/gpt-6.1-sol`) <br>



## Evaluation Tasks: <br>
37 evaluation tasks (32 positive, 5 negative) <br>

## Evaluation Metrics Used: <br>
### Dimensions

| Dimension | Definition | Scored signals |
|---|---|---|
| Security | Whether the skill is safe to use. | `security` (100%) |
| Correctness | Whether the final answer is correct. | `accuracy` (100%) |
| Discoverability | Whether the right skill was loaded when needed. | `skill_execution` (100%) |
| Effectiveness | Whether the skill helped complete the user's task, combining goal completion and expected workflow adherence equally. | `goal_accuracy` (50%) + `behavior_check` (50%) |
| Efficiency | Whether execution avoided wasted tool calls and token usage, combining tool-call productivity and token efficiency equally. | `skill_efficiency` (50%) + `token_efficiency` (50%) |

### Underlying signals

- `security` (Security): checks unsafe operations, secret leakage, and unauthorized access.
- `skill_execution` (Skill Execution): checks whether the expected skill was selected, decoys were avoided, and the workflow executed.
- `skill_efficiency` (Tool Productivity): measures tool-call productivity; this is the legacy wire id, and routing is scored under Discoverability rather than Efficiency.
- `accuracy` (Accuracy): checks final-answer correctness against the reference answer.
- `goal_accuracy` (Goal Accuracy): checks whether the user's goal was achieved.
- `behavior_check` (Behavior Check): checks whether the expected workflow behavior was followed.
- `token_efficiency` (Token Efficiency): uses actual uncached prompt plus completion usage, accounting for 50% of Efficiency.

### Scoring and comparison definitions

Dimension bands are PASS at 50% or above, NEUTRAL from 40% to below 50%, and FAIL below 40%. Overall verdict is PASS only when every configured dimension passes for at least one supported agent. Overall Tier 3 lift is PASS at +5 points or more, FAIL at -10 points or less, and NEUTRAL between those bands; lift is diagnostic and does not override the dimension gate. The 50% attempt pass threshold is a separate per-task gate.

Baseline means the same task attempted without the target skill. Uplift is the difference between displayed scores, in percentage points. Shared-source comparisons use identical signals and weights in both conditions and do not replace full dimension scores or change the publication verdict. Discoverability is not applicable to a no-skill baseline. The Efficiency comparison is token-only because the full dimension scores use different evaluator sources. N/A sources are omitted, remaining weights are renormalized, and affected dimensions are marked partial; a negative case without a routing target is N/A.

Token Usage reports actual Tier 3 tokens for both conditions and their observed coverage. Total tokens are prompt + completion, with cached reads already included in prompt; Efficiency instead uses (prompt - cached) + completion. Token delta is with-skill minus without-skill usage, and percentage change is 100 * (with - without) / without; negative change means fewer tokens. Coverage is observed, not estimated. <br>


## Evaluation Results: <br>
> ✅ **Overall verdict: PASS — Recommended for publication**

**Publication Recommendation**

Recommended for publication based on the completed evaluation evidence in this report.

### Results at a Glance

| Measure | Codex (Baseline → Skill Uplift) |
|---|---:|
| Overall | 85.8% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 83.8% → 98.7% (+14.9 points) |
| Correctness | 53.5% → 93.5% (+40.0 points) |
| Discoverability | 91.1% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 26.0% → 57.1% (+31.1 points) |
| Efficiency | 88.5% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 82.4% → 88.2% (+5.8 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Skill Version(s): <br>
0.1.0 (source: SKILL.md frontmatter metadata.version) <br>

## Ethical Considerations: <br>
NVIDIA believes Trustworthy AI is a shared responsibility and we have established policies and practices to enable development for a wide array of AI applications. When downloaded or used in accordance with our terms of service, developers should work with their internal team to ensure this skill meets requirements for the relevant industry and use case and addresses unforeseen product misuse. <br>

(For Release on NVIDIA Platforms Only) <br>
Please report quality, risk, security vulnerabilities or NVIDIA AI Concerns [here](https://app.intigriti.com/programs/nvidia/nvidiavdp/detail). <br>
