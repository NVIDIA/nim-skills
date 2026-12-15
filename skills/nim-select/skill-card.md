## Description: <br>
Check NVIDIA NIM compatibility before pulling by listing compatible models or selecting an image and profile using published metadata and inspected host or Kubernetes capacity, without pulling or deploying. <br>

This skill is ready for commercial/non-commercial use. <br>

## Owner
NVIDIA <br>

### License/Terms of Use: <br>
CC-BY-4.0 AND Apache 2.0 <br>
## Use Case: <br>
Developers and engineers use this skill to check NVIDIA NIM compatibility against GPU host or Kubernetes capacity, list models confirmed to fit, and select version-pinned images and profiles before downloading. Confirmed selections can be handed off, with user approval, to deployment or tuning skills. <br>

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
- [Profile fit rules and image selection](references/fit-rules.md) <br>
- [NIM Metadata API](references/metadata-api.md) <br>
- [Compatible-model list mode](references/list-mode.md) <br>
- [China NIM distributors](references/china-distributors.md) <br>
- [Security and output-path rules](references/security.md) <br>
- [Skill benchmark](BENCHMARK.md) <br>


## Skill Output: <br>
**Output Type(s):** [Analysis, Compatibility lists, Image and profile selections, JSON files, Deployment and tuning handoffs] <br>
**Output Format:** [JSON script results and user-facing reports of verdicts, model rows, pinned images, profile IDs, evidence, warnings, and confirmation questions] <br>
**Output Parameters:** [1D] <br>
**Other Properties Related to Output:** [Result files require an explicit output option and private output paths; NGC listing replies are cached by default. Unknown fit remains unconfirmed, and handoffs require user confirmation. Selection does not pull, run, deploy, or log in to a registry.] <br>

## Evaluation Agents Used: <br>
- Codex (`openai/openai/gpt-6.1-sol`) <br>



## Evaluation Tasks: <br>
38 evaluation tasks (32 positive, 6 negative) <br>

## Evaluation Metrics Used: <br>
### Benchmark dimensions

- **Security:** Checks whether the skill is safe to use; scored from `security` (100%).
- **Correctness:** Checks whether the answer is correct; scored from `accuracy` (100%).
- **Discoverability:** Checks whether the right skill was loaded when needed; scored from `skill_execution` (100%). It is not applicable to the no-skill baseline because no installed skill is available to discover.
- **Effectiveness:** Checks whether the skill helped complete the task; the equal-weight mean of `goal_accuracy` (50%) and `behavior_check` (50%).
- **Efficiency:** Checks whether tool calls and token usage were productive; combines `skill_efficiency` (50%) and `token_efficiency` (50%). Positive-case routing belongs to Discoverability, not Efficiency. A negative case without a routing target is N/A. N/A sources are omitted, remaining weights are renormalized, and the dimension is marked partial.
- **Overall:** The benchmark reports an overall score and applies an overall verdict gate: every configured dimension must pass for at least one supported agent. The report does not specify an aggregation formula for the overall percentage.

### Underlying signals

- `security` (Security): Checks unsafe operations, secret leakage, and unauthorized access.
- `skill_execution` (Skill Execution): Checks whether the expected skill was selected, decoys were avoided, and the workflow executed.
- `skill_efficiency` (Tool Productivity): Measures tool-call productivity; this is a legacy wire identifier, not a routing score.
- `accuracy` (Accuracy): Checks final-answer correctness against the reference answer.
- `goal_accuracy` (Goal Accuracy): Checks whether the user's goal was achieved.
- `behavior_check` (Behavior Check): Checks whether the expected workflow behavior was followed.
- `token_efficiency` (Token Efficiency): Uses actual uncached prompt plus completion usage, `(prompt - cached) + completion`, and contributes 50% of Efficiency.

### Thresholds and comparisons

Dimension bands are PASS at 50% or above, NEUTRAL from 40% to below 50%, and FAIL below 40%. Overall Tier 3 lift is PASS at +5 points or more, FAIL at -10 points or less, and NEUTRAL between those bands; lift is diagnostic and does not override the overall verdict gate. The 50% attempt pass threshold is a separate per-task gate. Baseline means the same task attempted without the target skill. Scores are rounded to one decimal, with additional precision near thresholds; uplift is the difference between displayed scores in percentage points. Shared-source comparisons use identical signals and weights across conditions and do not replace full dimension scores or change the publication verdict. A partial dimension uses only available configured signals.

### Token usage and coverage

The token table reports actual Tier 3 usage for each observed agent/case pair in both conditions. Total tokens are prompt plus completion; prompt includes cached reads, so cached tokens are not added twice. Delta is with-skill minus without-skill tokens; Change is `100 * (with - without) / without`, with negative values indicating fewer tokens. Coverage records observed case counts and is never estimated.

### Static and semantic validation

Tier 1 records static-validation status, validator count, and finding count; Tier 2 records semantic-deduplication status, validator count, and finding count; Tier 3 records live-evaluation status and agent/task counts. Tier 1 SkillSpector analyzers `mcp_tool_poisoning`, `semantic_developer_intent`, `semantic_quality_policy`, `semantic_security_discovery`, and `meta_analyzer` used `openai/openai/gpt-5.2`, revision `2.13.5`, through the `openai` adapter. Provider was not recorded; determinism was `nondeterministic / provider_defaults`, with temperature, seed, and reasoning effort not set. <br>


## Evaluation Results: <br>
> ✅ **Overall verdict: PASS — Recommended for publication**

**Publication Recommendation**

Recommended for publication based on the completed evaluation evidence in this report.

### Results at a Glance

| Measure | Codex (Baseline → Skill Uplift) |
|---|---:|
| Overall | 87.5% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 73.7% → 96.1% (+22.4 points) |
| Correctness | 59.0% → 94.7% (+35.7 points) |
| Discoverability | 85.4% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 39.3% → 81.8% (+42.5 points) |
| Efficiency | 79.2% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 76.9% → 84.8% (+7.9 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Skill Version(s): <br>
0.1.0 (source: SKILL.md frontmatter metadata.version) <br>

## Ethical Considerations: <br>
NVIDIA believes Trustworthy AI is a shared responsibility and we have established policies and practices to enable development for a wide array of AI applications. When downloaded or used in accordance with our terms of service, developers should work with their internal team to ensure this skill meets requirements for the relevant industry and use case and addresses unforeseen product misuse. <br>

(For Release on NVIDIA Platforms Only) <br>
Please report quality, risk, security vulnerabilities or NVIDIA AI Concerns [here](https://app.intigriti.com/programs/nvidia/nvidiavdp/detail). <br>
