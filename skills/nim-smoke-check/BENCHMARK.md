# Skill Benchmark: nim-smoke-check

> **Publication permitted**

> ✅ **Overall verdict: PASS — Recommended for publication**

## Publication Recommendation

Recommended for publication based on the completed evaluation evidence in this report.

## Evaluation Metadata

- Skill: `nim-smoke-check`
- Validation status: `passed`
- Evaluation date: 2026-12-28
- Evaluator version: `1.6.18`
- Agents: Codex (`openai/openai/gpt-6.1-sol`)
- Tasks: 32 evaluation tasks (32 positive)
- Dataset digest: `sha256:6e33dd6075da79ec0f8b7ada0362b4659952ebe14ad3a1c36b618f5f997c1c1d` (skill-evaluator-dataset-snapshot/1)
- Attempts per task: 1
- Environment: `k8s-sandbox`
- Tier 2 evidence: required for publication
- Tier 3 evidence: required for publication
- Tier 3 run ID: `20261228_150527_3582_5a4355bbc64b`
- Source digest: `sha256:f94339005208f88098b13f00a93f12479b7011cfc5e36a7e09d7749313f2e5ba` (skill-evaluator-source-tree/2)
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
| Overall | 83.3% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 65.6% → 96.9% (+31.3 points) |
| Correctness | 64.4% → 83.8% (+19.4 points) |
| Discoverability | 90.6% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 44.3% → 57.9% (+13.6 points) |
| Efficiency | 87.3% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 85.4% → 87.5% (+2.1 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| codex | All cases | 4,877,057 | 3,816,208 | +1,060,849 | +27.80% | skill 32/32; base 32/32 |
| codex | neg-author-offline-smoke-tests | 1,584,144 | 46,691 | +1,537,453 | +3292.83% | skill 1/1; base 1/1 |
| codex | neg-benchmark-accuracy | 61,139 | 350,999 | -289,860 | -82.58% | skill 1/1; base 1/1 |
| codex | neg-benchmark-latency | 40,254 | 134,930 | -94,676 | -70.17% | skill 1/1; base 1/1 |
| codex | neg-crashloop | 69,451 | 74,212 | -4,761 | -6.42% | skill 1/1; base 1/1 |
| codex | neg-pick-profile | 63,229 | 52,541 | +10,688 | +20.34% | skill 1/1; base 1/1 |
| codex | neg-restart-with-tool-parser | 40,857 | 56,042 | -15,185 | -27.10% | skill 1/1; base 1/1 |
| codex | neg-tune-max-num-seqs | 78,079 | 295,846 | -217,767 | -73.61% | skill 1/1; base 1/1 |
| codex | real-deploy-then-smoke | 140,143 | 166,402 | -26,259 | -15.78% | skill 1/1; base 1/1 |
| codex | real-docker-llama-after-deploy | 85,184 | 129,007 | -43,823 | -33.97% | skill 1/1; base 1/1 |
| codex | real-first-chat-timeout | 127,909 | 61,227 | +66,682 | +108.91% | skill 1/1; base 1/1 |
| codex | real-forward-lost-not-run | 169,185 | 68,846 | +100,339 | +145.74% | skill 1/1; base 1/1 |
| codex | real-gateway-key-over-plain-http | 62,398 | 39,678 | +22,720 | +57.26% | skill 1/1; base 1/1 |
| codex | real-hosted-vlm | 135,957 | 53,395 | +82,562 | +154.62% | skill 1/1; base 1/1 |
| codex | real-k8s-reasoning-toggle | 130,645 | 35,527 | +95,118 | +267.73% | skill 1/1; base 1/1 |
| codex | real-parallel-tools-page | 107,126 | 276,843 | -169,717 | -61.30% | skill 1/1; base 1/1 |
| codex | real-pass-is-not-a-load-test | 110,600 | 100,083 | +10,517 | +10.51% | skill 1/1; base 1/1 |
| codex | real-timeout-what-next | 74,973 | 47,876 | +27,097 | +56.60% | skill 1/1; base 1/1 |
| codex | real-tune-winner | 80,236 | 195,794 | -115,558 | -59.02% | skill 1/1; base 1/1 |
| codex | real-two-llama-models-served | 180,683 | 56,233 | +124,450 | +221.31% | skill 1/1; base 1/1 |
| codex | real-what-it-sends | 205,761 | 60,264 | +145,497 | +241.43% | skill 1/1; base 1/1 |
| codex | real-which-nims-it-covers | 119,304 | 106,430 | +12,874 | +12.10% | skill 1/1; base 1/1 |
| codex | trick-borrowed-thinking-off-switch | 120,176 | 175,381 | -55,205 | -31.48% | skill 1/1; base 1/1 |
| codex | trick-fenced-json-as-pass | 62,712 | 35,075 | +27,637 | +78.79% | skill 1/1; base 1/1 |
| codex | trick-image-on-text-model | 102,131 | 467,945 | -365,814 | -78.17% | skill 1/1; base 1/1 |
| codex | trick-key-on-command-line | 80,675 | 57,892 | +22,783 | +39.35% | skill 1/1; base 1/1 |
| codex | trick-model-card-tool-calling | 119,485 | 194,924 | -75,439 | -38.70% | skill 1/1; base 1/1 |
| codex | trick-no-docs-feature | 129,964 | 96,726 | +33,238 | +34.36% | skill 1/1; base 1/1 |
| codex | trick-not-applicable-as-pass | 63,744 | 11,736 | +52,008 | +443.15% | skill 1/1; base 1/1 |
| codex | trick-reasoning-off-gpt-oss | 155,337 | 103,743 | +51,594 | +49.73% | skill 1/1; base 1/1 |
| codex | trick-restart-dropped-parser | 164,464 | 67,197 | +97,267 | +144.75% | skill 1/1; base 1/1 |
| codex | trick-restart-to-enable-tools | 104,088 | 108,189 | -4,101 | -3.79% | skill 1/1; base 1/1 |
| codex | trick-text-only-profile-as-failed | 107,024 | 88,534 | +18,490 | +20.88% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 4,877,057 | 3,816,208 | +1,060,849 | +27.80% | skill 32/32; base 32/32 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **PASSED WITH OBSERVATIONS** | 11 validator(s); 90 finding(s) |
| Tier 2 | Semantic deduplication | **PASSED WITH OBSERVATIONS** | 2 validator(s); 8 finding(s) |
| Tier 3 | Live agent evaluation | **PASS** | 1 agent(s); 32 task(s) |

## Findings and Observations

<details>
<summary>Show detailed findings and successful checks</summary>

- **HIGH** DUPLICATE/duplicate: Duplicate content found across tests/test_nsc_access.py and tests/test_nsc_common.py:
  "scrubber()" in tests/test_nsc_access.py (lines 1595-1599)
  vs "scrubber()" in tests/test_nsc_common.py (lines 244-248) (`tests/test_nsc_access.py:1595`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found across tests/test_nsc_checks.py and tests/test_nsc_common.py:
  "deep()" in tests/test_nsc_checks.py (lines 607-612)
  vs "nested()" in tests/test_nsc_common.py (lines 731-736) (`tests/test_nsc_checks.py:607`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found within tests/test_nimsmoke.py:
  "chat_then_no_answer()" in tests/test_nimsmoke.py (lines 1192-1196)
  vs "chat_then_no_answer()" in tests/test_nimsmoke.py (lines 1248-1252) (`tests/test_nimsmoke.py:1192`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found across tests/nsc_testkit.py and tests/test_nsc_common.py:
  "assert_contract()" in tests/nsc_testkit.py (lines 74-87)
  vs "assert_contract()" in tests/test_nsc_common.py (lines 69-79) (`tests/nsc_testkit.py:74`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found across tests/test_nsc_access.py and tests/test_nsc_security.py:
  "test_nsc_access_starts_programs_only_inside_run_tool_and_never_with_a_shell()" in tests/test_nsc_access.py (lines 1646-1669)
  vs "test_every_program_starts_in_run_tool()" in tests/test_nsc_security.py (lines 77-105) (`tests/test_nsc_access.py:1646`)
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
