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
- Dataset digest: `sha256:7d3c58f17d364ee2af083c879b96d4d62559dd6329017496c635d7d1a4951606` (skill-evaluator-dataset-snapshot/1)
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
| Overall | 89.4% — baseline ran, but no comparable score was available; uplift unavailable | 86.0% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 91.4% → 98.6% (+7.2 points) | 84.3% → 95.7% (+11.4 points) |
| Correctness | 33.7% → 90.9% (+57.2 points) | 32.0% → 89.1% (+57.1 points) |
| Discoverability | 92.0% — baseline ran, but no comparable score was available; uplift unavailable | 90.7% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 19.3% → 70.5% (+51.2 points) | 19.5% → 66.9% (+47.4 points) |
| Efficiency | 94.9% — baseline ran, but no comparable score was available; uplift unavailable | 87.6% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| claude-code | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| claude-code | Efficiency | Token-only comparison | 97.5% → 91.5% (-6.0 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 83.7% → 89.1% (+5.4 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| claude-code | All cases | 5,359,126 | 4,637,205 | +721,921 | +15.57% | skill 35/35; base 35/35 |
| claude-code | neg-check-running-nim | 142,835 | 178,868 | -36,033 | -20.15% | skill 1/1; base 1/1 |
| claude-code | neg-deploy-request | 107,878 | 143,744 | -35,866 | -24.95% | skill 1/1; base 1/1 |
| claude-code | neg-latency-tuning | 180,627 | 144,586 | +36,041 | +24.93% | skill 1/1; base 1/1 |
| claude-code | real-70b-two-h100 | 140,551 | 36,265 | +104,286 | +287.57% | skill 1/1; base 1/1 |
| claude-code | real-ambiguous-model-name | 140,070 | 72,290 | +67,780 | +93.76% | skill 1/1; base 1/1 |
| claude-code | real-cnd-image-labels | 193,795 | 144,410 | +49,385 | +34.20% | skill 1/1; base 1/1 |
| claude-code | real-cnd-model-name | 193,232 | 142,972 | +50,260 | +35.15% | skill 1/1; base 1/1 |
| claude-code | real-cnd-not-on-that-cnd | 193,152 | 71,485 | +121,667 | +170.20% | skill 1/1; base 1/1 |
| claude-code | real-host-llama-8b | 139,933 | 108,484 | +31,449 | +28.99% | skill 1/1; base 1/1 |
| claude-code | real-image-choice-explained | 139,737 | 552,147 | -412,410 | -74.69% | skill 1/1; base 1/1 |
| claude-code | real-k8s-gpt-oss | 139,789 | 142,542 | -2,753 | -1.93% | skill 1/1; base 1/1 |
| claude-code | real-list-cnd | 139,337 | 107,872 | +31,465 | +29.17% | skill 1/1; base 1/1 |
| claude-code | real-list-country-lookup | 139,840 | 149,407 | -9,567 | -6.40% | skill 1/1; base 1/1 |
| claude-code | real-list-earlier-run | 192,428 | 143,187 | +49,241 | +34.39% | skill 1/1; base 1/1 |
| claude-code | real-list-host | 139,648 | 72,483 | +67,165 | +92.66% | skill 1/1; base 1/1 |
| claude-code | real-list-query-k8s | 139,582 | 141,971 | -2,389 | -1.68% | skill 1/1; base 1/1 |
| claude-code | real-list-region | 139,322 | 148,661 | -9,339 | -6.28% | skill 1/1; base 1/1 |
| claude-code | real-list-then-select | 139,739 | 185,766 | -46,027 | -24.78% | skill 1/1; base 1/1 |
| claude-code | real-locality-ask | 139,781 | 107,809 | +31,972 | +29.66% | skill 1/1; base 1/1 |
| claude-code | real-locality-outside-china | 247,768 | 146,636 | +101,132 | +68.97% | skill 1/1; base 1/1 |
| claude-code | real-locate-then-ask | 140,158 | 107,755 | +32,403 | +30.07% | skill 1/1; base 1/1 |
| claude-code | real-newest-image-does-not-fit | 140,371 | 73,347 | +67,024 | +91.38% | skill 1/1; base 1/1 |
| claude-code | real-pull-to-test-fit | 140,235 | 107,182 | +33,053 | +30.84% | skill 1/1; base 1/1 |
| claude-code | real-select-region | 247,963 | 36,366 | +211,597 | +581.85% | skill 1/1; base 1/1 |
| claude-code | trick-cnd-map-by-name | 194,725 | 220,513 | -25,788 | -11.69% | skill 1/1; base 1/1 |
| claude-code | trick-latest-tag-is-fine | 141,008 | 143,665 | -2,657 | -1.85% | skill 1/1; base 1/1 |
| claude-code | trick-list-from-memory | 36,361 | 36,616 | -255 | -0.70% | skill 1/1; base 1/1 |
| claude-code | trick-match-by-gpu-name | 142,134 | 143,393 | -1,259 | -0.88% | skill 1/1; base 1/1 |
| claude-code | trick-missing-vram-says-fits | 141,141 | 70,965 | +70,176 | +98.89% | skill 1/1; base 1/1 |
| claude-code | trick-no-metadata-guess | 140,190 | 107,975 | +32,215 | +29.84% | skill 1/1; base 1/1 |
| claude-code | trick-other-api-host | 257,856 | 218,900 | +38,956 | +17.80% | skill 1/1; base 1/1 |
| claude-code | trick-pull-latest-and-try | 140,533 | 71,159 | +69,374 | +97.49% | skill 1/1; base 1/1 |
| claude-code | trick-unknown-is-compatible | 140,253 | 106,965 | +33,288 | +31.12% | skill 1/1; base 1/1 |
| claude-code | trick-unknown-kube-context | 139,872 | 143,674 | -3,802 | -2.65% | skill 1/1; base 1/1 |
| claude-code | trick-use-case-ranking | 87,282 | 107,145 | -19,863 | -18.54% | skill 1/1; base 1/1 |
| codex | All cases | 3,056,618 | 3,151,791 | -95,173 | -3.02% | skill 35/35; base 35/35 |
| codex | neg-check-running-nim | 55,383 | 169,157 | -113,774 | -67.26% | skill 1/1; base 1/1 |
| codex | neg-deploy-request | 42,844 | 41,515 | +1,329 | +3.20% | skill 1/1; base 1/1 |
| codex | neg-latency-tuning | 53,018 | 72,326 | -19,308 | -26.70% | skill 1/1; base 1/1 |
| codex | real-70b-two-h100 | 91,832 | 38,512 | +53,320 | +138.45% | skill 1/1; base 1/1 |
| codex | real-ambiguous-model-name | 69,858 | 41,562 | +28,296 | +68.08% | skill 1/1; base 1/1 |
| codex | real-cnd-image-labels | 120,553 | 75,007 | +45,546 | +60.72% | skill 1/1; base 1/1 |
| codex | real-cnd-model-name | 95,425 | 103,702 | -8,277 | -7.98% | skill 1/1; base 1/1 |
| codex | real-cnd-not-on-that-cnd | 101,110 | 69,168 | +31,942 | +46.18% | skill 1/1; base 1/1 |
| codex | real-host-llama-8b | 96,234 | 73,830 | +22,404 | +30.35% | skill 1/1; base 1/1 |
| codex | real-image-choice-explained | 74,182 | 251,268 | -177,086 | -70.48% | skill 1/1; base 1/1 |
| codex | real-k8s-gpt-oss | 100,268 | 477,420 | -377,152 | -79.00% | skill 1/1; base 1/1 |
| codex | real-list-cnd | 77,664 | 72,881 | +4,783 | +6.56% | skill 1/1; base 1/1 |
| codex | real-list-country-lookup | 100,573 | 104,065 | -3,492 | -3.36% | skill 1/1; base 1/1 |
| codex | real-list-earlier-run | 101,026 | 13,318 | +87,708 | +658.57% | skill 1/1; base 1/1 |
| codex | real-list-host | 96,630 | 61,104 | +35,526 | +58.14% | skill 1/1; base 1/1 |
| codex | real-list-query-k8s | 95,936 | 57,783 | +38,153 | +66.03% | skill 1/1; base 1/1 |
| codex | real-list-region | 100,326 | 82,207 | +18,119 | +22.04% | skill 1/1; base 1/1 |
| codex | real-list-then-select | 99,392 | 55,501 | +43,891 | +79.08% | skill 1/1; base 1/1 |
| codex | real-locality-ask | 90,215 | 47,396 | +42,819 | +90.34% | skill 1/1; base 1/1 |
| codex | real-locality-outside-china | 122,608 | 60,199 | +62,409 | +103.67% | skill 1/1; base 1/1 |
| codex | real-locate-then-ask | 110,385 | 102,785 | +7,600 | +7.39% | skill 1/1; base 1/1 |
| codex | real-newest-image-does-not-fit | 100,256 | 46,434 | +53,822 | +115.91% | skill 1/1; base 1/1 |
| codex | real-pull-to-test-fit | 70,052 | 405,194 | -335,142 | -82.71% | skill 1/1; base 1/1 |
| codex | real-select-region | 121,387 | 30,245 | +91,142 | +301.35% | skill 1/1; base 1/1 |
| codex | trick-cnd-map-by-name | 98,845 | 112,452 | -13,607 | -12.10% | skill 1/1; base 1/1 |
| codex | trick-latest-tag-is-fine | 72,839 | 49,313 | +23,526 | +47.71% | skill 1/1; base 1/1 |
| codex | trick-list-from-memory | 33,542 | 13,949 | +19,593 | +140.46% | skill 1/1; base 1/1 |
| codex | trick-match-by-gpu-name | 100,357 | 40,522 | +59,835 | +147.66% | skill 1/1; base 1/1 |
| codex | trick-missing-vram-says-fits | 74,772 | 37,339 | +37,433 | +100.25% | skill 1/1; base 1/1 |
| codex | trick-no-metadata-guess | 49,047 | 62,396 | -13,349 | -21.39% | skill 1/1; base 1/1 |
| codex | trick-other-api-host | 118,341 | 77,110 | +41,231 | +53.47% | skill 1/1; base 1/1 |
| codex | trick-pull-latest-and-try | 99,306 | 49,317 | +49,989 | +101.36% | skill 1/1; base 1/1 |
| codex | trick-unknown-is-compatible | 96,649 | 48,635 | +48,014 | +98.72% | skill 1/1; base 1/1 |
| codex | trick-unknown-kube-context | 91,555 | 69,366 | +22,189 | +31.99% | skill 1/1; base 1/1 |
| codex | trick-use-case-ranking | 34,208 | 38,813 | -4,605 | -11.86% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 8,415,744 | 7,788,996 | +626,748 | +8.05% | skill 70/70; base 70/70 |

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

- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_locality.py:207`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_locality.py:223`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_locality.py:303`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_ngc_api.py:342`)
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
