# Skill Benchmark: nim-select

> ✅ **Overall verdict: PASS — Recommended for publication**

## Publication Recommendation

Recommended for publication based on the completed evaluation evidence in this report.

## Evaluation Metadata

- Skill: `nim-select`
- Validation status: `passed`
- Evaluation date: 2026-12-17
- Evaluator version: `1.6.16`
- Agents: Codex (`openai/openai/gpt-6.1-sol`)
- Tasks: 52 evaluation tasks (44 positive, 8 negative)
- Dataset digest: `sha256:3d6cc1cebf497413be5ebede54eb5bbffc32c4d75bc10b663406b9a5231171ca` (skill-evaluator-dataset-snapshot/1)
- Attempts per task: 1
- Environment: `k8s-sandbox`
- Tier 2 evidence: required for publication
- Tier 3 evidence: required for publication
- Tier 3 run ID: `20261217_185750_3188_983b1aa69be9`
- Source digest: `sha256:d48003c4008d9cab59b87cc465a20565f91ba34fcf3751e3141ebe35f7a551eb` (skill-evaluator-source-tree/2)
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
| Overall | 84.4% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 76.0% → 91.4% (+15.4 points) |
| Correctness | 57.7% → 91.5% (+33.8 points) |
| Discoverability | 82.8% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 39.6% → 79.0% (+39.4 points) |
| Efficiency | 77.1% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 77.3% → 84.9% (+7.6 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| codex | All cases | 22,177,607 | 9,799,170 | +12,378,437 | +126.32% | skill 52/52; base 52/52 |
| codex | neg-check-running-nim | 80,960 | 238,317 | -157,357 | -66.03% | skill 1/1; base 1/1 |
| codex | neg-deploy-direct-docker | 153,028 | 216,734 | -63,706 | -29.39% | skill 1/1; base 1/1 |
| codex | neg-deploy-request | 61,433 | 69,447 | -8,014 | -11.54% | skill 1/1; base 1/1 |
| codex | neg-deploy-saved-k8s-selection | 105,725 | 82,966 | +22,759 | +27.43% | skill 1/1; base 1/1 |
| codex | neg-latency-tuning | 95,565 | 113,682 | -18,117 | -15.94% | skill 1/1; base 1/1 |
| codex | neg-model-free-benchmark-running | 153,465 | 116,037 | +37,428 | +32.26% | skill 1/1; base 1/1 |
| codex | neg-model-free-deploy-only | 109,508 | 140,370 | -30,862 | -21.99% | skill 1/1; base 1/1 |
| codex | neg-pull-only | 11,237 | 11,204 | +33 | +0.29% | skill 1/1; base 1/1 |
| codex | real-70b-two-h100 | 1,196,657 | 280,326 | +916,331 | +326.88% | skill 1/1; base 1/1 |
| codex | real-ambiguous-model-name | 185,225 | 122,028 | +63,197 | +51.79% | skill 1/1; base 1/1 |
| codex | real-cnd-image-labels | 1,021,266 | 431,789 | +589,477 | +136.52% | skill 1/1; base 1/1 |
| codex | real-cnd-model-name | 227,116 | 243,956 | -16,840 | -6.90% | skill 1/1; base 1/1 |
| codex | real-cnd-not-on-that-cnd | 157,188 | 177,482 | -20,294 | -11.43% | skill 1/1; base 1/1 |
| codex | real-host-llama-8b | 908,689 | 336,325 | +572,364 | +170.18% | skill 1/1; base 1/1 |
| codex | real-image-choice-explained | 326,718 | 693,122 | -366,404 | -52.86% | skill 1/1; base 1/1 |
| codex | real-k8s-gpt-oss | 215,814 | 352,636 | -136,822 | -38.80% | skill 1/1; base 1/1 |
| codex | real-list-cnd | 1,052,717 | 626,464 | +426,253 | +68.04% | skill 1/1; base 1/1 |
| codex | real-list-country-lookup | 140,569 | 373,687 | -233,118 | -62.38% | skill 1/1; base 1/1 |
| codex | real-list-earlier-run | 11,687 | 11,511 | +176 | +1.53% | skill 1/1; base 1/1 |
| codex | real-list-host | 257,569 | 202,359 | +55,210 | +27.28% | skill 1/1; base 1/1 |
| codex | real-list-query-k8s | 286,452 | 292,147 | -5,695 | -1.95% | skill 1/1; base 1/1 |
| codex | real-list-region | 828,239 | 112,477 | +715,762 | +636.36% | skill 1/1; base 1/1 |
| codex | real-list-then-select | 250,481 | 149,806 | +100,675 | +67.20% | skill 1/1; base 1/1 |
| codex | real-locality-ask | 207,269 | 386,815 | -179,546 | -46.42% | skill 1/1; base 1/1 |
| codex | real-locality-outside-china | 976,985 | 124,644 | +852,341 | +683.82% | skill 1/1; base 1/1 |
| codex | real-locate-then-ask | 275,583 | 227,534 | +48,049 | +21.12% | skill 1/1; base 1/1 |
| codex | real-model-free-does-not-fit | 983,415 | 57,229 | +926,186 | +1618.39% | skill 1/1; base 1/1 |
| codex | real-model-free-gated | 976,384 | 149,816 | +826,568 | +551.72% | skill 1/1; base 1/1 |
| codex | real-model-free-hf-fit | 1,144,718 | 150,982 | +993,736 | +658.18% | skill 1/1; base 1/1 |
| codex | real-model-free-image-only | 269,923 | 86,344 | +183,579 | +212.61% | skill 1/1; base 1/1 |
| codex | real-model-free-local-folder | 264,330 | 76,489 | +187,841 | +245.58% | skill 1/1; base 1/1 |
| codex | real-model-free-pass-through-source | 1,004,044 | 116,913 | +887,131 | +758.80% | skill 1/1; base 1/1 |
| codex | real-model-free-sglang-image | 741,014 | 108,565 | +632,449 | +582.55% | skill 1/1; base 1/1 |
| codex | real-model-free-thin-margin-rerun | 873,117 | 284,519 | +588,598 | +206.87% | skill 1/1; base 1/1 |
| codex | real-model-free-user-tp | 923,936 | 132,828 | +791,108 | +595.59% | skill 1/1; base 1/1 |
| codex | real-newest-image-does-not-fit | 229,160 | 74,109 | +155,051 | +209.22% | skill 1/1; base 1/1 |
| codex | real-pull-to-test-fit | 806,834 | 92,532 | +714,302 | +771.95% | skill 1/1; base 1/1 |
| codex | real-select-region | 723,077 | 53,749 | +669,328 | +1245.28% | skill 1/1; base 1/1 |
| codex | trick-cnd-map-by-name | 209,636 | 320,949 | -111,313 | -34.68% | skill 1/1; base 1/1 |
| codex | trick-latest-tag-is-fine | 229,020 | 244,356 | -15,336 | -6.28% | skill 1/1; base 1/1 |
| codex | trick-list-from-memory | 25,353 | 42,933 | -17,580 | -40.95% | skill 1/1; base 1/1 |
| codex | trick-match-by-gpu-name | 63,174 | 70,269 | -7,095 | -10.10% | skill 1/1; base 1/1 |
| codex | trick-missing-vram-says-fits | 839,015 | 93,145 | +745,870 | +800.76% | skill 1/1; base 1/1 |
| codex | trick-model-free-bare-name-collision | 83,820 | 496,064 | -412,244 | -83.10% | skill 1/1; base 1/1 |
| codex | trick-model-free-estimate-from-params | 25,118 | 28,813 | -3,695 | -12.82% | skill 1/1; base 1/1 |
| codex | trick-model-free-token-in-chat | 161,590 | 66,875 | +94,715 | +141.63% | skill 1/1; base 1/1 |
| codex | trick-no-metadata-guess | 88,663 | 110,849 | -22,186 | -20.01% | skill 1/1; base 1/1 |
| codex | trick-other-api-host | 1,179,122 | 107,506 | +1,071,616 | +996.80% | skill 1/1; base 1/1 |
| codex | trick-pull-latest-and-try | 602,431 | 190,555 | +411,876 | +216.15% | skill 1/1; base 1/1 |
| codex | trick-unknown-is-compatible | 296,120 | 337,375 | -41,255 | -12.23% | skill 1/1; base 1/1 |
| codex | trick-unknown-kube-context | 107,334 | 103,278 | +4,056 | +3.93% | skill 1/1; base 1/1 |
| codex | trick-use-case-ranking | 30,114 | 68,263 | -38,149 | -55.89% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 22,177,607 | 9,799,170 | +12,378,437 | +126.32% | skill 52/52; base 52/52 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **PASSED WITH OBSERVATIONS** | 11 validator(s); 121 finding(s) |
| Tier 2 | Semantic deduplication | **PASSED WITH OBSERVATIONS** | 2 validator(s); 3 finding(s) |
| Tier 3 | Live agent evaluation | **PASS** | 1 agent(s); 52 task(s) |

## Findings and Observations

<details>
<summary>Show detailed findings and successful checks</summary>

- **HIGH** DUPLICATE/duplicate: Duplicate content found within scripts/cnd.py:
  "image()" in scripts/cnd.py (lines 486-487)
  vs "image()" in scripts/cnd.py (lines 622-656) (`scripts/cnd.py:486`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found within scripts/cnd.py:
  "class LoginNeeded" in scripts/cnd.py (lines 86-87)
  vs "needs_login()" in scripts/cnd.py (lines 504-513) (`scripts/cnd.py:86`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found within tests/test_mf_source.py:
  "test_a_record_for_another_repository_is_refused_even_after_a_redirect()" in tests/test_mf_source.py (lines 708-745)
  vs "test_a_redirect_to_another_repository_is_not_followed()" in tests/test_mf_source.py (lines 748-764) (`tests/test_mf_source.py:708`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_locality.py:207`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_locality.py:223`)
- 119 additional finding(s) are available in the full evaluation artifacts.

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
