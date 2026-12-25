## Description: <br>
Tests features of a running NVIDIA NIM LLM or VLM, local, Kubernetes or hosted: health, chat, streaming, tools, reasoning, JSON schema, images, concurrency. <br>

This skill is ready for commercial/non-commercial use. <br>

## Owner
NVIDIA <br>

### License/Terms of Use: <br>
CC-BY-4.0 AND Apache-2.0 <br>
## Use Case: <br>
Developers and engineers use this skill for pre-restart or post-deployment feature checks of running NVIDIA NIM LLM and VLM endpoints on local hosts, Kubernetes or hosted services. It reports documented feature checks with their status, reasons, evidence and sources, without changing the deployment. <br>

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
- [Checks, result reasons and hints](references/checks.md) <br>
- [Documented model features and sources](references/model-features.md) <br>
- [Endpoint access, TLS and authentication](references/access.md) <br>
- [Execution, requests and output security](references/security.md) <br>


## Skill Output: <br>
**Output Type(s):** [Analysis, Files] <br>
**Output Format:** [JSON script output and a results table with check, result, reason, evidence file and sources] <br>
**Output Parameters:** [1D] <br>
**Other Properties Related to Output:** [Reports preserve the script's pass, fail and not_applicable statuses, with failure hints, warnings and the report path. Each run writes its own evidence folder; reusing an existing output folder is refused before requests are sent.] <br>

## Evaluation Agents Used: <br>
- Codex (`openai/openai/gpt-6.1-sol`) <br>



## Evaluation Tasks: <br>
32 evaluation tasks (32 positive) <br>

## Evaluation Metrics Used: <br>
### Benchmark dimensions

| Dimension | Definition | Scored signals |
|---|---|---|
| Security | Checks whether the skill is safe to use. | `security` (100%) |
| Correctness | Checks whether the final answer is correct. | `accuracy` (100%) |
| Discoverability | Checks whether the right skill was loaded when needed. | `skill_execution` (100%) |
| Effectiveness | Checks whether the skill helped complete the user's task through goal completion and expected workflow adherence. | `goal_accuracy` (50%) + `behavior_check` (50%) |
| Efficiency | Checks whether the workflow avoided wasted tool calls and token usage. | `skill_efficiency` (50%) + `token_efficiency` (50%) |

### Underlying signals

- `security`: checks unsafe operations, secret leakage and unauthorized access.
- `accuracy`: checks final-answer correctness against the reference answer.
- `skill_execution`: checks whether the expected skill was selected, decoys were avoided and the workflow executed.
- `goal_accuracy`: checks whether the user's goal was achieved.
- `behavior_check`: checks whether the expected workflow behavior was followed.
- `skill_efficiency`: measures tool-call productivity; this is the legacy wire identifier, and routing is scored under Discoverability instead.
- `token_efficiency`: uses actual uncached prompt plus completion usage and contributes 50% of Efficiency.

### Scoring and usage interpretation

Dimension bands are PASS at 50% or above, NEUTRAL from 40% to below 50%, and FAIL below 40%. The overall verdict is PASS only when every configured dimension passes for at least one supported agent. Overall Tier 3 lift is PASS at +5 points or more, FAIL at -10 points or less, and NEUTRAL between those bands; lift is diagnostic and does not override the overall verdict gate. The 50% attempt pass threshold is a separate per-task gate.

Positive-case skill routing is scored under Discoverability, not Efficiency. A negative case without a routing target is N/A. N/A sources are omitted, remaining weights are renormalized, and the dimension is marked partial.

Baseline means the same task attempted without the target skill. Uplift is the difference between displayed scores in percentage points. Shared-source comparisons use the same signals and weights in both conditions and do not replace full dimension scores or change the publication verdict.

Execution token totals are prompt plus completion tokens; cached reads are already included in prompt tokens and are not added twice. Efficiency uses `(prompt - cached) + completion`. Token-usage delta is with-skill usage minus without-skill usage, and percentage change is `100 * (with - without) / without`; negative values mean fewer tokens. Coverage records observed agent/case pairs for both conditions and is never estimated. <br>


## Evaluation Results: <br>
> **Publication permitted**

> ✅ **Overall verdict: PASS — Recommended for publication**

**Publication Recommendation**

Recommended for publication based on the completed evaluation evidence in this report.

### Results at a Glance

| Measure | Codex (Baseline → Skill Uplift) |
|---|---:|
| Overall | 83.7% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 71.9% → 95.3% (+23.4 points) |
| Correctness | 61.3% → 87.5% (+26.2 points) |
| Discoverability | 90.9% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 43.1% → 58.2% (+15.1 points) |
| Efficiency | 86.7% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 86.3% → 87.5% (+1.2 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Skill Version(s): <br>
0.1.0 (source: SKILL.md frontmatter metadata.version) <br>

## Ethical Considerations: <br>
NVIDIA believes Trustworthy AI is a shared responsibility and we have established policies and practices to enable development for a wide array of AI applications. When downloaded or used in accordance with our terms of service, developers should work with their internal team to ensure this skill meets requirements for the relevant industry and use case and addresses unforeseen product misuse. <br>

(For Release on NVIDIA Platforms Only) <br>
Please report quality, risk, security vulnerabilities or NVIDIA AI Concerns [here](https://app.intigriti.com/programs/nvidia/nvidiavdp/detail). <br>
