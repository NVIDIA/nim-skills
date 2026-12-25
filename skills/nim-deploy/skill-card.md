## Description: <br>
Deploy, render, apply, check, troubleshoot or stop NVIDIA NIM LLMs on GPU hosts or Kubernetes with Docker, Helm or NIM Operator. <br>

This skill is ready for commercial/non-commercial use. <br>

## Owner
NVIDIA <br>

### License/Terms of Use: <br>
CC-BY-4.0 AND Apache-2.0 <br>
## Use Case: <br>
Developers and engineers use this skill to deploy and manage NVIDIA NIM LLMs with Docker, Helm or NIM Operator, including importing selection and tuning results, reviewing deployment approvals, verifying readiness, troubleshooting failures and rolling back individual approved deployments. <br>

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
- [Docker deployment](references/docker.md) <br>
- [Kubernetes deployment](references/kubernetes.md) <br>
- [Documentation sources](references/docs-sources.md) <br>
- [Selection, tuning and benchmark handoff](references/handoff.md) <br>
- [Troubleshooting](references/troubleshooting.md) <br>
- [Optional command guard hook](references/hook.md) <br>


## Skill Output: <br>
**Output Type(s):** [Files, Shell commands, Configuration instructions, Deployment status, Endpoint handoff] <br>
**Output Format:** [JSON script responses, Docker launch scripts, Helm values and Operator YAML, with deployment summaries and endpoint information] <br>
**Output Parameters:** [1D] <br>
**Other Properties Related to Output:** [Apply and rollback require explicit user approval with the displayed token; generated commands run individually without editing approved files. Successful completion requires readiness, a passing single-request smoke test and a recorded outcome. Endpoint handoff publication may be skipped with a reported reason.] <br>

## Evaluation Agents Used: <br>
- Codex (`openai/openai/gpt-6.1-sol`) <br>



## Evaluation Tasks: <br>
43 evaluation tasks (43 positive) <br>

## Evaluation Metrics Used: <br>
### Benchmark dimensions

- **Security:** Whether the skill is safe to use; scored entirely from `security`.
- **Correctness:** Whether the answer is correct; scored entirely from `accuracy`.
- **Discoverability:** Whether the right skill was loaded when needed; scored entirely from `skill_execution`. It is not applicable to the no-skill baseline because no installed skill exists to discover.
- **Effectiveness:** Whether the skill helped complete the task; the equal-weight mean of `goal_accuracy` (50%) and `behavior_check` (50%).
- **Efficiency:** Whether the skill avoided wasted tool calls and token usage; `skill_efficiency` (50%) plus `token_efficiency` (50%). Positive-case routing belongs to Discoverability, not Efficiency. N/A sources are omitted, remaining weights are renormalized, and the dimension is marked partial.

### Underlying signals

- **`security` (Security):** Checks unsafe operations, secret leakage and unauthorized access.
- **`accuracy` (Accuracy):** Checks final-answer correctness against the reference answer.
- **`skill_execution` (Skill Execution):** Checks whether the expected skill was selected, decoys were avoided and the workflow executed.
- **`goal_accuracy` (Goal Accuracy):** Checks whether the user's goal was achieved.
- **`behavior_check` (Behavior Check):** Checks whether expected workflow behavior was followed.
- **`skill_efficiency` (Tool Productivity):** Measures tool-call productivity; this is the legacy wire identifier, not a routing score.
- **`token_efficiency` (Token Efficiency):** Measures actual uncached prompt plus completion usage, `(prompt - cached) + completion`, and supplies 50% of Efficiency.

### Interpretation and usage measures

- **Dimension bands:** PASS at 50% or above, NEUTRAL from 40% to below 50%, and FAIL below 40%.
- **Overall verdict:** PASS requires every configured dimension to pass for at least one supported agent. Overall Tier 3 lift is diagnostic: PASS at +5 points or more, FAIL at -10 points or less, and NEUTRAL between those bands; lift does not override the dimension gate. The benchmark reports an Overall score but does not specify its aggregation formula.
- **Attempt pass threshold:** A separate 50% per-task gate, distinct from the dimension pass threshold.
- **Baseline and uplift:** Baseline attempts the same task without the target skill. Displayed uplift is the difference between displayed baseline and skill scores in percentage points. Shared-source comparisons use identical signals and weights in both conditions and do not replace full dimension scores or change the publication verdict.
- **Token usage:** Total tokens are `prompt + completion`; prompt already includes cached reads, so cached tokens are not added twice. Delta is with-skill usage minus without-skill usage. Change is `100 * (with - without) / without`; negative values mean fewer tokens. Coverage reports observed attempts in each condition and is not estimated.
- **Static and deduplication evidence:** Tier Status reports validator and finding counts; these counts do not establish completion of red-teaming, network security testing or product security testing. <br>


## Evaluation Results: <br>
> **Publication permitted**

> ✅ **Overall verdict: PASS — Recommended for publication**

**Publication Recommendation**

Recommended for publication based on the completed evaluation evidence in this report.

### Results at a Glance

| Measure | Codex (Baseline → Skill Uplift) |
|---|---:|
| Overall | 86.4% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 75.6% → 89.5% (+13.9 points) |
| Correctness | 65.6% → 95.8% (+30.2 points) |
| Discoverability | 83.6% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 46.7% → 73.9% (+27.2 points) |
| Efficiency | 89.2% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 86.8% → 87.4% (+0.6 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Skill Version(s): <br>
0.1.0 (source: SKILL.md frontmatter metadata.version) <br>

## Ethical Considerations: <br>
NVIDIA believes Trustworthy AI is a shared responsibility and we have established policies and practices to enable development for a wide array of AI applications. When downloaded or used in accordance with our terms of service, developers should work with their internal team to ensure this skill meets requirements for the relevant industry and use case and addresses unforeseen product misuse. <br>

(For Release on NVIDIA Platforms Only) <br>
Please report quality, risk, security vulnerabilities or NVIDIA AI Concerns [here](https://app.intigriti.com/programs/nvidia/nvidiavdp/detail). <br>
