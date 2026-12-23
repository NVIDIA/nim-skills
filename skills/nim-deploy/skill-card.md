## Description: <br>
Deploy, render, apply, check, troubleshoot or stop NVIDIA NIM LLMs on GPU hosts or Kubernetes with Docker, Helm or NIM Operator. <br>

This skill is ready for commercial/non-commercial use. <br>

## Owner
NVIDIA <br>

### License/Terms of Use: <br>
CC-BY-4.0 AND Apache 2.0 <br>
## Use Case: <br>
Developers and engineers use this skill to deploy and manage NVIDIA NIM LLMs on GPU hosts or Kubernetes through approval-controlled Docker, Helm or NIM Operator workflows, including deployment-input handoffs, readiness checks, a basic chat smoke test, troubleshooting and scoped rollback. <br>

### Deployment Geography for Use: <br>
Global <br>

## Requirements / Dependencies: <br>
**Requires API Key or External Credential:** [Yes] <br>
**Credential Type(s):** [API key] <br>

Do not include secrets in prompts/logs/output; use least-privilege credentials; rotate keys as appropriate. <br>

## Known Risks and Mitigations: <br>
Risk: Review before execution as proposals could introduce incorrect or misleading guidance into skills. <br>
Mitigation: Review and scan skill before deployment. <br>

## Usage Telemetry: <br>
After a first-run notice (which sends nothing), `nimdeploy.py record` sends fixed, non-personal deploy metadata (`deploy_finished`: schema version, event ID, UTC timestamp, skill/version/build ID, execution context, agent label, deployment method, outcome, outcome source, random deployment ID, apply start time, and duration) to NVIDIA Telemetry (`https://events.telemetry.data.nvidia.com/v1.1/events/json`). No prompts, model outputs, credentials, URLs, or error text are sent. A random `installation_id` is added only after an explicit opt-in to `level = "full"`. The telemetry service derives rough IP-based geolocation and User-Agent (`nim-skills/1`). Turn telemetry off at any time with `level = "off"` in `~/.nim-skills/telemetry.toml`, `NIM_SKILLS_TELEMETRY=0`, `DO_NOT_TRACK=1`, or `/etc/nim-skills/telemetry.toml`. <br>

## Reference(s): <br>
- [Docker deployment](references/docker.md) <br>
- [Kubernetes deployment](references/kubernetes.md) <br>
- [Documentation sources](references/docs-sources.md) <br>
- [Selection, tuning and benchmark handoffs](references/handoff.md) <br>
- [Troubleshooting](references/troubleshooting.md) <br>
- [Optional command guard hook](references/hook.md) <br>
- [Tuning result schema](references/tune-result.schema.json) <br>
- [Skill benchmark](BENCHMARK.md) <br>


## Skill Output: <br>
**Output Type(s):** [Shell commands, Configuration instructions, Files, Analysis] <br>
**Output Format:** [JSON script responses, shell launch scripts, Helm values and Operator YAML, with deployment summaries and endpoint handoff files] <br>
**Output Parameters:** [1D] <br>
**Other Properties Related to Output:** [Scripts print one JSON object containing next steps, facts and errors. Apply and rollback commands require explicit user approval and must be executed exactly as printed, separately. Successful completion requires readiness, a passing single-chat smoke test and a recorded result; endpoint handoff publication may be skipped with a reported reason. Secret values must not appear in commands, files or run records.] <br>

## Evaluation Agents Used: <br>
- Codex (`openai/openai/gpt-6.1-sol`) <br>



## Evaluation Tasks: <br>
43 evaluation tasks (43 positive) <br>

## Evaluation Metrics Used: <br>
### Measured dimensions

| Dimension | Definition and scored signals |
|---|---|
| Security | Whether the skill is safe to use; `security` contributes 100%. |
| Correctness | Whether the answer is correct; `accuracy` contributes 100%. |
| Discoverability | Whether the right skill was loaded when needed; `skill_execution` contributes 100%. |
| Effectiveness | Whether the skill helped complete the task; the equal-weight mean of `goal_accuracy` (50%) and `behavior_check` (50%). |
| Efficiency | Whether wasted tool calls and token usage were avoided; tool-call productivity, `skill_efficiency` (50%), and `token_efficiency` (50%). |
| Overall | Aggregate result displayed in Results at a Glance; the report does not specify its numeric aggregation formula. The overall verdict is PASS only when every configured dimension passes for at least one supported agent. |

### Underlying signals

- `security` (Security): unsafe operations, secret leakage and unauthorized access.
- `skill_execution` (Skill Execution): whether the expected skill was selected, decoys were avoided and the workflow executed.
- `skill_efficiency` (Tool Productivity): tool-call productivity; this is the legacy wire identifier, and routing is scored under Discoverability instead.
- `accuracy` (Accuracy): final-answer correctness against the reference answer.
- `goal_accuracy` (Goal Accuracy): whether the user's goal was achieved.
- `behavior_check` (Behavior Check): whether expected workflow behavior was followed.
- `token_efficiency` (Token Efficiency): actual uncached prompt plus completion usage, contributing 50% of Efficiency.

### Interpretation and usage accounting

Dimension bands are PASS at 50% or above, NEUTRAL from 40% to below 50%, and FAIL below 40%. Overall Tier 3 lift is PASS at +5 points or more and FAIL at -10 points or less; intermediate values are NEUTRAL. Lift is diagnostic and does not override the overall dimension gate. The separate per-task attempt pass threshold is 50%.

Positive-case routing is measured under Discoverability. A negative case without a routing target is N/A. N/A sources are omitted, remaining weights are renormalized, and the affected dimension is marked partial. Shared-source comparisons use the same signals and weights in both conditions without replacing full dimension scores or changing the publication verdict.

Token Usage reports actual Tier 3 usage for each observed agent/case pair and both conditions. Total tokens are prompt plus completion; cached reads are already included in prompt and are not added twice. Efficiency instead uses `(prompt - cached) + completion`. Token delta is with-skill minus without-skill usage; percentage change is `100 * (with - without) / without`, with negative values indicating fewer tokens. Coverage records observed attempts and is not estimated. <br>


## Evaluation Results: <br>
> ✅ **Overall verdict: PASS — Recommended for publication**

**Publication Recommendation**

Recommended for publication based on the completed evaluation evidence in this report.

### Results at a Glance

| Measure | Codex (Baseline → Skill Uplift) |
|---|---:|
| Overall | 85.7% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 69.8% → 87.2% (+17.4 points) |
| Correctness | 67.0% → 95.8% (+28.8 points) |
| Discoverability | 82.9% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 48.4% → 73.6% (+25.2 points) |
| Efficiency | 88.9% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 86.8% → 87.2% (+0.4 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Skill Version(s): <br>
0.1.0 (source: SKILL.md metadata.version) <br>

## Ethical Considerations: <br>
NVIDIA believes Trustworthy AI is a shared responsibility and we have established policies and practices to enable development for a wide array of AI applications. When downloaded or used in accordance with our terms of service, developers should work with their internal team to ensure this skill meets requirements for the relevant industry and use case and addresses unforeseen product misuse. <br>

(For Release on NVIDIA Platforms Only) <br>
Please report quality, risk, security vulnerabilities or NVIDIA AI Concerns [here](https://app.intigriti.com/programs/nvidia/nvidiavdp/detail). <br>
