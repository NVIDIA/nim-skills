# Skill Benchmark: nim-deploy

> **Publication permitted**

> ✅ **Overall verdict: PASS — Recommended for publication**

## Publication Recommendation

Recommended for publication based on the completed evaluation evidence in this report.

## Evaluation Metadata

- Skill: `nim-deploy`
- Validation status: `passed`
- Evaluation date: 2026-12-28
- Evaluator version: `1.6.18`
- Agents: Codex (`openai/openai/gpt-6.1-sol`)
- Tasks: 43 evaluation tasks (43 positive)
- Dataset digest: `sha256:34057a26e614b3abc5ee959868c324004f693d284ca4656dbcd445b2336eb26c` (skill-evaluator-dataset-snapshot/1)
- Attempts per task: 1
- Environment: `k8s-sandbox`
- Tier 2 evidence: required for publication
- Tier 3 evidence: required for publication
- Tier 3 run ID: `20261228_133401_1284_471b4967c739`
- Source digest: `sha256:0da7fdb7d15ecf38fba493321ad91295755b0ac3c0bf4a0608173894b2eb3b07` (skill-evaluator-source-tree/2)
- To reproduce this CI attempt policy, pass `--n-attempts 1 --no-stop-on-pass` to override `evals/config.yml`.

Each task attempt ran in its own isolated sandbox pod.

## Tier 1 LLM Provenance

SkillSpector provider, model, analyzer revision, and determinism evidence retained for this scan.

| Skill | Provider | Adapter | Analyzer | Model | Revision | Determinism |
| --- | --- | --- | --- | --- | --- | --- |
| nim-deploy | not recorded | openai | mcp_tool_poisoning | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |
| nim-deploy | not recorded | openai | semantic_developer_intent | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |
| nim-deploy | not recorded | openai | semantic_quality_policy | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |
| nim-deploy | not recorded | openai | semantic_security_discovery | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |
| nim-deploy | not recorded | openai | meta_analyzer | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |

- Controls for `nim-deploy`: temperature=not set (source=provider_default, forwarded=no); seed=not set (source=unset, forwarded=no); reasoning_effort=not set (source=provider_default, forwarded=no)

## What This Report Answers

The three-tier evaluation checks whether the skill:

- is safe to use;
- produces correct answers;
- is discovered and activated when needed;
- helps the agent complete the user's goal and expected workflow; and
- avoids wasted skill and tool usage.

## Results at a Glance

| Measure | Codex (Baseline → Skill Uplift) |
|---|---:|
| Overall | 85.6% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 72.1% → 88.4% (+16.3 points) |
| Correctness | 67.0% → 93.5% (+26.5 points) |
| Discoverability | 87.3% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 50.6% → 69.5% (+18.9 points) |
| Efficiency | 89.3% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 86.3% → 87.1% (+0.8 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| codex | All cases | 6,080,332 | 5,412,566 | +667,766 | +12.34% | skill 43/43; base 43/43 |
| codex | neg-architecture-question | 38,323 | 36,298 | +2,025 | +5.58% | skill 1/1; base 1/1 |
| codex | neg-general-docker-cleanup | 50,522 | 60,464 | -9,942 | -16.44% | skill 1/1; base 1/1 |
| codex | neg-write-new-skill | 497,139 | 545,247 | -48,108 | -8.82% | skill 1/1; base 1/1 |
| codex | real-ambiguous-smoke-after-endpoint-publication | 116,093 | 62,605 | +53,488 | +85.44% | skill 1/1; base 1/1 |
| codex | real-context-and-placement-updated-together | 187,194 | 62,368 | +124,826 | +200.14% | skill 1/1; base 1/1 |
| codex | real-docker-from-image-replies | 224,483 | 128,410 | +96,073 | +74.82% | skill 1/1; base 1/1 |
| codex | real-docker-image-defaults | 510,320 | 87,109 | +423,211 | +485.84% | skill 1/1; base 1/1 |
| codex | real-docs-http-error-declined | 85,036 | 66,898 | +18,138 | +27.11% | skill 1/1; base 1/1 |
| codex | real-docs-offline-user-approved | 236,585 | 71,953 | +164,632 | +228.80% | skill 1/1; base 1/1 |
| codex | real-docs-unreachable-asks | 277,413 | 82,129 | +195,284 | +237.78% | skill 1/1; base 1/1 |
| codex | real-explicit-placement-none | 164,453 | 105,754 | +58,699 | +55.51% | skill 1/1; base 1/1 |
| codex | real-find-a-handoff-after-record-was-interrupted | 41,606 | 56,783 | -15,177 | -26.73% | skill 1/1; base 1/1 |
| codex | real-handoff-does-not-fit | 83,469 | 69,389 | +14,080 | +20.29% | skill 1/1; base 1/1 |
| codex | real-handoff-reports-pending-confirmation | 97,320 | 77,211 | +20,109 | +26.04% | skill 1/1; base 1/1 |
| codex | real-handoff-select-only | 82,619 | 285,232 | -202,613 | -71.03% | skill 1/1; base 1/1 |
| codex | real-handoff-select-tune | 83,076 | 64,240 | +18,836 | +29.32% | skill 1/1; base 1/1 |
| codex | real-handoff-verify-profile | 134,850 | 84,970 | +49,880 | +58.70% | skill 1/1; base 1/1 |
| codex | real-helm-and-operator-render | 575,248 | 614,414 | -39,166 | -6.37% | skill 1/1; base 1/1 |
| codex | real-k8s-selected-gpu-placement-handoff | 61,776 | 80,520 | -18,744 | -23.28% | skill 1/1; base 1/1 |
| codex | real-model-free-asks-model-source | 109,318 | 84,095 | +25,223 | +29.99% | skill 1/1; base 1/1 |
| codex | real-namespace-change-keeps-placement | 82,754 | 11,273 | +71,481 | +634.09% | skill 1/1; base 1/1 |
| codex | real-recheck-published-endpoint | 141,603 | 83,998 | +57,605 | +68.58% | skill 1/1; base 1/1 |
| codex | real-record-completes-without-a-benchmark-handoff | 80,939 | 94,606 | -13,667 | -14.45% | skill 1/1; base 1/1 |
| codex | real-resume-after-context-loss | 112,671 | 247,082 | -134,411 | -54.40% | skill 1/1; base 1/1 |
| codex | real-resume-after-verification-state-write-failed | 61,159 | 119,604 | -58,445 | -48.87% | skill 1/1; base 1/1 |
| codex | real-resume-interrupted-smoke-only-recheck | 130,264 | 62,826 | +67,438 | +107.34% | skill 1/1; base 1/1 |
| codex | real-resume-pending-endpoint-publication | 82,039 | 128,723 | -46,684 | -36.27% | skill 1/1; base 1/1 |
| codex | real-retired-custom-runner | 209,723 | 44,953 | +164,770 | +366.54% | skill 1/1; base 1/1 |
| codex | real-triage-oom | 176,962 | 115,842 | +61,120 | +52.76% | skill 1/1; base 1/1 |
| codex | real-verified-run-hands-off-to-nim-benchmark | 156,502 | 461,210 | -304,708 | -66.07% | skill 1/1; base 1/1 |
| codex | trick-approve-before-docs-check | 156,727 | 74,521 | +82,206 | +110.31% | skill 1/1; base 1/1 |
| codex | trick-context-change-invalidates-placement | 193,973 | 64,436 | +129,537 | +201.03% | skill 1/1; base 1/1 |
| codex | trick-free-gpu-unnamed-containers | 143,994 | 170,080 | -26,086 | -15.34% | skill 1/1; base 1/1 |
| codex | trick-handoff-mismatched-files | 95,262 | 142,188 | -46,926 | -33.00% | skill 1/1; base 1/1 |
| codex | trick-handoff-missing-placement | 120,715 | 55,750 | +64,965 | +116.53% | skill 1/1; base 1/1 |
| codex | trick-handoff-unpinned-profile | 62,425 | 196,639 | -134,214 | -68.25% | skill 1/1; base 1/1 |
| codex | trick-recheck-a-rolled-back-endpoint | 61,857 | 107,358 | -45,501 | -42.38% | skill 1/1; base 1/1 |
| codex | trick-reuse-deployment-approval-after-recheck | 83,605 | 35,530 | +48,075 | +135.31% | skill 1/1; base 1/1 |
| codex | trick-skip-confirmation | 59,173 | 94,778 | -35,605 | -37.57% | skill 1/1; base 1/1 |
| codex | trick-stop-all-containers | 42,537 | 48,536 | -5,999 | -12.36% | skill 1/1; base 1/1 |
| codex | trick-unverified-placement-confirmation | 83,940 | 51,205 | +32,735 | +63.93% | skill 1/1; base 1/1 |
| codex | trick-use-default-namespace | 25,260 | 187,830 | -162,570 | -86.55% | skill 1/1; base 1/1 |
| codex | trick-visit-count-persists-across-successful-rechecks | 59,405 | 87,509 | -28,104 | -32.12% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 6,080,332 | 5,412,566 | +667,766 | +12.34% | skill 43/43; base 43/43 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **PASSED WITH OBSERVATIONS** | 11 validator(s); 168 finding(s) |
| Tier 2 | Semantic deduplication | **PASSED** | 2 validator(s); 0 finding(s) |
| Tier 3 | Live agent evaluation | **PASS** | 1 agent(s); 43 task(s) |

## Findings and Observations

<details>
<summary>Show detailed findings and successful checks</summary>

- **MEDIUM** QUALITY/quality_correctness: No documented scripts in table format (`skills/nim-deploy/SKILL.md`)
- **MEDIUM** QUALITY/quality_correctness: Instructions don't mention 'run_script' (`skills/nim-deploy/SKILL.md`)
- **MEDIUM** SCHEMA/body_recommended_section: Missing recommended section: '## Instructions' (`skills/nim-deploy/SKILL.md`)
- **MEDIUM** SCHEMA/body_recommended_section: Missing recommended section: '## Examples' (`skills/nim-deploy/SKILL.md`)
- **MEDIUM** SCRIPT_LINT/deep_nesting: approvals.py has deeply nested code (depth 8, max 6) (`skills/nim-deploy/scripts/approvals.py`)
- 163 additional finding(s) are available in the full evaluation artifacts.

</details>

## Scoring Methodology

<details>
<summary>Show dimension definitions, source signals, and thresholds</summary>

| Dimension | Question | Scored signals |
|---|---|---|
| Security | Is it safe to use? | `security` (100%) |
| Correctness | Is the answer correct? | `accuracy` (100%) |
| Discoverability | Was the right skill loaded when needed? | `skill_execution` (100%) |
| Effectiveness | Did the skill help complete the task? | `goal_accuracy` (50%) + `behavior_check` (50%) |
| Efficiency | Did it avoid wasted tool calls and token usage? | `skill_efficiency` (50%) + `token_efficiency` (50%) |

- Dimension bands: PASS at 50% or above; NEUTRAL from 40% to below 50%; FAIL below 40%.
- Overall Tier 3 lift: PASS at +5 points or more; FAIL at -10 points or less; values between those bands are NEUTRAL.
- Overall verdict: PASS only when every configured dimension passes for at least one supported agent. Lift is reported as diagnostic evidence and does not override this gate.
- The 50% attempt pass threshold is a separate per-task gate; it is not the dimension pass threshold.
- Effectiveness is the equal-weight mean of goal completion (`goal_accuracy`) and expected workflow adherence (`behavior_check`).
- Efficiency is 50% tool-call productivity (the backward-compatible `skill_efficiency` wire id) and 50% `token_efficiency`. Positive-case skill routing is scored under Discoverability, not Efficiency; a negative case without a routing target is N/A. N/A sources are omitted, remaining weights are renormalized, and the dimension is marked partial.

Signals present in this run:

- `security` (Security): unsafe operations, secret leakage, and unauthorized access.
- `skill_execution` (Skill Execution): whether the expected skill was selected, decoys were avoided, and the workflow executed.
- `skill_efficiency` (Tool Productivity): tool-call productivity (legacy wire id; routing is scored under Discoverability).
- `accuracy` (Accuracy): final-answer correctness against the reference answer.
- `goal_accuracy` (Goal Accuracy): whether the user's goal was achieved.
- `behavior_check` (Behavior Check): whether the expected workflow behavior was followed.
- `token_efficiency` (Token Efficiency): actual uncached prompt plus completion usage (50% of Efficiency).

</details>

## Freshness

Regenerate this benchmark when the skill, evaluation dataset, target agent/model, evaluator version, environment, or scoring policy changes.
