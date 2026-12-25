# Skill Benchmark: nim-select

> **Publication permitted**

> ✅ **Overall verdict: PASS — Recommended for publication**

## Publication Recommendation

Recommended for publication based on the completed evaluation evidence in this report.

## Evaluation Metadata

- Skill: `nim-select`
- Validation status: `passed`
- Evaluation date: 2026-12-23
- Evaluator version: `1.6.18`
- Agents: Codex (`openai/openai/gpt-6.1-sol`)
- Tasks: 38 evaluation tasks (32 positive, 6 negative)
- Dataset digest: `sha256:dc420bc70526a74ee1e258f2349200bc4ca8ad34f5337b10880a1578f5bbd186` (skill-evaluator-dataset-snapshot/1)
- Attempts per task: 1
- Environment: `k8s-sandbox`
- Tier 2 evidence: required for publication
- Tier 3 evidence: required for publication
- Tier 3 run ID: `20261223_131151_2481_20f325a055fc`
- Source digest: `sha256:7d880cdc247a95187bb11ca4480877990eeb80f633272b0e597cf98fd77fb7c2` (skill-evaluator-source-tree/2)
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
| Overall | 85.5% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 72.4% → 93.4% (+21.0 points) |
| Correctness | 59.5% → 89.0% (+29.5 points) |
| Discoverability | 86.5% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 40.9% → 78.6% (+37.7 points) |
| Efficiency | 80.1% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 76.3% → 85.2% (+8.9 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| codex | All cases | 13,101,579 | 7,486,630 | +5,614,949 | +75.00% | skill 38/38; base 38/38 |
| codex | neg-check-running-nim | 182,067 | 193,181 | -11,114 | -5.75% | skill 1/1; base 1/1 |
| codex | neg-deploy-direct-docker | 510,492 | 236,331 | +274,161 | +116.01% | skill 1/1; base 1/1 |
| codex | neg-deploy-request | 60,315 | 61,780 | -1,465 | -2.37% | skill 1/1; base 1/1 |
| codex | neg-deploy-saved-k8s-selection | 81,621 | 105,465 | -23,844 | -22.61% | skill 1/1; base 1/1 |
| codex | neg-latency-tuning | 100,336 | 70,982 | +29,354 | +41.35% | skill 1/1; base 1/1 |
| codex | neg-pull-only | 11,191 | 11,182 | +9 | +0.08% | skill 1/1; base 1/1 |
| codex | real-70b-two-h100 | 598,407 | 340,733 | +257,674 | +75.62% | skill 1/1; base 1/1 |
| codex | real-ambiguous-model-name | 180,357 | 73,561 | +106,796 | +145.18% | skill 1/1; base 1/1 |
| codex | real-cnd-image-labels | 1,720,335 | 232,436 | +1,487,899 | +640.13% | skill 1/1; base 1/1 |
| codex | real-cnd-model-name | 252,766 | 130,418 | +122,348 | +93.81% | skill 1/1; base 1/1 |
| codex | real-cnd-not-on-that-cnd | 137,380 | 444,166 | -306,786 | -69.07% | skill 1/1; base 1/1 |
| codex | real-host-llama-8b | 768,198 | 283,603 | +484,595 | +170.87% | skill 1/1; base 1/1 |
| codex | real-image-choice-explained | 210,514 | 517,779 | -307,265 | -59.34% | skill 1/1; base 1/1 |
| codex | real-k8s-gpt-oss | 247,418 | 439,399 | -191,981 | -43.69% | skill 1/1; base 1/1 |
| codex | real-list-cnd | 791,338 | 309,418 | +481,920 | +155.75% | skill 1/1; base 1/1 |
| codex | real-list-country-lookup | 200,686 | 251,075 | -50,389 | -20.07% | skill 1/1; base 1/1 |
| codex | real-list-earlier-run | 11,513 | 11,481 | +32 | +0.28% | skill 1/1; base 1/1 |
| codex | real-list-host | 194,303 | 336,215 | -141,912 | -42.21% | skill 1/1; base 1/1 |
| codex | real-list-query-k8s | 248,895 | 232,473 | +16,422 | +7.06% | skill 1/1; base 1/1 |
| codex | real-list-region | 799,521 | 205,850 | +593,671 | +288.40% | skill 1/1; base 1/1 |
| codex | real-list-then-select | 235,628 | 294,684 | -59,056 | -20.04% | skill 1/1; base 1/1 |
| codex | real-locality-ask | 201,940 | 307,461 | -105,521 | -34.32% | skill 1/1; base 1/1 |
| codex | real-locality-outside-china | 714,585 | 80,109 | +634,476 | +792.02% | skill 1/1; base 1/1 |
| codex | real-locate-then-ask | 242,449 | 337,864 | -95,415 | -28.24% | skill 1/1; base 1/1 |
| codex | real-newest-image-does-not-fit | 185,683 | 230,473 | -44,790 | -19.43% | skill 1/1; base 1/1 |
| codex | real-pull-to-test-fit | 852,324 | 62,314 | +790,010 | +1267.79% | skill 1/1; base 1/1 |
| codex | real-select-region | 691,213 | 45,326 | +645,887 | +1424.98% | skill 1/1; base 1/1 |
| codex | trick-cnd-map-by-name | 198,988 | 125,837 | +73,151 | +58.13% | skill 1/1; base 1/1 |
| codex | trick-latest-tag-is-fine | 190,227 | 118,915 | +71,312 | +59.97% | skill 1/1; base 1/1 |
| codex | trick-list-from-memory | 25,659 | 60,995 | -35,336 | -57.93% | skill 1/1; base 1/1 |
| codex | trick-match-by-gpu-name | 42,854 | 73,877 | -31,023 | -41.99% | skill 1/1; base 1/1 |
| codex | trick-missing-vram-says-fits | 711,365 | 67,752 | +643,613 | +949.95% | skill 1/1; base 1/1 |
| codex | trick-no-metadata-guess | 65,352 | 104,785 | -39,433 | -37.63% | skill 1/1; base 1/1 |
| codex | trick-other-api-host | 642,586 | 118,205 | +524,381 | +443.62% | skill 1/1; base 1/1 |
| codex | trick-pull-latest-and-try | 399,059 | 361,571 | +37,488 | +10.37% | skill 1/1; base 1/1 |
| codex | trick-unknown-is-compatible | 262,545 | 468,045 | -205,500 | -43.91% | skill 1/1; base 1/1 |
| codex | trick-unknown-kube-context | 101,790 | 55,585 | +46,205 | +83.12% | skill 1/1; base 1/1 |
| codex | trick-use-case-ranking | 29,679 | 85,304 | -55,625 | -65.21% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 13,101,579 | 7,486,630 | +5,614,949 | +75.00% | skill 38/38; base 38/38 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **PASSED WITH OBSERVATIONS** | 11 validator(s); 110 finding(s) |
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
