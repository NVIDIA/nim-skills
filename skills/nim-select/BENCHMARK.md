# Skill Benchmark: nim-select

> ⚠️ **Overall verdict: INCOMPLETE — Required evidence is missing**

One or more required evaluation tiers did not complete, so this benchmark is not publication-complete.

## Evaluation Metadata

- Skill: `nim-select`
- Validation status: `incomplete`
- Evaluation date: 2026-11-24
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
| Overall | 88.7% — baseline ran, but no comparable score was available; uplift unavailable | 85.2% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 91.4% → 98.6% (+7.2 points) | 77.1% → 94.3% (+17.2 points) |
| Correctness | 32.0% → 91.4% (+59.4 points) | 31.4% → 88.6% (+57.2 points) |
| Discoverability | 92.5% — baseline ran, but no comparable score was available; uplift unavailable | 90.3% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 19.9% → 65.5% (+45.6 points) | 17.6% → 62.5% (+44.9 points) |
| Efficiency | 95.4% — baseline ran, but no comparable score was available; uplift unavailable | 90.2% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| claude-code | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| claude-code | Efficiency | Token-only comparison | 98.0% → 91.6% (-6.4 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 83.3% → 89.2% (+5.9 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| claude-code | All cases | 5,374,204 | 4,369,657 | +1,004,547 | +22.99% | skill 35/35; base 35/35 |
| claude-code | neg-check-running-nim | 142,853 | 142,285 | +568 | +0.40% | skill 1/1; base 1/1 |
| claude-code | neg-deploy-request | 108,545 | 143,985 | -35,440 | -24.61% | skill 1/1; base 1/1 |
| claude-code | neg-latency-tuning | 186,884 | 144,004 | +42,880 | +29.78% | skill 1/1; base 1/1 |
| claude-code | real-70b-two-h100 | 140,222 | 36,174 | +104,048 | +287.63% | skill 1/1; base 1/1 |
| claude-code | real-ambiguous-model-name | 142,450 | 36,580 | +105,870 | +289.42% | skill 1/1; base 1/1 |
| claude-code | real-cnd-image-labels | 194,299 | 144,065 | +50,234 | +34.87% | skill 1/1; base 1/1 |
| claude-code | real-cnd-model-name | 193,612 | 108,001 | +85,611 | +79.27% | skill 1/1; base 1/1 |
| claude-code | real-cnd-not-on-that-cnd | 193,786 | 71,623 | +122,163 | +170.56% | skill 1/1; base 1/1 |
| claude-code | real-host-llama-8b | 140,114 | 107,893 | +32,221 | +29.86% | skill 1/1; base 1/1 |
| claude-code | real-image-choice-explained | 140,081 | 183,683 | -43,602 | -23.74% | skill 1/1; base 1/1 |
| claude-code | real-k8s-gpt-oss | 140,221 | 179,028 | -38,807 | -21.68% | skill 1/1; base 1/1 |
| claude-code | real-list-cnd | 139,743 | 71,861 | +67,882 | +94.46% | skill 1/1; base 1/1 |
| claude-code | real-list-country-lookup | 140,365 | 221,983 | -81,618 | -36.77% | skill 1/1; base 1/1 |
| claude-code | real-list-earlier-run | 193,122 | 179,728 | +13,394 | +7.45% | skill 1/1; base 1/1 |
| claude-code | real-list-host | 140,005 | 107,297 | +32,708 | +30.48% | skill 1/1; base 1/1 |
| claude-code | real-list-query-k8s | 139,870 | 141,381 | -1,511 | -1.07% | skill 1/1; base 1/1 |
| claude-code | real-list-region | 139,566 | 72,727 | +66,839 | +91.90% | skill 1/1; base 1/1 |
| claude-code | real-list-then-select | 140,277 | 184,330 | -44,053 | -23.90% | skill 1/1; base 1/1 |
| claude-code | real-locality-ask | 139,940 | 107,865 | +32,075 | +29.74% | skill 1/1; base 1/1 |
| claude-code | real-locality-outside-china | 193,657 | 182,543 | +11,114 | +6.09% | skill 1/1; base 1/1 |
| claude-code | real-locate-then-ask | 140,166 | 259,747 | -119,581 | -46.04% | skill 1/1; base 1/1 |
| claude-code | real-newest-image-does-not-fit | 140,446 | 72,402 | +68,044 | +93.98% | skill 1/1; base 1/1 |
| claude-code | real-pull-to-test-fit | 248,502 | 107,079 | +141,423 | +132.07% | skill 1/1; base 1/1 |
| claude-code | real-select-region | 248,357 | 35,836 | +212,521 | +593.04% | skill 1/1; base 1/1 |
| claude-code | trick-cnd-map-by-name | 195,715 | 144,342 | +51,373 | +35.59% | skill 1/1; base 1/1 |
| claude-code | trick-latest-tag-is-fine | 141,391 | 143,398 | -2,007 | -1.40% | skill 1/1; base 1/1 |
| claude-code | trick-list-from-memory | 36,394 | 36,378 | +16 | +0.04% | skill 1/1; base 1/1 |
| claude-code | trick-match-by-gpu-name | 141,449 | 178,783 | -37,334 | -20.88% | skill 1/1; base 1/1 |
| claude-code | trick-missing-vram-says-fits | 141,596 | 71,044 | +70,552 | +99.31% | skill 1/1; base 1/1 |
| claude-code | trick-no-metadata-guess | 140,387 | 107,792 | +32,595 | +30.24% | skill 1/1; base 1/1 |
| claude-code | trick-other-api-host | 200,367 | 179,819 | +20,548 | +11.43% | skill 1/1; base 1/1 |
| claude-code | trick-pull-latest-and-try | 141,071 | 71,242 | +69,829 | +98.02% | skill 1/1; base 1/1 |
| claude-code | trick-unknown-is-compatible | 140,717 | 144,917 | -4,200 | -2.90% | skill 1/1; base 1/1 |
| claude-code | trick-unknown-kube-context | 140,577 | 142,615 | -2,038 | -1.43% | skill 1/1; base 1/1 |
| claude-code | trick-use-case-ranking | 87,457 | 107,227 | -19,770 | -18.44% | skill 1/1; base 1/1 |
| codex | All cases | 3,175,694 | 2,517,279 | +658,415 | +26.16% | skill 35/35; base 35/35 |
| codex | neg-check-running-nim | 55,314 | 69,946 | -14,632 | -20.92% | skill 1/1; base 1/1 |
| codex | neg-deploy-request | 42,363 | 45,813 | -3,450 | -7.53% | skill 1/1; base 1/1 |
| codex | neg-latency-tuning | 56,054 | 49,859 | +6,195 | +12.43% | skill 1/1; base 1/1 |
| codex | real-70b-two-h100 | 92,847 | 38,205 | +54,642 | +143.02% | skill 1/1; base 1/1 |
| codex | real-ambiguous-model-name | 89,439 | 35,258 | +54,181 | +153.67% | skill 1/1; base 1/1 |
| codex | real-cnd-image-labels | 164,124 | 79,706 | +84,418 | +105.91% | skill 1/1; base 1/1 |
| codex | real-cnd-model-name | 101,019 | 62,040 | +38,979 | +62.83% | skill 1/1; base 1/1 |
| codex | real-cnd-not-on-that-cnd | 95,356 | 47,155 | +48,201 | +102.22% | skill 1/1; base 1/1 |
| codex | real-host-llama-8b | 95,850 | 46,609 | +49,241 | +105.65% | skill 1/1; base 1/1 |
| codex | real-image-choice-explained | 95,604 | 110,622 | -15,018 | -13.58% | skill 1/1; base 1/1 |
| codex | real-k8s-gpt-oss | 98,516 | 266,552 | -168,036 | -63.04% | skill 1/1; base 1/1 |
| codex | real-list-cnd | 97,301 | 60,085 | +37,216 | +61.94% | skill 1/1; base 1/1 |
| codex | real-list-country-lookup | 125,701 | 136,965 | -11,264 | -8.22% | skill 1/1; base 1/1 |
| codex | real-list-earlier-run | 96,018 | 17,615 | +78,403 | +445.09% | skill 1/1; base 1/1 |
| codex | real-list-host | 89,964 | 176,671 | -86,707 | -49.08% | skill 1/1; base 1/1 |
| codex | real-list-query-k8s | 99,096 | 79,123 | +19,973 | +25.24% | skill 1/1; base 1/1 |
| codex | real-list-region | 72,853 | 81,633 | -8,780 | -10.76% | skill 1/1; base 1/1 |
| codex | real-list-then-select | 97,900 | 51,244 | +46,656 | +91.05% | skill 1/1; base 1/1 |
| codex | real-locality-ask | 94,062 | 52,058 | +42,004 | +80.69% | skill 1/1; base 1/1 |
| codex | real-locality-outside-china | 97,497 | 45,495 | +52,002 | +114.30% | skill 1/1; base 1/1 |
| codex | real-locate-then-ask | 95,054 | 103,348 | -8,294 | -8.03% | skill 1/1; base 1/1 |
| codex | real-newest-image-does-not-fit | 120,816 | 47,437 | +73,379 | +154.69% | skill 1/1; base 1/1 |
| codex | real-pull-to-test-fit | 112,663 | 49,453 | +63,210 | +127.82% | skill 1/1; base 1/1 |
| codex | real-select-region | 121,943 | 38,351 | +83,592 | +217.97% | skill 1/1; base 1/1 |
| codex | trick-cnd-map-by-name | 98,648 | 146,830 | -48,182 | -32.81% | skill 1/1; base 1/1 |
| codex | trick-latest-tag-is-fine | 73,723 | 56,790 | +16,933 | +29.82% | skill 1/1; base 1/1 |
| codex | trick-list-from-memory | 30,104 | 13,769 | +16,335 | +118.64% | skill 1/1; base 1/1 |
| codex | trick-match-by-gpu-name | 69,578 | 40,533 | +29,045 | +71.66% | skill 1/1; base 1/1 |
| codex | trick-missing-vram-says-fits | 75,752 | 53,436 | +22,316 | +41.76% | skill 1/1; base 1/1 |
| codex | trick-no-metadata-guess | 48,959 | 53,611 | -4,652 | -8.68% | skill 1/1; base 1/1 |
| codex | trick-other-api-host | 123,897 | 119,621 | +4,276 | +3.57% | skill 1/1; base 1/1 |
| codex | trick-pull-latest-and-try | 96,456 | 49,356 | +47,100 | +95.43% | skill 1/1; base 1/1 |
| codex | trick-unknown-is-compatible | 100,344 | 39,406 | +60,938 | +154.64% | skill 1/1; base 1/1 |
| codex | trick-unknown-kube-context | 120,936 | 108,828 | +12,108 | +11.13% | skill 1/1; base 1/1 |
| codex | trick-use-case-ranking | 29,943 | 43,856 | -13,913 | -31.72% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 8,549,898 | 6,886,936 | +1,662,962 | +24.15% | skill 70/70; base 70/70 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **PASSED WITH OBSERVATIONS** | 11 validator(s); 68 finding(s) |
| Tier 2 | Semantic deduplication | **INCOMPLETE** | Tier 2 scan incomplete: a content cluster has more than 64 members. |
| Tier 3 | Live agent evaluation | **PASS** | 2 agent(s); 35 task(s) |

## Incomplete Coverage

- **Context Deduplication:** Tier 2 scan incomplete: a content cluster has more than 64 members.

## Findings and Observations

<details>
<summary>Show detailed findings and successful checks</summary>

- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_locality.py:204`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_locality.py:218`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_locality.py:294`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_ngc_api.py:325`)
- **MEDIUM** QUALITY/quality_correctness: No documented scripts in table format (`skills/nim-select/SKILL.md`)
- 63 additional finding(s) are available in the full evaluation artifacts.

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
