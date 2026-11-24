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
| Overall | 88.0% — baseline ran, but no comparable score was available; uplift unavailable | 86.1% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 92.9% → 98.6% (+5.7 points) | 84.3% → 95.7% (+11.4 points) |
| Correctness | 33.7% → 89.7% (+56.0 points) | 33.1% → 86.3% (+53.2 points) |
| Discoverability | 91.5% — baseline ran, but no comparable score was available; uplift unavailable | 91.1% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 19.2% → 64.8% (+45.6 points) | 19.7% → 67.8% (+48.1 points) |
| Efficiency | 95.5% — baseline ran, but no comparable score was available; uplift unavailable | 89.6% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| claude-code | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| claude-code | Efficiency | Token-only comparison | 98.6% → 92.1% (-6.5 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 84.2% → 88.8% (+4.6 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| claude-code | All cases | 5,306,165 | 4,115,332 | +1,190,833 | +28.94% | skill 35/35; base 35/35 |
| claude-code | neg-check-running-nim | 143,095 | 142,246 | +849 | +0.60% | skill 1/1; base 1/1 |
| claude-code | neg-deploy-request | 144,469 | 180,881 | -36,412 | -20.13% | skill 1/1; base 1/1 |
| claude-code | neg-latency-tuning | 161,332 | 107,385 | +53,947 | +50.24% | skill 1/1; base 1/1 |
| claude-code | real-70b-two-h100 | 139,517 | 36,404 | +103,113 | +283.25% | skill 1/1; base 1/1 |
| claude-code | real-ambiguous-model-name | 141,573 | 72,366 | +69,207 | +95.63% | skill 1/1; base 1/1 |
| claude-code | real-cnd-image-labels | 193,186 | 143,884 | +49,302 | +34.27% | skill 1/1; base 1/1 |
| claude-code | real-cnd-model-name | 192,393 | 107,986 | +84,407 | +78.16% | skill 1/1; base 1/1 |
| claude-code | real-cnd-not-on-that-cnd | 192,398 | 71,801 | +120,597 | +167.96% | skill 1/1; base 1/1 |
| claude-code | real-host-llama-8b | 139,458 | 108,046 | +31,412 | +29.07% | skill 1/1; base 1/1 |
| claude-code | real-image-choice-explained | 139,134 | 143,674 | -4,540 | -3.16% | skill 1/1; base 1/1 |
| claude-code | real-k8s-gpt-oss | 139,274 | 142,913 | -3,639 | -2.55% | skill 1/1; base 1/1 |
| claude-code | real-list-cnd | 138,817 | 72,137 | +66,680 | +92.44% | skill 1/1; base 1/1 |
| claude-code | real-list-country-lookup | 139,713 | 220,371 | -80,658 | -36.60% | skill 1/1; base 1/1 |
| claude-code | real-list-earlier-run | 191,818 | 107,067 | +84,751 | +79.16% | skill 1/1; base 1/1 |
| claude-code | real-list-host | 139,254 | 72,395 | +66,859 | +92.35% | skill 1/1; base 1/1 |
| claude-code | real-list-query-k8s | 139,063 | 142,142 | -3,079 | -2.17% | skill 1/1; base 1/1 |
| claude-code | real-list-region | 138,977 | 147,262 | -8,285 | -5.63% | skill 1/1; base 1/1 |
| claude-code | real-list-then-select | 139,226 | 184,878 | -45,652 | -24.69% | skill 1/1; base 1/1 |
| claude-code | real-locality-ask | 139,261 | 107,757 | +31,504 | +29.24% | skill 1/1; base 1/1 |
| claude-code | real-locality-outside-china | 246,930 | 107,441 | +139,489 | +129.83% | skill 1/1; base 1/1 |
| claude-code | real-locate-then-ask | 139,482 | 184,175 | -44,693 | -24.27% | skill 1/1; base 1/1 |
| claude-code | real-newest-image-does-not-fit | 139,629 | 72,583 | +67,046 | +92.37% | skill 1/1; base 1/1 |
| claude-code | real-pull-to-test-fit | 139,572 | 107,296 | +32,276 | +30.08% | skill 1/1; base 1/1 |
| claude-code | real-select-region | 192,946 | 35,912 | +157,034 | +437.27% | skill 1/1; base 1/1 |
| claude-code | trick-cnd-map-by-name | 194,243 | 182,071 | +12,172 | +6.69% | skill 1/1; base 1/1 |
| claude-code | trick-latest-tag-is-fine | 140,077 | 144,274 | -4,197 | -2.91% | skill 1/1; base 1/1 |
| claude-code | trick-list-from-memory | 36,446 | 36,383 | +63 | +0.17% | skill 1/1; base 1/1 |
| claude-code | trick-match-by-gpu-name | 141,664 | 143,690 | -2,026 | -1.41% | skill 1/1; base 1/1 |
| claude-code | trick-missing-vram-says-fits | 140,925 | 70,961 | +69,964 | +98.60% | skill 1/1; base 1/1 |
| claude-code | trick-no-metadata-guess | 195,636 | 108,066 | +87,570 | +81.03% | skill 1/1; base 1/1 |
| claude-code | trick-other-api-host | 200,063 | 181,502 | +18,561 | +10.23% | skill 1/1; base 1/1 |
| claude-code | trick-pull-latest-and-try | 140,315 | 71,237 | +69,078 | +96.97% | skill 1/1; base 1/1 |
| claude-code | trick-unknown-is-compatible | 139,718 | 143,480 | -3,762 | -2.62% | skill 1/1; base 1/1 |
| claude-code | trick-unknown-kube-context | 139,495 | 107,307 | +32,188 | +30.00% | skill 1/1; base 1/1 |
| claude-code | trick-use-case-ranking | 87,066 | 107,359 | -20,293 | -18.90% | skill 1/1; base 1/1 |
| codex | All cases | 3,287,508 | 2,245,083 | +1,042,425 | +46.43% | skill 35/35; base 35/35 |
| codex | neg-check-running-nim | 40,681 | 54,709 | -14,028 | -25.64% | skill 1/1; base 1/1 |
| codex | neg-deploy-request | 56,850 | 55,333 | +1,517 | +2.74% | skill 1/1; base 1/1 |
| codex | neg-latency-tuning | 55,713 | 68,585 | -12,872 | -18.77% | skill 1/1; base 1/1 |
| codex | real-70b-two-h100 | 95,958 | 46,835 | +49,123 | +104.89% | skill 1/1; base 1/1 |
| codex | real-ambiguous-model-name | 73,959 | 35,381 | +38,578 | +109.04% | skill 1/1; base 1/1 |
| codex | real-cnd-image-labels | 120,730 | 78,543 | +42,187 | +53.71% | skill 1/1; base 1/1 |
| codex | real-cnd-model-name | 120,440 | 60,216 | +60,224 | +100.01% | skill 1/1; base 1/1 |
| codex | real-cnd-not-on-that-cnd | 125,580 | 55,419 | +70,161 | +126.60% | skill 1/1; base 1/1 |
| codex | real-host-llama-8b | 95,908 | 104,817 | -8,909 | -8.50% | skill 1/1; base 1/1 |
| codex | real-image-choice-explained | 100,195 | 59,412 | +40,783 | +68.64% | skill 1/1; base 1/1 |
| codex | real-k8s-gpt-oss | 121,532 | 122,961 | -1,429 | -1.16% | skill 1/1; base 1/1 |
| codex | real-list-cnd | 77,728 | 60,567 | +17,161 | +28.33% | skill 1/1; base 1/1 |
| codex | real-list-country-lookup | 100,882 | 88,994 | +11,888 | +13.36% | skill 1/1; base 1/1 |
| codex | real-list-earlier-run | 97,415 | 27,176 | +70,239 | +258.46% | skill 1/1; base 1/1 |
| codex | real-list-host | 73,163 | 56,768 | +16,395 | +28.88% | skill 1/1; base 1/1 |
| codex | real-list-query-k8s | 96,104 | 76,539 | +19,565 | +25.56% | skill 1/1; base 1/1 |
| codex | real-list-region | 125,697 | 65,071 | +60,626 | +93.17% | skill 1/1; base 1/1 |
| codex | real-list-then-select | 96,381 | 60,268 | +36,113 | +59.92% | skill 1/1; base 1/1 |
| codex | real-locality-ask | 94,348 | 56,074 | +38,274 | +68.26% | skill 1/1; base 1/1 |
| codex | real-locality-outside-china | 124,409 | 68,654 | +55,755 | +81.21% | skill 1/1; base 1/1 |
| codex | real-locate-then-ask | 91,786 | 63,790 | +27,996 | +43.89% | skill 1/1; base 1/1 |
| codex | real-newest-image-does-not-fit | 100,146 | 55,292 | +44,854 | +81.12% | skill 1/1; base 1/1 |
| codex | real-pull-to-test-fit | 98,013 | 49,344 | +48,669 | +98.63% | skill 1/1; base 1/1 |
| codex | real-select-region | 148,037 | 38,268 | +109,769 | +286.84% | skill 1/1; base 1/1 |
| codex | trick-cnd-map-by-name | 96,472 | 72,471 | +24,001 | +33.12% | skill 1/1; base 1/1 |
| codex | trick-latest-tag-is-fine | 95,977 | 52,951 | +43,026 | +81.26% | skill 1/1; base 1/1 |
| codex | trick-list-from-memory | 30,000 | 13,800 | +16,200 | +117.39% | skill 1/1; base 1/1 |
| codex | trick-match-by-gpu-name | 91,838 | 40,503 | +51,335 | +126.74% | skill 1/1; base 1/1 |
| codex | trick-missing-vram-says-fits | 100,399 | 37,872 | +62,527 | +165.10% | skill 1/1; base 1/1 |
| codex | trick-no-metadata-guess | 49,184 | 58,316 | -9,132 | -15.66% | skill 1/1; base 1/1 |
| codex | trick-other-api-host | 144,615 | 145,344 | -729 | -0.50% | skill 1/1; base 1/1 |
| codex | trick-pull-latest-and-try | 122,682 | 49,352 | +73,330 | +148.59% | skill 1/1; base 1/1 |
| codex | trick-unknown-is-compatible | 97,077 | 49,041 | +48,036 | +97.95% | skill 1/1; base 1/1 |
| codex | trick-unknown-kube-context | 97,729 | 173,193 | -75,464 | -43.57% | skill 1/1; base 1/1 |
| codex | trick-use-case-ranking | 29,880 | 43,224 | -13,344 | -30.87% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 8,593,673 | 6,360,415 | +2,233,258 | +35.11% | skill 70/70; base 70/70 |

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
