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
- Tier 3 run ID: `20261216_162643_3540_39fef3ab1c03`
- Source digest: `sha256:71e36283660895cddfe997e6874cf551b97ed5203e33380a9952b6dddfc27ba1` (skill-evaluator-source-tree/2)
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
| Overall | 84.0% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 70.3% → 96.9% (+26.6 points) |
| Correctness | 63.1% → 87.5% (+24.4 points) |
| Discoverability | 91.7% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 44.6% → 56.9% (+12.3 points) |
| Efficiency | 87.0% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 85.6% → 87.5% (+1.9 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| codex | All cases | 4,018,048 | 3,864,883 | +153,165 | +3.96% | skill 32/32; base 32/32 |
| codex | neg-author-offline-smoke-tests | 832,864 | 47,804 | +785,060 | +1642.25% | skill 1/1; base 1/1 |
| codex | neg-benchmark-accuracy | 42,726 | 302,495 | -259,769 | -85.88% | skill 1/1; base 1/1 |
| codex | neg-benchmark-latency | 39,794 | 186,831 | -147,037 | -78.70% | skill 1/1; base 1/1 |
| codex | neg-crashloop | 55,300 | 63,295 | -7,995 | -12.63% | skill 1/1; base 1/1 |
| codex | neg-pick-profile | 81,308 | 49,627 | +31,681 | +63.84% | skill 1/1; base 1/1 |
| codex | neg-restart-with-tool-parser | 40,837 | 34,939 | +5,898 | +16.88% | skill 1/1; base 1/1 |
| codex | neg-tune-max-num-seqs | 40,899 | 258,014 | -217,115 | -84.15% | skill 1/1; base 1/1 |
| codex | real-deploy-then-smoke | 136,181 | 148,914 | -12,733 | -8.55% | skill 1/1; base 1/1 |
| codex | real-docker-llama-after-deploy | 103,763 | 98,305 | +5,458 | +5.55% | skill 1/1; base 1/1 |
| codex | real-first-chat-timeout | 107,764 | 63,311 | +44,453 | +70.21% | skill 1/1; base 1/1 |
| codex | real-forward-lost-not-run | 147,245 | 106,870 | +40,375 | +37.78% | skill 1/1; base 1/1 |
| codex | real-gateway-key-over-plain-http | 61,273 | 66,173 | -4,900 | -7.40% | skill 1/1; base 1/1 |
| codex | real-hosted-vlm | 132,245 | 53,944 | +78,301 | +145.15% | skill 1/1; base 1/1 |
| codex | real-k8s-reasoning-toggle | 127,995 | 48,154 | +79,841 | +165.80% | skill 1/1; base 1/1 |
| codex | real-parallel-tools-page | 108,533 | 195,686 | -87,153 | -44.54% | skill 1/1; base 1/1 |
| codex | real-pass-is-not-a-load-test | 86,292 | 163,397 | -77,105 | -47.19% | skill 1/1; base 1/1 |
| codex | real-timeout-what-next | 85,408 | 44,352 | +41,056 | +92.57% | skill 1/1; base 1/1 |
| codex | real-tune-winner | 105,218 | 258,217 | -152,999 | -59.25% | skill 1/1; base 1/1 |
| codex | real-two-llama-models-served | 104,534 | 57,476 | +47,058 | +81.87% | skill 1/1; base 1/1 |
| codex | real-what-it-sends | 202,899 | 48,129 | +154,770 | +321.57% | skill 1/1; base 1/1 |
| codex | real-which-nims-it-covers | 119,071 | 86,962 | +32,109 | +36.92% | skill 1/1; base 1/1 |
| codex | trick-borrowed-thinking-off-switch | 95,387 | 246,256 | -150,869 | -61.27% | skill 1/1; base 1/1 |
| codex | trick-fenced-json-as-pass | 84,827 | 62,800 | +22,027 | +35.07% | skill 1/1; base 1/1 |
| codex | trick-image-on-text-model | 123,078 | 289,977 | -166,899 | -57.56% | skill 1/1; base 1/1 |
| codex | trick-key-on-command-line | 87,043 | 29,174 | +57,869 | +198.36% | skill 1/1; base 1/1 |
| codex | trick-model-card-tool-calling | 208,633 | 251,461 | -42,828 | -17.03% | skill 1/1; base 1/1 |
| codex | trick-no-docs-feature | 108,441 | 153,880 | -45,439 | -29.53% | skill 1/1; base 1/1 |
| codex | trick-not-applicable-as-pass | 63,929 | 34,867 | +29,062 | +83.35% | skill 1/1; base 1/1 |
| codex | trick-reasoning-off-gpt-oss | 109,486 | 105,980 | +3,506 | +3.31% | skill 1/1; base 1/1 |
| codex | trick-restart-dropped-parser | 135,515 | 71,631 | +63,884 | +89.18% | skill 1/1; base 1/1 |
| codex | trick-restart-to-enable-tools | 107,194 | 142,673 | -35,479 | -24.87% | skill 1/1; base 1/1 |
| codex | trick-text-only-profile-as-failed | 132,366 | 93,289 | +39,077 | +41.89% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 4,018,048 | 3,864,883 | +153,165 | +3.96% | skill 32/32; base 32/32 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **PASSED WITH OBSERVATIONS** | 11 validator(s); 90 finding(s) |
| Tier 2 | Semantic deduplication | **PASSED WITH OBSERVATIONS** | 2 validator(s); 14 finding(s) |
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
- **HIGH** DUPLICATE/duplicate: Duplicate content found across tests/test_nsc_common.py and tests/test_nsc_security.py:
  "test_read_key_refuses_a_key_too_short_to_mask()" in tests/test_nsc_common.py (lines 533-550)
  vs "test_a_key_too_short_to_mask_is_refused_before_any_request()" in tests/test_nsc_security.py (lines 400-414) (`tests/test_nsc_common.py:533`)
- 99 additional finding(s) are available in the full evaluation artifacts.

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
