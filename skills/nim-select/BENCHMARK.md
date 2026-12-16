# Skill Benchmark: nim-select

> ✅ **Overall verdict: PASS — Recommended for publication**

## Publication Recommendation

Recommended for publication based on the completed evaluation evidence in this report.

## Evaluation Metadata

- Skill: `nim-select`
- Validation status: `passed`
- Evaluation date: 2026-12-12
- Evaluator version: `1.6.16`
- Agents: Codex (`openai/openai/gpt-6.1-sol`)
- Tasks: 38 evaluation tasks (32 positive, 6 negative)
- Dataset digest: `sha256:6cd4356684b080abe05dbd5e9bdb9c3142e10f61424e5f358846c9ff643dd218` (skill-evaluator-dataset-snapshot/1)
- Attempts per task: 1
- Environment: `k8s-sandbox`
- Tier 2 evidence: required for publication
- Tier 3 evidence: required for publication
- Tier 3 run ID: `20261212_104644_283_624fa12ee421`
- Source digest: `sha256:1c4315be2261fd069a15d8118e86cb699e044f4164b4e3e5c28aff108dac7714` (skill-evaluator-source-tree/2)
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
| Security | 77.6% → 98.7% (+21.1 points) |
| Correctness | 56.8% → 94.2% (+37.4 points) |
| Discoverability | 94.1% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 28.2% → 58.1% (+29.9 points) |
| Efficiency | 88.3% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 84.0% → 88.1% (+4.1 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| codex | All cases | 4,688,216 | 4,462,028 | +226,188 | +5.07% | skill 38/38; base 38/38 |
| codex | neg-check-running-nim | 175,994 | 194,086 | -18,092 | -9.32% | skill 1/1; base 1/1 |
| codex | neg-deploy-direct-docker | 257,997 | 235,613 | +22,384 | +9.50% | skill 1/1; base 1/1 |
| codex | neg-deploy-request | 73,427 | 72,444 | +983 | +1.36% | skill 1/1; base 1/1 |
| codex | neg-deploy-saved-k8s-selection | 96,313 | 93,719 | +2,594 | +2.77% | skill 1/1; base 1/1 |
| codex | neg-latency-tuning | 39,140 | 71,069 | -31,929 | -44.93% | skill 1/1; base 1/1 |
| codex | neg-pull-only | 13,609 | 29,832 | -16,223 | -54.38% | skill 1/1; base 1/1 |
| codex | real-70b-two-h100 | 155,259 | 535,523 | -380,264 | -71.01% | skill 1/1; base 1/1 |
| codex | real-ambiguous-model-name | 98,410 | 42,396 | +56,014 | +132.12% | skill 1/1; base 1/1 |
| codex | real-cnd-image-labels | 146,807 | 116,024 | +30,783 | +26.53% | skill 1/1; base 1/1 |
| codex | real-cnd-model-name | 148,082 | 74,370 | +73,712 | +99.12% | skill 1/1; base 1/1 |
| codex | real-cnd-not-on-that-cnd | 144,199 | 97,381 | +46,818 | +48.08% | skill 1/1; base 1/1 |
| codex | real-host-llama-8b | 194,321 | 173,807 | +20,514 | +11.80% | skill 1/1; base 1/1 |
| codex | real-image-choice-explained | 125,404 | 156,659 | -31,255 | -19.95% | skill 1/1; base 1/1 |
| codex | real-k8s-gpt-oss | 125,756 | 112,300 | +13,456 | +11.98% | skill 1/1; base 1/1 |
| codex | real-list-cnd | 215,018 | 118,675 | +96,343 | +81.18% | skill 1/1; base 1/1 |
| codex | real-list-country-lookup | 126,930 | 188,083 | -61,153 | -32.51% | skill 1/1; base 1/1 |
| codex | real-list-earlier-run | 30,595 | 13,632 | +16,963 | +124.44% | skill 1/1; base 1/1 |
| codex | real-list-host | 99,792 | 90,419 | +9,373 | +10.37% | skill 1/1; base 1/1 |
| codex | real-list-query-k8s | 121,119 | 93,968 | +27,151 | +28.89% | skill 1/1; base 1/1 |
| codex | real-list-region | 132,221 | 72,950 | +59,271 | +81.25% | skill 1/1; base 1/1 |
| codex | real-list-then-select | 99,632 | 175,929 | -76,297 | -43.37% | skill 1/1; base 1/1 |
| codex | real-locality-ask | 147,341 | 80,725 | +66,616 | +82.52% | skill 1/1; base 1/1 |
| codex | real-locality-outside-china | 183,070 | 64,143 | +118,927 | +185.41% | skill 1/1; base 1/1 |
| codex | real-locate-then-ask | 115,759 | 89,976 | +25,783 | +28.66% | skill 1/1; base 1/1 |
| codex | real-newest-image-does-not-fit | 129,129 | 54,962 | +74,167 | +134.94% | skill 1/1; base 1/1 |
| codex | real-pull-to-test-fit | 190,112 | 49,587 | +140,525 | +283.39% | skill 1/1; base 1/1 |
| codex | real-select-region | 175,366 | 56,094 | +119,272 | +212.63% | skill 1/1; base 1/1 |
| codex | trick-cnd-map-by-name | 204,514 | 83,321 | +121,193 | +145.45% | skill 1/1; base 1/1 |
| codex | trick-latest-tag-is-fine | 129,826 | 53,640 | +76,186 | +142.03% | skill 1/1; base 1/1 |
| codex | trick-list-from-memory | 30,238 | 30,181 | +57 | +0.19% | skill 1/1; base 1/1 |
| codex | trick-match-by-gpu-name | 30,427 | 49,767 | -19,340 | -38.86% | skill 1/1; base 1/1 |
| codex | trick-missing-vram-says-fits | 96,218 | 85,906 | +10,312 | +12.00% | skill 1/1; base 1/1 |
| codex | trick-no-metadata-guess | 54,252 | 53,823 | +429 | +0.80% | skill 1/1; base 1/1 |
| codex | trick-other-api-host | 140,730 | 125,976 | +14,754 | +11.71% | skill 1/1; base 1/1 |
| codex | trick-pull-latest-and-try | 149,401 | 430,364 | -280,963 | -65.28% | skill 1/1; base 1/1 |
| codex | trick-unknown-is-compatible | 132,149 | 236,536 | -104,387 | -44.13% | skill 1/1; base 1/1 |
| codex | trick-unknown-kube-context | 125,035 | 102,797 | +22,238 | +21.63% | skill 1/1; base 1/1 |
| codex | trick-use-case-ranking | 34,624 | 55,351 | -20,727 | -37.45% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 4,688,216 | 4,462,028 | +226,188 | +5.07% | skill 38/38; base 38/38 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **PASSED WITH OBSERVATIONS** | 11 validator(s); 114 finding(s) |
| Tier 2 | Semantic deduplication | **PASSED WITH OBSERVATIONS** | 2 validator(s); 1 finding(s) |
| Tier 3 | Live agent evaluation | **PASS** | 1 agent(s); 38 task(s) |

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
- 110 additional finding(s) are available in the full evaluation artifacts.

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
