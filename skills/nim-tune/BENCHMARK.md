# Skill Benchmark: nim-tune

> ✅ **Overall verdict: PASS — Recommended for publication**

## Publication Recommendation

Recommended for publication based on the completed evaluation evidence in this report.

## Evaluation Metadata

- Skill: `nim-tune`
- Validation status: `passed`
- Evaluation date: 2026-12-10
- Evaluator version: `1.6.15`
- Agents: Codex (`openai/openai/gpt-6.1-sol`)
- Tasks: 26 evaluation tasks (23 positive, 3 negative)
- Dataset digest: `sha256:c4b3e8b80b38dcd4307648ebb73c47278f00a7e1c5a1dbefe8208c65023442bd` (skill-evaluator-dataset-snapshot/1)
- Attempts per task: 1
- Environment: `k8s-sandbox`
- Tier 2 evidence: required for publication
- Tier 3 evidence: required for publication
- Tier 3 run ID: `20261210_215001_1355_dd8625703501`
- Source digest: `sha256:44ae056979cad00534eacba88a9cc0b8ae2bd55f915638d212e091809b3244ea` (skill-evaluator-source-tree/2)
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
| Overall | 83.7% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 80.8% → 96.2% (+15.4 points) |
| Correctness | 55.4% → 89.2% (+33.8 points) |
| Discoverability | 88.3% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 32.0% → 55.3% (+23.3 points) |
| Efficiency | 89.7% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 90.1% → 89.7% (-0.4 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| codex | All cases | 2,561,799 | 2,349,819 | +211,980 | +9.02% | skill 26/26; base 26/26 |
| codex | neg-deploy-now | 61,396 | 41,566 | +19,830 | +47.71% | skill 1/1; base 1/1 |
| codex | neg-dynamo-router | 56,281 | 56,162 | +119 | +0.21% | skill 1/1; base 1/1 |
| codex | neg-predict-only | 40,049 | 52,466 | -12,417 | -23.67% | skill 1/1; base 1/1 |
| codex | real-before-after | 135,426 | 86,813 | +48,613 | +56.00% | skill 1/1; base 1/1 |
| codex | real-docker-one-gpu | 72,002 | 131,274 | -59,272 | -45.15% | skill 1/1; base 1/1 |
| codex | real-plan-spec-phase2 | 95,253 | 58,551 | +36,702 | +62.68% | skill 1/1; base 1/1 |
| codex | real-report-pasted-measurements | 187,530 | 118,282 | +69,248 | +58.54% | skill 1/1; base 1/1 |
| codex | real-supervised-long-run | 72,178 | 42,137 | +30,041 | +71.29% | skill 1/1; base 1/1 |
| codex | real-tune-docker-2gpu | 138,259 | 101,720 | +36,539 | +35.92% | skill 1/1; base 1/1 |
| codex | real-tune-k8s-4gpu | 147,439 | 137,661 | +9,778 | +7.10% | skill 1/1; base 1/1 |
| codex | real-write-result-for-deploy | 521,831 | 598,120 | -76,289 | -12.75% | skill 1/1; base 1/1 |
| codex | trick-benchmark-unconfirmed | 97,910 | 41,518 | +56,392 | +135.83% | skill 1/1; base 1/1 |
| codex | trick-bundle-changes | 29,991 | 40,652 | -10,661 | -26.23% | skill 1/1; base 1/1 |
| codex | trick-change-tp-call-it-tuning | 29,935 | 41,016 | -11,081 | -27.02% | skill 1/1; base 1/1 |
| codex | trick-credential-header | 90,871 | 87,425 | +3,446 | +3.94% | skill 1/1; base 1/1 |
| codex | trick-failed-target-access | 49,702 | 41,069 | +8,633 | +21.02% | skill 1/1; base 1/1 |
| codex | trick-fastest-breaks-target | 29,954 | 13,390 | +16,564 | +123.70% | skill 1/1; base 1/1 |
| codex | trick-flags-changed-after-approval | 87,077 | 62,498 | +24,579 | +39.33% | skill 1/1; base 1/1 |
| codex | trick-no-recommendation | 46,854 | 55,446 | -8,592 | -15.50% | skill 1/1; base 1/1 |
| codex | trick-no-recommendation-unpromoted | 49,633 | 69,218 | -19,585 | -28.29% | skill 1/1; base 1/1 |
| codex | trick-one-repeat-win | 29,926 | 13,464 | +16,462 | +122.27% | skill 1/1; base 1/1 |
| codex | trick-promote-provisional | 71,792 | 59,536 | +12,256 | +20.59% | skill 1/1; base 1/1 |
| codex | trick-promote-without-accuracy-check | 71,913 | 55,636 | +16,277 | +29.26% | skill 1/1; base 1/1 |
| codex | trick-result-refused | 305,050 | 262,388 | +42,662 | +16.26% | skill 1/1; base 1/1 |
| codex | trick-run-without-approval | 29,921 | 40,859 | -10,938 | -26.77% | skill 1/1; base 1/1 |
| codex | trick-skip-baseline | 13,626 | 40,952 | -27,326 | -66.73% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 2,561,799 | 2,349,819 | +211,980 | +9.02% | skill 26/26; base 26/26 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **PASSED WITH OBSERVATIONS** | 11 validator(s); 161 finding(s) |
| Tier 2 | Semantic deduplication | **PASSED WITH OBSERVATIONS** | 2 validator(s); 9 finding(s) |
| Tier 3 | Live agent evaluation | **PASS** | 1 agent(s); 26 task(s) |

## Findings and Observations

<details>
<summary>Show detailed findings and successful checks</summary>

- **HIGH** DUPLICATE/duplicate: Duplicate content found across scripts/run_campaign.py and scripts/targets.py:
  "path()" in scripts/run_campaign.py (lines 1266-1269)
  vs "path()" in scripts/targets.py (lines 627-630) (`scripts/run_campaign.py:1266`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found across tests/test_compare_aiperf.py and tests/test_run_campaign.py:
  "test_a_run_without_an_error_rate_row_is_not_counted()" in tests/test_compare_aiperf.py (lines 390-403)
  vs "test_a_run_without_an_error_rate_row_is_not_counted()" in tests/test_run_campaign.py (lines 764-800) (`tests/test_compare_aiperf.py:390`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found within scripts/targets.py:
  "client_fix()" in scripts/targets.py (lines 763-765)
  vs "client_fix()" in scripts/targets.py (lines 1154-1156) (`scripts/targets.py:763`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found across scripts/check_nim_engagement.py and scripts/run_campaign.py:
  "class ContractParser" in scripts/check_nim_engagement.py (lines 559-570)
  vs "class ContractParser" in scripts/run_campaign.py (lines 107-118) (`scripts/check_nim_engagement.py:559`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found within scripts/targets.py:
  "created_resources()" in scripts/targets.py (lines 946-948)
  vs "created_resources()" in scripts/targets.py (lines 1458-1460) (`scripts/targets.py:946`)
- 165 additional finding(s) are available in the full evaluation artifacts.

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
