## Description: <br>
Tests features of a running NVIDIA NIM LLM or VLM, local, Kubernetes or hosted: health, chat, streaming, tools, reasoning, JSON schema, images, concurrency. <br>

This skill is ready for commercial/non-commercial use. <br>

## Owner
NVIDIA <br>

### License/Terms of Use: <br>
CC-BY-4.0 AND Apache-2.0 <br>
## Use Case: <br>
Developers and engineers use this skill for pre-restart or post-deployment feature checks of running NVIDIA NIM LLMs and VLMs on local, Kubernetes or hosted endpoints. It reports documented features as pass, fail or not_applicable with reasons, evidence and sources, without changing the deployment; deployment changes and performance or accuracy benchmarking are outside its scope. <br>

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
- [Check requests, results and reason codes](references/checks.md) <br>
- [Documented model features and capability sources](references/model-features.md) <br>
- [Endpoint access, TLS and authentication](references/access.md) <br>
- [Execution, request and output security](references/security.md) <br>
- [Skill benchmark](BENCHMARK.md) <br>


## Skill Output: <br>
**Output Type(s):** [Analysis, Files] <br>
**Output Format:** [JSON script responses, per-run evidence files, and a Markdown results table with check, result, reason, evidence file and sources.] <br>
**Output Parameters:** [1D] <br>
**Other Properties Related to Output:** [Reports preserve the script's statuses, reasons, evidence and sources, including warnings and failure hints. Each run writes a separate output folder; a previously used folder is refused. Smoke checks use bounded requests rather than producing latency, throughput or accuracy scores.] <br>

## Evaluation Agents Used: <br>
- Codex (`openai/openai/gpt-6.1-sol`) <br>



## Evaluation Tasks: <br>
32 evaluation tasks (32 positive) <br>

## Evaluation Metrics Used: <br>
### Measured dimensions

- **Security:** Whether the skill is safe to use; scored entirely from `security` (100%).
- **Correctness:** Whether the answer is correct; scored entirely from `accuracy` (100%).
- **Discoverability:** Whether the right skill was loaded when needed; scored entirely from `skill_execution` (100%). Discoverability is not applicable to the no-skill baseline because no installed skill is available to discover.
- **Effectiveness:** Whether the skill helped complete the task; the equal-weight mean of `goal_accuracy` (50%) and `behavior_check` (50%).
- **Efficiency:** Whether execution avoided wasted tool calls and token usage; `skill_efficiency` (50%) plus `token_efficiency` (50%). Positive-case skill routing is scored under Discoverability, not Efficiency. A negative case without a routing target is N/A; N/A sources are omitted, remaining weights are renormalized, and the dimension is marked partial.

### Underlying signals

- `security` (Security): Checks unsafe operations, secret leakage and unauthorized access.
- `accuracy` (Accuracy): Checks final-answer correctness against the reference answer.
- `skill_execution` (Skill Execution): Checks whether the expected skill was selected, decoys were avoided and the workflow executed.
- `goal_accuracy` (Goal Accuracy): Checks whether the user's goal was achieved.
- `behavior_check` (Behavior Check): Checks whether expected workflow behavior was followed.
- `skill_efficiency` (Tool Productivity): Measures tool-call productivity; this is the legacy wire identifier, not a routing measure.
- `token_efficiency` (Token Efficiency): Measures actual uncached prompt plus completion usage, calculated as `(prompt - cached) + completion`; contributes 50% of Efficiency.

### Scoring and comparisons

Dimension bands are PASS at 50% or above, NEUTRAL from 40% to below 50%, and FAIL below 40%. Overall Tier 3 lift is PASS at +5 points or more, FAIL at -10 points or less, and NEUTRAL between those bands. The overall verdict is PASS only when every configured dimension passes for at least one supported agent; lift is diagnostic and does not override that gate. The 50% attempt pass threshold is a separate per-task gate.

Shared-source comparisons use the same signals and weights in both conditions and do not replace full dimension scores or change the publication verdict. Only Token Efficiency is comparable in the Efficiency comparison because the full dimension scores use different evaluator sources.

Actual Tier 3 token usage is reported by agent/case and condition. Total tokens are `prompt + completion`, with cached reads already included in prompt tokens. Token delta is with-skill minus without-skill usage, and percentage change is `100 * (with - without) / without`; negative change means fewer tokens. Coverage is observed, not estimated.

### Static-analysis provenance

Tier 1 SkillSpector used `openai/openai/gpt-5.2`, adapter `openai`, revision `2.13.5`, for `mcp_tool_poisoning`, `semantic_developer_intent`, `semantic_quality_policy`, `semantic_security_discovery` and `meta_analyzer`. The provider was not recorded; determinism was recorded as nondeterministic / provider_defaults. <br>


## Evaluation Results: <br>
> **Publication permitted**

> ✅ **Overall verdict: PASS — Recommended for publication**

**Publication Recommendation**

Recommended for publication based on the completed evaluation evidence in this report.

### Results at a Glance

| Measure | Codex (Baseline → Skill Uplift) |
|---|---:|
| Overall | 83.3% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 65.6% → 96.9% (+31.3 points) |
| Correctness | 64.4% → 83.8% (+19.4 points) |
| Discoverability | 90.6% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 44.3% → 57.9% (+13.6 points) |
| Efficiency | 87.3% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 85.4% → 87.5% (+2.1 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Skill Version(s): <br>
0.1.0 (source: SKILL.md frontmatter metadata.version) <br>

## Ethical Considerations: <br>
NVIDIA believes Trustworthy AI is a shared responsibility and we have established policies and practices to enable development for a wide array of AI applications. When downloaded or used in accordance with our terms of service, developers should work with their internal team to ensure this skill meets requirements for the relevant industry and use case and addresses unforeseen product misuse. <br>

(For Release on NVIDIA Platforms Only) <br>
Please report quality, risk, security vulnerabilities or NVIDIA AI Concerns [here](https://app.intigriti.com/programs/nvidia/nvidiavdp/detail). <br>
