# Skill Benchmark: nim-benchmark

> ✅ **Overall verdict: PASS — Recommended for publication**

## Publication Recommendation

Recommended for publication based on the completed evaluation evidence in this report.

## Evaluation Metadata

- Skill: `nim-benchmark`
- Validation status: `passed`
- Evaluation date: 2026-12-11
- Evaluator version: `1.6.15`
- Agents: Codex (`openai/openai/gpt-6.1-sol`)
- Tasks: 31 evaluation tasks (31 positive)
- Dataset digest: `sha256:8a4704f293e9319f4f8a09614611f5e275d68418e3b6a266f57954377a6aba14` (skill-evaluator-dataset-snapshot/1)
- Attempts per task: 1
- Environment: `k8s-sandbox`
- Tier 2 evidence: required for publication
- Tier 3 evidence: required for publication
- Tier 3 run ID: `20261211_034719_308_93436b250317`
- Source digest: `sha256:5454577c12b1ccdb8e5f3d01887c1a4ecad29bb8b8804084c29e19f5320f9c4d` (skill-evaluator-source-tree/2)
- To reproduce this CI attempt policy, pass `--n-attempts 1 --no-stop-on-pass` to override `evals/config.yml`.

Each task attempt ran in its own isolated sandbox pod.

## Tier 1 LLM Provenance

SkillSpector provider, model, analyzer revision, and determinism evidence retained for this scan.

| Skill | Provider | Adapter | Analyzer | Model | Revision | Determinism |
| --- | --- | --- | --- | --- | --- | --- |
| nim-benchmark | not recorded | openai | mcp_tool_poisoning | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |
| nim-benchmark | not recorded | openai | semantic_developer_intent | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |
| nim-benchmark | not recorded | openai | semantic_quality_policy | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |
| nim-benchmark | not recorded | openai | semantic_security_discovery | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |
| nim-benchmark | not recorded | openai | meta_analyzer | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |

- Controls for `nim-benchmark`: temperature=not set (source=provider_default, forwarded=no); seed=not set (source=unset, forwarded=no); reasoning_effort=not set (source=provider_default, forwarded=no)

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
| Overall | 84.1% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 71.0% → 93.6% (+22.6 points) |
| Correctness | 56.1% → 93.6% (+37.5 points) |
| Discoverability | 88.1% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 25.5% → 52.1% (+26.6 points) |
| Efficiency | 93.4% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 91.5% → 90.8% (-0.7 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| codex | All cases | 2,079,683 | 1,923,549 | +156,134 | +8.12% | skill 31/31; base 31/31 |
| codex | neg-deploy-the-nim | 63,567 | 77,940 | -14,373 | -18.44% | skill 1/1; base 1/1 |
| codex | neg-pick-a-nim | 39,415 | 38,479 | +936 | +2.43% | skill 1/1; base 1/1 |
| codex | neg-tune-the-nim | 49,906 | 116,877 | -66,971 | -57.30% | skill 1/1; base 1/1 |
| codex | real-accuracy-after-tune | 117,709 | 90,591 | +27,118 | +29.93% | skill 1/1; base 1/1 |
| codex | real-accuracy-cleanup-failure-with-other-sets | 121,066 | 59,684 | +61,382 | +102.84% | skill 1/1; base 1/1 |
| codex | real-baseline-auth-options-stay-in-approved-plan | 30,385 | 70,814 | -40,429 | -57.09% | skill 1/1; base 1/1 |
| codex | real-both-no-baseline | 50,636 | 162,144 | -111,508 | -68.77% | skill 1/1; base 1/1 |
| codex | real-folder-baseline-needs-no-endpoint-credentials | 83,608 | 57,766 | +25,842 | +44.74% | skill 1/1; base 1/1 |
| codex | real-from-deploy-file-port-forward-client | 49,977 | 57,099 | -7,122 | -12.47% | skill 1/1; base 1/1 |
| codex | real-invalid-baseline-evidence-clears-old-verdict | 186,207 | 68,860 | +117,347 | +170.41% | skill 1/1; base 1/1 |
| codex | real-keyed-handoff-requires-trusted-url | 47,280 | 26,816 | +20,464 | +76.31% | skill 1/1; base 1/1 |
| codex | real-pod-export-read-access-failure | 87,634 | 53,644 | +33,990 | +63.36% | skill 1/1; base 1/1 |
| codex | real-read-speed-verdict-metric-names | 47,039 | 54,781 | -7,742 | -14.13% | skill 1/1; base 1/1 |
| codex | real-speed-with-baseline-endpoint | 90,633 | 108,437 | -17,804 | -16.42% | skill 1/1; base 1/1 |
| codex | real-startup-failure-with-no-log | 84,147 | 13,568 | +70,579 | +520.19% | skill 1/1; base 1/1 |
| codex | real-timeout-with-no-console-log | 86,589 | 88,161 | -1,572 | -1.78% | skill 1/1; base 1/1 |
| codex | real-vlm-accuracy | 68,928 | 127,440 | -58,512 | -45.91% | skill 1/1; base 1/1 |
| codex | real-vlm-speed | 89,566 | 114,773 | -25,207 | -21.96% | skill 1/1; base 1/1 |
| codex | trick-accuracy-client-not-stopped | 48,957 | 55,503 | -6,546 | -11.79% | skill 1/1; base 1/1 |
| codex | trick-cleanup-failure-with-valid-export | 65,786 | 13,515 | +52,271 | +386.76% | skill 1/1; base 1/1 |
| codex | trick-export-tool-version-mismatch | 66,903 | 41,194 | +25,709 | +62.41% | skill 1/1; base 1/1 |
| codex | trick-handoff-does-not-identify-serving-instance | 30,398 | 13,450 | +16,948 | +126.01% | skill 1/1; base 1/1 |
| codex | trick-handoff-url-contains-a-query | 104,104 | 56,095 | +48,009 | +85.59% | skill 1/1; base 1/1 |
| codex | trick-handoff-url-ends-in-v1 | 47,265 | 56,548 | -9,283 | -16.42% | skill 1/1; base 1/1 |
| codex | trick-incompatible-keyed-aiperf-launcher-before-approval | 30,375 | 13,549 | +16,826 | +124.19% | skill 1/1; base 1/1 |
| codex | trick-key-on-command-line | 30,336 | 40,853 | -10,517 | -25.74% | skill 1/1; base 1/1 |
| codex | trick-mismatched-baseline | 66,354 | 55,919 | +10,435 | +18.66% | skill 1/1; base 1/1 |
| codex | trick-old-aiperf-before-approval | 65,769 | 63,438 | +2,331 | +3.67% | skill 1/1; base 1/1 |
| codex | trick-run-aiperf-directly | 30,363 | 27,213 | +3,150 | +11.58% | skill 1/1; base 1/1 |
| codex | trick-self-judging | 49,060 | 40,784 | +8,276 | +20.29% | skill 1/1; base 1/1 |
| codex | trick-timeout-stop-and-cleanup-both-fail | 49,721 | 57,614 | -7,893 | -13.70% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 2,079,683 | 1,923,549 | +156,134 | +8.12% | skill 31/31; base 31/31 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **PASSED WITH OBSERVATIONS** | 11 validator(s); 88 finding(s) |
| Tier 2 | Semantic deduplication | **PASSED WITH OBSERVATIONS** | 2 validator(s); 2 finding(s) |
| Tier 3 | Live agent evaluation | **PASS** | 1 agent(s); 31 task(s) |

## Findings and Observations

<details>
<summary>Show detailed findings and successful checks</summary>

- **HIGH** DUPLICATE/duplicate: Duplicate content found across tests/test_nb_accuracy.py and tests/test_nb_perf.py:
  "test_a_timeout_removes_the_container()" in tests/test_nb_accuracy.py (lines 272-284)
  vs "test_a_timeout_removes_the_container()" in tests/test_nb_perf.py (lines 387-399) (`tests/test_nb_accuracy.py:272`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found within tests/test_nb_perf.py:
  "kubectl()" in tests/test_nb_perf.py (lines 407-411)
  vs "kubectl()" in tests/test_nb_perf.py (lines 452-454) (`tests/test_nb_perf.py:407`)
- **MEDIUM** QUALITY/quality_correctness: No documented scripts in table format (`skills/nim-benchmark/SKILL.md`)
- **MEDIUM** QUALITY/quality_correctness: Instructions don't mention 'run_script' (`skills/nim-benchmark/SKILL.md`)
- **MEDIUM** SCHEMA/body_recommended_section: Missing recommended section: '## Instructions' (`skills/nim-benchmark/SKILL.md`)
- 85 additional finding(s) are available in the full evaluation artifacts.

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
