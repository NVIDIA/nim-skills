## Description: <br>
Deploy, render, apply, check, troubleshoot or stop NVIDIA NIM LLMs on GPU hosts or Kubernetes with Docker, Helm or NIM Operator. <br>

This skill is ready for commercial/non-commercial use. <br>

## Owner
NVIDIA <br>

### License/Terms of Use: <br>
CC-BY-4.0 AND Apache 2.0 <br>
## Use Case: <br>
Developers and engineers use this skill to deploy and manage NVIDIA NIM LLMs on GPU hosts or Kubernetes, including rendering deployment artifacts, validating inputs, obtaining explicit user approval, checking readiness, troubleshooting failures, and rolling back individual deployments. It also accepts nim-select and nim-tune handoffs and records verified endpoints for subsequent benchmarking. <br>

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
- [Deployment documentation sources](references/docs-sources.md) <br>
- [Selection, tuning, and benchmark handoffs](references/handoff.md) <br>
- [Troubleshooting](references/troubleshooting.md) <br>
- [Optional command guard hook](references/hook.md) <br>
- [Skill benchmark](BENCHMARK.md) <br>


## Skill Output: <br>
**Output Type(s):** [Shell commands, Files, Configuration instructions, Analysis] <br>
**Output Format:** [JSON command responses, Docker launch shell scripts, Helm values and NIM Operator YAML files, and deployment status and endpoint information] <br>
**Output Parameters:** [1D] <br>
**Other Properties Related to Output:** [Records run state, approval summaries and tokens, readiness and single-request smoke-test results, and endpoint handoff information when publication succeeds; otherwise reports the endpoint-file skip reason. Secret values are prohibited in commands, files, and run records.] <br>

## Evaluation Agents Used: <br>
- Codex (`openai/openai/gpt-6.1-sol`) <br>



## Evaluation Tasks: <br>
43 evaluation tasks (43 positive) <br>

## Evaluation Metrics Used: <br>
### Reported benchmark dimensions

- **Security:** Is it safe to use? Scored entirely from `security` (100%).
- **Correctness:** Is the answer correct? Scored entirely from `accuracy` (100%).
- **Discoverability:** Was the right skill loaded when needed? Scored entirely from `skill_execution` (100%). Discoverability is not applicable to the no-skill baseline because there is no installed skill to discover.
- **Effectiveness:** Did the skill help complete the task? Equal-weight mean of goal completion (`goal_accuracy`, 50%) and expected workflow adherence (`behavior_check`, 50%).
- **Efficiency:** Did it avoid wasted tool calls and token usage? Equal-weight mean of tool-call productivity (`skill_efficiency`, 50%) and `token_efficiency` (50%). Positive-case skill routing is scored under Discoverability, not Efficiency; a negative case without a routing target is N/A. N/A sources are omitted, remaining weights are renormalized, and the dimension is marked partial.

### Underlying evaluation signals

- `security` (Security): checks unsafe operations, secret leakage, and unauthorized access.
- `skill_execution` (Skill Execution): checks whether the expected skill was selected, decoys were avoided, and the workflow executed.
- `skill_efficiency` (Tool Productivity): measures tool-call productivity; this is the legacy wire ID, and routing is scored under Discoverability.
- `accuracy` (Accuracy): checks final-answer correctness against the reference answer.
- `goal_accuracy` (Goal Accuracy): checks whether the user's goal was achieved.
- `behavior_check` (Behavior Check): checks whether the expected workflow behavior was followed.
- `token_efficiency` (Token Efficiency): uses actual uncached prompt plus completion usage, `(prompt - cached) + completion`, and contributes 50% of Efficiency.

### Scoring and comparison definitions

Dimension bands are PASS at 50% or above, NEUTRAL from 40% to below 50%, and FAIL below 40%. Overall Tier 3 lift is PASS at +5 points or more, FAIL at -10 points or less, and NEUTRAL between those bands. The overall verdict is PASS only when every configured dimension passes for at least one supported agent; lift is diagnostic and does not override this gate. The separate per-task attempt pass threshold is 50%.

Baseline means the same task attempted without the target skill. Scores are rounded to one decimal, with additional precision for threshold-adjacent values so the displayed band matches the verdict. Uplift is derived from displayed scores and expressed in percentage points. Shared-source comparisons use the same signals and weights in both conditions; they do not replace full dimension scores or change the publication verdict. Only Token Efficiency is comparable in the Efficiency comparison because the full dimension scores use different evaluator sources.

Token Usage reports actual Tier 3 execution usage for every observed agent/case pair in both conditions. Total tokens are `prompt + completion`; prompt tokens include cached reads, so cached tokens are not added twice. Delta is with-skill usage minus without-skill usage. Change is `100 * (with - without) / without`; negative means fewer tokens. Coverage records observed attempts and is never estimated; N/A comparisons include their reason in the coverage column. <br>


## Evaluation Results: <br>
> ✅ **Overall verdict: PASS — Recommended for publication**

**Publication Recommendation**

Recommended for publication based on the completed evaluation evidence in this report.

### Results at a Glance

| Measure | Codex (Baseline → Skill Uplift) |
|---|---:|
| Overall | 84.6% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 68.6% → 89.5% (+20.9 points) |
| Correctness | 65.6% → 92.6% (+27.0 points) |
| Discoverability | 85.0% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 47.3% → 66.8% (+19.5 points) |
| Efficiency | 89.3% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 87.1% → 87.1% (±0.0 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Skill Version(s): <br>
0.1.0 (source: SKILL.md frontmatter metadata.version) <br>

## Ethical Considerations: <br>
NVIDIA believes Trustworthy AI is a shared responsibility and we have established policies and practices to enable development for a wide array of AI applications. When downloaded or used in accordance with our terms of service, developers should work with their internal team to ensure this skill meets requirements for the relevant industry and use case and addresses unforeseen product misuse. <br>

(For Release on NVIDIA Platforms Only) <br>
Please report quality, risk, security vulnerabilities or NVIDIA AI Concerns [here](https://app.intigriti.com/programs/nvidia/nvidiavdp/detail). <br>
