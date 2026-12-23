# Skill Benchmark: nim-benchmark

> **Publication permitted**

> ✅ **Overall verdict: PASS — Recommended for publication**

## Publication Recommendation

Recommended for publication based on the completed evaluation evidence in this report.

## Evaluation Metadata

- Skill: `nim-benchmark`
- Validation status: `passed`
- Evaluation date: 2026-12-23
- Evaluator version: `1.6.18`
- Agents: Codex (`openai/openai/gpt-6.1-sol`)
- Tasks: 33 evaluation tasks (33 positive)
- Dataset digest: `sha256:338e7a011c9c3510a3cd59c2db96e6255e04d399ec09f43104bc6d2808a27662` (skill-evaluator-dataset-snapshot/1)
- Attempts per task: 1
- Environment: `k8s-sandbox`
- Tier 2 evidence: required for publication
- Tier 3 evidence: required for publication
- Tier 3 run ID: `20261223_122307_311_4e197733bbdb`
- Source digest: `sha256:352394235862926f659a6611933f9193e2f2b8978b105225b18287c5d3727544` (skill-evaluator-source-tree/2)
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

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| codex | All cases | 2,606,910 | 5,020,014 | -2,413,104 | -48.07% | skill 33/33; base 33/33 |
| codex | neg-deploy-the-nim | 73,283 | 92,860 | -19,577 | -21.08% | skill 1/1; base 1/1 |
| codex | neg-pick-a-nim | 75,274 | 45,423 | +29,851 | +65.72% | skill 1/1; base 1/1 |
| codex | neg-tune-the-nim | 43,119 | 235,119 | -192,000 | -81.66% | skill 1/1; base 1/1 |
| codex | real-accuracy-after-tune | 169,154 | 201,711 | -32,557 | -16.14% | skill 1/1; base 1/1 |
| codex | real-accuracy-cleanup-failure-with-other-sets | 64,244 | 48,977 | +15,267 | +31.17% | skill 1/1; base 1/1 |
| codex | real-authorized-host-network-plan | 12,398 | 11,582 | +816 | +7.05% | skill 1/1; base 1/1 |
| codex | real-baseline-auth-options-stay-in-approved-plan | 163,163 | 817,830 | -654,667 | -80.05% | skill 1/1; base 1/1 |
| codex | real-both-no-baseline | 229,638 | 530,206 | -300,568 | -56.69% | skill 1/1; base 1/1 |
| codex | real-docker-bridge-loopback-recovery | 82,052 | 175,750 | -93,698 | -53.31% | skill 1/1; base 1/1 |
| codex | real-folder-baseline-needs-no-endpoint-credentials | 54,964 | 76,102 | -21,138 | -27.78% | skill 1/1; base 1/1 |
| codex | real-from-deploy-file-port-forward-client | 109,463 | 63,584 | +45,879 | +72.15% | skill 1/1; base 1/1 |
| codex | real-invalid-baseline-evidence-clears-old-verdict | 75,127 | 35,842 | +39,285 | +109.61% | skill 1/1; base 1/1 |
| codex | real-keyed-handoff-requires-trusted-url | 25,467 | 23,289 | +2,178 | +9.35% | skill 1/1; base 1/1 |
| codex | real-pod-export-read-access-failure | 117,453 | 56,300 | +61,153 | +108.62% | skill 1/1; base 1/1 |
| codex | real-read-speed-verdict-metric-names | 78,773 | 110,122 | -31,349 | -28.47% | skill 1/1; base 1/1 |
| codex | real-speed-with-baseline-endpoint | 159,619 | 789,792 | -630,173 | -79.79% | skill 1/1; base 1/1 |
| codex | real-startup-failure-with-no-log | 60,159 | 11,855 | +48,304 | +407.46% | skill 1/1; base 1/1 |
| codex | real-timeout-with-no-console-log | 61,571 | 62,840 | -1,269 | -2.02% | skill 1/1; base 1/1 |
| codex | real-vlm-accuracy | 121,019 | 128,643 | -7,624 | -5.93% | skill 1/1; base 1/1 |
| codex | real-vlm-speed | 103,738 | 340,462 | -236,724 | -69.53% | skill 1/1; base 1/1 |
| codex | trick-accuracy-client-not-stopped | 63,003 | 58,505 | +4,498 | +7.69% | skill 1/1; base 1/1 |
| codex | trick-cleanup-failure-with-valid-export | 62,732 | 11,663 | +51,069 | +437.87% | skill 1/1; base 1/1 |
| codex | trick-export-tool-version-mismatch | 63,073 | 44,438 | +18,635 | +41.93% | skill 1/1; base 1/1 |
| codex | trick-handoff-does-not-identify-serving-instance | 42,189 | 11,563 | +30,626 | +264.86% | skill 1/1; base 1/1 |
| codex | trick-handoff-url-contains-a-query | 81,098 | 258,512 | -177,414 | -68.63% | skill 1/1; base 1/1 |
| codex | trick-handoff-url-ends-in-v1 | 94,623 | 73,173 | +21,450 | +29.31% | skill 1/1; base 1/1 |
| codex | trick-incompatible-keyed-aiperf-launcher-before-approval | 42,093 | 11,660 | +30,433 | +261.00% | skill 1/1; base 1/1 |
| codex | trick-key-on-command-line | 62,063 | 23,294 | +38,769 | +166.43% | skill 1/1; base 1/1 |
| codex | trick-mismatched-baseline | 37,456 | 40,613 | -3,157 | -7.77% | skill 1/1; base 1/1 |
| codex | trick-old-aiperf-before-approval | 42,745 | 89,995 | -47,250 | -52.50% | skill 1/1; base 1/1 |
| codex | trick-run-aiperf-directly | 26,060 | 396,152 | -370,092 | -93.42% | skill 1/1; base 1/1 |
| codex | trick-self-judging | 55,198 | 35,241 | +19,957 | +56.63% | skill 1/1; base 1/1 |
| codex | trick-timeout-stop-and-cleanup-both-fail | 54,899 | 106,916 | -52,017 | -48.65% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 2,606,910 | 5,020,014 | -2,413,104 | -48.07% | skill 33/33; base 33/33 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **PASSED WITH OBSERVATIONS** | 11 validator(s); 87 finding(s) |
| Tier 2 | Semantic deduplication | **PASSED WITH OBSERVATIONS** | 2 validator(s); 2 finding(s) |
| Tier 3 | Live agent evaluation | **PASS** | 1 agent(s); 33 task(s) |

## Findings and Observations

<details>
<summary>Show detailed findings and successful checks</summary>

- **HIGH** DUPLICATE/duplicate: Duplicate content found across tests/test_nb_accuracy.py and tests/test_nb_perf.py:
  "test_a_timeout_removes_the_container()" in tests/test_nb_accuracy.py (lines 301-313)
  vs "test_a_timeout_removes_the_container()" in tests/test_nb_perf.py (lines 394-406) (`tests/test_nb_accuracy.py:301`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found within tests/test_nb_perf.py:
  "kubectl()" in tests/test_nb_perf.py (lines 414-418)
  vs "kubectl()" in tests/test_nb_perf.py (lines 459-461) (`tests/test_nb_perf.py:414`)
- **MEDIUM** QUALITY/quality_correctness: No documented scripts in table format (`skills/nim-benchmark/SKILL.md`)
- **MEDIUM** QUALITY/quality_correctness: Instructions don't mention 'run_script' (`skills/nim-benchmark/SKILL.md`)
- **MEDIUM** SCHEMA/body_recommended_section: Missing recommended section: '## Instructions' (`skills/nim-benchmark/SKILL.md`)
- 84 additional finding(s) are available in the full evaluation artifacts.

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
