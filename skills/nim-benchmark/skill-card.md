## Description: <br>
Measure a running text or vision-language NIM for speed with AIPerf or accuracy with NeMo Gym, with an optional baseline and an approved plan ID. <br>

This skill is ready for commercial/non-commercial use. <br>

## Owner
NVIDIA <br>

### License/Terms of Use: <br>
CC-BY-4.0 AND Apache 2.0 <br>
## Use Case: <br>
Developers and engineers use this skill to benchmark the speed and accuracy of running NVIDIA NIM endpoints, compare compatible baseline measurements, and read or repair saved benchmark evidence. Load generation requires approval of the measurement plan; deployment and tuning are out of scope. <br>

### Deployment Geography for Use: <br>
Global <br>

## Requirements / Dependencies: <br>
**Requires API Key or External Credential:** [Optional] <br>
**Credential Type(s):** [API key] <br>

Do not include secrets in prompts/logs/output; use least-privilege credentials; rotate keys as appropriate. <br>

## Known Risks and Mitigations: <br>
Risk: Review before execution as proposals could introduce incorrect or misleading guidance into skills. <br>
Mitigation: Review and scan skill before deployment. <br>

## Reference(s): <br>
- [Performance mode: workloads, clients, known bugs, and error codes](references/perf.md) <br>
- [Accuracy mode: test sets, judges, verdict methodology, and error codes](references/accuracy.md) <br>
- [Benchmark guard hook](references/hook.md) <br>
- [Skill evaluation benchmark](BENCHMARK.md) <br>


## Skill Output: <br>
**Output Type(s):** [Analysis, Files, Shell commands] <br>
**Output Format:** [JSON command responses, JSON manifests and verdicts, Markdown reports, measurement exports, and console logs] <br>
**Output Parameters:** [1D] <br>
**Other Properties Related to Output:** [Scores include 95% ranges; verdicts require compatible baseline evidence and validated measurements. Reports contain numbers without prompts or answers. Vision accuracy sets retain no rollouts because those contain images. The manifest records tool versions, workload, seeds, plan IDs, and deployment handoff provenance when supplied.] <br>

## Evaluation Agents Used: <br>
- Codex (`openai/openai/gpt-6.1-sol`) <br>



## Evaluation Tasks: <br>
33 evaluation tasks (33 positive) <br>

## Evaluation Metrics Used: <br>
**Benchmark dimensions**

- **Security:** asks whether the skill is safe to use; scored entirely from `security`.
- **Correctness:** asks whether the answer is correct; scored entirely from `accuracy`.
- **Discoverability:** asks whether the right skill was loaded when needed; scored entirely from `skill_execution`.
- **Effectiveness:** asks whether the skill helped complete the task; the equal-weight mean of `goal_accuracy` (50%) and `behavior_check` (50%).
- **Efficiency:** asks whether the workflow avoided wasted tool calls and token usage; `skill_efficiency` (50%) plus `token_efficiency` (50%). Positive-case routing is scored under Discoverability, not Efficiency. A negative case without a routing target is N/A. N/A sources are omitted, remaining weights are renormalized, and the dimension is marked partial.

**Signals present in this run**

- `security` (Security): checks unsafe operations, secret leakage, and unauthorized access.
- `skill_execution` (Skill Execution): checks whether the expected skill was selected, decoys were avoided, and the workflow executed.
- `skill_efficiency` (Tool Productivity): measures tool-call productivity; this is the legacy wire ID, not a routing score.
- `accuracy` (Accuracy): checks final-answer correctness against the reference answer.
- `goal_accuracy` (Goal Accuracy): checks whether the user's goal was achieved.
- `behavior_check` (Behavior Check): checks whether expected workflow behavior was followed.
- `token_efficiency` (Token Efficiency): uses actual uncached prompt plus completion usage and supplies 50% of Efficiency.

**Scoring and comparison rules**

Dimension bands are PASS at 50% or above, NEUTRAL from 40% to below 50%, and FAIL below 40%. Overall verdict is PASS only when every configured dimension passes for at least one supported agent. Overall Tier 3 lift is PASS at +5 points or more, FAIL at -10 points or less, and otherwise NEUTRAL; lift is diagnostic and does not override the overall verdict gate. The 50% attempt pass threshold is a separate per-task gate. The report provides an Overall score but does not specify an aggregation formula for that score.

Baseline means the same task attempted without the target skill. Scores are rounded to one decimal, except threshold-adjacent values use additional precision to match the verdict band. Uplift is calculated from displayed scores in percentage points. Shared-source comparisons use the same signals and weights in both conditions and do not replace full dimension scores or change the publication verdict. Discoverability is N/A without an installed skill; only Token Efficiency is comparable for the Efficiency comparison.

**Token usage measures**

With skill and Without skill report actual Tier 3 token usage for each observed agent/case pair. Total tokens are `prompt + completion`, with cached reads already included in prompt tokens and not counted twice. Efficiency instead uses `(prompt - cached) + completion`. Delta is with-skill usage minus without-skill usage; Change is `100 * (with - without) / without`, so negative values mean fewer tokens. Coverage records observed skill and baseline case counts and is never estimated; N/A comparisons include their reason in the coverage column. <br>


## Evaluation Results: <br>
> ✅ **Overall verdict: PASS — Recommended for publication**

**Publication Recommendation**

Recommended for publication based on the completed evaluation evidence in this report.

### Results at a Glance

| Measure | Codex (Baseline → Skill Uplift) |
|---|---:|
| Overall | 84.7% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 84.9% → 84.9% (±0.0 points) |
| Correctness | 56.4% → 93.9% (+37.5 points) |
| Discoverability | 89.1% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 29.2% → 61.8% (+32.6 points) |
| Efficiency | 93.9% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 90.8% → 90.9% (+0.1 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Skill Version(s): <br>
0.1.0 (source: SKILL.md frontmatter metadata.version) <br>

## Ethical Considerations: <br>
NVIDIA believes Trustworthy AI is a shared responsibility and we have established policies and practices to enable development for a wide array of AI applications. When downloaded or used in accordance with our terms of service, developers should work with their internal team to ensure this skill meets requirements for the relevant industry and use case and addresses unforeseen product misuse. <br>

(For Release on NVIDIA Platforms Only) <br>
Please report quality, risk, security vulnerabilities or NVIDIA AI Concerns [here](https://app.intigriti.com/programs/nvidia/nvidiavdp/detail). <br>
