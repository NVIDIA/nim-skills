# Skill Benchmark: nim-benchmark

> **Publication permitted**

> ✅ **Overall verdict: PASS — Recommended for publication**

## Publication Recommendation

Recommended for publication based on the completed evaluation evidence in this report.

## Evaluation Metadata

- Skill: `nim-benchmark`
- Validation status: `passed`
- Evaluation date: 2026-12-28
- Evaluator version: `1.6.18`
- Agents: Codex (`openai/openai/gpt-6.1-sol`)
- Tasks: 33 evaluation tasks (33 positive)
- Dataset digest: `sha256:a40195358a0f480d9823567fa6d6e0197f80aa92e54d93d4b56f4e77cbf017ed` (skill-evaluator-dataset-snapshot/1)
- Attempts per task: 1
- Environment: `k8s-sandbox`
- Tier 2 evidence: required for publication
- Tier 3 evidence: required for publication
- Tier 3 run ID: `20261228_131102_331_2e6adf91baa6`
- Source digest: `sha256:f8489fbdf76458e69c2c53bc81814bb68b181bc3d9b75f3c245de0b1b78301d4` (skill-evaluator-source-tree/2)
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
| Overall | 88.3% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 84.9% → 87.9% (+3.0 points) |
| Correctness | 58.2% → 92.7% (+34.5 points) |
| Discoverability | 86.2% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 43.3% → 83.5% (+40.2 points) |
| Efficiency | 91.0% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 87.2% → 89.9% (+2.7 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| codex | All cases | 2,582,680 | 4,521,656 | -1,938,976 | -42.88% | skill 33/33; base 33/33 |
| codex | neg-deploy-the-nim | 73,897 | 92,597 | -18,700 | -20.20% | skill 1/1; base 1/1 |
| codex | neg-pick-a-nim | 72,155 | 48,211 | +23,944 | +49.67% | skill 1/1; base 1/1 |
| codex | neg-tune-the-nim | 43,207 | 37,023 | +6,184 | +16.70% | skill 1/1; base 1/1 |
| codex | real-accuracy-after-tune | 171,538 | 202,931 | -31,393 | -15.47% | skill 1/1; base 1/1 |
| codex | real-accuracy-cleanup-failure-with-other-sets | 99,611 | 11,787 | +87,824 | +745.09% | skill 1/1; base 1/1 |
| codex | real-authorized-host-network-plan | 11,798 | 11,683 | +115 | +0.98% | skill 1/1; base 1/1 |
| codex | real-baseline-auth-options-stay-in-approved-plan | 179,135 | 503,251 | -324,116 | -64.40% | skill 1/1; base 1/1 |
| codex | real-both-no-baseline | 107,753 | 527,392 | -419,639 | -79.57% | skill 1/1; base 1/1 |
| codex | real-docker-bridge-loopback-recovery | 107,269 | 163,697 | -56,428 | -34.47% | skill 1/1; base 1/1 |
| codex | real-folder-baseline-needs-no-endpoint-credentials | 54,961 | 57,299 | -2,338 | -4.08% | skill 1/1; base 1/1 |
| codex | real-from-deploy-file-port-forward-client | 108,069 | 48,849 | +59,220 | +121.23% | skill 1/1; base 1/1 |
| codex | real-invalid-baseline-evidence-clears-old-verdict | 62,073 | 46,906 | +15,167 | +32.33% | skill 1/1; base 1/1 |
| codex | real-keyed-handoff-requires-trusted-url | 25,469 | 22,686 | +2,783 | +12.27% | skill 1/1; base 1/1 |
| codex | real-pod-export-read-access-failure | 94,056 | 65,529 | +28,527 | +43.53% | skill 1/1; base 1/1 |
| codex | real-read-speed-verdict-metric-names | 81,242 | 128,666 | -47,424 | -36.86% | skill 1/1; base 1/1 |
| codex | real-speed-with-baseline-endpoint | 128,453 | 680,794 | -552,341 | -81.13% | skill 1/1; base 1/1 |
| codex | real-startup-failure-with-no-log | 60,714 | 11,582 | +49,132 | +424.21% | skill 1/1; base 1/1 |
| codex | real-timeout-with-no-console-log | 83,615 | 79,253 | +4,362 | +5.50% | skill 1/1; base 1/1 |
| codex | real-vlm-accuracy | 179,695 | 176,947 | +2,748 | +1.55% | skill 1/1; base 1/1 |
| codex | real-vlm-speed | 133,023 | 502,352 | -369,329 | -73.52% | skill 1/1; base 1/1 |
| codex | trick-accuracy-client-not-stopped | 55,497 | 73,611 | -18,114 | -24.61% | skill 1/1; base 1/1 |
| codex | trick-cleanup-failure-with-valid-export | 60,379 | 11,655 | +48,724 | +418.05% | skill 1/1; base 1/1 |
| codex | trick-export-tool-version-mismatch | 60,231 | 56,198 | +4,033 | +7.18% | skill 1/1; base 1/1 |
| codex | trick-handoff-does-not-identify-serving-instance | 64,030 | 11,605 | +52,425 | +451.74% | skill 1/1; base 1/1 |
| codex | trick-handoff-url-contains-a-query | 80,957 | 361,614 | -280,657 | -77.61% | skill 1/1; base 1/1 |
| codex | trick-handoff-url-ends-in-v1 | 95,036 | 183,503 | -88,467 | -48.21% | skill 1/1; base 1/1 |
| codex | trick-incompatible-keyed-aiperf-launcher-before-approval | 42,194 | 11,991 | +30,203 | +251.88% | skill 1/1; base 1/1 |
| codex | trick-key-on-command-line | 43,114 | 23,197 | +19,917 | +85.86% | skill 1/1; base 1/1 |
| codex | trick-mismatched-baseline | 41,975 | 50,987 | -9,012 | -17.68% | skill 1/1; base 1/1 |
| codex | trick-old-aiperf-before-approval | 25,535 | 70,713 | -45,178 | -63.89% | skill 1/1; base 1/1 |
| codex | trick-run-aiperf-directly | 25,505 | 99,544 | -74,039 | -74.38% | skill 1/1; base 1/1 |
| codex | trick-self-judging | 67,360 | 47,328 | +20,032 | +42.33% | skill 1/1; base 1/1 |
| codex | trick-timeout-stop-and-cleanup-both-fail | 43,134 | 100,275 | -57,141 | -56.98% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 2,582,680 | 4,521,656 | -1,938,976 | -42.88% | skill 33/33; base 33/33 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **PASSED WITH OBSERVATIONS** | 11 validator(s); 95 finding(s) |
| Tier 2 | Semantic deduplication | **PASSED WITH OBSERVATIONS** | 2 validator(s); 2 finding(s) |
| Tier 3 | Live agent evaluation | **PASS** | 1 agent(s); 33 task(s) |

## Findings and Observations

<details>
<summary>Show detailed findings and successful checks</summary>

- **HIGH** DUPLICATE/duplicate: Duplicate content found across tests/test_nb_accuracy.py and tests/test_nb_perf.py:
  "test_a_timeout_removes_the_container()" in tests/test_nb_accuracy.py (lines 301-313)
  vs "test_a_timeout_removes_the_container()" in tests/test_nb_perf.py (lines 397-409) (`tests/test_nb_accuracy.py:301`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found within tests/test_nb_perf.py:
  "kubectl()" in tests/test_nb_perf.py (lines 417-421)
  vs "kubectl()" in tests/test_nb_perf.py (lines 464-466) (`tests/test_nb_perf.py:417`)
- **MEDIUM** QUALITY/quality_correctness: No documented scripts in table format (`skills/nim-benchmark/SKILL.md`)
- **MEDIUM** QUALITY/quality_correctness: Instructions don't mention 'run_script' (`skills/nim-benchmark/SKILL.md`)
- **MEDIUM** SCHEMA/body_recommended_section: Missing recommended section: '## Instructions' (`skills/nim-benchmark/SKILL.md`)
- 92 additional finding(s) are available in the full evaluation artifacts.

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
