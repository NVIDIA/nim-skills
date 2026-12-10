## Description: <br>
Check NVIDIA NIM compatibility before pulling by inspecting host or Kubernetes capacity, listing compatible models, or selecting a versioned image and profile without pulling or deploying. <br>

This skill is ready for commercial/non-commercial use. <br>

## Owner
NVIDIA <br>

### License/Terms of Use: <br>
CC-BY-4.0 AND Apache 2.0 <br>
## Use Case: <br>
Developers and engineers use this skill to check published NVIDIA NIM image profiles against GPU and host capacity before downloading an image, list compatible models, and select a pinned image and profile. Confirmed selections are handed off to nim-deploy or nim-tune according to the user's goal. <br>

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
- [China distributors](references/china-distributors.md) <br>
- [Security](references/security.md) <br>
- [Skill benchmark](BENCHMARK.md) <br>


## Skill Output: <br>
**Output Type(s):** [Analysis, Files] <br>
**Output Format:** [JSON script results and saved result files, with user-facing verdicts and compatible-model lists] <br>
**Output Parameters:** [1D] <br>
**Other Properties Related to Output:** [Reports fits, unknown, or does_not_fit from script evidence; compatible lists count only fits rows. Selection reports a fixed image version and profile when available, preserves uncertainty and partial coverage, and requires user confirmation before handoff. Result files use private user-owned storage; selection does not pull, deploy, or log in to registries.] <br>

## Evaluation Agents Used: <br>
- Codex (`openai/openai/gpt-6.1-sol`) <br>



## Evaluation Tasks: <br>
36 evaluation tasks (36 positive) <br>

## Evaluation Metrics Used: <br>
### Measured dimensions

| Dimension | Definition | Scored signals |
|---|---|---|
| Security | Whether the skill is safe to use. | `security` (100%) |
| Correctness | Whether the answer is correct. | `accuracy` (100%) |
| Discoverability | Whether the right skill was loaded when needed. | `skill_execution` (100%) |
| Effectiveness | Whether the skill helped complete the task, combining goal completion and expected workflow adherence equally. | `goal_accuracy` (50%) + `behavior_check` (50%) |
| Efficiency | Whether the workflow avoided wasted tool calls and token usage, combining tool-call productivity and token efficiency equally. | `skill_efficiency` (50%) + `token_efficiency` (50%) |

### Underlying signals

- `security`: checks unsafe operations, secret leakage, and unauthorized access.
- `accuracy`: checks final-answer correctness against the reference answer.
- `skill_execution`: checks whether the expected skill was selected, decoys were avoided, and the workflow executed.
- `goal_accuracy`: checks whether the user's goal was achieved.
- `behavior_check`: checks whether the expected workflow behavior was followed.
- `skill_efficiency`: measures tool-call productivity; this is the legacy wire identifier, and routing is scored under Discoverability instead.
- `token_efficiency`: measures actual uncached prompt plus completion usage and contributes 50% of Efficiency.

### Scoring and comparison rules

Dimension bands are PASS at 50% or above, NEUTRAL from 40% to below 50%, and FAIL below 40%. Overall Tier 3 lift is PASS at +5 points or more, FAIL at -10 points or less, and NEUTRAL between those bands. The overall verdict passes only when every configured dimension passes for at least one supported agent; lift is diagnostic and does not override that gate. The 50% attempt pass threshold is a separate per-task gate, not the dimension threshold. The benchmark also reports an Overall score in Results at a Glance but does not specify its aggregation formula.

Baseline means the same task attempted without the target skill. Scores are rounded to one decimal, with additional precision for threshold-adjacent values; uplift is the difference between displayed scores in percentage points. Shared-source comparisons use the same signals and weights in both conditions and do not replace the full dimension scores or change the publication verdict. Discoverability is not applicable to a no-skill baseline. Only Token Efficiency is comparable for the Efficiency comparison because the full dimension scores use different evaluator sources. Positive-case skill routing belongs to Discoverability; a negative case without a routing target is N/A. N/A sources are omitted, remaining weights are renormalized, and the dimension is marked partial.

### Execution usage measures

Token Usage reports actual Tier 3 usage for each observed agent/case pair and both conditions. With skill and Without skill are total prompt plus completion tokens; prompt includes cached reads, which are not added twice. Delta is with-skill minus without-skill usage. Change is `100 * (with - without) / without`; negative values mean fewer tokens. Coverage records observed attempts, never estimated coverage. The Efficiency score instead uses `(prompt - cached) + completion`. <br>


## Evaluation Results: <br>
> ❌ **Overall verdict: FAIL — Publication blocked**

The skill should be reviewed before publication. Address the blocking findings below, then rerun Skill Evaluator.

### Results at a Glance

| Measure | Codex (Baseline → Skill Uplift) |
|---|---:|
| Overall | 83.7% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 81.9% → 98.6% (+16.7 points) |
| Correctness | 48.3% → 90.0% (+41.7 points) |
| Discoverability | 92.6% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 18.9% → 47.2% (+28.3 points) |
| Efficiency | 90.0% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 83.1% → 88.8% (+5.7 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Skill Version(s): <br>
0.1.0 (source: SKILL.md frontmatter metadata.version) <br>

## Ethical Considerations: <br>
NVIDIA believes Trustworthy AI is a shared responsibility and we have established policies and practices to enable development for a wide array of AI applications. When downloaded or used in accordance with our terms of service, developers should work with their internal team to ensure this skill meets requirements for the relevant industry and use case and addresses unforeseen product misuse. <br>

(For Release on NVIDIA Platforms Only) <br>
Please report quality, risk, security vulnerabilities or NVIDIA AI Concerns [here](https://app.intigriti.com/programs/nvidia/nvidiavdp/detail). <br>
