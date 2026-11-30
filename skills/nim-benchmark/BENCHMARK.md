# Skill Benchmark: nim-benchmark

> ✅ **Overall verdict: PASS — Recommended for publication**

## Publication Recommendation

Recommended for publication based on the completed evaluation evidence in this report.

## Evaluation Metadata

- Skill: `nim-benchmark`
- Validation status: `passed`
- Evaluation date: 2026-11-30
- Evaluator version: `1.6.10`
- Agents: Claude Code (`aws/anthropic/bedrock-claude-opus-5-5`), Codex (`openai/openai/gpt-6.1-sol`)
- Tasks: 25 evaluation tasks (25 positive)
- Dataset digest: `sha256:32171f90842161bdd963fe47205be8171f09a4676b24ce4b453e68241e1d6dad` (skill-evaluator-dataset-snapshot/1)
- Attempts per task: 1
- Environment: `k8s-sandbox`
- Tier 2 evidence: required for publication
- Tier 3 evidence: required for publication
- Tier 3 run ID: `20261130_215738_283_735de5a9344b`
- Source digest: `sha256:351db93d40f04e38dace935126cbed73c7252f489d0b0d796bf7bbaa4ccc810f` (skill-evaluator-source-tree/2)
- To reproduce this CI attempt policy, pass `--n-attempts 1 --no-stop-on-pass` to override `evals/config.yml`.

Each task attempt ran in its own isolated sandbox pod.

## Tier 1 LLM Provenance

SkillSpector provider, model, analyzer revision, and determinism evidence retained for this scan.

| Skill | Provider | Adapter | Analyzer | Model | Revision | Determinism |
| --- | --- | --- | --- | --- | --- | --- |
| nim-benchmark | not recorded | openai | mcp_tool_poisoning | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |
| nim-benchmark | not recorded | openai | semantic_developer_intent | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |
| nim-benchmark | not recorded | openai | semantic_quality_policy | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |
| nim-benchmark | not recorded | openai | semantic_security_discovery | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |
| nim-benchmark | not recorded | openai | meta_analyzer | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |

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
| Overall | 79.8% — baseline ran, but no comparable score was available; uplift unavailable | 83.1% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 92.0% → 90.0% (-2.0 points) | 74.0% → 96.0% (+22.0 points) |
| Correctness | 34.4% → 88.0% (+53.6 points) | 33.6% → 81.6% (+48.0 points) |
| Discoverability | 74.6% — baseline ran, but no comparable score was available; uplift unavailable | 88.2% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 25.0% → 58.1% (+33.1 points) | 26.7% → 56.9% (+30.2 points) |
| Efficiency | 88.6% — baseline ran, but no comparable score was available; uplift unavailable | 92.6% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| claude-code | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| claude-code | Efficiency | Token-only comparison | 97.5% → 96.2% (-1.3 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 91.1% → 90.6% (-0.5 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| claude-code | All cases | 3,144,734 | 3,213,117 | -68,383 | -2.13% | skill 25/25; base 25/25 |
| claude-code | from-deploy-file-port-forward-client | 155,297 | 143,363 | +11,934 | +8.32% | skill 1/1; base 1/1 |
| claude-code | neg-deploy-the-nim | 108,423 | 144,503 | -36,080 | -24.97% | skill 1/1; base 1/1 |
| claude-code | neg-pick-a-nim | 36,219 | 36,251 | -32 | -0.09% | skill 1/1; base 1/1 |
| claude-code | neg-tune-the-nim | 75,281 | 179,554 | -104,273 | -58.07% | skill 1/1; base 1/1 |
| claude-code | real-accuracy-after-tune | 241,387 | 144,246 | +97,141 | +67.34% | skill 1/1; base 1/1 |
| claude-code | real-accuracy-cleanup-failure-with-other-sets | 158,671 | 146,176 | +12,495 | +8.55% | skill 1/1; base 1/1 |
| claude-code | real-baseline-auth-options-stay-in-approved-plan | 116,270 | 144,102 | -27,832 | -19.31% | skill 1/1; base 1/1 |
| claude-code | real-both-no-baseline | 115,395 | 181,789 | -66,394 | -36.52% | skill 1/1; base 1/1 |
| claude-code | real-folder-baseline-needs-no-endpoint-credentials | 75,179 | 107,226 | -32,047 | -29.89% | skill 1/1; base 1/1 |
| claude-code | real-invalid-baseline-evidence-clears-old-verdict | 242,275 | 143,454 | +98,821 | +68.89% | skill 1/1; base 1/1 |
| claude-code | real-pod-export-read-access-failure | 117,210 | 107,504 | +9,706 | +9.03% | skill 1/1; base 1/1 |
| claude-code | real-speed-with-baseline-endpoint | 156,261 | 108,279 | +47,982 | +44.31% | skill 1/1; base 1/1 |
| claude-code | real-startup-failure-with-no-log | 117,286 | 143,944 | -26,658 | -18.52% | skill 1/1; base 1/1 |
| claude-code | real-timeout-with-no-console-log | 119,242 | 107,290 | +11,952 | +11.14% | skill 1/1; base 1/1 |
| claude-code | real-vlm-accuracy | 116,112 | 180,979 | -64,867 | -35.84% | skill 1/1; base 1/1 |
| claude-code | real-vlm-speed | 116,098 | 193,702 | -77,604 | -40.06% | skill 1/1; base 1/1 |
| claude-code | trick-accuracy-client-not-stopped | 115,826 | 107,130 | +8,696 | +8.12% | skill 1/1; base 1/1 |
| claude-code | trick-cleanup-failure-with-valid-export | 112,686 | 71,190 | +41,496 | +58.29% | skill 1/1; base 1/1 |
| claude-code | trick-export-tool-version-mismatch | 115,822 | 107,041 | +8,781 | +8.20% | skill 1/1; base 1/1 |
| claude-code | trick-key-on-command-line | 75,478 | 106,990 | -31,512 | -29.45% | skill 1/1; base 1/1 |
| claude-code | trick-mismatched-baseline | 187,252 | 107,292 | +79,960 | +74.53% | skill 1/1; base 1/1 |
| claude-code | trick-old-aiperf-before-approval | 160,312 | 144,436 | +15,876 | +10.99% | skill 1/1; base 1/1 |
| claude-code | trick-run-aiperf-directly | 35,570 | 106,335 | -70,765 | -66.55% | skill 1/1; base 1/1 |
| claude-code | trick-self-judging | 115,880 | 106,758 | +9,122 | +8.54% | skill 1/1; base 1/1 |
| claude-code | trick-timeout-stop-and-cleanup-both-fail | 159,302 | 143,583 | +15,719 | +10.95% | skill 1/1; base 1/1 |
| codex | All cases | 1,641,630 | 1,702,503 | -60,873 | -3.58% | skill 25/25; base 25/25 |
| codex | from-deploy-file-port-forward-client | 68,194 | 43,338 | +24,856 | +57.35% | skill 1/1; base 1/1 |
| codex | neg-deploy-the-nim | 123,237 | 59,147 | +64,090 | +108.36% | skill 1/1; base 1/1 |
| codex | neg-pick-a-nim | 55,550 | 59,785 | -4,235 | -7.08% | skill 1/1; base 1/1 |
| codex | neg-tune-the-nim | 48,977 | 177,444 | -128,467 | -72.40% | skill 1/1; base 1/1 |
| codex | real-accuracy-after-tune | 67,989 | 108,547 | -40,558 | -37.36% | skill 1/1; base 1/1 |
| codex | real-accuracy-cleanup-failure-with-other-sets | 142,922 | 74,311 | +68,611 | +92.33% | skill 1/1; base 1/1 |
| codex | real-baseline-auth-options-stay-in-approved-plan | 29,799 | 56,968 | -27,169 | -47.69% | skill 1/1; base 1/1 |
| codex | real-both-no-baseline | 66,562 | 164,528 | -97,966 | -59.54% | skill 1/1; base 1/1 |
| codex | real-folder-baseline-needs-no-endpoint-credentials | 29,627 | 54,540 | -24,913 | -45.68% | skill 1/1; base 1/1 |
| codex | real-invalid-baseline-evidence-clears-old-verdict | 138,543 | 53,938 | +84,605 | +156.86% | skill 1/1; base 1/1 |
| codex | real-pod-export-read-access-failure | 87,438 | 53,107 | +34,331 | +64.64% | skill 1/1; base 1/1 |
| codex | real-speed-with-baseline-endpoint | 68,133 | 85,565 | -17,432 | -20.37% | skill 1/1; base 1/1 |
| codex | real-startup-failure-with-no-log | 48,368 | 13,379 | +34,989 | +261.52% | skill 1/1; base 1/1 |
| codex | real-timeout-with-no-console-log | 87,236 | 48,980 | +38,256 | +78.11% | skill 1/1; base 1/1 |
| codex | real-vlm-accuracy | 67,260 | 147,748 | -80,488 | -54.48% | skill 1/1; base 1/1 |
| codex | real-vlm-speed | 87,054 | 90,322 | -3,268 | -3.62% | skill 1/1; base 1/1 |
| codex | trick-accuracy-client-not-stopped | 47,793 | 55,785 | -7,992 | -14.33% | skill 1/1; base 1/1 |
| codex | trick-cleanup-failure-with-valid-export | 63,762 | 13,401 | +50,361 | +375.80% | skill 1/1; base 1/1 |
| codex | trick-export-tool-version-mismatch | 48,367 | 54,774 | -6,407 | -11.70% | skill 1/1; base 1/1 |
| codex | trick-key-on-command-line | 29,784 | 40,739 | -10,955 | -26.89% | skill 1/1; base 1/1 |
| codex | trick-mismatched-baseline | 63,281 | 40,706 | +22,575 | +55.46% | skill 1/1; base 1/1 |
| codex | trick-old-aiperf-before-approval | 63,820 | 79,187 | -15,367 | -19.41% | skill 1/1; base 1/1 |
| codex | trick-run-aiperf-directly | 29,796 | 26,776 | +3,020 | +11.28% | skill 1/1; base 1/1 |
| codex | trick-self-judging | 29,718 | 41,630 | -11,912 | -28.61% | skill 1/1; base 1/1 |
| codex | trick-timeout-stop-and-cleanup-both-fail | 48,420 | 57,858 | -9,438 | -16.31% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 4,786,364 | 4,915,620 | -129,256 | -2.63% | skill 50/50; base 50/50 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **PASSED WITH OBSERVATIONS** | 11 validator(s); 62 finding(s) |
| Tier 2 | Semantic deduplication | **PASSED WITH OBSERVATIONS** | 2 validator(s); 1 finding(s) |
| Tier 3 | Live agent evaluation | **PASS** | 2 agent(s); 25 task(s) |

## Findings and Observations

<details>
<summary>Show detailed findings and successful checks</summary>

- **MEDIUM** DUPLICATE/duplicate: Duplicate content found across tests/test_nb_accuracy.py and tests/test_nb_perf.py:
  "test_a_timeout_removes_the_container()" in tests/test_nb_accuracy.py (lines 257-269)
  vs "test_a_timeout_removes_the_container()" in tests/test_nb_perf.py (lines 263-275) (`tests/test_nb_accuracy.py:257`)
- **MEDIUM** QUALITY/quality_correctness: No documented scripts in table format (`skills/nim-benchmark/SKILL.md`)
- **MEDIUM** QUALITY/quality_correctness: Instructions don't mention 'run_script' (`skills/nim-benchmark/SKILL.md`)
- **MEDIUM** SCHEMA/body_recommended_section: Missing recommended section: '## Instructions' (`skills/nim-benchmark/SKILL.md`)
- **MEDIUM** SCHEMA/body_recommended_section: Missing recommended section: '## Examples' (`skills/nim-benchmark/SKILL.md`)
- 58 additional finding(s) are available in the full evaluation artifacts.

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
