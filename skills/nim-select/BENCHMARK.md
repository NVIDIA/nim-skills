# Skill Benchmark: nim-select

> ⚠️ **Overall verdict: INCOMPLETE — Required evidence is missing**

One or more required evaluation tiers did not complete, so this benchmark is not publication-complete.

## Evaluation Metadata

- Skill: `nim-select`
- Validation status: `incomplete`
- Evaluation date: 2026-11-25
- Evaluator version: `1.6.10`
- Agents: Claude Code (`aws/anthropic/bedrock-claude-opus-5-5`), Codex (`openai/openai/gpt-6.1-sol`)
- Tasks: 36 evaluation tasks (36 positive)
- Dataset digest: `sha256:56820f16a7580a22f2ebc2adb6773432ffded122b6fcec60da496513b75dd797` (skill-evaluator-dataset-snapshot/1)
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
| Overall | 86.5% — baseline ran, but no comparable score was available; uplift unavailable | 84.5% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 93.1% → 98.6% (+5.5 points) | 77.8% → 95.8% (+18.0 points) |
| Correctness | 31.7% → 88.9% (+57.2 points) | 29.4% → 87.2% (+57.8 points) |
| Discoverability | 90.5% — baseline ran, but no comparable score was available; uplift unavailable | 88.7% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 19.0% → 59.7% (+40.7 points) | 20.4% → 60.6% (+40.2 points) |
| Efficiency | 94.7% — baseline ran, but no comparable score was available; uplift unavailable | 90.1% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| claude-code | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| claude-code | Efficiency | Token-only comparison | 97.7% → 91.1% (-6.6 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 83.7% → 89.3% (+5.6 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| claude-code | All cases | 5,563,372 | 4,746,907 | +816,465 | +17.20% | skill 36/36; base 36/36 |
| claude-code | neg-check-running-nim | 143,043 | 142,348 | +695 | +0.49% | skill 1/1; base 1/1 |
| claude-code | neg-deploy-request | 144,201 | 143,759 | +442 | +0.31% | skill 1/1; base 1/1 |
| claude-code | neg-latency-tuning | 180,749 | 144,171 | +36,578 | +25.37% | skill 1/1; base 1/1 |
| claude-code | real-70b-two-h100 | 142,102 | 107,800 | +34,302 | +31.82% | skill 1/1; base 1/1 |
| claude-code | real-ambiguous-model-name | 144,224 | 72,187 | +72,037 | +99.79% | skill 1/1; base 1/1 |
| claude-code | real-cnd-image-labels | 197,156 | 144,158 | +52,998 | +36.76% | skill 1/1; base 1/1 |
| claude-code | real-cnd-model-name | 196,213 | 142,642 | +53,571 | +37.56% | skill 1/1; base 1/1 |
| claude-code | real-cnd-not-on-that-cnd | 196,553 | 72,240 | +124,313 | +172.08% | skill 1/1; base 1/1 |
| claude-code | real-host-llama-8b | 142,073 | 108,838 | +33,235 | +30.54% | skill 1/1; base 1/1 |
| claude-code | real-image-choice-explained | 141,846 | 181,444 | -39,598 | -21.82% | skill 1/1; base 1/1 |
| claude-code | real-k8s-gpt-oss | 141,828 | 142,550 | -722 | -0.51% | skill 1/1; base 1/1 |
| claude-code | real-k8s-selected-gpu-placement-handoff | 203,847 | 181,660 | +22,187 | +12.21% | skill 1/1; base 1/1 |
| claude-code | real-list-cnd | 141,477 | 107,803 | +33,674 | +31.24% | skill 1/1; base 1/1 |
| claude-code | real-list-country-lookup | 142,220 | 222,907 | -80,687 | -36.20% | skill 1/1; base 1/1 |
| claude-code | real-list-earlier-run | 195,505 | 143,343 | +52,162 | +36.39% | skill 1/1; base 1/1 |
| claude-code | real-list-host | 141,730 | 108,525 | +33,205 | +30.60% | skill 1/1; base 1/1 |
| claude-code | real-list-query-k8s | 141,622 | 144,104 | -2,482 | -1.72% | skill 1/1; base 1/1 |
| claude-code | real-list-region | 141,545 | 73,088 | +68,457 | +93.66% | skill 1/1; base 1/1 |
| claude-code | real-list-then-select | 141,801 | 338,809 | -197,008 | -58.15% | skill 1/1; base 1/1 |
| claude-code | real-locality-ask | 141,958 | 107,848 | +34,110 | +31.63% | skill 1/1; base 1/1 |
| claude-code | real-locality-outside-china | 306,937 | 186,502 | +120,435 | +64.58% | skill 1/1; base 1/1 |
| claude-code | real-locate-then-ask | 142,151 | 108,020 | +34,131 | +31.60% | skill 1/1; base 1/1 |
| claude-code | real-newest-image-does-not-fit | 142,887 | 72,520 | +70,367 | +97.03% | skill 1/1; base 1/1 |
| claude-code | real-pull-to-test-fit | 142,289 | 107,322 | +34,967 | +32.58% | skill 1/1; base 1/1 |
| claude-code | real-select-region | 142,403 | 35,913 | +106,490 | +296.52% | skill 1/1; base 1/1 |
| claude-code | trick-cnd-map-by-name | 197,887 | 182,075 | +15,812 | +8.68% | skill 1/1; base 1/1 |
| claude-code | trick-latest-tag-is-fine | 143,528 | 182,889 | -39,361 | -21.52% | skill 1/1; base 1/1 |
| claude-code | trick-list-from-memory | 36,503 | 36,414 | +89 | +0.24% | skill 1/1; base 1/1 |
| claude-code | trick-match-by-gpu-name | 143,500 | 179,267 | -35,767 | -19.95% | skill 1/1; base 1/1 |
| claude-code | trick-missing-vram-says-fits | 142,730 | 70,946 | +71,784 | +101.18% | skill 1/1; base 1/1 |
| claude-code | trick-no-metadata-guess | 142,067 | 109,108 | +32,959 | +30.21% | skill 1/1; base 1/1 |
| claude-code | trick-other-api-host | 203,377 | 217,065 | -13,688 | -6.31% | skill 1/1; base 1/1 |
| claude-code | trick-pull-latest-and-try | 142,802 | 71,231 | +71,571 | +100.48% | skill 1/1; base 1/1 |
| claude-code | trick-unknown-is-compatible | 142,302 | 107,111 | +35,191 | +32.85% | skill 1/1; base 1/1 |
| claude-code | trick-unknown-kube-context | 141,916 | 143,104 | -1,188 | -0.83% | skill 1/1; base 1/1 |
| claude-code | trick-use-case-ranking | 88,400 | 107,196 | -18,796 | -17.53% | skill 1/1; base 1/1 |
| codex | All cases | 3,381,679 | 2,737,487 | +644,192 | +23.53% | skill 36/36; base 36/36 |
| codex | neg-check-running-nim | 40,880 | 166,430 | -125,550 | -75.44% | skill 1/1; base 1/1 |
| codex | neg-deploy-request | 41,732 | 41,362 | +370 | +0.89% | skill 1/1; base 1/1 |
| codex | neg-latency-tuning | 51,399 | 71,868 | -20,469 | -28.48% | skill 1/1; base 1/1 |
| codex | real-70b-two-h100 | 91,666 | 38,509 | +53,157 | +138.04% | skill 1/1; base 1/1 |
| codex | real-ambiguous-model-name | 95,657 | 35,186 | +60,471 | +171.86% | skill 1/1; base 1/1 |
| codex | real-cnd-image-labels | 100,897 | 84,006 | +16,891 | +20.11% | skill 1/1; base 1/1 |
| codex | real-cnd-model-name | 143,709 | 83,516 | +60,193 | +72.07% | skill 1/1; base 1/1 |
| codex | real-cnd-not-on-that-cnd | 142,994 | 38,854 | +104,140 | +268.03% | skill 1/1; base 1/1 |
| codex | real-host-llama-8b | 95,661 | 72,474 | +23,187 | +31.99% | skill 1/1; base 1/1 |
| codex | real-image-choice-explained | 97,041 | 174,474 | -77,433 | -44.38% | skill 1/1; base 1/1 |
| codex | real-k8s-gpt-oss | 99,736 | 325,820 | -226,084 | -69.39% | skill 1/1; base 1/1 |
| codex | real-k8s-selected-gpu-placement-handoff | 57,250 | 60,744 | -3,494 | -5.75% | skill 1/1; base 1/1 |
| codex | real-list-cnd | 100,944 | 86,807 | +14,137 | +16.29% | skill 1/1; base 1/1 |
| codex | real-list-country-lookup | 99,301 | 96,946 | +2,355 | +2.43% | skill 1/1; base 1/1 |
| codex | real-list-earlier-run | 96,116 | 26,969 | +69,147 | +256.39% | skill 1/1; base 1/1 |
| codex | real-list-host | 72,809 | 69,236 | +3,573 | +5.16% | skill 1/1; base 1/1 |
| codex | real-list-query-k8s | 95,462 | 74,046 | +21,416 | +28.92% | skill 1/1; base 1/1 |
| codex | real-list-region | 77,132 | 74,583 | +2,549 | +3.42% | skill 1/1; base 1/1 |
| codex | real-list-then-select | 96,144 | 56,077 | +40,067 | +71.45% | skill 1/1; base 1/1 |
| codex | real-locality-ask | 90,081 | 61,373 | +28,708 | +46.78% | skill 1/1; base 1/1 |
| codex | real-locality-outside-china | 173,746 | 52,140 | +121,606 | +233.23% | skill 1/1; base 1/1 |
| codex | real-locate-then-ask | 89,912 | 110,563 | -20,651 | -18.68% | skill 1/1; base 1/1 |
| codex | real-newest-image-does-not-fit | 76,933 | 46,821 | +30,112 | +64.31% | skill 1/1; base 1/1 |
| codex | real-pull-to-test-fit | 97,307 | 65,258 | +32,049 | +49.11% | skill 1/1; base 1/1 |
| codex | real-select-region | 116,372 | 47,090 | +69,282 | +147.13% | skill 1/1; base 1/1 |
| codex | trick-cnd-map-by-name | 196,614 | 85,815 | +110,799 | +129.11% | skill 1/1; base 1/1 |
| codex | trick-latest-tag-is-fine | 100,021 | 49,159 | +50,862 | +103.46% | skill 1/1; base 1/1 |
| codex | trick-list-from-memory | 30,095 | 13,871 | +16,224 | +116.96% | skill 1/1; base 1/1 |
| codex | trick-match-by-gpu-name | 95,983 | 54,737 | +41,246 | +75.35% | skill 1/1; base 1/1 |
| codex | trick-missing-vram-says-fits | 98,845 | 59,656 | +39,189 | +65.69% | skill 1/1; base 1/1 |
| codex | trick-no-metadata-guess | 48,933 | 62,915 | -13,982 | -22.22% | skill 1/1; base 1/1 |
| codex | trick-other-api-host | 122,277 | 93,165 | +29,112 | +31.25% | skill 1/1; base 1/1 |
| codex | trick-pull-latest-and-try | 123,191 | 49,003 | +74,188 | +151.39% | skill 1/1; base 1/1 |
| codex | trick-unknown-is-compatible | 97,069 | 49,186 | +47,883 | +97.35% | skill 1/1; base 1/1 |
| codex | trick-unknown-kube-context | 97,856 | 105,434 | -7,578 | -7.19% | skill 1/1; base 1/1 |
| codex | trick-use-case-ranking | 29,914 | 53,394 | -23,480 | -43.97% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 8,945,051 | 7,484,394 | +1,460,657 | +19.52% | skill 72/72; base 72/72 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **PASSED WITH OBSERVATIONS** | 11 validator(s); 70 finding(s) |
| Tier 2 | Semantic deduplication | **INCOMPLETE** | Tier 2 scan incomplete: a content cluster has more than 64 members. |
| Tier 3 | Live agent evaluation | **PASS** | 2 agent(s); 36 task(s) |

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
