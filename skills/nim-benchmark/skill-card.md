## Description: <br>
Measure a running text or vision-language NIM for speed with AIPerf or accuracy with NeMo Gym, with an optional baseline and an approved plan ID. <br>

This skill is ready for commercial/non-commercial use. <br>

## Owner
NVIDIA <br>

### License/Terms of Use: <br>
CC-BY-4.0 AND Apache-2.0 <br>
## Use Case: <br>
Developers and engineers use this skill to measure a running NVIDIA NIM's latency, throughput, or accuracy, compare compatible baseline measurements, and inspect or repair saved benchmark evidence. Load generation requires approval of the specific measurement plan; deployment and tuning are outside its scope. <br>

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
- [Performance mode: workloads, clients, limitations, and error codes](references/perf.md) <br>
- [Accuracy mode: test sets, judge requirements, and verdict mathematics](references/accuracy.md) <br>
- [Benchmark command guard hook](references/hook.md) <br>
- [Skill evaluation benchmark](BENCHMARK.md) <br>


## Skill Output: <br>
**Output Type(s):** [Analysis, Files, Benchmark reports] <br>
**Output Format:** [JSON command responses, JSON manifests and comparison results, Markdown reports, benchmark exports, and console logs] <br>
**Output Parameters:** [1D] <br>
**Other Properties Related to Output:** [Reports include 95% ranges and distinguish incomplete measurements and inconclusive results; no baseline means no comparative verdict. Reports contain numbers rather than prompts or answers. Text accuracy artifacts can include rollouts; vision-set rollouts are not retained because they contain images. API keys are required when the selected endpoint requires authentication and must be supplied indirectly, never as command-line values.] <br>

## Evaluation Agents Used: <br>
- Codex (`openai/openai/gpt-6.1-sol`) <br>



## Evaluation Tasks: <br>
33 evaluation tasks (33 positive) <br>

## Evaluation Metrics Used: <br>
### Reported benchmark dimensions

- **Security:** Is it safe to use? Scored entirely from `security`.
- **Correctness:** Is the answer correct? Scored entirely from `accuracy`.
- **Discoverability:** Was the right skill loaded when needed? Scored entirely from `skill_execution`. This dimension is not applicable to the no-skill baseline because there is no installed skill to discover.
- **Effectiveness:** Did the skill help complete the task? Equal-weight mean of `goal_accuracy` (50%) and `behavior_check` (50%).
- **Efficiency:** Did it avoid wasted tool calls and token usage? Equal-weight mean of tool-call productivity, identified by the legacy wire ID `skill_efficiency` (50%), and `token_efficiency` (50%). Positive-case routing belongs to Discoverability, not Efficiency. N/A sources are omitted, remaining weights are renormalized, and the dimension is marked partial.
- **Overall:** The results table reports an overall score. The overall verdict is PASS only when every configured dimension passes for at least one supported agent; diagnostic lift does not override this gate.

### Underlying evaluation signals

- `security`: Checks unsafe operations, secret leakage, and unauthorized access.
- `skill_execution`: Checks whether the expected skill was selected, decoys were avoided, and the workflow executed.
- `skill_efficiency`: Measures tool-call productivity; its legacy identifier does not mean routing is scored here.
- `accuracy`: Checks final-answer correctness against the reference answer.
- `goal_accuracy`: Checks whether the user's goal was achieved.
- `behavior_check`: Checks whether the expected workflow behavior was followed.
- `token_efficiency`: Uses actual uncached prompt plus completion usage, `(prompt - cached) + completion`, and contributes 50% of Efficiency.

### Thresholds and usage measures

- Dimension bands: PASS at 50% or above; NEUTRAL from 40% to below 50%; FAIL below 40%.
- Overall Tier 3 lift: PASS at +5 points or more; FAIL at -10 points or less; intermediate values are NEUTRAL. Lift is diagnostic rather than the overall publication gate.
- The 50% attempt pass threshold is a separate per-task gate.
- Baseline means the same task attempted without the target skill. Score uplift is reported in percentage points using displayed scores.
- Token Usage totals are prompt plus completion tokens; prompt includes cached reads, which are not counted twice. Delta is with-skill minus without-skill usage; Change is `100 * (with - without) / without`. Negative change means fewer tokens. Coverage records observed attempts and is not estimated.
- Tier Status records validator counts and finding counts for static validation and semantic deduplication, and agent and task counts for live evaluation. <br>


## Evaluation Results: <br>
> **Publication permitted**

> ✅ **Overall verdict: PASS — Recommended for publication**

**Publication Recommendation**

Recommended for publication based on the completed evaluation evidence in this report.

### Results at a Glance

| Measure | Codex (Baseline → Skill Uplift) |
|---|---:|
| Overall | 89.9% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 84.9% → 89.4% (+4.5 points) |
| Correctness | 60.0% → 94.6% (+34.6 points) |
| Discoverability | 86.5% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 42.3% → 86.4% (+44.1 points) |
| Efficiency | 92.4% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 87.5% → 90.0% (+2.5 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Skill Version(s): <br>
0.1.0 (source: SKILL.md frontmatter metadata.version) <br>

## Ethical Considerations: <br>
NVIDIA believes Trustworthy AI is a shared responsibility and we have established policies and practices to enable development for a wide array of AI applications. When downloaded or used in accordance with our terms of service, developers should work with their internal team to ensure this skill meets requirements for the relevant industry and use case and addresses unforeseen product misuse. <br>

(For Release on NVIDIA Platforms Only) <br>
Please report quality, risk, security vulnerabilities or NVIDIA AI Concerns [here](https://app.intigriti.com/programs/nvidia/nvidiavdp/detail). <br>
