## Description: <br>
Check NVIDIA NIM fit before pulling, including run-to-check-fit requests. <br>

This skill is ready for commercial/non-commercial use. <br>

## Owner
NVIDIA <br>

### License/Terms of Use: <br>
CC-BY-4.0 AND Apache 2.0 <br>
## Use Case: <br>
Developers and engineers use this skill to check NVIDIA NIM compatibility against host or Kubernetes GPU capacity before pulling an image, list compatible models, and select a versioned image and profile for a user-confirmed handoff to deployment or tuning. <br>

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
- [Profile fit rules and ranking](references/fit-rules.md) <br>
- [NIM Metadata API](references/metadata-api.md) <br>
- [Compatible-model list mode](references/list-mode.md) <br>
- [China NIM distributors](references/china-distributors.md) <br>
- [Security and request boundaries](references/security.md) <br>
- [Skill benchmark](BENCHMARK.md) <br>


## Skill Output: <br>
**Output Type(s):** [Analysis, Compatibility verdicts, Model lists, Files] <br>
**Output Format:** [JSON script results and optional JSON result files, with user-facing reports of compatibility verdicts, model rows, image versions, profiles, and confirmation questions.] <br>
**Output Parameters:** [1D] <br>
**Other Properties Related to Output:** [Result files require --out and private output directories; missing directories are created with 0700 permissions. Unknown compatibility remains unconfirmed. Selection does not pull, run, deploy, or log in to a registry; handoff requires user confirmation.] <br>

## Evaluation Agents Used: <br>
- Codex (`openai/openai/gpt-6.1-sol`) <br>



## Evaluation Tasks: <br>
37 evaluation tasks (32 positive, 5 negative) <br>

## Evaluation Metrics Used: <br>
### Measured dimensions
- **Security:** Whether the skill is safe to use; scored entirely from `security`.
- **Correctness:** Whether the answer is correct; scored entirely from `accuracy`.
- **Discoverability:** Whether the right skill was loaded when needed; scored entirely from `skill_execution`. It is not applicable to the no-skill baseline because no skill is installed to discover.
- **Effectiveness:** Whether the skill helped complete the task; the equal-weight mean of goal completion (`goal_accuracy`, 50%) and expected workflow adherence (`behavior_check`, 50%).
- **Efficiency:** Whether tool calls and token usage were productive; combines tool-call productivity (`skill_efficiency`, 50%) and `token_efficiency` (50%). Positive-case routing belongs to Discoverability, not Efficiency. A negative case without a routing target is N/A. N/A sources are omitted, remaining weights are renormalized, and the dimension is marked partial.
- **Overall:** The benchmark's overall score is retained as recorded; no aggregate-score formula is specified. The overall verdict passes only when every configured dimension passes for at least one supported agent. Diagnostic lift does not override this gate.

### Underlying signals
- `security` — Checks unsafe operations, secret leakage, and unauthorized access.
- `skill_execution` — Checks whether the expected skill was selected, decoys were avoided, and the workflow executed.
- `skill_efficiency` — Measures tool-call productivity; this is the legacy wire identifier, not a routing score.
- `accuracy` — Measures final-answer correctness against the reference answer.
- `goal_accuracy` — Measures whether the user's goal was achieved.
- `behavior_check` — Checks whether expected workflow behavior was followed.
- `token_efficiency` — Uses actual uncached prompt plus completion usage, `(prompt - cached) + completion`, and supplies 50% of Efficiency.

### Comparisons, usage, and thresholds
Baseline means the same task attempted without the target skill. Uplift is derived from displayed scores and expressed in percentage points. Shared-source comparisons use identical signals and weights in both conditions and do not replace full dimension scores or change the publication verdict. The Efficiency comparison is token-only because full dimension scores use different evaluator sources.

The Token Usage table reports actual Tier 3 usage by agent/case and condition: total tokens are `prompt + completion`, with cached reads already included in prompt tokens. Delta is with-skill minus without-skill usage; percentage change is `100 * (with - without) / without`, with negative values indicating fewer tokens. Coverage records observed attempts and is never estimated.

Dimension bands are PASS at 50% or above, NEUTRAL from 40% to below 50%, and FAIL below 40%. Overall Tier 3 lift is PASS at +5 points or more, FAIL at -10 points or less, and otherwise NEUTRAL. The separate per-task attempt pass threshold is 50%. <br>


## Evaluation Results: <br>
> ❌ **Overall verdict: FAIL — Publication blocked**

The skill should be reviewed before publication. Address the blocking findings below, then rerun Skill Evaluator.

### Results at a Glance

| Measure | Codex (Baseline → Skill Uplift) |
|---|---:|
| Overall | 83.1% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 79.7% → 96.0% (+16.3 points) |
| Correctness | 51.4% → 88.7% (+37.3 points) |
| Discoverability | 93.8% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 22.7% → 47.3% (+24.6 points) |
| Efficiency | 89.7% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 83.6% → 88.5% (+4.9 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Skill Version(s): <br>
0.1.0 (source: SKILL.md frontmatter metadata.version) <br>

## Ethical Considerations: <br>
NVIDIA believes Trustworthy AI is a shared responsibility and we have established policies and practices to enable development for a wide array of AI applications. When downloaded or used in accordance with our terms of service, developers should work with their internal team to ensure this skill meets requirements for the relevant industry and use case and addresses unforeseen product misuse. <br>

(For Release on NVIDIA Platforms Only) <br>
Please report quality, risk, security vulnerabilities or NVIDIA AI Concerns [here](https://app.intigriti.com/programs/nvidia/nvidiavdp/detail). <br>
