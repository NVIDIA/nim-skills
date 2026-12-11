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
- Dataset digest: `sha256:d53e927301bb366ea2dbf2fa64a189e290bcfa6405cd4ea8cc440a227d2f00b3` (skill-evaluator-dataset-snapshot/1)
- Attempts per task: 1
- Environment: `k8s-sandbox`
- Tier 2 evidence: required for publication
- Tier 3 evidence: required for publication
- Tier 3 run ID: `20261211_033303_283_4126fc896dff`
- Source digest: `sha256:28433b6e4d264acbc7cb7f5f90e3b7fbe79f465915039947b17bb479549ef19e` (skill-evaluator-source-tree/2)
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
| Overall | 85.8% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 83.8% → 98.7% (+14.9 points) |
| Correctness | 53.5% → 93.5% (+40.0 points) |
| Discoverability | 91.1% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 26.0% → 57.1% (+31.1 points) |
| Efficiency | 88.5% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 82.4% → 88.2% (+5.8 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| codex | All cases | 4,466,153 | 4,280,766 | +185,387 | +4.33% | skill 37/37; base 37/37 |
| codex | neg-check-running-nim | 215,258 | 115,481 | +99,777 | +86.40% | skill 1/1; base 1/1 |
| codex | neg-deploy-request | 73,431 | 71,816 | +1,615 | +2.25% | skill 1/1; base 1/1 |
| codex | neg-deploy-saved-k8s-selection | 94,753 | 70,955 | +23,798 | +33.54% | skill 1/1; base 1/1 |
| codex | neg-latency-tuning | 81,927 | 34,465 | +47,462 | +137.71% | skill 1/1; base 1/1 |
| codex | neg-pull-only | 13,583 | 29,811 | -16,228 | -54.44% | skill 1/1; base 1/1 |
| codex | real-70b-two-h100 | 157,379 | 91,040 | +66,339 | +72.87% | skill 1/1; base 1/1 |
| codex | real-ambiguous-model-name | 152,302 | 50,976 | +101,326 | +198.77% | skill 1/1; base 1/1 |
| codex | real-cnd-image-labels | 167,863 | 263,279 | -95,416 | -36.24% | skill 1/1; base 1/1 |
| codex | real-cnd-model-name | 153,091 | 98,693 | +54,398 | +55.12% | skill 1/1; base 1/1 |
| codex | real-cnd-not-on-that-cnd | 157,304 | 98,345 | +58,959 | +59.95% | skill 1/1; base 1/1 |
| codex | real-host-llama-8b | 158,317 | 320,908 | -162,591 | -50.67% | skill 1/1; base 1/1 |
| codex | real-image-choice-explained | 142,183 | 336,876 | -194,693 | -57.79% | skill 1/1; base 1/1 |
| codex | real-k8s-gpt-oss | 119,209 | 113,666 | +5,543 | +4.88% | skill 1/1; base 1/1 |
| codex | real-list-cnd | 156,368 | 317,502 | -161,134 | -50.75% | skill 1/1; base 1/1 |
| codex | real-list-country-lookup | 129,543 | 277,523 | -147,980 | -53.32% | skill 1/1; base 1/1 |
| codex | real-list-earlier-run | 13,919 | 13,612 | +307 | +2.26% | skill 1/1; base 1/1 |
| codex | real-list-host | 99,604 | 85,917 | +13,687 | +15.93% | skill 1/1; base 1/1 |
| codex | real-list-query-k8s | 121,213 | 87,151 | +34,062 | +39.08% | skill 1/1; base 1/1 |
| codex | real-list-region | 133,092 | 148,066 | -14,974 | -10.11% | skill 1/1; base 1/1 |
| codex | real-list-then-select | 99,807 | 186,258 | -86,451 | -46.41% | skill 1/1; base 1/1 |
| codex | real-locality-ask | 124,918 | 73,899 | +51,019 | +69.04% | skill 1/1; base 1/1 |
| codex | real-locality-outside-china | 186,872 | 71,683 | +115,189 | +160.69% | skill 1/1; base 1/1 |
| codex | real-locate-then-ask | 123,675 | 312,166 | -188,491 | -60.38% | skill 1/1; base 1/1 |
| codex | real-newest-image-does-not-fit | 128,823 | 55,223 | +73,600 | +133.28% | skill 1/1; base 1/1 |
| codex | real-pull-to-test-fit | 202,674 | 49,640 | +153,034 | +308.29% | skill 1/1; base 1/1 |
| codex | real-select-region | 205,794 | 55,084 | +150,710 | +273.60% | skill 1/1; base 1/1 |
| codex | trick-cnd-map-by-name | 149,345 | 82,946 | +66,399 | +80.05% | skill 1/1; base 1/1 |
| codex | trick-latest-tag-is-fine | 100,282 | 37,677 | +62,605 | +166.16% | skill 1/1; base 1/1 |
| codex | trick-list-from-memory | 30,408 | 30,213 | +195 | +0.65% | skill 1/1; base 1/1 |
| codex | trick-match-by-gpu-name | 30,513 | 36,653 | -6,140 | -16.75% | skill 1/1; base 1/1 |
| codex | trick-missing-vram-says-fits | 98,384 | 87,081 | +11,303 | +12.98% | skill 1/1; base 1/1 |
| codex | trick-no-metadata-guess | 54,484 | 53,527 | +957 | +1.79% | skill 1/1; base 1/1 |
| codex | trick-other-api-host | 139,608 | 113,446 | +26,162 | +23.06% | skill 1/1; base 1/1 |
| codex | trick-pull-latest-and-try | 201,068 | 75,777 | +125,291 | +165.34% | skill 1/1; base 1/1 |
| codex | trick-unknown-is-compatible | 103,388 | 180,517 | -77,129 | -42.73% | skill 1/1; base 1/1 |
| codex | trick-unknown-kube-context | 115,436 | 105,221 | +10,215 | +9.71% | skill 1/1; base 1/1 |
| codex | trick-use-case-ranking | 30,335 | 47,673 | -17,338 | -36.37% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 4,466,153 | 4,280,766 | +185,387 | +4.33% | skill 37/37; base 37/37 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **PASSED WITH OBSERVATIONS** | 11 validator(s); 106 finding(s) |
| Tier 2 | Semantic deduplication | **PASSED WITH OBSERVATIONS** | 2 validator(s); 2 finding(s) |
| Tier 3 | Live agent evaluation | **PASS** | 1 agent(s); 37 task(s) |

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
