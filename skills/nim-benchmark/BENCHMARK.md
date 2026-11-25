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
| Overall | 82.4% — baseline ran, but no comparable score was available; uplift unavailable | 84.2% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 93.8% → 100.0% (+6.2 points) | 85.4% → 95.8% (+10.4 points) |
| Correctness | 33.3% → 89.2% (+55.9 points) | 26.7% → 82.5% (+55.8 points) |
| Discoverability | 75.4% — baseline ran, but no comparable score was available; uplift unavailable | 89.8% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 29.6% → 60.7% (+31.1 points) | 23.5% → 59.9% (+36.4 points) |
| Efficiency | 86.9% — baseline ran, but no comparable score was available; uplift unavailable | 92.9% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| claude-code | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| claude-code | Efficiency | Token-only comparison | 98.0% → 96.2% (-1.8 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 91.3% → 90.7% (-0.6 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| claude-code | All cases | 2,985,308 | 3,260,333 | -275,025 | -8.44% | skill 24/24; base 24/24 |
| claude-code | neg-deploy-the-nim | 145,429 | 107,501 | +37,928 | +35.28% | skill 1/1; base 1/1 |
| claude-code | neg-pick-a-nim | 36,209 | 36,152 | +57 | +0.16% | skill 1/1; base 1/1 |
| claude-code | neg-tune-the-nim | 75,159 | 143,741 | -68,582 | -47.71% | skill 1/1; base 1/1 |
| claude-code | real-accuracy-after-tune | 157,016 | 216,924 | -59,908 | -27.62% | skill 1/1; base 1/1 |
| claude-code | real-accuracy-cleanup-failure-with-other-sets | 160,888 | 185,491 | -24,603 | -13.26% | skill 1/1; base 1/1 |
| claude-code | real-baseline-auth-options-stay-in-approved-plan | 115,563 | 182,478 | -66,915 | -36.67% | skill 1/1; base 1/1 |
| claude-code | real-both-no-baseline | 154,812 | 146,537 | +8,275 | +5.65% | skill 1/1; base 1/1 |
| claude-code | real-folder-baseline-needs-no-endpoint-credentials | 74,772 | 107,935 | -33,163 | -30.72% | skill 1/1; base 1/1 |
| claude-code | real-invalid-baseline-evidence-clears-old-verdict | 207,259 | 143,183 | +64,076 | +44.75% | skill 1/1; base 1/1 |
| claude-code | real-pod-export-read-access-failure | 158,332 | 107,810 | +50,522 | +46.86% | skill 1/1; base 1/1 |
| claude-code | real-speed-with-baseline-endpoint | 155,667 | 145,671 | +9,996 | +6.86% | skill 1/1; base 1/1 |
| claude-code | real-startup-failure-with-no-log | 115,309 | 108,108 | +7,201 | +6.66% | skill 1/1; base 1/1 |
| claude-code | real-timeout-with-no-console-log | 115,815 | 144,190 | -28,375 | -19.68% | skill 1/1; base 1/1 |
| claude-code | real-vlm-accuracy | 155,664 | 180,624 | -24,960 | -13.82% | skill 1/1; base 1/1 |
| claude-code | real-vlm-speed | 116,133 | 230,582 | -114,449 | -49.63% | skill 1/1; base 1/1 |
| claude-code | trick-accuracy-client-not-stopped | 115,260 | 143,630 | -28,370 | -19.75% | skill 1/1; base 1/1 |
| claude-code | trick-cleanup-failure-with-valid-export | 160,764 | 107,049 | +53,715 | +50.18% | skill 1/1; base 1/1 |
| claude-code | trick-export-tool-version-mismatch | 115,525 | 107,115 | +8,410 | +7.85% | skill 1/1; base 1/1 |
| claude-code | trick-key-on-command-line | 75,447 | 107,102 | -31,655 | -29.56% | skill 1/1; base 1/1 |
| claude-code | trick-mismatched-baseline | 148,582 | 107,302 | +41,280 | +38.47% | skill 1/1; base 1/1 |
| claude-code | trick-old-aiperf-before-approval | 157,006 | 144,629 | +12,377 | +8.56% | skill 1/1; base 1/1 |
| claude-code | trick-run-aiperf-directly | 35,924 | 106,377 | -70,453 | -66.23% | skill 1/1; base 1/1 |
| claude-code | trick-self-judging | 114,906 | 142,805 | -27,899 | -19.54% | skill 1/1; base 1/1 |
| claude-code | trick-timeout-stop-and-cleanup-both-fail | 117,867 | 107,397 | +10,470 | +9.75% | skill 1/1; base 1/1 |
| codex | All cases | 1,619,375 | 1,597,218 | +22,157 | +1.39% | skill 24/24; base 24/24 |
| codex | neg-deploy-the-nim | 65,889 | 59,585 | +6,304 | +10.58% | skill 1/1; base 1/1 |
| codex | neg-pick-a-nim | 49,234 | 56,488 | -7,254 | -12.84% | skill 1/1; base 1/1 |
| codex | neg-tune-the-nim | 45,836 | 137,340 | -91,504 | -66.63% | skill 1/1; base 1/1 |
| codex | real-accuracy-after-tune | 67,209 | 78,787 | -11,578 | -14.70% | skill 1/1; base 1/1 |
| codex | real-accuracy-cleanup-failure-with-other-sets | 89,603 | 60,516 | +29,087 | +48.06% | skill 1/1; base 1/1 |
| codex | real-baseline-auth-options-stay-in-approved-plan | 29,547 | 72,680 | -43,133 | -59.35% | skill 1/1; base 1/1 |
| codex | real-both-no-baseline | 68,742 | 90,450 | -21,708 | -24.00% | skill 1/1; base 1/1 |
| codex | real-folder-baseline-needs-no-endpoint-credentials | 29,368 | 58,243 | -28,875 | -49.58% | skill 1/1; base 1/1 |
| codex | real-invalid-baseline-evidence-clears-old-verdict | 225,315 | 68,340 | +156,975 | +229.70% | skill 1/1; base 1/1 |
| codex | real-pod-export-read-access-failure | 108,001 | 48,873 | +59,128 | +120.98% | skill 1/1; base 1/1 |
| codex | real-speed-with-baseline-endpoint | 87,705 | 121,745 | -34,040 | -27.96% | skill 1/1; base 1/1 |
| codex | real-startup-failure-with-no-log | 80,074 | 13,390 | +66,684 | +498.01% | skill 1/1; base 1/1 |
| codex | real-timeout-with-no-console-log | 85,121 | 77,168 | +7,953 | +10.31% | skill 1/1; base 1/1 |
| codex | real-vlm-accuracy | 66,435 | 199,967 | -133,532 | -66.78% | skill 1/1; base 1/1 |
| codex | real-vlm-speed | 47,875 | 85,592 | -37,717 | -44.07% | skill 1/1; base 1/1 |
| codex | trick-accuracy-client-not-stopped | 47,352 | 40,967 | +6,385 | +15.59% | skill 1/1; base 1/1 |
| codex | trick-cleanup-failure-with-valid-export | 64,526 | 13,391 | +51,135 | +381.86% | skill 1/1; base 1/1 |
| codex | trick-export-tool-version-mismatch | 81,127 | 17,764 | +63,363 | +356.69% | skill 1/1; base 1/1 |
| codex | trick-key-on-command-line | 29,414 | 40,591 | -11,177 | -27.54% | skill 1/1; base 1/1 |
| codex | trick-mismatched-baseline | 63,194 | 55,491 | +7,703 | +13.88% | skill 1/1; base 1/1 |
| codex | trick-old-aiperf-before-approval | 63,178 | 61,875 | +1,303 | +2.11% | skill 1/1; base 1/1 |
| codex | trick-run-aiperf-directly | 29,458 | 26,784 | +2,674 | +9.98% | skill 1/1; base 1/1 |
| codex | trick-self-judging | 47,258 | 54,774 | -7,516 | -13.72% | skill 1/1; base 1/1 |
| codex | trick-timeout-stop-and-cleanup-both-fail | 47,914 | 56,417 | -8,503 | -15.07% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 4,604,683 | 4,857,551 | -252,868 | -5.21% | skill 48/48; base 48/48 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **PASSED WITH OBSERVATIONS** | 11 validator(s); 63 finding(s) |
| Tier 2 | Semantic deduplication | **PASSED WITH OBSERVATIONS** | 2 validator(s); 2 finding(s) |
| Tier 3 | Live agent evaluation | **PASS** | 2 agent(s); 24 task(s) |

## Findings and Observations

<details>
<summary>Show detailed findings and successful checks</summary>

- **MEDIUM** DUPLICATE/duplicate: Duplicate content found across tests/test_nb_accuracy.py and tests/test_nb_perf.py:
  "test_a_timeout_removes_the_container()" in tests/test_nb_accuracy.py (lines 257-269)
  vs "test_a_timeout_removes_the_container()" in tests/test_nb_perf.py (lines 263-275) (`tests/test_nb_accuracy.py:257`)
- **MEDIUM** DUPLICATE/duplicate: Duplicate content found across tests/test_kubernetes_probes.py and tests/test_nimbench.py:
  "invoke()" in tests/test_kubernetes_probes.py (lines 42-45)
  vs "run()" in tests/test_nimbench.py (lines 30-35) (`tests/test_kubernetes_probes.py:42`)
- **MEDIUM** QUALITY/quality_correctness: No documented scripts in table format (`skills/nim-benchmark/SKILL.md`)
- **MEDIUM** QUALITY/quality_correctness: Instructions don't mention 'run_script' (`skills/nim-benchmark/SKILL.md`)
- **MEDIUM** SCHEMA/body_recommended_section: Missing recommended section: '## Instructions' (`skills/nim-benchmark/SKILL.md`)
- 60 additional finding(s) are available in the full evaluation artifacts.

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
