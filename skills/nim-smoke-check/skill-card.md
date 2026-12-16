## Description: <br>
Tests features of a running NVIDIA NIM LLM or VLM, local, Kubernetes or hosted: health, chat, streaming, tools, reasoning, JSON schema, images, concurrency. <br>

This skill is ready for commercial/non-commercial use. <br>

## Owner
NVIDIA <br>

### License/Terms of Use: <br>
CC-BY-4.0 AND Apache 2.0 <br>
## Use Case: <br>
Developers and engineers use this skill to smoke-test documented features of running NVIDIA NIM LLMs and VLMs after deployment, investigate feature failures before a restart or fix, and interpret results and evidence without changing the deployment or host. <br>

### Deployment Geography for Use: <br>
Global <br>

## Requirements / Dependencies: <br>
**Requires API Key or External Credential:** [Only for hosted endpoints or gateways that require authentication] <br>
**Credential Type(s):** [API key for endpoints that require one, supplied by environment variable name with `--api-key-env NAME`] <br>

Do not include secrets in prompts/logs/output; use least-privilege credentials; rotate keys as appropriate. <br>

## Known Risks and Mitigations: <br>
Risk: Review before execution as proposals could introduce incorrect or misleading guidance into skills. <br>
Mitigation: Review and scan skill before deployment. <br>

## Reference(s): <br>
- [Checks, result reasons and request details](references/checks.md) <br>
- [Model features and documentation sources](references/model-features.md) <br>
- [Docker, Kubernetes and hosted access](references/access.md) <br>
- [Security, request destinations and output handling](references/security.md) <br>
- [Skill Benchmark: nim-smoke-check](BENCHMARK.md) <br>


## Skill Output: <br>
**Output Type(s):** [Analysis, Files, Shell commands] <br>
**Output Format:** [JSON command output and Markdown result tables with check, result, reason, evidence file and sources] <br>
**Output Parameters:** [1D] <br>
**Other Properties Related to Output:** [Each run preserves its own report and request/response evidence; reused output folders are refused. Report script statuses unchanged, explain every not_applicable result, include hints for failures and warnings, and provide the report path. Deployment changes and performance or accuracy benchmarking are outside scope.] <br>

## Evaluation Agents Used: <br>
- Codex (`openai/openai/gpt-6.1-sol`) <br>



## Evaluation Tasks: <br>
32 evaluation tasks (32 positive) <br>

## Evaluation Metrics Used: <br>
### Reported benchmark dimensions

| Dimension | Definition | Scored signals |
|---|---|---|
| Security | Whether the skill is safe to use. | `security` (100%) |
| Correctness | Whether the answer is correct. | `accuracy` (100%) |
| Discoverability | Whether the right skill was loaded when needed. | `skill_execution` (100%) |
| Effectiveness | Whether the skill helped complete the task, combining goal completion and expected workflow adherence equally. | `goal_accuracy` (50%) + `behavior_check` (50%) |
| Efficiency | Whether execution avoided wasted tool calls and token usage, combining tool-call productivity and token efficiency equally. | `skill_efficiency` (50%) + `token_efficiency` (50%) |

### Underlying evaluation signals

- `security` (Security): checks unsafe operations, secret leakage and unauthorized access.
- `skill_execution` (Skill Execution): checks whether the expected skill was selected, decoys were avoided and the workflow executed.
- `skill_efficiency` (Tool Productivity): measures tool-call productivity; this is the legacy wire identifier, and routing is scored under Discoverability rather than Efficiency.
- `accuracy` (Accuracy): checks final-answer correctness against the reference answer.
- `goal_accuracy` (Goal Accuracy): checks whether the user's goal was achieved.
- `behavior_check` (Behavior Check): checks whether expected workflow behavior was followed.
- `token_efficiency` (Token Efficiency): uses actual uncached prompt plus completion usage and supplies 50% of Efficiency.

### Scoring and comparison rules

Dimension bands are PASS at 50% or above, NEUTRAL from 40% to below 50%, and FAIL below 40%. Overall Tier 3 lift is PASS at +5 points or more, FAIL at -10 points or less, and NEUTRAL between those bands. The Overall verdict is PASS only when every configured dimension passes for at least one supported agent; lift is diagnostic and does not override this gate. The separate per-task attempt pass threshold is 50%.

Positive-case routing is scored under Discoverability. A negative case without a routing target is N/A. N/A sources are omitted, remaining weights are renormalized, and the dimension is marked partial. Shared-source comparisons use the same signals and weights in both conditions and do not replace full dimension scores or change the publication verdict. Discoverability has no no-skill baseline because there is no installed skill to discover; only Token Efficiency is comparable in the Efficiency shared-source comparison.

Baseline means the same task attempted without the target skill. Scores are rounded to one decimal, except threshold-adjacent values use additional precision so the displayed band matches the verdict. Uplift is derived from displayed scores and expressed in percentage points. Overall is retained as the benchmark's aggregate measure; no additional aggregation formula is specified.

### Token-usage measures

With skill and Without skill report actual Tier 3 execution tokens for each observed agent/case pair. Prompt tokens include cached reads, so total tokens are `prompt + completion`, without adding cached tokens twice. The Efficiency score instead uses `(prompt - cached) + completion`. Delta is with-skill minus without-skill tokens. Change is `100 * (with - without) / without`; negative values mean fewer tokens. Coverage records observed attempts and is never estimated; N/A comparisons carry their reason in the coverage column. <br>


## Evaluation Results: <br>
> ✅ **Overall verdict: PASS — Recommended for publication**

**Publication Recommendation**

Recommended for publication based on the completed evaluation evidence in this report.

### Results at a Glance

| Measure | Codex (Baseline → Skill Uplift) |
|---|---:|
| Overall | 83.7% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 65.6% → 95.3% (+29.7 points) |
| Correctness | 65.0% → 86.9% (+21.9 points) |
| Discoverability | 89.1% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 44.2% → 60.8% (+16.6 points) |
| Efficiency | 86.5% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 84.4% → 86.8% (+2.4 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Skill Version(s): <br>
0.1.0 (source: SKILL.md metadata.version) <br>

## Ethical Considerations: <br>
NVIDIA believes Trustworthy AI is a shared responsibility and we have established policies and practices to enable development for a wide array of AI applications. When downloaded or used in accordance with our terms of service, developers should work with their internal team to ensure this skill meets requirements for the relevant industry and use case and addresses unforeseen product misuse. <br>

(For Release on NVIDIA Platforms Only) <br>
Please report quality, risk, security vulnerabilities or NVIDIA AI Concerns [here](https://app.intigriti.com/programs/nvidia/nvidiavdp/detail). <br>
