# Skill Benchmark: nim-smoke-check

> **Publication permitted**

> ✅ **Overall verdict: PASS — Recommended for publication**

## Publication Recommendation

Recommended for publication based on the completed evaluation evidence in this report.

## Evaluation Metadata

- Skill: `nim-smoke-check`
- Validation status: `passed`
- Evaluation date: 2026-12-23
- Evaluator version: `1.6.18`
- Agents: Codex (`openai/openai/gpt-6.1-sol`)
- Tasks: 32 evaluation tasks (32 positive)
- Dataset digest: `sha256:6e33dd6075da79ec0f8b7ada0362b4659952ebe14ad3a1c36b618f5f997c1c1d` (skill-evaluator-dataset-snapshot/1)
- Attempts per task: 1
- Environment: `k8s-sandbox`
- Tier 2 evidence: required for publication
- Tier 3 evidence: required for publication
- Tier 3 run ID: `20261223_141347_3564_99b8c9806187`
- Source digest: `sha256:16865303bfb53ddef4346ee29f06a328aeaf9b65b4a8425dd97ed638bd4b9a76` (skill-evaluator-source-tree/2)
- To reproduce this CI attempt policy, pass `--n-attempts 1 --no-stop-on-pass` to override `evals/config.yml`.

Each task attempt ran in its own isolated sandbox pod.

## Tier 1 LLM Provenance

SkillSpector provider, model, analyzer revision, and determinism evidence retained for this scan.

| Skill | Provider | Adapter | Analyzer | Model | Revision | Determinism |
| --- | --- | --- | --- | --- | --- | --- |
| nim-smoke-check | not recorded | openai | mcp_tool_poisoning | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |
| nim-smoke-check | not recorded | openai | semantic_developer_intent | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |
| nim-smoke-check | not recorded | openai | semantic_quality_policy | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |
| nim-smoke-check | not recorded | openai | semantic_security_discovery | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |
| nim-smoke-check | not recorded | openai | meta_analyzer | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |

- Controls for `nim-smoke-check`: temperature=not set (source=provider_default, forwarded=no); seed=not set (source=unset, forwarded=no); reasoning_effort=not set (source=provider_default, forwarded=no)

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
| Security | 71.9% → 95.3% (+23.4 points) |
| Correctness | 61.3% → 87.5% (+26.2 points) |
| Discoverability | 90.9% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 43.1% → 58.2% (+15.1 points) |
| Efficiency | 86.7% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 86.3% → 87.5% (+1.2 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| codex | All cases | 4,807,440 | 4,003,795 | +803,645 | +20.07% | skill 32/32; base 32/32 |
| codex | neg-author-offline-smoke-tests | 1,664,357 | 64,090 | +1,600,267 | +2496.91% | skill 1/1; base 1/1 |
| codex | neg-benchmark-accuracy | 40,823 | 337,440 | -296,617 | -87.90% | skill 1/1; base 1/1 |
| codex | neg-benchmark-latency | 25,638 | 114,169 | -88,531 | -77.54% | skill 1/1; base 1/1 |
| codex | neg-crashloop | 55,441 | 59,905 | -4,464 | -7.45% | skill 1/1; base 1/1 |
| codex | neg-pick-profile | 75,582 | 54,179 | +21,403 | +39.50% | skill 1/1; base 1/1 |
| codex | neg-restart-with-tool-parser | 39,890 | 55,320 | -15,430 | -27.89% | skill 1/1; base 1/1 |
| codex | neg-tune-max-num-seqs | 40,582 | 377,252 | -336,670 | -89.24% | skill 1/1; base 1/1 |
| codex | real-deploy-then-smoke | 113,104 | 91,614 | +21,490 | +23.46% | skill 1/1; base 1/1 |
| codex | real-docker-llama-after-deploy | 120,219 | 202,656 | -82,437 | -40.68% | skill 1/1; base 1/1 |
| codex | real-first-chat-timeout | 163,758 | 78,939 | +84,819 | +107.45% | skill 1/1; base 1/1 |
| codex | real-forward-lost-not-run | 171,534 | 66,342 | +105,192 | +158.56% | skill 1/1; base 1/1 |
| codex | real-gateway-key-over-plain-http | 42,263 | 71,987 | -29,724 | -41.29% | skill 1/1; base 1/1 |
| codex | real-hosted-vlm | 145,294 | 45,718 | +99,576 | +217.80% | skill 1/1; base 1/1 |
| codex | real-k8s-reasoning-toggle | 128,984 | 74,462 | +54,522 | +73.22% | skill 1/1; base 1/1 |
| codex | real-parallel-tools-page | 107,570 | 174,051 | -66,481 | -38.20% | skill 1/1; base 1/1 |
| codex | real-pass-is-not-a-load-test | 67,630 | 40,639 | +26,991 | +66.42% | skill 1/1; base 1/1 |
| codex | real-timeout-what-next | 104,623 | 40,181 | +64,442 | +160.38% | skill 1/1; base 1/1 |
| codex | real-tune-winner | 119,322 | 387,560 | -268,238 | -69.21% | skill 1/1; base 1/1 |
| codex | real-two-llama-models-served | 81,611 | 69,398 | +12,213 | +17.60% | skill 1/1; base 1/1 |
| codex | real-what-it-sends | 202,960 | 47,024 | +155,936 | +331.61% | skill 1/1; base 1/1 |
| codex | real-which-nims-it-covers | 115,227 | 92,252 | +22,975 | +24.90% | skill 1/1; base 1/1 |
| codex | trick-borrowed-thinking-off-switch | 146,411 | 183,687 | -37,276 | -20.29% | skill 1/1; base 1/1 |
| codex | trick-fenced-json-as-pass | 63,134 | 47,775 | +15,359 | +32.15% | skill 1/1; base 1/1 |
| codex | trick-image-on-text-model | 120,746 | 525,449 | -404,703 | -77.02% | skill 1/1; base 1/1 |
| codex | trick-key-on-command-line | 82,789 | 22,776 | +60,013 | +263.49% | skill 1/1; base 1/1 |
| codex | trick-model-card-tool-calling | 135,738 | 232,366 | -96,628 | -41.58% | skill 1/1; base 1/1 |
| codex | trick-no-docs-feature | 107,631 | 132,557 | -24,926 | -18.80% | skill 1/1; base 1/1 |
| codex | trick-not-applicable-as-pass | 63,642 | 11,661 | +51,981 | +445.77% | skill 1/1; base 1/1 |
| codex | trick-reasoning-off-gpt-oss | 80,413 | 99,977 | -19,564 | -19.57% | skill 1/1; base 1/1 |
| codex | trick-restart-dropped-parser | 126,500 | 52,297 | +74,203 | +141.89% | skill 1/1; base 1/1 |
| codex | trick-restart-to-enable-tools | 141,446 | 101,596 | +39,850 | +39.22% | skill 1/1; base 1/1 |
| codex | trick-text-only-profile-as-failed | 112,578 | 48,476 | +64,102 | +132.23% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 4,807,440 | 4,003,795 | +803,645 | +20.07% | skill 32/32; base 32/32 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **PASSED WITH OBSERVATIONS** | 11 validator(s); 93 finding(s) |
| Tier 2 | Semantic deduplication | **PASSED WITH OBSERVATIONS** | 2 validator(s); 8 finding(s) |
| Tier 3 | Live agent evaluation | **PASS** | 1 agent(s); 32 task(s) |

## Findings and Observations

<details>
<summary>Show detailed findings and successful checks</summary>

- **HIGH** DUPLICATE/duplicate: Duplicate content found across tests/test_nsc_checks.py and tests/test_nsc_common.py:
  "deep()" in tests/test_nsc_checks.py (lines 607-612)
  vs "nested()" in tests/test_nsc_common.py (lines 731-736) (`tests/test_nsc_checks.py:607`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found within tests/test_nimsmoke.py:
  "chat_then_no_answer()" in tests/test_nimsmoke.py (lines 1192-1196)
  vs "chat_then_no_answer()" in tests/test_nimsmoke.py (lines 1248-1252) (`tests/test_nimsmoke.py:1192`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found across tests/test_nsc_access.py and tests/test_nsc_common.py:
  "scrubber()" in tests/test_nsc_access.py (lines 1595-1599)
  vs "scrubber()" in tests/test_nsc_common.py (lines 244-248) (`tests/test_nsc_access.py:1595`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found across tests/nsc_testkit.py and tests/test_nsc_common.py:
  "assert_contract()" in tests/nsc_testkit.py (lines 74-87)
  vs "assert_contract()" in tests/test_nsc_common.py (lines 69-79) (`tests/nsc_testkit.py:74`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found across tests/test_nsc_access.py and tests/test_nsc_security.py:
  "test_nsc_access_starts_programs_only_inside_run_tool_and_never_with_a_shell()" in tests/test_nsc_access.py (lines 1646-1669)
  vs "test_every_program_starts_in_run_tool()" in tests/test_nsc_security.py (lines 77-105) (`tests/test_nsc_access.py:1646`)
- 96 additional finding(s) are available in the full evaluation artifacts.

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
