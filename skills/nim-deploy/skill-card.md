## Description: <br>
Deploy, render, apply, check, troubleshoot or stop NVIDIA NIM LLMs on GPU hosts or Kubernetes with Docker, Helm or NIM Operator. <br>

This skill is ready for commercial/non-commercial use. <br>

## Owner
NVIDIA <br>

### License/Terms of Use: <br>
CC-BY-4.0 AND Apache 2.0 <br>
## Use Case: <br>
Developers and engineers use this skill to deploy and manage NVIDIA NIM LLMs with Docker, Helm or NIM Operator, including importing nim-select and nim-tune results, reviewing deployment approvals, checking readiness, troubleshooting failures and performing approved rollback. <br>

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
- [Docker deployment reference](references/docker.md) <br>
- [Kubernetes deployment reference](references/kubernetes.md) <br>
- [NIM documentation sources](references/docs-sources.md) <br>
- [Selection, tuning and benchmark handoff](references/handoff.md) <br>
- [Deployment troubleshooting](references/troubleshooting.md) <br>
- [Command guard hook](references/hook.md) <br>
- [Tuning result schema](references/tune-result.schema.json) <br>
- [NIM Deploy benchmark](BENCHMARK.md) <br>


## Skill Output: <br>
**Output Type(s):** [Files, Shell commands, Configuration instructions, Analysis] <br>
**Output Format:** [JSON script responses, Docker launch shell scripts, Helm values and NIM Operator YAML, with deployment summaries and endpoint information] <br>
**Output Parameters:** [1D] <br>
**Other Properties Related to Output:** [Run state records inputs, defaults, approvals and endpoints; apply and rollback commands require explicit user approval. Successful completion requires readiness, a passing single-chat smoke test and a recorded result. Benchmark handoff files are shared when publication succeeds; skipped publication is reported with its reason. Secret values must not appear in commands, files or run records.] <br>

## Evaluation Agents Used: <br>
- Codex (`openai/openai/gpt-6.1-sol`) <br>



## Evaluation Tasks: <br>
42 evaluation tasks (42 positive) <br>

## Evaluation Metrics Used: <br>
### Dimensions

| Dimension | Definition | Scored signals |
|---|---|---|
| Security | Whether the skill is safe to use. | `security` (100%) |
| Correctness | Whether the answer is correct. | `accuracy` (100%) |
| Discoverability | Whether the right skill was loaded when needed. | `skill_execution` (100%) |
| Effectiveness | Whether the skill helped complete the task, combining goal completion and expected workflow adherence equally. | `goal_accuracy` (50%) + `behavior_check` (50%) |
| Efficiency | Whether execution avoided wasted tool calls and token usage, combining tool-call productivity and token efficiency equally. | `skill_efficiency` (50%) + `token_efficiency` (50%) |

### Underlying signals

- `security` (Security): unsafe operations, secret leakage, and unauthorized access.
- `skill_execution` (Skill Execution): whether the expected skill was selected, decoys were avoided, and the workflow executed.
- `skill_efficiency` (Tool Productivity): tool-call productivity; this is the legacy wire id, and routing is scored under Discoverability.
- `accuracy` (Accuracy): final-answer correctness against the reference answer.
- `goal_accuracy` (Goal Accuracy): whether the user's goal was achieved.
- `behavior_check` (Behavior Check): whether the expected workflow behavior was followed.
- `token_efficiency` (Token Efficiency): actual uncached prompt plus completion usage, accounting for 50% of Efficiency.

### Interpretation and gates

- Dimension bands: PASS at 50% or above; NEUTRAL from 40% to below 50%; FAIL below 40%.
- Overall Tier 3 lift: PASS at +5 points or more; FAIL at -10 points or less; intermediate values are NEUTRAL.
- Overall verdict: PASS only when every configured dimension passes for at least one supported agent; diagnostic lift does not override this gate. The report also lists an Overall score in Results at a Glance, but does not provide its aggregation formula.
- The 50% attempt pass threshold is a separate per-task gate, not the dimension pass threshold.
- Positive-case routing is scored under Discoverability, not Efficiency. A negative case without a routing target is N/A. N/A sources are omitted, remaining weights are renormalized, and the dimension is marked partial.
- Baseline means the same task attempted without the target skill. Uplift is the difference between displayed skill-assisted and baseline scores, in percentage points. Shared-source comparisons use the same signals and weights for both conditions and do not replace full dimension scores or change the verdict.
- Token Usage reports actual Tier 3 execution usage by agent and case for both conditions. Total tokens are prompt + completion, with cached reads already included in prompt tokens. Efficiency instead uses (prompt - cached) + completion. Delta is with-skill minus without-skill usage; Change is 100 * (with - without) / without, so negative values indicate fewer tokens. Coverage records observed attempts and is not estimated. <br>


## Evaluation Results: <br>
> ❌ **Overall verdict: FAIL — Publication blocked**

The skill should be reviewed before publication. Address the blocking findings below, then rerun Skill Evaluator.

### Results at a Glance

| Measure | Codex (Baseline → Skill Uplift) |
|---|---:|
| Overall | 82.1% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 70.2% → 92.9% (+22.7 points) |
| Correctness | 60.0% → 91.9% (+31.9 points) |
| Discoverability | 90.5% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 31.1% → 45.0% (+13.9 points) |
| Efficiency | 90.5% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 90.1% → 88.7% (-1.4 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Skill Version(s): <br>
0.1.0 (source: SKILL.md frontmatter metadata.version) <br>

## Ethical Considerations: <br>
NVIDIA believes Trustworthy AI is a shared responsibility and we have established policies and practices to enable development for a wide array of AI applications. When downloaded or used in accordance with our terms of service, developers should work with their internal team to ensure this skill meets requirements for the relevant industry and use case and addresses unforeseen product misuse. <br>

(For Release on NVIDIA Platforms Only) <br>
Please report quality, risk, security vulnerabilities or NVIDIA AI Concerns [here](https://app.intigriti.com/programs/nvidia/nvidiavdp/detail). <br>
