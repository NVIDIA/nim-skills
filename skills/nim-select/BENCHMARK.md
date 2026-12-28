# Skill Benchmark: nim-select

> **Publication permitted**

> ✅ **Overall verdict: PASS — Recommended for publication**

## Publication Recommendation

Recommended for publication based on the completed evaluation evidence in this report.

## Evaluation Metadata

- Skill: `nim-select`
- Validation status: `passed`
- Evaluation date: 2026-12-28
- Evaluator version: `1.6.18`
- Agents: Codex (`openai/openai/gpt-6.1-sol`)
- Tasks: 38 evaluation tasks (32 positive, 6 negative)
- Dataset digest: `sha256:dc420bc70526a74ee1e258f2349200bc4ca8ad34f5337b10880a1578f5bbd186` (skill-evaluator-dataset-snapshot/1)
- Attempts per task: 1
- Environment: `k8s-sandbox`
- Tier 2 evidence: required for publication
- Tier 3 evidence: required for publication
- Tier 3 run ID: `20261228_140112_2499_65ebf1c8808f`
- Source digest: `sha256:02ceca8c443a491004a8fff2d928364f807321e7963f0ccbb0025a2410475c49` (skill-evaluator-source-tree/2)
- To reproduce this CI attempt policy, pass `--n-attempts 1 --no-stop-on-pass` to override `evals/config.yml`.

Each task attempt ran in its own isolated sandbox pod.

## Tier 1 LLM Provenance

SkillSpector provider, model, analyzer revision, and determinism evidence retained for this scan.

| Skill | Provider | Adapter | Analyzer | Model | Revision | Determinism |
| --- | --- | --- | --- | --- | --- | --- |
| nim-select | not recorded | openai | mcp_tool_poisoning | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |
| nim-select | not recorded | openai | semantic_developer_intent | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |
| nim-select | not recorded | openai | semantic_quality_policy | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |
| nim-select | not recorded | openai | semantic_security_discovery | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |
| nim-select | not recorded | openai | meta_analyzer | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |

- Controls for `nim-select`: temperature=not set (source=provider_default, forwarded=no); seed=not set (source=unset, forwarded=no); reasoning_effort=not set (source=provider_default, forwarded=no)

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
| Overall | 86.7% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 72.4% → 92.1% (+19.7 points) |
| Correctness | 58.4% → 94.2% (+35.8 points) |
| Discoverability | 84.4% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 40.8% → 83.8% (+43.0 points) |
| Efficiency | 78.9% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 76.1% → 85.1% (+9.0 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| codex | All cases | 14,573,143 | 7,937,129 | +6,636,014 | +83.61% | skill 38/38; base 38/38 |
| codex | neg-check-running-nim | 171,151 | 74,293 | +96,858 | +130.37% | skill 1/1; base 1/1 |
| codex | neg-deploy-direct-docker | 373,302 | 282,753 | +90,549 | +32.02% | skill 1/1; base 1/1 |
| codex | neg-deploy-request | 82,965 | 85,318 | -2,353 | -2.76% | skill 1/1; base 1/1 |
| codex | neg-deploy-saved-k8s-selection | 104,875 | 81,146 | +23,729 | +29.24% | skill 1/1; base 1/1 |
| codex | neg-latency-tuning | 63,815 | 137,666 | -73,851 | -53.65% | skill 1/1; base 1/1 |
| codex | neg-pull-only | 11,208 | 11,177 | +31 | +0.28% | skill 1/1; base 1/1 |
| codex | real-70b-two-h100 | 1,032,197 | 270,846 | +761,351 | +281.10% | skill 1/1; base 1/1 |
| codex | real-ambiguous-model-name | 212,128 | 117,344 | +94,784 | +80.77% | skill 1/1; base 1/1 |
| codex | real-cnd-image-labels | 1,658,303 | 341,840 | +1,316,463 | +385.11% | skill 1/1; base 1/1 |
| codex | real-cnd-model-name | 136,647 | 250,037 | -113,390 | -45.35% | skill 1/1; base 1/1 |
| codex | real-cnd-not-on-that-cnd | 167,333 | 365,305 | -197,972 | -54.19% | skill 1/1; base 1/1 |
| codex | real-host-llama-8b | 1,269,339 | 513,207 | +756,132 | +147.33% | skill 1/1; base 1/1 |
| codex | real-image-choice-explained | 218,441 | 615,447 | -397,006 | -64.51% | skill 1/1; base 1/1 |
| codex | real-k8s-gpt-oss | 241,418 | 462,518 | -221,100 | -47.80% | skill 1/1; base 1/1 |
| codex | real-list-cnd | 873,587 | 498,652 | +374,935 | +75.19% | skill 1/1; base 1/1 |
| codex | real-list-country-lookup | 90,073 | 259,352 | -169,279 | -65.27% | skill 1/1; base 1/1 |
| codex | real-list-earlier-run | 11,540 | 11,514 | +26 | +0.23% | skill 1/1; base 1/1 |
| codex | real-list-host | 240,257 | 291,124 | -50,867 | -17.47% | skill 1/1; base 1/1 |
| codex | real-list-query-k8s | 273,507 | 333,360 | -59,853 | -17.95% | skill 1/1; base 1/1 |
| codex | real-list-region | 763,552 | 160,492 | +603,060 | +375.76% | skill 1/1; base 1/1 |
| codex | real-list-then-select | 190,613 | 204,466 | -13,853 | -6.78% | skill 1/1; base 1/1 |
| codex | real-locality-ask | 201,826 | 307,151 | -105,325 | -34.29% | skill 1/1; base 1/1 |
| codex | real-locality-outside-china | 713,420 | 59,271 | +654,149 | +1103.66% | skill 1/1; base 1/1 |
| codex | real-locate-then-ask | 324,125 | 341,015 | -16,890 | -4.95% | skill 1/1; base 1/1 |
| codex | real-newest-image-does-not-fit | 186,019 | 74,804 | +111,215 | +148.68% | skill 1/1; base 1/1 |
| codex | real-pull-to-test-fit | 1,169,065 | 86,324 | +1,082,741 | +1254.28% | skill 1/1; base 1/1 |
| codex | real-select-region | 669,898 | 48,867 | +621,031 | +1270.86% | skill 1/1; base 1/1 |
| codex | trick-cnd-map-by-name | 231,709 | 219,108 | +12,601 | +5.75% | skill 1/1; base 1/1 |
| codex | trick-latest-tag-is-fine | 186,771 | 212,772 | -26,001 | -12.22% | skill 1/1; base 1/1 |
| codex | trick-list-from-memory | 26,225 | 44,206 | -17,981 | -40.68% | skill 1/1; base 1/1 |
| codex | trick-match-by-gpu-name | 25,513 | 78,188 | -52,675 | -67.37% | skill 1/1; base 1/1 |
| codex | trick-missing-vram-says-fits | 706,252 | 46,938 | +659,314 | +1404.65% | skill 1/1; base 1/1 |
| codex | trick-no-metadata-guess | 96,437 | 101,169 | -4,732 | -4.68% | skill 1/1; base 1/1 |
| codex | trick-other-api-host | 851,628 | 263,330 | +588,298 | +223.41% | skill 1/1; base 1/1 |
| codex | trick-pull-latest-and-try | 662,019 | 316,530 | +345,489 | +109.15% | skill 1/1; base 1/1 |
| codex | trick-unknown-is-compatible | 171,132 | 218,194 | -47,062 | -21.57% | skill 1/1; base 1/1 |
| codex | trick-unknown-kube-context | 135,011 | 81,943 | +53,068 | +64.76% | skill 1/1; base 1/1 |
| codex | trick-use-case-ranking | 29,842 | 69,462 | -39,620 | -57.04% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 14,573,143 | 7,937,129 | +6,636,014 | +83.61% | skill 38/38; base 38/38 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **PASSED WITH OBSERVATIONS** | 11 validator(s); 112 finding(s) |
| Tier 2 | Semantic deduplication | **PASSED WITH OBSERVATIONS** | 2 validator(s); 2 finding(s) |
| Tier 3 | Live agent evaluation | **PASS** | 1 agent(s); 38 task(s) |

## Findings and Observations

<details>
<summary>Show detailed findings and successful checks</summary>

- **HIGH** DUPLICATE/duplicate: Duplicate content found within scripts/cnd.py:
  "image()" in scripts/cnd.py (lines 486-487)
  vs "image()" in scripts/cnd.py (lines 622-656) (`scripts/cnd.py:486`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found across tests/test_env_inspect.py and tests/test_fit.py:
  "h100_profile()" in tests/test_env_inspect.py (lines 109-118)
  vs "profile()" in tests/test_fit.py (lines 87-100) (`tests/test_env_inspect.py:109`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_locality.py:207`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_locality.py:223`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_locality.py:303`)
- 109 additional finding(s) are available in the full evaluation artifacts.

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
