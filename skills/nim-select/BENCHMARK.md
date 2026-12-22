# Skill Benchmark: nim-select

> ✅ **Overall verdict: PASS — Recommended for publication**

## Publication Recommendation

Recommended for publication based on the completed evaluation evidence in this report.

## Evaluation Metadata

- Skill: `nim-select`
- Validation status: `passed`
- Evaluation date: 2026-12-16
- Evaluator version: `1.6.16`
- Agents: Codex (`openai/openai/gpt-6.1-sol`)
- Tasks: 38 evaluation tasks (32 positive, 6 negative)
- Dataset digest: `sha256:dc420bc70526a74ee1e258f2349200bc4ca8ad34f5337b10880a1578f5bbd186` (skill-evaluator-dataset-snapshot/1)
- Attempts per task: 1
- Environment: `k8s-sandbox`
- Tier 2 evidence: required for publication
- Tier 3 evidence: required for publication
- Tier 3 run ID: `20261216_190636_2438_088db368aa0c`
- Source digest: `sha256:78e51cd294f87c13bb8f03cd5df76fe90673a7e3ba5245f341f48b6a47c877bf` (skill-evaluator-source-tree/2)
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
| Overall | 87.4% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 73.7% → 93.4% (+19.7 points) |
| Correctness | 57.9% → 94.7% (+36.8 points) |
| Discoverability | 84.7% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 40.1% → 84.1% (+44.0 points) |
| Efficiency | 80.2% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 75.9% → 85.2% (+9.3 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| codex | All cases | 14,123,169 | 7,636,752 | +6,486,417 | +84.94% | skill 38/38; base 38/38 |
| codex | neg-check-running-nim | 153,166 | 186,588 | -33,422 | -17.91% | skill 1/1; base 1/1 |
| codex | neg-deploy-direct-docker | 307,951 | 284,097 | +23,854 | +8.40% | skill 1/1; base 1/1 |
| codex | neg-deploy-request | 86,879 | 64,941 | +21,938 | +33.78% | skill 1/1; base 1/1 |
| codex | neg-deploy-saved-k8s-selection | 82,483 | 82,102 | +381 | +0.46% | skill 1/1; base 1/1 |
| codex | neg-latency-tuning | 123,546 | 134,402 | -10,856 | -8.08% | skill 1/1; base 1/1 |
| codex | neg-pull-only | 11,205 | 11,189 | +16 | +0.14% | skill 1/1; base 1/1 |
| codex | real-70b-two-h100 | 777,422 | 409,521 | +367,901 | +89.84% | skill 1/1; base 1/1 |
| codex | real-ambiguous-model-name | 185,286 | 116,082 | +69,204 | +59.62% | skill 1/1; base 1/1 |
| codex | real-cnd-image-labels | 1,632,787 | 219,962 | +1,412,825 | +642.30% | skill 1/1; base 1/1 |
| codex | real-cnd-model-name | 222,027 | 171,246 | +50,781 | +29.65% | skill 1/1; base 1/1 |
| codex | real-cnd-not-on-that-cnd | 158,964 | 147,188 | +11,776 | +8.00% | skill 1/1; base 1/1 |
| codex | real-host-llama-8b | 1,109,902 | 384,387 | +725,515 | +188.75% | skill 1/1; base 1/1 |
| codex | real-image-choice-explained | 210,166 | 548,623 | -338,457 | -61.69% | skill 1/1; base 1/1 |
| codex | real-k8s-gpt-oss | 333,372 | 484,723 | -151,351 | -31.22% | skill 1/1; base 1/1 |
| codex | real-list-cnd | 786,146 | 810,388 | -24,242 | -2.99% | skill 1/1; base 1/1 |
| codex | real-list-country-lookup | 108,964 | 241,506 | -132,542 | -54.88% | skill 1/1; base 1/1 |
| codex | real-list-earlier-run | 11,602 | 11,595 | +7 | +0.06% | skill 1/1; base 1/1 |
| codex | real-list-host | 166,909 | 309,756 | -142,847 | -46.12% | skill 1/1; base 1/1 |
| codex | real-list-query-k8s | 229,873 | 323,089 | -93,216 | -28.85% | skill 1/1; base 1/1 |
| codex | real-list-region | 799,369 | 232,134 | +567,235 | +244.36% | skill 1/1; base 1/1 |
| codex | real-list-then-select | 242,713 | 278,493 | -35,780 | -12.85% | skill 1/1; base 1/1 |
| codex | real-locality-ask | 210,744 | 77,038 | +133,706 | +173.56% | skill 1/1; base 1/1 |
| codex | real-locality-outside-china | 686,491 | 79,306 | +607,185 | +765.62% | skill 1/1; base 1/1 |
| codex | real-locate-then-ask | 182,545 | 358,720 | -176,175 | -49.11% | skill 1/1; base 1/1 |
| codex | real-newest-image-does-not-fit | 159,019 | 64,826 | +94,193 | +145.30% | skill 1/1; base 1/1 |
| codex | real-pull-to-test-fit | 660,422 | 65,461 | +594,961 | +908.88% | skill 1/1; base 1/1 |
| codex | real-select-region | 869,787 | 44,241 | +825,546 | +1866.02% | skill 1/1; base 1/1 |
| codex | trick-cnd-map-by-name | 161,023 | 180,299 | -19,276 | -10.69% | skill 1/1; base 1/1 |
| codex | trick-latest-tag-is-fine | 187,452 | 220,877 | -33,425 | -15.13% | skill 1/1; base 1/1 |
| codex | trick-list-from-memory | 27,303 | 60,334 | -33,031 | -54.75% | skill 1/1; base 1/1 |
| codex | trick-match-by-gpu-name | 63,367 | 104,414 | -41,047 | -39.31% | skill 1/1; base 1/1 |
| codex | trick-missing-vram-says-fits | 764,065 | 90,374 | +673,691 | +745.45% | skill 1/1; base 1/1 |
| codex | trick-no-metadata-guess | 88,257 | 94,070 | -5,813 | -6.18% | skill 1/1; base 1/1 |
| codex | trick-other-api-host | 1,220,026 | 116,017 | +1,104,009 | +951.59% | skill 1/1; base 1/1 |
| codex | trick-pull-latest-and-try | 677,330 | 222,947 | +454,383 | +203.81% | skill 1/1; base 1/1 |
| codex | trick-unknown-is-compatible | 313,416 | 266,557 | +46,859 | +17.58% | skill 1/1; base 1/1 |
| codex | trick-unknown-kube-context | 81,289 | 62,839 | +18,450 | +29.36% | skill 1/1; base 1/1 |
| codex | trick-use-case-ranking | 29,901 | 76,420 | -46,519 | -60.87% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 14,123,169 | 7,636,752 | +6,486,417 | +84.94% | skill 38/38; base 38/38 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **PASSED WITH OBSERVATIONS** | 11 validator(s); 107 finding(s) |
| Tier 2 | Semantic deduplication | **PASSED WITH OBSERVATIONS** | 2 validator(s); 1 finding(s) |
| Tier 3 | Live agent evaluation | **PASS** | 1 agent(s); 38 task(s) |

## Findings and Observations

<details>
<summary>Show detailed findings and successful checks</summary>

- **HIGH** DUPLICATE/duplicate: Duplicate content found within scripts/cnd.py:
  "class LoginNeeded" in scripts/cnd.py (lines 86-87)
  vs "needs_login()" in scripts/cnd.py (lines 504-513) (`scripts/cnd.py:86`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_locality.py:207`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_locality.py:223`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_locality.py:303`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_ngc_api.py:342`)
- 103 additional finding(s) are available in the full evaluation artifacts.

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
