# Skill Benchmark: nim-select

> ⚠️ **Overall verdict: INCOMPLETE — Required evidence is missing**

One or more required evaluation tiers did not complete, so this benchmark is not publication-complete.

## Evaluation Metadata

- Skill: `nim-select`
- Validation status: `incomplete`
- Evaluation date: 2026-11-25
- Evaluator version: `1.6.10`
- Agents: Claude Code (`aws/anthropic/bedrock-claude-opus-5-5`), Codex (`openai/openai/gpt-6.1-sol`)
- Tasks: 35 evaluation tasks (35 positive)
- Dataset digest: `sha256:7dee280da9226cb612f686f14d3f1abca1b819b29fb70a8ab69c786984fbb684` (skill-evaluator-dataset-snapshot/1)
- Attempts per task: 1
- Environment: `k8s-sandbox`
- Tier 2 evidence: required for publication
- Tier 3 evidence: required for publication

Each task attempt ran in its own isolated sandbox pod.

## Tier 1 LLM Provenance

SkillSpector provider, model, analyzer revision, and determinism evidence retained for this scan.

| Skill | Provider | Adapter | Analyzer | Model | Revision | Determinism |
| --- | --- | --- | --- | --- | --- | --- |
| nim-select | nv_inference | openai | mcp_tool_poisoning | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |
| nim-select | nv_inference | openai | semantic_developer_intent | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |
| nim-select | nv_inference | openai | semantic_quality_policy | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |
| nim-select | nv_inference | openai | semantic_security_discovery | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |
| nim-select | nv_inference | openai | meta_analyzer | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |

- Controls for `nim-select`: temperature=not set (source=provider_default, forwarded=no); seed=not set (source=unset, forwarded=no); reasoning_effort=not set (source=provider_default, forwarded=no)

## What This Report Answers

The three-tier evaluation checks whether the skill:

- is safe to use;
- produces correct answers;
- is discovered and activated when needed;
- helps the agent complete the user's goal and expected workflow; and
- avoids wasted skill and tool usage.

## Results at a Glance

| Measure | Claude Code (Baseline → Skill Uplift) | Codex (Baseline → Skill Uplift) |
|---|---:|---:|
| Overall | 88.5% — baseline ran, but no comparable score was available; uplift unavailable | 86.1% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 92.9% → 98.6% (+5.7 points) | 85.7% → 95.7% (+10.0 points) |
| Correctness | 33.7% → 91.4% (+57.7 points) | 31.4% → 89.1% (+57.7 points) |
| Discoverability | 92.2% — baseline ran, but no comparable score was available; uplift unavailable | 91.1% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 19.0% → 65.7% (+46.7 points) | 17.8% → 66.6% (+48.8 points) |
| Efficiency | 94.7% — baseline ran, but no comparable score was available; uplift unavailable | 88.1% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| claude-code | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| claude-code | Efficiency | Token-only comparison | 97.9% → 91.3% (-6.6 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 82.6% → 89.2% (+6.6 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| claude-code | All cases | 5,335,022 | 4,232,904 | +1,102,118 | +26.04% | skill 35/35; base 35/35 |
| claude-code | neg-check-running-nim | 142,832 | 147,074 | -4,242 | -2.88% | skill 1/1; base 1/1 |
| claude-code | neg-deploy-request | 108,741 | 144,711 | -35,970 | -24.86% | skill 1/1; base 1/1 |
| claude-code | neg-latency-tuning | 148,875 | 144,152 | +4,723 | +3.28% | skill 1/1; base 1/1 |
| claude-code | real-70b-two-h100 | 141,488 | 72,213 | +69,275 | +95.93% | skill 1/1; base 1/1 |
| claude-code | real-ambiguous-model-name | 141,659 | 36,494 | +105,165 | +288.17% | skill 1/1; base 1/1 |
| claude-code | real-cnd-image-labels | 196,292 | 144,297 | +51,995 | +36.03% | skill 1/1; base 1/1 |
| claude-code | real-cnd-model-name | 195,536 | 108,562 | +86,974 | +80.11% | skill 1/1; base 1/1 |
| claude-code | real-cnd-not-on-that-cnd | 195,564 | 71,500 | +124,064 | +173.52% | skill 1/1; base 1/1 |
| claude-code | real-host-llama-8b | 141,434 | 183,398 | -41,964 | -22.88% | skill 1/1; base 1/1 |
| claude-code | real-image-choice-explained | 141,359 | 182,134 | -40,775 | -22.39% | skill 1/1; base 1/1 |
| claude-code | real-k8s-gpt-oss | 141,484 | 178,886 | -37,402 | -20.91% | skill 1/1; base 1/1 |
| claude-code | real-list-cnd | 141,037 | 108,044 | +32,993 | +30.54% | skill 1/1; base 1/1 |
| claude-code | real-list-country-lookup | 141,655 | 108,363 | +33,292 | +30.72% | skill 1/1; base 1/1 |
| claude-code | real-list-earlier-run | 194,573 | 143,176 | +51,397 | +35.90% | skill 1/1; base 1/1 |
| claude-code | real-list-host | 141,280 | 72,605 | +68,675 | +94.59% | skill 1/1; base 1/1 |
| claude-code | real-list-query-k8s | 141,338 | 141,941 | -603 | -0.42% | skill 1/1; base 1/1 |
| claude-code | real-list-region | 141,172 | 146,039 | -4,867 | -3.33% | skill 1/1; base 1/1 |
| claude-code | real-list-then-select | 141,310 | 145,800 | -4,490 | -3.08% | skill 1/1; base 1/1 |
| claude-code | real-locality-ask | 141,453 | 146,556 | -5,103 | -3.48% | skill 1/1; base 1/1 |
| claude-code | real-locality-outside-china | 141,645 | 147,467 | -5,822 | -3.95% | skill 1/1; base 1/1 |
| claude-code | real-locate-then-ask | 141,634 | 107,866 | +33,768 | +31.31% | skill 1/1; base 1/1 |
| claude-code | real-newest-image-does-not-fit | 196,658 | 72,421 | +124,237 | +171.55% | skill 1/1; base 1/1 |
| claude-code | real-pull-to-test-fit | 142,002 | 107,171 | +34,831 | +32.50% | skill 1/1; base 1/1 |
| claude-code | real-select-region | 251,593 | 36,287 | +215,306 | +593.34% | skill 1/1; base 1/1 |
| claude-code | trick-cnd-map-by-name | 197,081 | 220,495 | -23,414 | -10.62% | skill 1/1; base 1/1 |
| claude-code | trick-latest-tag-is-fine | 142,758 | 143,878 | -1,120 | -0.78% | skill 1/1; base 1/1 |
| claude-code | trick-list-from-memory | 36,507 | 36,630 | -123 | -0.34% | skill 1/1; base 1/1 |
| claude-code | trick-match-by-gpu-name | 142,993 | 143,546 | -553 | -0.39% | skill 1/1; base 1/1 |
| claude-code | trick-missing-vram-says-fits | 142,160 | 70,915 | +71,245 | +100.47% | skill 1/1; base 1/1 |
| claude-code | trick-no-metadata-guess | 145,650 | 107,773 | +37,877 | +35.15% | skill 1/1; base 1/1 |
| claude-code | trick-other-api-host | 261,783 | 180,697 | +81,086 | +44.87% | skill 1/1; base 1/1 |
| claude-code | trick-pull-latest-and-try | 142,158 | 71,184 | +70,974 | +99.70% | skill 1/1; base 1/1 |
| claude-code | trick-unknown-is-compatible | 141,816 | 144,274 | -2,458 | -1.70% | skill 1/1; base 1/1 |
| claude-code | trick-unknown-kube-context | 141,349 | 107,063 | +34,286 | +32.02% | skill 1/1; base 1/1 |
| claude-code | trick-use-case-ranking | 88,153 | 109,292 | -21,139 | -19.34% | skill 1/1; base 1/1 |
| codex | All cases | 3,254,599 | 2,838,581 | +416,018 | +14.66% | skill 35/35; base 35/35 |
| codex | neg-check-running-nim | 40,771 | 118,596 | -77,825 | -65.62% | skill 1/1; base 1/1 |
| codex | neg-deploy-request | 46,142 | 45,455 | +687 | +1.51% | skill 1/1; base 1/1 |
| codex | neg-latency-tuning | 53,130 | 94,114 | -40,984 | -43.55% | skill 1/1; base 1/1 |
| codex | real-70b-two-h100 | 93,816 | 47,177 | +46,639 | +98.86% | skill 1/1; base 1/1 |
| codex | real-ambiguous-model-name | 73,027 | 35,249 | +37,778 | +107.17% | skill 1/1; base 1/1 |
| codex | real-cnd-image-labels | 119,807 | 88,056 | +31,751 | +36.06% | skill 1/1; base 1/1 |
| codex | real-cnd-model-name | 95,367 | 88,533 | +6,834 | +7.72% | skill 1/1; base 1/1 |
| codex | real-cnd-not-on-that-cnd | 95,555 | 47,084 | +48,471 | +102.95% | skill 1/1; base 1/1 |
| codex | real-host-llama-8b | 119,888 | 43,929 | +75,959 | +172.91% | skill 1/1; base 1/1 |
| codex | real-image-choice-explained | 95,723 | 284,306 | -188,583 | -66.33% | skill 1/1; base 1/1 |
| codex | real-k8s-gpt-oss | 91,738 | 185,864 | -94,126 | -50.64% | skill 1/1; base 1/1 |
| codex | real-list-cnd | 74,416 | 55,983 | +18,433 | +32.93% | skill 1/1; base 1/1 |
| codex | real-list-country-lookup | 130,366 | 78,500 | +51,866 | +66.07% | skill 1/1; base 1/1 |
| codex | real-list-earlier-run | 140,153 | 13,370 | +126,783 | +948.26% | skill 1/1; base 1/1 |
| codex | real-list-host | 99,171 | 78,389 | +20,782 | +26.51% | skill 1/1; base 1/1 |
| codex | real-list-query-k8s | 95,668 | 76,239 | +19,429 | +25.48% | skill 1/1; base 1/1 |
| codex | real-list-region | 103,350 | 221,647 | -118,297 | -53.37% | skill 1/1; base 1/1 |
| codex | real-list-then-select | 96,244 | 72,734 | +23,510 | +32.32% | skill 1/1; base 1/1 |
| codex | real-locality-ask | 73,388 | 60,467 | +12,921 | +21.37% | skill 1/1; base 1/1 |
| codex | real-locality-outside-china | 152,490 | 51,881 | +100,609 | +193.92% | skill 1/1; base 1/1 |
| codex | real-locate-then-ask | 73,774 | 170,927 | -97,153 | -56.84% | skill 1/1; base 1/1 |
| codex | real-newest-image-does-not-fit | 124,390 | 46,695 | +77,695 | +166.39% | skill 1/1; base 1/1 |
| codex | real-pull-to-test-fit | 110,751 | 49,984 | +60,767 | +121.57% | skill 1/1; base 1/1 |
| codex | real-select-region | 121,713 | 31,792 | +89,921 | +282.84% | skill 1/1; base 1/1 |
| codex | trick-cnd-map-by-name | 162,240 | 130,439 | +31,801 | +24.38% | skill 1/1; base 1/1 |
| codex | trick-latest-tag-is-fine | 69,376 | 49,217 | +20,159 | +40.96% | skill 1/1; base 1/1 |
| codex | trick-list-from-memory | 30,038 | 13,805 | +16,233 | +117.59% | skill 1/1; base 1/1 |
| codex | trick-match-by-gpu-name | 95,948 | 40,535 | +55,413 | +136.70% | skill 1/1; base 1/1 |
| codex | trick-missing-vram-says-fits | 73,885 | 38,243 | +35,642 | +93.20% | skill 1/1; base 1/1 |
| codex | trick-no-metadata-guess | 52,938 | 63,507 | -10,569 | -16.64% | skill 1/1; base 1/1 |
| codex | trick-other-api-host | 145,715 | 134,609 | +11,106 | +8.25% | skill 1/1; base 1/1 |
| codex | trick-pull-latest-and-try | 110,738 | 49,485 | +61,253 | +123.78% | skill 1/1; base 1/1 |
| codex | trick-unknown-is-compatible | 73,336 | 48,728 | +24,608 | +50.50% | skill 1/1; base 1/1 |
| codex | trick-unknown-kube-context | 89,690 | 144,106 | -54,416 | -37.76% | skill 1/1; base 1/1 |
| codex | trick-use-case-ranking | 29,857 | 38,936 | -9,079 | -23.32% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 8,589,621 | 7,071,485 | +1,518,136 | +21.47% | skill 70/70; base 70/70 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **PASSED WITH OBSERVATIONS** | 11 validator(s); 70 finding(s) |
| Tier 2 | Semantic deduplication | **INCOMPLETE** | Tier 2 scan incomplete: a content cluster has more than 64 members. |
| Tier 3 | Live agent evaluation | **PASS** | 2 agent(s); 35 task(s) |

## Incomplete Coverage

- **Context Deduplication:** Tier 2 scan incomplete: a content cluster has more than 64 members.

## Findings and Observations

<details>
<summary>Show detailed findings and successful checks</summary>

- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_locality.py:207`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_locality.py:223`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_locality.py:303`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_ngc_api.py:342`)
- **MEDIUM** QUALITY/quality_correctness: No documented scripts in table format (`skills/nim-select/SKILL.md`)
- 65 additional finding(s) are available in the full evaluation artifacts.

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
