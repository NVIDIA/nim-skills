# Skill Benchmark: nim-select

> ✅ **Overall verdict: PASS — Recommended for publication**

## Publication Recommendation

Recommended for publication based on the completed evaluation evidence in this report.

## Evaluation Metadata

- Skill: `nim-select`
- Validation status: `passed`
- Evaluation date: 2026-12-15
- Evaluator version: `1.6.16`
- Agents: Codex (`openai/openai/gpt-6.1-sol`)
- Tasks: 38 evaluation tasks (32 positive, 6 negative)
- Dataset digest: `sha256:dc420bc70526a74ee1e258f2349200bc4ca8ad34f5337b10880a1578f5bbd186` (skill-evaluator-dataset-snapshot/1)
- Attempts per task: 1
- Environment: `k8s-sandbox`
- Tier 2 evidence: required for publication
- Tier 3 evidence: required for publication
- Tier 3 run ID: `20261215_162349_2499_5263c29936d3`
- Source digest: `sha256:4a3225de641a0c65555216b9ae33ec5f9fd0a3ec2a0d7e53fa5984fbee228a32` (skill-evaluator-source-tree/2)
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
| Overall | 87.5% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 73.7% → 96.1% (+22.4 points) |
| Correctness | 59.0% → 94.7% (+35.7 points) |
| Discoverability | 85.4% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 39.3% → 81.8% (+42.5 points) |
| Efficiency | 79.2% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 76.9% → 84.8% (+7.9 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| codex | All cases | 13,623,536 | 7,444,601 | +6,178,935 | +83.00% | skill 38/38; base 38/38 |
| codex | neg-check-running-nim | 201,194 | 132,985 | +68,209 | +51.29% | skill 1/1; base 1/1 |
| codex | neg-deploy-direct-docker | 696,487 | 227,788 | +468,699 | +205.76% | skill 1/1; base 1/1 |
| codex | neg-deploy-request | 90,914 | 91,115 | -201 | -0.22% | skill 1/1; base 1/1 |
| codex | neg-deploy-saved-k8s-selection | 81,845 | 82,062 | -217 | -0.26% | skill 1/1; base 1/1 |
| codex | neg-latency-tuning | 81,125 | 95,664 | -14,539 | -15.20% | skill 1/1; base 1/1 |
| codex | neg-pull-only | 11,209 | 11,199 | +10 | +0.09% | skill 1/1; base 1/1 |
| codex | real-70b-two-h100 | 911,485 | 375,529 | +535,956 | +142.72% | skill 1/1; base 1/1 |
| codex | real-ambiguous-model-name | 221,646 | 76,970 | +144,676 | +187.96% | skill 1/1; base 1/1 |
| codex | real-cnd-image-labels | 1,228,451 | 194,230 | +1,034,221 | +532.47% | skill 1/1; base 1/1 |
| codex | real-cnd-model-name | 224,788 | 226,506 | -1,718 | -0.76% | skill 1/1; base 1/1 |
| codex | real-cnd-not-on-that-cnd | 159,224 | 366,409 | -207,185 | -56.54% | skill 1/1; base 1/1 |
| codex | real-host-llama-8b | 1,326,470 | 391,824 | +934,646 | +238.54% | skill 1/1; base 1/1 |
| codex | real-image-choice-explained | 228,849 | 420,555 | -191,706 | -45.58% | skill 1/1; base 1/1 |
| codex | real-k8s-gpt-oss | 299,260 | 574,279 | -275,019 | -47.89% | skill 1/1; base 1/1 |
| codex | real-list-cnd | 655,526 | 637,197 | +18,329 | +2.88% | skill 1/1; base 1/1 |
| codex | real-list-country-lookup | 114,068 | 277,856 | -163,788 | -58.95% | skill 1/1; base 1/1 |
| codex | real-list-earlier-run | 11,642 | 11,566 | +76 | +0.66% | skill 1/1; base 1/1 |
| codex | real-list-host | 187,527 | 342,549 | -155,022 | -45.26% | skill 1/1; base 1/1 |
| codex | real-list-query-k8s | 189,208 | 162,254 | +26,954 | +16.61% | skill 1/1; base 1/1 |
| codex | real-list-region | 707,040 | 283,370 | +423,670 | +149.51% | skill 1/1; base 1/1 |
| codex | real-list-then-select | 215,256 | 283,411 | -68,155 | -24.05% | skill 1/1; base 1/1 |
| codex | real-locality-ask | 239,511 | 293,974 | -54,463 | -18.53% | skill 1/1; base 1/1 |
| codex | real-locality-outside-china | 1,012,997 | 68,153 | +944,844 | +1386.36% | skill 1/1; base 1/1 |
| codex | real-locate-then-ask | 176,348 | 121,728 | +54,620 | +44.87% | skill 1/1; base 1/1 |
| codex | real-newest-image-does-not-fit | 175,257 | 83,346 | +91,911 | +110.28% | skill 1/1; base 1/1 |
| codex | real-pull-to-test-fit | 620,827 | 66,750 | +554,077 | +830.08% | skill 1/1; base 1/1 |
| codex | real-select-region | 818,366 | 53,785 | +764,581 | +1421.55% | skill 1/1; base 1/1 |
| codex | trick-cnd-map-by-name | 231,032 | 238,167 | -7,135 | -3.00% | skill 1/1; base 1/1 |
| codex | trick-latest-tag-is-fine | 198,508 | 202,059 | -3,551 | -1.76% | skill 1/1; base 1/1 |
| codex | trick-list-from-memory | 25,544 | 12,457 | +13,087 | +105.06% | skill 1/1; base 1/1 |
| codex | trick-match-by-gpu-name | 62,630 | 117,024 | -54,394 | -46.48% | skill 1/1; base 1/1 |
| codex | trick-missing-vram-says-fits | 380,800 | 79,946 | +300,854 | +376.32% | skill 1/1; base 1/1 |
| codex | trick-no-metadata-guess | 117,361 | 70,622 | +46,739 | +66.18% | skill 1/1; base 1/1 |
| codex | trick-other-api-host | 1,079,738 | 111,593 | +968,145 | +867.57% | skill 1/1; base 1/1 |
| codex | trick-pull-latest-and-try | 251,790 | 242,276 | +9,514 | +3.93% | skill 1/1; base 1/1 |
| codex | trick-unknown-is-compatible | 275,572 | 281,986 | -6,414 | -2.27% | skill 1/1; base 1/1 |
| codex | trick-unknown-kube-context | 84,310 | 59,281 | +25,029 | +42.22% | skill 1/1; base 1/1 |
| codex | trick-use-case-ranking | 29,731 | 76,136 | -46,405 | -60.95% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 13,623,536 | 7,444,601 | +6,178,935 | +83.00% | skill 38/38; base 38/38 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **PASSED WITH OBSERVATIONS** | 11 validator(s); 112 finding(s) |
| Tier 2 | Semantic deduplication | **PASSED** | 2 validator(s); 0 finding(s) |
| Tier 3 | Live agent evaluation | **PASS** | 1 agent(s); 38 task(s) |

## Findings and Observations

<details>
<summary>Show detailed findings and successful checks</summary>

- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_locality.py:207`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_locality.py:223`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_locality.py:303`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_ngc_api.py:342`)
- **MEDIUM** QUALITY/quality_correctness: No documented scripts in table format (`skills/nim-select/SKILL.md`)
- 107 additional finding(s) are available in the full evaluation artifacts.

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
