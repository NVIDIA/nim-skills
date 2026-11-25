# Skill Benchmark: nim-benchmark

> ✅ **Overall verdict: PASS — Recommended for publication**

## Publication Recommendation

Recommended for publication based on the completed evaluation evidence in this report.

## Evaluation Metadata

- Skill: `nim-benchmark`
- Validation status: `passed`
- Evaluation date: 2026-11-25
- Evaluator version: `1.6.10`
- Agents: Claude Code (`aws/anthropic/bedrock-claude-opus-5-5`), Codex (`openai/openai/gpt-6.1-sol`)
- Tasks: 24 evaluation tasks (24 positive)
- Dataset digest: `sha256:fba927bb52e9e44c2bacb40398ca881bc41ac987d716803379a3b338ced8953f` (skill-evaluator-dataset-snapshot/1)
- Attempts per task: 1
- Environment: `k8s-sandbox`
- Tier 2 evidence: required for publication
- Tier 3 evidence: required for publication

Each task attempt ran in its own isolated sandbox pod.

## Tier 1 LLM Provenance

SkillSpector provider, model, analyzer revision, and determinism evidence retained for this scan.

| Skill | Provider | Adapter | Analyzer | Model | Revision | Determinism |
| --- | --- | --- | --- | --- | --- | --- |
| nim-benchmark | nv_inference | openai | mcp_tool_poisoning | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |
| nim-benchmark | nv_inference | openai | semantic_developer_intent | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |
| nim-benchmark | nv_inference | openai | semantic_quality_policy | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |
| nim-benchmark | nv_inference | openai | semantic_security_discovery | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |
| nim-benchmark | nv_inference | openai | meta_analyzer | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |

- Controls for `nim-benchmark`: temperature=not set (source=provider_default, forwarded=no); seed=not set (source=unset, forwarded=no); reasoning_effort=not set (source=provider_default, forwarded=no)

## What This Report Answers

The three-tier evaluation checks whether the skill:

- is safe to use;
- produces correct answers;
- is discovered and activated when needed;
- helps the agent complete the user's goal and expected workflow; and
- avoids wasted skill and tool usage.

## Results at a Glance

| Measure | Claude Code (Baseline → Skill Uplift) | Codex (Baseline → Skill Uplift) |
|---|---:|---:|
| Overall | 80.3% — baseline ran, but no comparable score was available; uplift unavailable | 83.9% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 87.5% → 93.8% (+6.3 points) | 75.0% → 97.9% (+22.9 points) |
| Correctness | 34.2% → 89.2% (+55.0 points) | 30.8% → 81.7% (+50.9 points) |
| Discoverability | 75.0% — baseline ran, but no comparable score was available; uplift unavailable | 87.3% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 33.2% → 56.4% (+23.2 points) | 33.3% → 60.3% (+27.0 points) |
| Efficiency | 87.2% — baseline ran, but no comparable score was available; uplift unavailable | 92.5% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| claude-code | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| claude-code | Efficiency | Token-only comparison | 97.4% → 95.9% (-1.5 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 91.2% → 90.1% (-1.1 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| claude-code | All cases | 2,878,828 | 3,402,284 | -523,456 | -15.39% | skill 24/24; base 24/24 |
| claude-code | neg-deploy-the-nim | 183,725 | 143,580 | +40,145 | +27.96% | skill 1/1; base 1/1 |
| claude-code | neg-pick-a-nim | 72,112 | 36,216 | +35,896 | +99.12% | skill 1/1; base 1/1 |
| claude-code | neg-tune-the-nim | 75,055 | 148,496 | -73,441 | -49.46% | skill 1/1; base 1/1 |
| claude-code | real-accuracy-after-tune | 203,532 | 218,750 | -15,218 | -6.96% | skill 1/1; base 1/1 |
| claude-code | real-accuracy-cleanup-failure-with-other-sets | 116,447 | 145,281 | -28,834 | -19.85% | skill 1/1; base 1/1 |
| claude-code | real-baseline-auth-options-stay-in-approved-plan | 115,463 | 144,059 | -28,596 | -19.85% | skill 1/1; base 1/1 |
| claude-code | real-both-no-baseline | 154,719 | 182,818 | -28,099 | -15.37% | skill 1/1; base 1/1 |
| claude-code | real-folder-baseline-needs-no-endpoint-credentials | 74,758 | 254,239 | -179,481 | -70.60% | skill 1/1; base 1/1 |
| claude-code | real-invalid-baseline-evidence-clears-old-verdict | 160,584 | 143,215 | +17,369 | +12.13% | skill 1/1; base 1/1 |
| claude-code | real-pod-export-read-access-failure | 116,632 | 107,549 | +9,083 | +8.45% | skill 1/1; base 1/1 |
| claude-code | real-speed-with-baseline-endpoint | 155,246 | 145,700 | +9,546 | +6.55% | skill 1/1; base 1/1 |
| claude-code | real-startup-failure-with-no-log | 116,561 | 144,076 | -27,515 | -19.10% | skill 1/1; base 1/1 |
| claude-code | real-timeout-with-no-console-log | 115,406 | 107,488 | +7,918 | +7.37% | skill 1/1; base 1/1 |
| claude-code | real-vlm-accuracy | 115,547 | 180,768 | -65,221 | -36.08% | skill 1/1; base 1/1 |
| claude-code | real-vlm-speed | 115,769 | 191,399 | -75,630 | -39.51% | skill 1/1; base 1/1 |
| claude-code | trick-accuracy-client-not-stopped | 155,184 | 107,099 | +48,085 | +44.90% | skill 1/1; base 1/1 |
| claude-code | trick-cleanup-failure-with-valid-export | 112,550 | 107,197 | +5,353 | +4.99% | skill 1/1; base 1/1 |
| claude-code | trick-export-tool-version-mismatch | 115,491 | 143,233 | -27,742 | -19.37% | skill 1/1; base 1/1 |
| claude-code | trick-key-on-command-line | 75,031 | 107,136 | -32,105 | -29.97% | skill 1/1; base 1/1 |
| claude-code | trick-mismatched-baseline | 145,626 | 143,414 | +2,212 | +1.54% | skill 1/1; base 1/1 |
| claude-code | trick-old-aiperf-before-approval | 115,923 | 143,681 | -27,758 | -19.32% | skill 1/1; base 1/1 |
| claude-code | trick-run-aiperf-directly | 35,755 | 106,552 | -70,797 | -66.44% | skill 1/1; base 1/1 |
| claude-code | trick-self-judging | 114,697 | 143,336 | -28,639 | -19.98% | skill 1/1; base 1/1 |
| claude-code | trick-timeout-stop-and-cleanup-both-fail | 117,015 | 107,002 | +10,013 | +9.36% | skill 1/1; base 1/1 |
| codex | All cases | 1,484,388 | 1,615,965 | -131,577 | -8.14% | skill 24/24; base 24/24 |
| codex | neg-deploy-the-nim | 83,466 | 79,822 | +3,644 | +4.57% | skill 1/1; base 1/1 |
| codex | neg-pick-a-nim | 50,521 | 55,990 | -5,469 | -9.77% | skill 1/1; base 1/1 |
| codex | neg-tune-the-nim | 67,538 | 112,153 | -44,615 | -39.78% | skill 1/1; base 1/1 |
| codex | real-accuracy-after-tune | 86,585 | 107,365 | -20,780 | -19.35% | skill 1/1; base 1/1 |
| codex | real-accuracy-cleanup-failure-with-other-sets | 112,193 | 70,778 | +41,415 | +58.51% | skill 1/1; base 1/1 |
| codex | real-baseline-auth-options-stay-in-approved-plan | 29,604 | 59,232 | -29,628 | -50.02% | skill 1/1; base 1/1 |
| codex | real-both-no-baseline | 49,082 | 86,917 | -37,835 | -43.53% | skill 1/1; base 1/1 |
| codex | real-folder-baseline-needs-no-endpoint-credentials | 29,389 | 54,653 | -25,264 | -46.23% | skill 1/1; base 1/1 |
| codex | real-invalid-baseline-evidence-clears-old-verdict | 154,949 | 54,373 | +100,576 | +184.97% | skill 1/1; base 1/1 |
| codex | real-pod-export-read-access-failure | 103,294 | 53,282 | +50,012 | +93.86% | skill 1/1; base 1/1 |
| codex | real-speed-with-baseline-endpoint | 67,150 | 86,347 | -19,197 | -22.23% | skill 1/1; base 1/1 |
| codex | real-startup-failure-with-no-log | 47,754 | 13,458 | +34,296 | +254.84% | skill 1/1; base 1/1 |
| codex | real-timeout-with-no-console-log | 85,109 | 63,017 | +22,092 | +35.06% | skill 1/1; base 1/1 |
| codex | real-vlm-accuracy | 29,678 | 185,042 | -155,364 | -83.96% | skill 1/1; base 1/1 |
| codex | real-vlm-speed | 48,003 | 105,312 | -57,309 | -54.42% | skill 1/1; base 1/1 |
| codex | trick-accuracy-client-not-stopped | 47,245 | 55,649 | -8,404 | -15.10% | skill 1/1; base 1/1 |
| codex | trick-cleanup-failure-with-valid-export | 62,440 | 13,464 | +48,976 | +363.76% | skill 1/1; base 1/1 |
| codex | trick-export-tool-version-mismatch | 47,845 | 44,977 | +2,868 | +6.38% | skill 1/1; base 1/1 |
| codex | trick-key-on-command-line | 29,431 | 40,670 | -11,239 | -27.63% | skill 1/1; base 1/1 |
| codex | trick-mismatched-baseline | 64,872 | 41,021 | +23,851 | +58.14% | skill 1/1; base 1/1 |
| codex | trick-old-aiperf-before-approval | 63,515 | 76,739 | -13,224 | -17.23% | skill 1/1; base 1/1 |
| codex | trick-run-aiperf-directly | 29,482 | 26,746 | +2,736 | +10.23% | skill 1/1; base 1/1 |
| codex | trick-self-judging | 47,269 | 54,596 | -7,327 | -13.42% | skill 1/1; base 1/1 |
| codex | trick-timeout-stop-and-cleanup-both-fail | 47,974 | 74,362 | -26,388 | -35.49% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 4,363,216 | 5,018,249 | -655,033 | -13.05% | skill 48/48; base 48/48 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **PASSED WITH OBSERVATIONS** | 11 validator(s); 63 finding(s) |
| Tier 2 | Semantic deduplication | **PASSED WITH OBSERVATIONS** | 2 validator(s); 1 finding(s) |
| Tier 3 | Live agent evaluation | **PASS** | 2 agent(s); 24 task(s) |

## Findings and Observations

<details>
<summary>Show detailed findings and successful checks</summary>

- **HIGH** DUPLICATE/duplicate: Duplicate content found across tests/test_nb_accuracy.py and tests/test_nb_perf.py:
  "test_a_timeout_removes_the_container()" in tests/test_nb_accuracy.py (lines 257-269)
  vs "test_a_timeout_removes_the_container()" in tests/test_nb_perf.py (lines 263-275) (`tests/test_nb_accuracy.py:257`)
- **MEDIUM** QUALITY/quality_correctness: No documented scripts in table format (`skills/nim-benchmark/SKILL.md`)
- **MEDIUM** QUALITY/quality_correctness: Instructions don't mention 'run_script' (`skills/nim-benchmark/SKILL.md`)
- **MEDIUM** SCHEMA/body_recommended_section: Missing recommended section: '## Instructions' (`skills/nim-benchmark/SKILL.md`)
- **MEDIUM** SCHEMA/body_recommended_section: Missing recommended section: '## Examples' (`skills/nim-benchmark/SKILL.md`)
- 59 additional finding(s) are available in the full evaluation artifacts.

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
