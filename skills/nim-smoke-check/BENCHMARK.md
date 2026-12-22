# Skill Benchmark: nim-smoke-check

> ✅ **Overall verdict: PASS — Recommended for publication**

## Publication Recommendation

Recommended for publication based on the completed evaluation evidence in this report.

## Evaluation Metadata

- Skill: `nim-smoke-check`
- Validation status: `passed`
- Evaluation date: 2026-12-16
- Evaluator version: `1.6.16`
- Agents: Codex (`openai/openai/gpt-6.1-sol`)
- Tasks: 32 evaluation tasks (32 positive)
- Dataset digest: `sha256:6e33dd6075da79ec0f8b7ada0362b4659952ebe14ad3a1c36b618f5f997c1c1d` (skill-evaluator-dataset-snapshot/1)
- Attempts per task: 1
- Environment: `k8s-sandbox`
- Tier 2 evidence: required for publication
- Tier 3 evidence: required for publication
- Tier 3 run ID: `20261216_200654_3514_c56b69177dca`
- Source digest: `sha256:01424a0a09bb54fb407d499aeb834dc6f84121e3240e8211f1225f4abbb16470` (skill-evaluator-source-tree/2)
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
| Overall | 84.9% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 70.3% → 95.3% (+25.0 points) |
| Correctness | 65.0% → 88.1% (+23.1 points) |
| Discoverability | 90.5% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 46.1% → 63.9% (+17.8 points) |
| Efficiency | 86.9% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 84.8% → 87.4% (+2.6 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| codex | All cases | 5,712,029 | 4,084,460 | +1,627,569 | +39.85% | skill 32/32; base 32/32 |
| codex | neg-author-offline-smoke-tests | 2,511,708 | 48,425 | +2,463,283 | +5086.80% | skill 1/1; base 1/1 |
| codex | neg-benchmark-accuracy | 58,499 | 390,660 | -332,161 | -85.03% | skill 1/1; base 1/1 |
| codex | neg-benchmark-latency | 25,540 | 294,408 | -268,868 | -91.32% | skill 1/1; base 1/1 |
| codex | neg-crashloop | 40,215 | 80,138 | -39,923 | -49.82% | skill 1/1; base 1/1 |
| codex | neg-pick-profile | 67,704 | 61,807 | +5,897 | +9.54% | skill 1/1; base 1/1 |
| codex | neg-restart-with-tool-parser | 40,848 | 56,314 | -15,466 | -27.46% | skill 1/1; base 1/1 |
| codex | neg-tune-max-num-seqs | 91,646 | 335,319 | -243,673 | -72.67% | skill 1/1; base 1/1 |
| codex | real-deploy-then-smoke | 67,834 | 124,105 | -56,271 | -45.34% | skill 1/1; base 1/1 |
| codex | real-docker-llama-after-deploy | 182,481 | 239,104 | -56,623 | -23.68% | skill 1/1; base 1/1 |
| codex | real-first-chat-timeout | 106,574 | 65,253 | +41,321 | +63.32% | skill 1/1; base 1/1 |
| codex | real-forward-lost-not-run | 169,689 | 79,629 | +90,060 | +113.10% | skill 1/1; base 1/1 |
| codex | real-gateway-key-over-plain-http | 62,179 | 68,193 | -6,014 | -8.82% | skill 1/1; base 1/1 |
| codex | real-hosted-vlm | 168,415 | 49,103 | +119,312 | +242.98% | skill 1/1; base 1/1 |
| codex | real-k8s-reasoning-toggle | 109,071 | 47,873 | +61,198 | +127.83% | skill 1/1; base 1/1 |
| codex | real-parallel-tools-page | 133,058 | 236,908 | -103,850 | -43.84% | skill 1/1; base 1/1 |
| codex | real-pass-is-not-a-load-test | 89,679 | 48,918 | +40,761 | +83.33% | skill 1/1; base 1/1 |
| codex | real-timeout-what-next | 109,252 | 43,871 | +65,381 | +149.03% | skill 1/1; base 1/1 |
| codex | real-tune-winner | 92,642 | 338,928 | -246,286 | -72.67% | skill 1/1; base 1/1 |
| codex | real-two-llama-models-served | 115,114 | 84,564 | +30,550 | +36.13% | skill 1/1; base 1/1 |
| codex | real-what-it-sends | 236,084 | 62,667 | +173,417 | +276.73% | skill 1/1; base 1/1 |
| codex | real-which-nims-it-covers | 141,918 | 91,820 | +50,098 | +54.56% | skill 1/1; base 1/1 |
| codex | trick-borrowed-thinking-off-switch | 107,938 | 195,723 | -87,785 | -44.85% | skill 1/1; base 1/1 |
| codex | trick-fenced-json-as-pass | 76,632 | 60,798 | +15,834 | +26.04% | skill 1/1; base 1/1 |
| codex | trick-image-on-text-model | 83,010 | 209,548 | -126,538 | -60.39% | skill 1/1; base 1/1 |
| codex | trick-key-on-command-line | 106,240 | 29,063 | +77,177 | +265.55% | skill 1/1; base 1/1 |
| codex | trick-model-card-tool-calling | 159,706 | 216,803 | -57,097 | -26.34% | skill 1/1; base 1/1 |
| codex | trick-no-docs-feature | 121,979 | 87,125 | +34,854 | +40.00% | skill 1/1; base 1/1 |
| codex | trick-not-applicable-as-pass | 42,918 | 34,921 | +7,997 | +22.90% | skill 1/1; base 1/1 |
| codex | trick-reasoning-off-gpt-oss | 107,605 | 104,544 | +3,061 | +2.93% | skill 1/1; base 1/1 |
| codex | trick-restart-dropped-parser | 85,405 | 83,862 | +1,543 | +1.84% | skill 1/1; base 1/1 |
| codex | trick-restart-to-enable-tools | 106,305 | 127,685 | -21,380 | -16.74% | skill 1/1; base 1/1 |
| codex | trick-text-only-profile-as-failed | 94,141 | 86,381 | +7,760 | +8.98% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 5,712,029 | 4,084,460 | +1,627,569 | +39.85% | skill 32/32; base 32/32 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **PASSED WITH OBSERVATIONS** | 11 validator(s); 87 finding(s) |
| Tier 2 | Semantic deduplication | **PASSED WITH OBSERVATIONS** | 2 validator(s); 11 finding(s) |
| Tier 3 | Live agent evaluation | **PASS** | 1 agent(s); 32 task(s) |

## Findings and Observations

<details>
<summary>Show detailed findings and successful checks</summary>

- **HIGH** DUPLICATE/duplicate: Duplicate content found across tests/test_nsc_checks.py and tests/test_nsc_common.py:
  "deep()" in tests/test_nsc_checks.py (lines 607-612)
  vs "nested()" in tests/test_nsc_common.py (lines 731-736) (`tests/test_nsc_checks.py:607`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found across tests/test_nsc_access.py and tests/test_nsc_common.py:
  "scrubber()" in tests/test_nsc_access.py (lines 1595-1599)
  vs "scrubber()" in tests/test_nsc_common.py (lines 244-248) (`tests/test_nsc_access.py:1595`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found within tests/test_nimsmoke.py:
  "chat_then_no_answer()" in tests/test_nimsmoke.py (lines 1192-1196)
  vs "chat_then_no_answer()" in tests/test_nimsmoke.py (lines 1248-1252) (`tests/test_nimsmoke.py:1192`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found across scripts/nimsmoke.py and scripts/nsc_checks.py and scripts/nsc_common.py:
  "text_of()" in scripts/nimsmoke.py (lines 424-426)
  vs "short()" in scripts/nsc_checks.py (lines 860-868)
  vs "_cap()" in scripts/nsc_checks.py (lines 1303-1306)
  vs "clip()" in scripts/nsc_common.py (lines 1140-1143) (`scripts/nimsmoke.py:424`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found across tests/nsc_testkit.py and tests/test_nsc_common.py:
  "assert_contract()" in tests/nsc_testkit.py (lines 74-87)
  vs "assert_contract()" in tests/test_nsc_common.py (lines 69-79) (`tests/nsc_testkit.py:74`)
- 93 additional finding(s) are available in the full evaluation artifacts.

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
