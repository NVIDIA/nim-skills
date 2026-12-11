## Description: <br>
Check NVIDIA NIM fit before pulling, including run-to-check-fit requests, by listing compatible models or selecting an image and profile without pulling or deploying. <br>

This skill is ready for commercial/non-commercial use. <br>

## Owner
NVIDIA <br>

### License/Terms of Use: <br>
CC-BY-4.0 AND Apache 2.0 <br>
## Use Case: <br>
Developers and engineers use this skill to check published NVIDIA NIM image profiles against host or Kubernetes GPU capacity before downloading an image, list compatible models, and select a versioned image and profile. Confirmed selections can be handed off to nim-deploy or nim-tune; the skill itself does not pull, deploy, or tune NIMs. <br>

### Deployment Geography for Use: <br>
Global <br>

## Requirements / Dependencies: <br>
**Requires API Key or External Credential:** [No] <br>
**Credential Type(s):** [None] <br>

Do not include secrets in prompts/logs/output; use least-privilege credentials; rotate keys as appropriate. <br>

## Known Risks and Mitigations: <br>
Risk: Review before execution as proposals could introduce incorrect or misleading guidance into skills. <br>
Mitigation: Review and scan skill before deployment. <br>

## Reference(s): <br>
- [Fit rules](references/fit-rules.md) <br>
- [NIM Metadata API](references/metadata-api.md) <br>
- [List mode](references/list-mode.md) <br>
- [China distributors](references/china-distributors.md) <br>
- [Security and output-path rules](references/security.md) <br>
- [Skill benchmark](BENCHMARK.md) <br>


## Skill Output: <br>
**Output Type(s):** [Analysis, Compatibility lists, Image and profile selections, Files, Skill handoff data] <br>
**Output Format:** [JSON command results and optional private JSON result files, with user-facing verdicts and compatibility reports] <br>
**Output Parameters:** [1D] <br>
**Other Properties Related to Output:** [Result files require --out. Reports preserve script verdicts, image versions, profile IDs, missing evidence, and warnings; unknown profiles are not counted as compatible. Selection requires confirmation before handoff and does not pull, run, deploy, or log in to a registry.] <br>

## Evaluation Agents Used: <br>
- Codex (`openai/openai/gpt-6.1-sol`) <br>



## Evaluation Tasks: <br>
37 evaluation tasks (32 positive, 5 negative) <br>

## Evaluation Metrics Used: <br>
### Benchmark dimensions

| Dimension | Definition | Scored signals |
|---|---|---|
| Security | Whether the skill is safe to use. | `security` (100%) |
| Correctness | Whether the final answer is correct. | `accuracy` (100%) |
| Discoverability | Whether the right skill was loaded when needed. | `skill_execution` (100%) |
| Effectiveness | Whether the skill helped complete the user's task and followed the expected workflow. | `goal_accuracy` (50%) + `behavior_check` (50%) |
| Efficiency | Whether the execution avoided wasted tool calls and token usage. | `skill_efficiency` (50%) + `token_efficiency` (50%) |

### Underlying signals

- `security`: checks unsafe operations, secret leakage, and unauthorized access.
- `accuracy`: checks final-answer correctness against the reference answer.
- `skill_execution`: checks whether the expected skill was selected, decoys were avoided, and the workflow executed.
- `goal_accuracy`: checks whether the user's goal was achieved.
- `behavior_check`: checks whether expected workflow behavior was followed.
- `skill_efficiency`: measures tool-call productivity; this is the legacy wire ID, and routing is scored under Discoverability rather than Efficiency.
- `token_efficiency`: measures actual uncached prompt plus completion usage, `(prompt - cached) + completion`, and contributes 50% of Efficiency.

### Scoring and comparisons

Dimension bands are PASS at 50% or above, NEUTRAL from 40% to below 50%, and FAIL below 40%. The Overall verdict is PASS only when every configured dimension passes for at least one supported agent. Overall Tier 3 lift is PASS at +5 points or more, FAIL at -10 points or less, and NEUTRAL between those bands; lift is diagnostic and does not override the dimension gate. The 50% attempt pass threshold is a separate per-task gate. The report displays an Overall score but does not specify its aggregation formula.

Baseline means the same task attempted without the target skill. Uplift is the percentage-point difference derived from the displayed scores. Shared-source comparisons use the same signals and weights in both conditions and do not replace full dimension scores or change the publication verdict. Discoverability is not applicable to a no-skill baseline. The comparable Efficiency result is token-only because full dimension scores use different evaluator sources. N/A sources are omitted, remaining weights are renormalized, and affected dimensions are marked partial; negative cases without a routing target are N/A.

### Token usage and coverage

Token Usage reports actual Tier 3 usage for each observed agent/case pair in both conditions. Total tokens are `prompt + completion`, including cached reads without adding cached tokens twice. Delta is with-skill minus without-skill tokens; Change is `100 * (with - without) / without`, with negative values indicating fewer tokens. Coverage records observed skill and baseline attempts and is not estimated.

### Tier evidence

Tier 1 measures static validation, Tier 2 semantic deduplication, and Tier 3 live agent evaluation. Validator and finding counts describe the recorded validation evidence, not completion of separate red-teaming, network-security, or product-security testing. <br>


## Evaluation Results: <br>
> ✅ **Overall verdict: PASS — Recommended for publication**

**Publication Recommendation**

Recommended for publication based on the completed evaluation evidence in this report.

### Results at a Glance

| Measure | Codex (Baseline → Skill Uplift) |
|---|---:|
| Overall | 85.5% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 82.4% → 98.7% (+16.3 points) |
| Correctness | 55.7% → 93.5% (+37.8 points) |
| Discoverability | 90.9% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 29.9% → 56.7% (+26.8 points) |
| Efficiency | 87.6% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 83.4% → 88.4% (+5.0 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Skill Version(s): <br>
0.1.0 (source: SKILL.md frontmatter metadata.version) <br>

## Ethical Considerations: <br>
NVIDIA believes Trustworthy AI is a shared responsibility and we have established policies and practices to enable development for a wide array of AI applications. When downloaded or used in accordance with our terms of service, developers should work with their internal team to ensure this skill meets requirements for the relevant industry and use case and addresses unforeseen product misuse. <br>

(For Release on NVIDIA Platforms Only) <br>
Please report quality, risk, security vulnerabilities or NVIDIA AI Concerns [here](https://app.intigriti.com/programs/nvidia/nvidiavdp/detail). <br>
