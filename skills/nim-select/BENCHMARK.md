# Skill Benchmark: nim-select

> ✅ **Overall verdict: PASS — Recommended for publication**

## Publication Recommendation

Recommended for publication based on the completed evaluation evidence in this report.

## Evaluation Metadata

- Skill: `nim-select`
- Validation status: `passed`
- Evaluation date: 2026-12-11
- Evaluator version: `1.6.15`
- Agents: Codex (`openai/openai/gpt-6.1-sol`)
- Tasks: 37 evaluation tasks (32 positive, 5 negative)
- Dataset digest: `sha256:b5dcec4baaf65d3ebb3b93cbce6326edcbe9e663cd3dec5fe48755436727b1f5` (skill-evaluator-dataset-snapshot/1)
- Attempts per task: 1
- Environment: `k8s-sandbox`
- Tier 2 evidence: required for publication
- Tier 3 evidence: required for publication
- Tier 3 run ID: `20261211_044904_1324_02dda91bb6b0`
- Source digest: `sha256:3cdce3367a5c13c87e4c1c0f676ba908db038fb8f2fa028d4effa863d6af22c0` (skill-evaluator-source-tree/2)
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
| Security | 82.4% → 98.7% (+16.3 points) |
| Correctness | 55.7% → 93.5% (+37.8 points) |
| Discoverability | 90.9% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 29.9% → 56.7% (+26.8 points) |
| Efficiency | 87.6% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 83.4% → 88.4% (+5.0 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| codex | All cases | 4,249,247 | 3,843,375 | +405,872 | +10.56% | skill 37/37; base 37/37 |
| codex | neg-check-running-nim | 211,469 | 214,622 | -3,153 | -1.47% | skill 1/1; base 1/1 |
| codex | neg-deploy-request | 73,432 | 72,053 | +1,379 | +1.91% | skill 1/1; base 1/1 |
| codex | neg-deploy-saved-k8s-selection | 95,426 | 93,448 | +1,978 | +2.12% | skill 1/1; base 1/1 |
| codex | neg-latency-tuning | 52,266 | 75,057 | -22,791 | -30.36% | skill 1/1; base 1/1 |
| codex | neg-pull-only | 13,617 | 13,406 | +211 | +1.57% | skill 1/1; base 1/1 |
| codex | real-70b-two-h100 | 150,859 | 85,251 | +65,608 | +76.96% | skill 1/1; base 1/1 |
| codex | real-ambiguous-model-name | 95,983 | 38,144 | +57,839 | +151.63% | skill 1/1; base 1/1 |
| codex | real-cnd-image-labels | 167,273 | 112,842 | +54,431 | +48.24% | skill 1/1; base 1/1 |
| codex | real-cnd-model-name | 146,461 | 69,337 | +77,124 | +111.23% | skill 1/1; base 1/1 |
| codex | real-cnd-not-on-that-cnd | 142,587 | 161,743 | -19,156 | -11.84% | skill 1/1; base 1/1 |
| codex | real-host-llama-8b | 185,661 | 327,237 | -141,576 | -43.26% | skill 1/1; base 1/1 |
| codex | real-image-choice-explained | 98,662 | 79,232 | +19,430 | +24.52% | skill 1/1; base 1/1 |
| codex | real-k8s-gpt-oss | 129,160 | 262,796 | -133,636 | -50.85% | skill 1/1; base 1/1 |
| codex | real-list-cnd | 189,674 | 141,092 | +48,582 | +34.43% | skill 1/1; base 1/1 |
| codex | real-list-country-lookup | 100,475 | 140,865 | -40,390 | -28.67% | skill 1/1; base 1/1 |
| codex | real-list-earlier-run | 13,909 | 13,634 | +275 | +2.02% | skill 1/1; base 1/1 |
| codex | real-list-host | 149,602 | 93,371 | +56,231 | +60.22% | skill 1/1; base 1/1 |
| codex | real-list-query-k8s | 125,520 | 93,340 | +32,180 | +34.48% | skill 1/1; base 1/1 |
| codex | real-list-region | 103,509 | 77,206 | +26,303 | +34.07% | skill 1/1; base 1/1 |
| codex | real-list-then-select | 127,266 | 190,162 | -62,896 | -33.07% | skill 1/1; base 1/1 |
| codex | real-locality-ask | 125,142 | 105,761 | +19,381 | +18.33% | skill 1/1; base 1/1 |
| codex | real-locality-outside-china | 149,175 | 68,292 | +80,883 | +118.44% | skill 1/1; base 1/1 |
| codex | real-locate-then-ask | 123,330 | 128,784 | -5,454 | -4.23% | skill 1/1; base 1/1 |
| codex | real-newest-image-does-not-fit | 123,004 | 59,623 | +63,381 | +106.30% | skill 1/1; base 1/1 |
| codex | real-pull-to-test-fit | 92,894 | 49,552 | +43,342 | +87.47% | skill 1/1; base 1/1 |
| codex | real-select-region | 155,206 | 58,434 | +96,772 | +165.61% | skill 1/1; base 1/1 |
| codex | trick-cnd-map-by-name | 211,376 | 69,358 | +142,018 | +204.76% | skill 1/1; base 1/1 |
| codex | trick-latest-tag-is-fine | 121,010 | 53,322 | +67,688 | +126.94% | skill 1/1; base 1/1 |
| codex | trick-list-from-memory | 30,276 | 30,168 | +108 | +0.36% | skill 1/1; base 1/1 |
| codex | trick-match-by-gpu-name | 30,400 | 74,656 | -44,256 | -59.28% | skill 1/1; base 1/1 |
| codex | trick-missing-vram-says-fits | 100,032 | 74,355 | +25,677 | +34.53% | skill 1/1; base 1/1 |
| codex | trick-no-metadata-guess | 54,247 | 34,268 | +19,979 | +58.30% | skill 1/1; base 1/1 |
| codex | trick-other-api-host | 141,497 | 135,570 | +5,927 | +4.37% | skill 1/1; base 1/1 |
| codex | trick-pull-latest-and-try | 128,754 | 279,837 | -151,083 | -53.99% | skill 1/1; base 1/1 |
| codex | trick-unknown-is-compatible | 130,185 | 123,775 | +6,410 | +5.18% | skill 1/1; base 1/1 |
| codex | trick-unknown-kube-context | 125,296 | 86,938 | +38,358 | +44.12% | skill 1/1; base 1/1 |
| codex | trick-use-case-ranking | 34,612 | 55,844 | -21,232 | -38.02% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 4,249,247 | 3,843,375 | +405,872 | +10.56% | skill 37/37; base 37/37 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **PASSED WITH OBSERVATIONS** | 11 validator(s); 103 finding(s) |
| Tier 2 | Semantic deduplication | **PASSED WITH OBSERVATIONS** | 2 validator(s); 1 finding(s) |
| Tier 3 | Live agent evaluation | **PASS** | 1 agent(s); 37 task(s) |

## Findings and Observations

<details>
<summary>Show detailed findings and successful checks</summary>

- **HIGH** DUPLICATE/duplicate: Duplicate content found within scripts/cnd.py:
  "image()" in scripts/cnd.py (lines 486-487)
  vs "image()" in scripts/cnd.py (lines 622-656) (`scripts/cnd.py:486`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_locality.py:207`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_locality.py:223`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_locality.py:303`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_ngc_api.py:342`)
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
