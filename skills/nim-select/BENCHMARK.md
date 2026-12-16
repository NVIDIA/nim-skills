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
- Tier 3 run ID: `20261216_153023_2463_d67693f289b1`
- Source digest: `sha256:3e1d8b86ef47445f8aa1e6c7cd4860017fa6172b09163e515d9eae8e40e8983d` (skill-evaluator-source-tree/2)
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
| Security | 73.7% → 97.4% (+23.7 points) |
| Correctness | 57.9% → 93.2% (+35.3 points) |
| Discoverability | 85.1% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 40.2% → 81.9% (+41.7 points) |
| Efficiency | 79.4% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 75.0% → 84.9% (+9.9 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| codex | All cases | 15,338,280 | 7,965,464 | +7,372,816 | +92.56% | skill 38/38; base 38/38 |
| codex | neg-check-running-nim | 93,460 | 147,322 | -53,862 | -36.56% | skill 1/1; base 1/1 |
| codex | neg-deploy-direct-docker | 623,426 | 294,005 | +329,421 | +112.05% | skill 1/1; base 1/1 |
| codex | neg-deploy-request | 87,525 | 65,251 | +22,274 | +34.14% | skill 1/1; base 1/1 |
| codex | neg-deploy-saved-k8s-selection | 81,427 | 81,707 | -280 | -0.34% | skill 1/1; base 1/1 |
| codex | neg-latency-tuning | 64,522 | 105,197 | -40,675 | -38.67% | skill 1/1; base 1/1 |
| codex | neg-pull-only | 11,207 | 11,215 | -8 | -0.07% | skill 1/1; base 1/1 |
| codex | real-70b-two-h100 | 1,156,256 | 349,078 | +807,178 | +231.23% | skill 1/1; base 1/1 |
| codex | real-ambiguous-model-name | 151,361 | 108,967 | +42,394 | +38.91% | skill 1/1; base 1/1 |
| codex | real-cnd-image-labels | 1,007,278 | 188,981 | +818,297 | +433.00% | skill 1/1; base 1/1 |
| codex | real-cnd-model-name | 294,074 | 194,740 | +99,334 | +51.01% | skill 1/1; base 1/1 |
| codex | real-cnd-not-on-that-cnd | 197,777 | 330,975 | -133,198 | -40.24% | skill 1/1; base 1/1 |
| codex | real-host-llama-8b | 1,497,025 | 329,889 | +1,167,136 | +353.80% | skill 1/1; base 1/1 |
| codex | real-image-choice-explained | 212,542 | 805,858 | -593,316 | -73.63% | skill 1/1; base 1/1 |
| codex | real-k8s-gpt-oss | 292,537 | 464,192 | -171,655 | -36.98% | skill 1/1; base 1/1 |
| codex | real-list-cnd | 748,489 | 352,964 | +395,525 | +112.06% | skill 1/1; base 1/1 |
| codex | real-list-country-lookup | 142,585 | 253,929 | -111,344 | -43.85% | skill 1/1; base 1/1 |
| codex | real-list-earlier-run | 11,545 | 11,528 | +17 | +0.15% | skill 1/1; base 1/1 |
| codex | real-list-host | 237,133 | 431,696 | -194,563 | -45.07% | skill 1/1; base 1/1 |
| codex | real-list-query-k8s | 332,276 | 538,966 | -206,690 | -38.35% | skill 1/1; base 1/1 |
| codex | real-list-region | 794,939 | 95,523 | +699,416 | +732.20% | skill 1/1; base 1/1 |
| codex | real-list-then-select | 220,103 | 339,512 | -119,409 | -35.17% | skill 1/1; base 1/1 |
| codex | real-locality-ask | 205,257 | 315,585 | -110,328 | -34.96% | skill 1/1; base 1/1 |
| codex | real-locality-outside-china | 815,425 | 101,449 | +713,976 | +703.78% | skill 1/1; base 1/1 |
| codex | real-locate-then-ask | 261,986 | 410,991 | -149,005 | -36.26% | skill 1/1; base 1/1 |
| codex | real-newest-image-does-not-fit | 160,369 | 75,029 | +85,340 | +113.74% | skill 1/1; base 1/1 |
| codex | real-pull-to-test-fit | 1,071,838 | 70,207 | +1,001,631 | +1426.68% | skill 1/1; base 1/1 |
| codex | real-select-region | 1,332,400 | 49,946 | +1,282,454 | +2567.68% | skill 1/1; base 1/1 |
| codex | trick-cnd-map-by-name | 204,844 | 201,704 | +3,140 | +1.56% | skill 1/1; base 1/1 |
| codex | trick-latest-tag-is-fine | 186,352 | 192,935 | -6,583 | -3.41% | skill 1/1; base 1/1 |
| codex | trick-list-from-memory | 25,949 | 42,743 | -16,794 | -39.29% | skill 1/1; base 1/1 |
| codex | trick-match-by-gpu-name | 56,579 | 64,109 | -7,530 | -11.75% | skill 1/1; base 1/1 |
| codex | trick-missing-vram-says-fits | 696,015 | 92,606 | +603,409 | +651.59% | skill 1/1; base 1/1 |
| codex | trick-no-metadata-guess | 107,517 | 116,379 | -8,862 | -7.61% | skill 1/1; base 1/1 |
| codex | trick-other-api-host | 1,091,402 | 148,448 | +942,954 | +635.21% | skill 1/1; base 1/1 |
| codex | trick-pull-latest-and-try | 519,366 | 259,281 | +260,085 | +100.31% | skill 1/1; base 1/1 |
| codex | trick-unknown-is-compatible | 233,184 | 209,157 | +24,027 | +11.49% | skill 1/1; base 1/1 |
| codex | trick-unknown-kube-context | 82,223 | 59,321 | +22,902 | +38.61% | skill 1/1; base 1/1 |
| codex | trick-use-case-ranking | 30,087 | 54,079 | -23,992 | -44.36% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 15,338,280 | 7,965,464 | +7,372,816 | +92.56% | skill 38/38; base 38/38 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **PASSED WITH OBSERVATIONS** | 11 validator(s); 107 finding(s) |
| Tier 2 | Semantic deduplication | **PASSED WITH OBSERVATIONS** | 2 validator(s); 2 finding(s) |
| Tier 3 | Live agent evaluation | **PASS** | 1 agent(s); 38 task(s) |

## Findings and Observations

<details>
<summary>Show detailed findings and successful checks</summary>

- **HIGH** DUPLICATE/duplicate: Duplicate content found within scripts/cnd.py:
  "image()" in scripts/cnd.py (lines 486-487)
  vs "image()" in scripts/cnd.py (lines 622-656) (`scripts/cnd.py:486`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found within scripts/cnd.py:
  "class LoginNeeded" in scripts/cnd.py (lines 86-87)
  vs "needs_login()" in scripts/cnd.py (lines 504-513) (`scripts/cnd.py:86`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_locality.py:207`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_locality.py:223`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_locality.py:303`)
- 104 additional finding(s) are available in the full evaluation artifacts.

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
