## Description: <br>
Measure a running text, vision-language, embedding, reranking or BioNeMo NIM for speed (AIPerf, or a small client for BioNeMo) and for accuracy or quality (NeMo Gym, or native suites), with an optional baseline and an approved plan ID. <br>

This skill is ready for commercial/non-commercial use. <br>

## Owner
NVIDIA <br>

### License/Terms of Use: <br>
CC-BY-4.0 AND Apache 2.0 <br>
## Use Case: <br>
Developers and engineers use this skill to benchmark running text, vision-language, embedding, reranking and BioNeMo NIM endpoints for latency, throughput, and accuracy or quality, and to read, compare, or repair saved benchmark evidence. Measurements require approval of the generated plan; deployment and tuning are outside scope. <br>

### Deployment Geography for Use: <br>
Global <br>

## Requirements / Dependencies: <br>
**Requires API Key or External Credential:** [Optional] <br>
**Credential Type(s):** [API key] <br>

Do not include secrets in prompts/logs/output; use least-privilege credentials; rotate keys as appropriate. <br>

## Known Risks and Mitigations: <br>
Risk: Review before execution as proposals could introduce incorrect or misleading guidance into skills. <br>
Mitigation: Review and scan skill before deployment. <br>
Risk: The native suites and the BioNeMo load run in the skill's own process on the user's machine, not in Docker, so their requests leave from that machine. <br>
Mitigation: No load is sent before the user approves the plan, which shows the endpoint and the number of requests or items; no prompt, answer, vector, image or structure is saved. <br>

## Reference(s): <br>
- [Performance mode](references/perf.md) <br>
- [Accuracy mode](references/accuracy.md) <br>
- [Benchmark guard hook](references/hook.md) <br>
- [Skill benchmark](BENCHMARK.md) <br>


## Skill Output: <br>
**Output Type(s):** [Analysis, Files] <br>
**Output Format:** [JSON script responses and saved manifests, metrics, scores, comparisons, and Markdown reports; tool exports and console logs] <br>
**Output Parameters:** [1D] <br>
**Other Properties Related to Output:** [Reported scores include 95% ranges. Verdicts require a valid, compatible baseline and counted measurements; otherwise the report gives numbers without a verdict. Reports contain no prompts or answers. Vision accuracy sets retain no rollouts because they contain images. The workflow requires that no client started by the run remain running.] <br>

## Evaluation Agents Used: <br>
- Codex (`openai/openai/gpt-6.1-sol`) <br>



## Evaluation Tasks: <br>
42 evaluation tasks (42 positive) <br>

## Evaluation Metrics Used: <br>
### Measured dimensions

| Dimension | Definition | Scored signals |
|---|---|---|
| Security | Whether the skill is safe to use. | `security` (100%) |
| Correctness | Whether the answer is correct. | `accuracy` (100%) |
| Discoverability | Whether the right skill was loaded when needed. | `skill_execution` (100%) |
| Effectiveness | Whether the skill helped complete the task, combining goal completion and expected workflow adherence equally. | `goal_accuracy` (50%) + `behavior_check` (50%) |
| Efficiency | Whether the skill avoided wasted tool calls and token usage, combining tool-call productivity and token efficiency equally. | `skill_efficiency` (50%) + `token_efficiency` (50%) |

### Underlying signals

- `security` (Security): checks unsafe operations, secret leakage, and unauthorized access.
- `skill_execution` (Skill Execution): checks whether the expected skill was selected, decoys were avoided, and the workflow executed.
- `skill_efficiency` (Tool Productivity): measures tool-call productivity; this is the legacy wire identifier, and routing is scored under Discoverability instead.
- `accuracy` (Accuracy): checks final-answer correctness against the reference answer.
- `goal_accuracy` (Goal Accuracy): checks whether the user's goal was achieved.
- `behavior_check` (Behavior Check): checks whether the expected workflow behavior was followed.
- `token_efficiency` (Token Efficiency): uses actual uncached prompt plus completion usage and supplies 50% of Efficiency.

### Scoring and interpretation

Dimension bands are PASS at 50% or above, NEUTRAL from 40% to below 50%, and FAIL below 40%. Overall Tier 3 lift is PASS at +5 points or more and FAIL at -10 points or less; intermediate values are NEUTRAL. The Overall verdict is PASS only when every configured dimension passes for at least one supported agent; lift is diagnostic and does not override this gate. The 50% attempt pass threshold is a separate per-task gate. No separate formula for the displayed Overall percentage is specified.

Positive-case routing is scored under Discoverability, not Efficiency. A negative case without a routing target is N/A. N/A sources are omitted, remaining weights are renormalized, and the dimension is marked partial.

Baseline means the same task attempted without the target skill. Scores are rounded to one decimal, except threshold-adjacent values use additional precision so the displayed band matches the verdict. Uplift is derived from displayed scores and expressed in percentage points. Shared-source comparisons use the same signals and weights in both conditions; they do not replace full dimension scores or change the publication verdict. Only Token Efficiency is comparable in the reported Efficiency comparison because full dimension scores use different evaluator sources.

Token Usage totals are prompt + completion; prompt includes cached reads, so cached tokens are not added twice. Efficiency instead uses (prompt - cached) + completion. Token Delta is with-skill minus without-skill usage; Change is 100 × (with - without) / without, with negative values indicating fewer tokens. Coverage records observed agent/case pairs for both conditions and is never estimated. <br>


## Evaluation Results: <br>
> ✅ **Overall verdict: PASS — Recommended for publication**

**Publication Recommendation**

Recommended for publication based on the completed evaluation evidence in this report.

### Results at a Glance

| Measure | Codex (Baseline → Skill Uplift) |
|---|---:|
| Overall | 82.9% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 82.1% → 86.9% (+4.8 points) |
| Correctness | 57.1% → 92.4% (+35.3 points) |
| Discoverability | 88.0% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 24.5% → 54.9% (+30.4 points) |
| Efficiency | 92.4% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 90.3% → 90.6% (+0.3 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Skill Version(s): <br>
0.1.0 (source: SKILL.md frontmatter metadata.version) <br>

## Ethical Considerations: <br>
NVIDIA believes Trustworthy AI is a shared responsibility and we have established policies and practices to enable development for a wide array of AI applications. When downloaded or used in accordance with our terms of service, developers should work with their internal team to ensure this skill meets requirements for the relevant industry and use case and addresses unforeseen product misuse. <br>

(For Release on NVIDIA Platforms Only) <br>
Please report quality, risk, security vulnerabilities or NVIDIA AI Concerns [here](https://app.intigriti.com/programs/nvidia/nvidiavdp/detail). <br>
