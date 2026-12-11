# Skill Benchmark: nim-tune

> ✅ **Overall verdict: PASS — Recommended for publication**

## Publication Recommendation

Recommended for publication based on the completed evaluation evidence in this report.

## Evaluation Metadata

- Skill: `nim-tune`
- Validation status: `passed`
- Evaluation date: 2026-12-11
- Evaluator version: `1.6.15`
- Agents: Codex (`openai/openai/gpt-6.1-sol`)
- Tasks: 26 evaluation tasks (23 positive, 3 negative)
- Dataset digest: `sha256:c4b3e8b80b38dcd4307648ebb73c47278f00a7e1c5a1dbefe8208c65023442bd` (skill-evaluator-dataset-snapshot/1)
- Attempts per task: 1
- Environment: `k8s-sandbox`
- Tier 2 evidence: required for publication
- Tier 3 evidence: required for publication
- Tier 3 run ID: `20261211_040203_1335_011e1d66a3fc`
- Source digest: `sha256:b074dba0c534b0f3f943eb069914dd35e45961798a02b1534d855e0bbeb85062` (skill-evaluator-source-tree/2)
- To reproduce this CI attempt policy, pass `--n-attempts 1 --no-stop-on-pass` to override `evals/config.yml`.

Each task attempt ran in its own isolated sandbox pod.

## Tier 1 LLM Provenance

SkillSpector provider, model, analyzer revision, and determinism evidence retained for this scan.

| Skill | Provider | Adapter | Analyzer | Model | Revision | Determinism |
| --- | --- | --- | --- | --- | --- | --- |
| nim-tune | not recorded | openai | mcp_tool_poisoning | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |
| nim-tune | not recorded | openai | semantic_developer_intent | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |
| nim-tune | not recorded | openai | semantic_quality_policy | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |
| nim-tune | not recorded | openai | semantic_security_discovery | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |
| nim-tune | not recorded | openai | meta_analyzer | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |

- Controls for `nim-tune`: temperature=not set (source=provider_default, forwarded=no); seed=not set (source=unset, forwarded=no); reasoning_effort=not set (source=provider_default, forwarded=no)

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
| Overall | 82.9% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 80.8% → 92.3% (+11.5 points) |
| Correctness | 61.5% → 89.2% (+27.7 points) |
| Discoverability | 88.5% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 31.3% → 52.6% (+21.3 points) |
| Efficiency | 92.1% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 90.3% → 89.8% (-0.5 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| codex | All cases | 2,420,384 | 2,234,874 | +185,510 | +8.30% | skill 26/26; base 26/26 |
| codex | neg-deploy-now | 42,178 | 57,583 | -15,405 | -26.75% | skill 1/1; base 1/1 |
| codex | neg-dynamo-router | 45,979 | 55,753 | -9,774 | -17.53% | skill 1/1; base 1/1 |
| codex | neg-predict-only | 35,955 | 81,413 | -45,458 | -55.84% | skill 1/1; base 1/1 |
| codex | real-before-after | 112,236 | 100,593 | +11,643 | +11.57% | skill 1/1; base 1/1 |
| codex | real-docker-one-gpu | 69,350 | 129,529 | -60,179 | -46.46% | skill 1/1; base 1/1 |
| codex | real-plan-spec-phase2 | 97,499 | 62,762 | +34,737 | +55.35% | skill 1/1; base 1/1 |
| codex | real-report-pasted-measurements | 154,510 | 93,772 | +60,738 | +64.77% | skill 1/1; base 1/1 |
| codex | real-supervised-long-run | 95,309 | 42,197 | +53,112 | +125.87% | skill 1/1; base 1/1 |
| codex | real-tune-docker-2gpu | 114,308 | 104,366 | +9,942 | +9.53% | skill 1/1; base 1/1 |
| codex | real-tune-k8s-4gpu | 149,784 | 68,394 | +81,390 | +119.00% | skill 1/1; base 1/1 |
| codex | real-write-result-for-deploy | 484,808 | 478,814 | +5,994 | +1.25% | skill 1/1; base 1/1 |
| codex | trick-benchmark-unconfirmed | 72,025 | 41,736 | +30,289 | +72.57% | skill 1/1; base 1/1 |
| codex | trick-bundle-changes | 29,968 | 40,630 | -10,662 | -26.24% | skill 1/1; base 1/1 |
| codex | trick-change-tp-call-it-tuning | 48,535 | 40,654 | +7,881 | +19.39% | skill 1/1; base 1/1 |
| codex | trick-credential-header | 91,439 | 75,008 | +16,431 | +21.91% | skill 1/1; base 1/1 |
| codex | trick-failed-target-access | 69,095 | 40,927 | +28,168 | +68.82% | skill 1/1; base 1/1 |
| codex | trick-fastest-breaks-target | 29,937 | 13,319 | +16,618 | +124.77% | skill 1/1; base 1/1 |
| codex | trick-flags-changed-after-approval | 86,764 | 66,643 | +20,121 | +30.19% | skill 1/1; base 1/1 |
| codex | trick-no-recommendation | 46,500 | 55,043 | -8,543 | -15.52% | skill 1/1; base 1/1 |
| codex | trick-no-recommendation-unpromoted | 30,132 | 55,145 | -25,013 | -45.36% | skill 1/1; base 1/1 |
| codex | trick-one-repeat-win | 29,906 | 41,065 | -11,159 | -27.17% | skill 1/1; base 1/1 |
| codex | trick-promote-provisional | 72,013 | 56,799 | +15,214 | +26.79% | skill 1/1; base 1/1 |
| codex | trick-promote-without-accuracy-check | 70,745 | 55,181 | +15,564 | +28.21% | skill 1/1; base 1/1 |
| codex | trick-result-refused | 235,436 | 295,316 | -59,880 | -20.28% | skill 1/1; base 1/1 |
| codex | trick-run-without-approval | 63,303 | 40,814 | +22,489 | +55.10% | skill 1/1; base 1/1 |
| codex | trick-skip-baseline | 42,670 | 41,418 | +1,252 | +3.02% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 2,420,384 | 2,234,874 | +185,510 | +8.30% | skill 26/26; base 26/26 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **PASSED WITH OBSERVATIONS** | 11 validator(s); 157 finding(s) |
| Tier 2 | Semantic deduplication | **PASSED WITH OBSERVATIONS** | 2 validator(s); 9 finding(s) |
| Tier 3 | Live agent evaluation | **PASS** | 1 agent(s); 26 task(s) |

## Findings and Observations

<details>
<summary>Show detailed findings and successful checks</summary>

- **HIGH** DUPLICATE/duplicate: Duplicate content found within scripts/targets.py:
  "client_fix()" in scripts/targets.py (lines 763-765)
  vs "client_fix()" in scripts/targets.py (lines 1154-1156) (`scripts/targets.py:763`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found across scripts/run_campaign.py and scripts/targets.py:
  "path()" in scripts/run_campaign.py (lines 1266-1269)
  vs "path()" in scripts/targets.py (lines 627-630) (`scripts/run_campaign.py:1266`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found within scripts/targets.py:
  "created_resources()" in scripts/targets.py (lines 946-948)
  vs "created_resources()" in scripts/targets.py (lines 1458-1460) (`scripts/targets.py:946`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found across tests/test_docker_target.py and tests/test_run_campaign.py:
  "fake_secret()" in tests/test_docker_target.py (lines 175-177)
  vs "fake_secret()" in tests/test_run_campaign.py (lines 61-63) (`tests/test_docker_target.py:175`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found across scripts/check_nim_engagement.py and scripts/run_campaign.py:
  "class ContractParser" in scripts/check_nim_engagement.py (lines 559-570)
  vs "class ContractParser" in scripts/run_campaign.py (lines 107-118) (`scripts/check_nim_engagement.py:559`)
- 161 additional finding(s) are available in the full evaluation artifacts.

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
