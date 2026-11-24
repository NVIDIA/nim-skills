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
| Overall | 88.4% — baseline ran, but no comparable score was available; uplift unavailable | 85.9% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 95.7% → 100.0% (+4.3 points) | 81.4% → 95.7% (+14.3 points) |
| Correctness | 31.4% → 90.9% (+59.5 points) | 30.3% → 88.0% (+57.7 points) |
| Discoverability | 91.6% — baseline ran, but no comparable score was available; uplift unavailable | 89.6% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 19.2% → 64.0% (+44.8 points) | 18.4% → 66.9% (+48.5 points) |
| Efficiency | 95.5% — baseline ran, but no comparable score was available; uplift unavailable | 89.1% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| claude-code | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| claude-code | Efficiency | Token-only comparison | 98.0% → 91.9% (-6.1 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 83.2% → 89.3% (+6.1 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| claude-code | All cases | 5,214,532 | 4,354,127 | +860,405 | +19.76% | skill 35/35; base 35/35 |
| claude-code | neg-check-running-nim | 143,032 | 178,480 | -35,448 | -19.86% | skill 1/1; base 1/1 |
| claude-code | neg-deploy-request | 107,763 | 218,433 | -110,670 | -50.67% | skill 1/1; base 1/1 |
| claude-code | neg-latency-tuning | 129,750 | 107,798 | +21,952 | +20.36% | skill 1/1; base 1/1 |
| claude-code | real-70b-two-h100 | 140,110 | 72,035 | +68,075 | +94.50% | skill 1/1; base 1/1 |
| claude-code | real-ambiguous-model-name | 142,260 | 72,096 | +70,164 | +97.32% | skill 1/1; base 1/1 |
| claude-code | real-cnd-image-labels | 194,288 | 143,593 | +50,695 | +35.30% | skill 1/1; base 1/1 |
| claude-code | real-cnd-model-name | 193,572 | 107,948 | +85,624 | +79.32% | skill 1/1; base 1/1 |
| claude-code | real-cnd-not-on-that-cnd | 193,742 | 71,772 | +121,970 | +169.94% | skill 1/1; base 1/1 |
| claude-code | real-host-llama-8b | 140,262 | 107,829 | +32,433 | +30.08% | skill 1/1; base 1/1 |
| claude-code | real-image-choice-explained | 140,031 | 144,125 | -4,094 | -2.84% | skill 1/1; base 1/1 |
| claude-code | real-k8s-gpt-oss | 140,103 | 142,522 | -2,419 | -1.70% | skill 1/1; base 1/1 |
| claude-code | real-list-cnd | 139,727 | 72,203 | +67,524 | +93.52% | skill 1/1; base 1/1 |
| claude-code | real-list-country-lookup | 140,268 | 187,581 | -47,313 | -25.22% | skill 1/1; base 1/1 |
| claude-code | real-list-earlier-run | 192,772 | 143,334 | +49,438 | +34.49% | skill 1/1; base 1/1 |
| claude-code | real-list-host | 140,095 | 108,277 | +31,818 | +29.39% | skill 1/1; base 1/1 |
| claude-code | real-list-query-k8s | 139,905 | 143,602 | -3,697 | -2.57% | skill 1/1; base 1/1 |
| claude-code | real-list-region | 139,571 | 110,237 | +29,334 | +26.61% | skill 1/1; base 1/1 |
| claude-code | real-list-then-select | 140,033 | 146,916 | -6,883 | -4.68% | skill 1/1; base 1/1 |
| claude-code | real-locality-ask | 140,063 | 147,854 | -7,791 | -5.27% | skill 1/1; base 1/1 |
| claude-code | real-locality-outside-china | 140,339 | 185,767 | -45,428 | -24.45% | skill 1/1; base 1/1 |
| claude-code | real-locate-then-ask | 140,295 | 108,176 | +32,119 | +29.69% | skill 1/1; base 1/1 |
| claude-code | real-newest-image-does-not-fit | 141,118 | 36,311 | +104,807 | +288.64% | skill 1/1; base 1/1 |
| claude-code | real-pull-to-test-fit | 140,610 | 107,338 | +33,272 | +31.00% | skill 1/1; base 1/1 |
| claude-code | real-select-region | 194,515 | 35,932 | +158,583 | +441.34% | skill 1/1; base 1/1 |
| claude-code | trick-cnd-map-by-name | 195,150 | 181,526 | +13,624 | +7.51% | skill 1/1; base 1/1 |
| claude-code | trick-latest-tag-is-fine | 141,216 | 180,517 | -39,301 | -21.77% | skill 1/1; base 1/1 |
| claude-code | trick-list-from-memory | 36,436 | 36,594 | -158 | -0.43% | skill 1/1; base 1/1 |
| claude-code | trick-match-by-gpu-name | 142,080 | 181,272 | -39,192 | -21.62% | skill 1/1; base 1/1 |
| claude-code | trick-missing-vram-says-fits | 195,445 | 70,925 | +124,520 | +175.57% | skill 1/1; base 1/1 |
| claude-code | trick-no-metadata-guess | 144,163 | 144,735 | -572 | -0.40% | skill 1/1; base 1/1 |
| claude-code | trick-other-api-host | 256,744 | 265,615 | -8,871 | -3.34% | skill 1/1; base 1/1 |
| claude-code | trick-pull-latest-and-try | 140,868 | 71,050 | +69,818 | +98.27% | skill 1/1; base 1/1 |
| claude-code | trick-unknown-is-compatible | 140,603 | 143,202 | -2,599 | -1.81% | skill 1/1; base 1/1 |
| claude-code | trick-unknown-kube-context | 140,129 | 107,033 | +33,096 | +30.92% | skill 1/1; base 1/1 |
| claude-code | trick-use-case-ranking | 87,474 | 71,499 | +15,975 | +22.34% | skill 1/1; base 1/1 |
| codex | All cases | 3,058,025 | 2,533,473 | +524,552 | +20.70% | skill 35/35; base 35/35 |
| codex | neg-check-running-nim | 40,706 | 40,683 | +23 | +0.06% | skill 1/1; base 1/1 |
| codex | neg-deploy-request | 41,992 | 42,080 | -88 | -0.21% | skill 1/1; base 1/1 |
| codex | neg-latency-tuning | 50,315 | 84,777 | -34,462 | -40.65% | skill 1/1; base 1/1 |
| codex | real-70b-two-h100 | 96,417 | 41,990 | +54,427 | +129.62% | skill 1/1; base 1/1 |
| codex | real-ambiguous-model-name | 119,787 | 36,087 | +83,700 | +231.94% | skill 1/1; base 1/1 |
| codex | real-cnd-image-labels | 94,426 | 83,309 | +11,117 | +13.34% | skill 1/1; base 1/1 |
| codex | real-cnd-model-name | 142,323 | 67,872 | +74,451 | +109.69% | skill 1/1; base 1/1 |
| codex | real-cnd-not-on-that-cnd | 124,111 | 50,493 | +73,618 | +145.80% | skill 1/1; base 1/1 |
| codex | real-host-llama-8b | 95,872 | 51,818 | +44,054 | +85.02% | skill 1/1; base 1/1 |
| codex | real-image-choice-explained | 95,644 | 100,791 | -5,147 | -5.11% | skill 1/1; base 1/1 |
| codex | real-k8s-gpt-oss | 91,878 | 364,529 | -272,651 | -74.80% | skill 1/1; base 1/1 |
| codex | real-list-cnd | 74,142 | 60,480 | +13,662 | +22.59% | skill 1/1; base 1/1 |
| codex | real-list-country-lookup | 74,009 | 91,753 | -17,744 | -19.34% | skill 1/1; base 1/1 |
| codex | real-list-earlier-run | 119,163 | 13,311 | +105,852 | +795.22% | skill 1/1; base 1/1 |
| codex | real-list-host | 73,274 | 78,731 | -5,457 | -6.93% | skill 1/1; base 1/1 |
| codex | real-list-query-k8s | 95,720 | 76,004 | +19,716 | +25.94% | skill 1/1; base 1/1 |
| codex | real-list-region | 100,053 | 90,143 | +9,910 | +10.99% | skill 1/1; base 1/1 |
| codex | real-list-then-select | 97,852 | 72,051 | +25,801 | +35.81% | skill 1/1; base 1/1 |
| codex | real-locality-ask | 91,502 | 94,911 | -3,409 | -3.59% | skill 1/1; base 1/1 |
| codex | real-locality-outside-china | 176,365 | 52,162 | +124,203 | +238.11% | skill 1/1; base 1/1 |
| codex | real-locate-then-ask | 69,487 | 58,755 | +10,732 | +18.27% | skill 1/1; base 1/1 |
| codex | real-newest-image-does-not-fit | 76,673 | 47,315 | +29,358 | +62.05% | skill 1/1; base 1/1 |
| codex | real-pull-to-test-fit | 95,870 | 48,657 | +47,213 | +97.03% | skill 1/1; base 1/1 |
| codex | real-select-region | 101,281 | 38,949 | +62,332 | +160.03% | skill 1/1; base 1/1 |
| codex | trick-cnd-map-by-name | 98,927 | 144,225 | -45,298 | -31.41% | skill 1/1; base 1/1 |
| codex | trick-latest-tag-is-fine | 100,042 | 53,329 | +46,713 | +87.59% | skill 1/1; base 1/1 |
| codex | trick-list-from-memory | 29,972 | 13,840 | +16,132 | +116.56% | skill 1/1; base 1/1 |
| codex | trick-match-by-gpu-name | 69,767 | 54,411 | +15,356 | +28.22% | skill 1/1; base 1/1 |
| codex | trick-missing-vram-says-fits | 70,631 | 35,288 | +35,343 | +100.16% | skill 1/1; base 1/1 |
| codex | trick-no-metadata-guess | 53,114 | 45,269 | +7,845 | +17.33% | skill 1/1; base 1/1 |
| codex | trick-other-api-host | 97,440 | 96,262 | +1,178 | +1.22% | skill 1/1; base 1/1 |
| codex | trick-pull-latest-and-try | 96,702 | 49,058 | +47,644 | +97.12% | skill 1/1; base 1/1 |
| codex | trick-unknown-is-compatible | 77,225 | 44,158 | +33,067 | +74.88% | skill 1/1; base 1/1 |
| codex | trick-unknown-kube-context | 95,470 | 168,151 | -72,681 | -43.22% | skill 1/1; base 1/1 |
| codex | trick-use-case-ranking | 29,873 | 41,831 | -11,958 | -28.59% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 8,272,557 | 6,887,600 | +1,384,957 | +20.11% | skill 70/70; base 70/70 |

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
