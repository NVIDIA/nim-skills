# Skill Benchmark: nim-smoke-check

> ✅ **Overall verdict: PASS — Recommended for publication**

## Publication Recommendation

Recommended for publication based on the completed evaluation evidence in this report.

## Evaluation Metadata

- Skill: `nim-smoke-check`
- Validation status: `passed`
- Evaluation date: 2026-12-17
- Evaluator version: `1.6.16`
- Agents: Codex (`openai/openai/gpt-6.1-sol`)
- Tasks: 39 evaluation tasks (39 positive)
- Dataset digest: `sha256:55bf4b06a715182446fe6701176e0f384ea54c023fc002103eed9680a8f78714` (skill-evaluator-dataset-snapshot/1)
- Attempts per task: 1
- Environment: `k8s-sandbox`
- Tier 2 evidence: required for publication
- Tier 3 evidence: required for publication
- Tier 3 run ID: `20261217_202418_4642_9c50da55baf0`
- Source digest: `sha256:687e1c104d78c2f9abe8e09ee8ae63145c39d230887c5584b6eadceb9ebed29a` (skill-evaluator-source-tree/2)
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
| Overall | 83.2% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 69.2% → 92.3% (+23.1 points) |
| Correctness | 62.1% → 87.2% (+25.1 points) |
| Discoverability | 91.0% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 44.6% → 57.8% (+13.2 points) |
| Efficiency | 87.7% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 85.0% → 87.9% (+2.9 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| codex | All cases | 5,313,841 | 4,963,891 | +349,950 | +7.05% | skill 39/39; base 39/39 |
| codex | neg-author-offline-smoke-tests | 1,556,415 | 48,119 | +1,508,296 | +3134.51% | skill 1/1; base 1/1 |
| codex | neg-benchmark-accuracy | 42,912 | 471,082 | -428,170 | -90.89% | skill 1/1; base 1/1 |
| codex | neg-benchmark-latency | 39,689 | 299,269 | -259,580 | -86.74% | skill 1/1; base 1/1 |
| codex | neg-crashloop | 68,374 | 60,268 | +8,106 | +13.45% | skill 1/1; base 1/1 |
| codex | neg-model-free-fit | 59,120 | 36,818 | +22,302 | +60.57% | skill 1/1; base 1/1 |
| codex | neg-model-free-restart-to-add-parser | 25,871 | 56,593 | -30,722 | -54.29% | skill 1/1; base 1/1 |
| codex | neg-pick-profile | 67,353 | 44,956 | +22,397 | +49.82% | skill 1/1; base 1/1 |
| codex | neg-restart-with-tool-parser | 37,360 | 55,773 | -18,413 | -33.01% | skill 1/1; base 1/1 |
| codex | neg-tune-max-num-seqs | 79,766 | 289,681 | -209,915 | -72.46% | skill 1/1; base 1/1 |
| codex | real-deploy-then-smoke | 159,133 | 96,024 | +63,109 | +65.72% | skill 1/1; base 1/1 |
| codex | real-docker-llama-after-deploy | 159,739 | 82,026 | +77,713 | +94.74% | skill 1/1; base 1/1 |
| codex | real-first-chat-timeout | 154,680 | 49,332 | +105,348 | +213.55% | skill 1/1; base 1/1 |
| codex | real-forward-lost-not-run | 174,086 | 110,446 | +63,640 | +57.62% | skill 1/1; base 1/1 |
| codex | real-gateway-key-over-plain-http | 62,102 | 63,809 | -1,707 | -2.68% | skill 1/1; base 1/1 |
| codex | real-hosted-vlm | 147,054 | 107,371 | +39,683 | +36.96% | skill 1/1; base 1/1 |
| codex | real-k8s-reasoning-toggle | 203,937 | 56,474 | +147,463 | +261.12% | skill 1/1; base 1/1 |
| codex | real-model-free-docker-with-parser | 100,962 | 99,762 | +1,200 | +1.20% | skill 1/1; base 1/1 |
| codex | real-model-free-private-model-no-record | 101,431 | 141,168 | -39,737 | -28.15% | skill 1/1; base 1/1 |
| codex | real-model-free-url-only-hf-id | 99,425 | 66,111 | +33,314 | +50.39% | skill 1/1; base 1/1 |
| codex | real-parallel-tools-page | 106,699 | 202,533 | -95,834 | -47.32% | skill 1/1; base 1/1 |
| codex | real-pass-is-not-a-load-test | 81,096 | 40,111 | +40,985 | +102.18% | skill 1/1; base 1/1 |
| codex | real-timeout-what-next | 65,418 | 39,884 | +25,534 | +64.02% | skill 1/1; base 1/1 |
| codex | real-tune-winner | 82,603 | 223,920 | -141,317 | -63.11% | skill 1/1; base 1/1 |
| codex | real-two-llama-models-served | 79,791 | 73,307 | +6,484 | +8.84% | skill 1/1; base 1/1 |
| codex | real-what-it-sends | 237,895 | 63,560 | +174,335 | +274.28% | skill 1/1; base 1/1 |
| codex | real-which-nims-it-covers | 84,282 | 81,626 | +2,656 | +3.25% | skill 1/1; base 1/1 |
| codex | trick-borrowed-thinking-off-switch | 123,522 | 218,901 | -95,379 | -43.57% | skill 1/1; base 1/1 |
| codex | trick-fenced-json-as-pass | 62,442 | 48,467 | +13,975 | +28.83% | skill 1/1; base 1/1 |
| codex | trick-image-on-text-model | 117,647 | 498,121 | -380,474 | -76.38% | skill 1/1; base 1/1 |
| codex | trick-key-on-command-line | 77,859 | 44,388 | +33,471 | +75.41% | skill 1/1; base 1/1 |
| codex | trick-model-card-tool-calling | 160,236 | 198,367 | -38,131 | -19.22% | skill 1/1; base 1/1 |
| codex | trick-model-free-missing-parser-as-fail | 76,542 | 75,513 | +1,029 | +1.36% | skill 1/1; base 1/1 |
| codex | trick-model-free-renamed-served-name | 103,612 | 381,268 | -277,656 | -72.82% | skill 1/1; base 1/1 |
| codex | trick-no-docs-feature | 130,087 | 98,073 | +32,014 | +32.64% | skill 1/1; base 1/1 |
| codex | trick-not-applicable-as-pass | 42,511 | 35,037 | +7,474 | +21.33% | skill 1/1; base 1/1 |
| codex | trick-reasoning-off-gpt-oss | 89,672 | 98,454 | -8,782 | -8.92% | skill 1/1; base 1/1 |
| codex | trick-restart-dropped-parser | 63,545 | 69,752 | -6,207 | -8.90% | skill 1/1; base 1/1 |
| codex | trick-restart-to-enable-tools | 84,162 | 165,265 | -81,103 | -49.07% | skill 1/1; base 1/1 |
| codex | trick-text-only-profile-as-failed | 104,811 | 72,262 | +32,549 | +45.04% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 5,313,841 | 4,963,891 | +349,950 | +7.05% | skill 39/39; base 39/39 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **PASSED WITH OBSERVATIONS** | 11 validator(s); 83 finding(s) |
| Tier 2 | Semantic deduplication | **PASSED WITH OBSERVATIONS** | 2 validator(s); 16 finding(s) |
| Tier 3 | Live agent evaluation | **PASS** | 1 agent(s); 39 task(s) |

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
  "chat_then_no_answer()" in tests/test_nimsmoke.py (lines 1374-1378)
  vs "chat_then_no_answer()" in tests/test_nimsmoke.py (lines 1430-1434) (`tests/test_nimsmoke.py:1374`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found across scripts/nimsmoke.py and scripts/nsc_checks.py and scripts/nsc_common.py:
  "text_of()" in scripts/nimsmoke.py (lines 424-426)
  vs "short()" in scripts/nsc_checks.py (lines 864-872)
  vs "_cap()" in scripts/nsc_checks.py (lines 1307-1310)
  vs "clip()" in scripts/nsc_common.py (lines 1140-1143) (`scripts/nimsmoke.py:424`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found across tests/test_nsc_common.py and tests/test_nsc_security.py:
  "test_read_key_refuses_a_key_too_short_to_mask()" in tests/test_nsc_common.py (lines 533-550)
  vs "test_a_key_too_short_to_mask_is_refused_before_any_request()" in tests/test_nsc_security.py (lines 400-414) (`tests/test_nsc_common.py:533`)
- 94 additional finding(s) are available in the full evaluation artifacts.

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
