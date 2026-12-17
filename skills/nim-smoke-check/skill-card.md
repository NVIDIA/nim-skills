## Description: <br>
Tests features of a running NVIDIA NIM LLM or VLM, local, Kubernetes or hosted: health, chat, streaming, tools, reasoning, JSON schema, images and concurrency. <br>

This skill is ready for commercial/non-commercial use. <br>

## Owner
NVIDIA <br>

### License/Terms of Use: <br>
CC-BY-4.0 AND Apache 2.0 <br>
## Use Case: <br>
Developers and engineers use this skill for pre-restart or post-deployment feature checks of running NVIDIA NIM LLMs and VLMs, with evidence-backed pass, fail and not_applicable reports. Deployment changes, performance benchmarking and accuracy measurement are outside its scope. <br>

### Deployment Geography for Use: <br>
Global <br>

## Requirements / Dependencies: <br>
**Requires API Key or External Credential:** [Yes] <br>
**Credential Type(s):** [API key] <br>

Do not include secrets in prompts/logs/output; use least-privilege credentials; rotate keys as appropriate. <br>

## Known Risks and Mitigations: <br>
Risk: Review before execution as proposals could introduce incorrect or misleading guidance into skills. <br>
Mitigation: Review and scan skill before deployment. <br>

## Reference(s): <br>
- [Check requests, results, reason codes and hints](references/checks.md) <br>
- [Documented model features and applicability](references/model-features.md) <br>
- [Docker, Kubernetes and hosted endpoint access](references/access.md) <br>
- [Security, request destinations and output handling](references/security.md) <br>
- [Skill benchmark](BENCHMARK.md) <br>


## Skill Output: <br>
**Output Type(s):** [Analysis, Files, Shell commands] <br>
**Output Format:** [JSON script output and evidence files, summarized in a Markdown results table] <br>
**Output Parameters:** [1D] <br>
**Other Properties Related to Output:** [Reports preserve each check's status, reason, evidence file and documentation sources, with failure hints, warnings and the report path. Each run uses its own output folder; an existing used folder is refused before requests are sent. Credentials must not appear in commands, files or answers.] <br>

## Evaluation Agents Used: <br>
- Codex (`openai/openai/gpt-6.1-sol`) <br>



## Evaluation Tasks: <br>
39 evaluation tasks (39 positive) <br>

## Evaluation Metrics Used: <br>
### Benchmark dimensions

| Dimension | Definition | Scored signals |
|---|---|---|
| Security | Whether the skill is safe to use. | `security` (100%) |
| Correctness | Whether the final answer is correct. | `accuracy` (100%) |
| Discoverability | Whether the right skill was loaded when needed. | `skill_execution` (100%) |
| Effectiveness | Whether the skill helped complete the user's task and expected workflow. | `goal_accuracy` (50%) + `behavior_check` (50%) |
| Efficiency | Whether the skill avoided wasted tool calls and token usage. | `skill_efficiency` (50%) + `token_efficiency` (50%) |

### Underlying signals

- `security`: checks unsafe operations, secret leakage and unauthorized access.
- `skill_execution` (Skill Execution): checks whether the expected skill was selected, decoys were avoided and the workflow executed.
- `skill_efficiency` (Tool Productivity): measures tool-call productivity; this is the legacy wire identifier, and routing is scored under Discoverability rather than Efficiency.
- `accuracy` (Accuracy): checks final-answer correctness against the reference answer.
- `goal_accuracy` (Goal Accuracy): checks whether the user's goal was achieved.
- `behavior_check` (Behavior Check): checks whether expected workflow behavior was followed.
- `token_efficiency` (Token Efficiency): uses actual uncached prompt plus completion usage and supplies 50% of Efficiency.

### Scoring and comparison definitions

Dimension bands are PASS at 50% or above, NEUTRAL from 40% to below 50%, and FAIL below 40%. Overall verdict is PASS only when every configured dimension passes for at least one supported agent. Overall Tier 3 lift is PASS at +5 points or more, FAIL at -10 points or less, and NEUTRAL between those bands; lift is diagnostic and does not override the overall verdict gate. The 50% attempt pass threshold is a separate per-task gate, not the dimension threshold. The benchmark reports an Overall score but does not provide a separate aggregation formula for that score.

Effectiveness is the equal-weight mean of goal completion and expected workflow adherence. Efficiency is the equal-weight mean of tool-call productivity and token efficiency. Positive-case routing is scored under Discoverability; a negative case without a routing target is N/A. N/A sources are omitted, remaining weights are renormalized, and the dimension is marked partial.

Baseline means the same task attempted without the target skill. Scores are rounded to one decimal, with additional precision for threshold-adjacent values when needed to match the verdict band. Uplift is derived from displayed scores and expressed in percentage points. Shared-source comparisons use identical signals and weights in both conditions; they neither replace the full dimension scores nor change the publication verdict.

Token Usage reports actual Tier 3 execution usage for observed agent/case pairs in both conditions. Total tokens are prompt plus completion, with cached reads already included in prompt and not added twice. Efficiency instead uses `(prompt - cached) + completion`. Delta is with-skill minus without-skill tokens; Change is `100 * (with - without) / without`, so negative values mean fewer tokens. Coverage records observed attempts rather than estimates; N/A comparisons include their reason in the coverage column. <br>


## Evaluation Results: <br>
> ✅ **Overall verdict: PASS — Recommended for publication**

**Publication Recommendation**

Recommended for publication based on the completed evaluation evidence in this report.

### Results at a Glance

| Measure | Codex (Baseline → Skill Uplift) |
|---|---:|
| Overall | 83.2% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 69.2% → 92.3% (+23.1 points) |
| Correctness | 62.1% → 87.2% (+25.1 points) |
| Discoverability | 91.0% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 44.6% → 57.8% (+13.2 points) |
| Efficiency | 87.7% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 85.0% → 87.9% (+2.9 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Skill Version(s): <br>
0.1.0 (source: SKILL.md frontmatter metadata.version) <br>

## Ethical Considerations: <br>
NVIDIA believes Trustworthy AI is a shared responsibility and we have established policies and practices to enable development for a wide array of AI applications. When downloaded or used in accordance with our terms of service, developers should work with their internal team to ensure this skill meets requirements for the relevant industry and use case and addresses unforeseen product misuse. <br>

(For Release on NVIDIA Platforms Only) <br>
Please report quality, risk, security vulnerabilities or NVIDIA AI Concerns [here](https://app.intigriti.com/programs/nvidia/nvidiavdp/detail). <br>
