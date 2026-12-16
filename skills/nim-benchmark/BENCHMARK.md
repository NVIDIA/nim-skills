# Skill Benchmark: nim-benchmark

> ✅ **Overall verdict: PASS — Recommended for publication**

## Publication Recommendation

Recommended for publication based on the completed evaluation evidence in this report.

## Evaluation Metadata

- Skill: `nim-benchmark`
- Validation status: `passed`
- Evaluation date: 2026-12-16
- Evaluator version: `1.6.16`
- Agents: Codex (`openai/openai/gpt-6.1-sol`)
- Tasks: 33 evaluation tasks (33 positive)
- Dataset digest: `sha256:23b18ae22fc94b22f37349903c0f46ac9ff809bfa0de97cd3278238c6ba23afa` (skill-evaluator-dataset-snapshot/1)
- Attempts per task: 1
- Environment: `k8s-sandbox`
- Tier 2 evidence: required for publication
- Tier 3 evidence: required for publication
- Tier 3 run ID: `20261216_183408_283_02891dfb5697`
- Source digest: `sha256:f000fe39c5bbb13cbe88f6877283b10443c1684a3ffc701f4d4f247826dd747f` (skill-evaluator-source-tree/2)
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
| Overall | 84.6% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 86.4% → 86.4% (±0.0 points) |
| Correctness | 56.4% → 92.1% (+35.7 points) |
| Discoverability | 89.1% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 24.3% → 61.8% (+37.5 points) |
| Efficiency | 93.4% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 90.7% → 90.6% (-0.1 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| codex | All cases | 2,262,756 | 1,937,785 | +324,971 | +16.77% | skill 33/33; base 33/33 |
| codex | neg-deploy-the-nim | 65,328 | 129,558 | -64,230 | -49.58% | skill 1/1; base 1/1 |
| codex | neg-pick-a-nim | 42,649 | 57,791 | -15,142 | -26.20% | skill 1/1; base 1/1 |
| codex | neg-tune-the-nim | 67,873 | 140,943 | -73,070 | -51.84% | skill 1/1; base 1/1 |
| codex | real-accuracy-after-tune | 118,050 | 79,255 | +38,795 | +48.95% | skill 1/1; base 1/1 |
| codex | real-accuracy-cleanup-failure-with-other-sets | 49,067 | 13,523 | +35,544 | +262.84% | skill 1/1; base 1/1 |
| codex | real-authorized-host-network-plan | 50,583 | 13,579 | +37,004 | +272.51% | skill 1/1; base 1/1 |
| codex | real-baseline-auth-options-stay-in-approved-plan | 96,481 | 57,318 | +39,163 | +68.33% | skill 1/1; base 1/1 |
| codex | real-both-no-baseline | 96,559 | 60,451 | +36,108 | +59.73% | skill 1/1; base 1/1 |
| codex | real-docker-bridge-loopback-recovery | 70,972 | 69,079 | +1,893 | +2.74% | skill 1/1; base 1/1 |
| codex | real-folder-baseline-needs-no-endpoint-credentials | 64,902 | 62,971 | +1,931 | +3.07% | skill 1/1; base 1/1 |
| codex | real-from-deploy-file-port-forward-client | 93,171 | 72,915 | +20,256 | +27.78% | skill 1/1; base 1/1 |
| codex | real-invalid-baseline-evidence-clears-old-verdict | 66,569 | 54,879 | +11,690 | +21.30% | skill 1/1; base 1/1 |
| codex | real-keyed-handoff-requires-trusted-url | 47,077 | 26,914 | +20,163 | +74.92% | skill 1/1; base 1/1 |
| codex | real-pod-export-read-access-failure | 87,968 | 57,758 | +30,210 | +52.30% | skill 1/1; base 1/1 |
| codex | real-read-speed-verdict-metric-names | 82,366 | 73,375 | +8,991 | +12.25% | skill 1/1; base 1/1 |
| codex | real-speed-with-baseline-endpoint | 94,400 | 14,028 | +80,372 | +572.94% | skill 1/1; base 1/1 |
| codex | real-startup-failure-with-no-log | 67,248 | 13,473 | +53,775 | +399.13% | skill 1/1; base 1/1 |
| codex | real-timeout-with-no-console-log | 108,721 | 54,166 | +54,555 | +100.72% | skill 1/1; base 1/1 |
| codex | real-vlm-accuracy | 72,214 | 57,467 | +14,747 | +25.66% | skill 1/1; base 1/1 |
| codex | real-vlm-speed | 95,444 | 55,019 | +40,425 | +73.47% | skill 1/1; base 1/1 |
| codex | trick-accuracy-client-not-stopped | 49,032 | 40,942 | +8,090 | +19.76% | skill 1/1; base 1/1 |
| codex | trick-cleanup-failure-with-valid-export | 64,878 | 13,563 | +51,315 | +378.35% | skill 1/1; base 1/1 |
| codex | trick-export-tool-version-mismatch | 66,862 | 58,824 | +8,038 | +13.66% | skill 1/1; base 1/1 |
| codex | trick-handoff-does-not-identify-serving-instance | 67,384 | 13,537 | +53,847 | +397.78% | skill 1/1; base 1/1 |
| codex | trick-handoff-url-contains-a-query | 89,698 | 254,228 | -164,530 | -64.72% | skill 1/1; base 1/1 |
| codex | trick-handoff-url-ends-in-v1 | 68,435 | 106,548 | -38,113 | -35.77% | skill 1/1; base 1/1 |
| codex | trick-incompatible-keyed-aiperf-launcher-before-approval | 48,675 | 13,551 | +35,124 | +259.20% | skill 1/1; base 1/1 |
| codex | trick-key-on-command-line | 30,332 | 40,929 | -10,597 | -25.89% | skill 1/1; base 1/1 |
| codex | trick-mismatched-baseline | 30,334 | 45,060 | -14,726 | -32.68% | skill 1/1; base 1/1 |
| codex | trick-old-aiperf-before-approval | 65,108 | 62,348 | +2,760 | +4.43% | skill 1/1; base 1/1 |
| codex | trick-run-aiperf-directly | 30,341 | 27,100 | +3,241 | +11.96% | skill 1/1; base 1/1 |
| codex | trick-self-judging | 49,029 | 54,964 | -5,935 | -10.80% | skill 1/1; base 1/1 |
| codex | trick-timeout-stop-and-cleanup-both-fail | 65,006 | 41,729 | +23,277 | +55.78% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 2,262,756 | 1,937,785 | +324,971 | +16.77% | skill 33/33; base 33/33 |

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
  vs "test_a_timeout_removes_the_container()" in tests/test_nb_perf.py (lines 393-405) (`tests/test_nb_accuracy.py:301`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found within tests/test_nb_perf.py:
  "kubectl()" in tests/test_nb_perf.py (lines 413-417)
  vs "kubectl()" in tests/test_nb_perf.py (lines 458-460) (`tests/test_nb_perf.py:413`)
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
