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
| Overall | 87.7% — baseline ran, but no comparable score was available; uplift unavailable | 86.5% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 97.1% → 98.6% (+1.5 points) | 80.0% → 95.7% (+15.7 points) |
| Correctness | 34.3% → 90.9% (+56.6 points) | 31.4% → 90.3% (+58.9 points) |
| Discoverability | 92.1% — baseline ran, but no comparable score was available; uplift unavailable | 90.8% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 17.5% → 62.9% (+45.4 points) | 18.6% → 67.6% (+49.0 points) |
| Efficiency | 94.3% — baseline ran, but no comparable score was available; uplift unavailable | 87.8% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| claude-code | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| claude-code | Efficiency | Token-only comparison | 97.9% → 91.2% (-6.7 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 82.6% → 89.1% (+6.5 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| claude-code | All cases | 5,410,821 | 4,453,219 | +957,602 | +21.50% | skill 35/35; base 35/35 |
| claude-code | neg-check-running-nim | 142,959 | 179,313 | -36,354 | -20.27% | skill 1/1; base 1/1 |
| claude-code | neg-deploy-request | 108,435 | 107,562 | +873 | +0.81% | skill 1/1; base 1/1 |
| claude-code | neg-latency-tuning | 182,058 | 144,823 | +37,235 | +25.71% | skill 1/1; base 1/1 |
| claude-code | real-70b-two-h100 | 141,274 | 107,626 | +33,648 | +31.26% | skill 1/1; base 1/1 |
| claude-code | real-ambiguous-model-name | 143,510 | 36,582 | +106,928 | +292.30% | skill 1/1; base 1/1 |
| claude-code | real-cnd-image-labels | 195,928 | 143,875 | +52,053 | +36.18% | skill 1/1; base 1/1 |
| claude-code | real-cnd-model-name | 195,237 | 145,905 | +49,332 | +33.81% | skill 1/1; base 1/1 |
| claude-code | real-cnd-not-on-that-cnd | 195,251 | 35,980 | +159,271 | +442.67% | skill 1/1; base 1/1 |
| claude-code | real-host-llama-8b | 141,151 | 184,882 | -43,731 | -23.65% | skill 1/1; base 1/1 |
| claude-code | real-image-choice-explained | 141,088 | 220,150 | -79,062 | -35.91% | skill 1/1; base 1/1 |
| claude-code | real-k8s-gpt-oss | 141,241 | 215,861 | -74,620 | -34.57% | skill 1/1; base 1/1 |
| claude-code | real-list-cnd | 141,011 | 108,222 | +32,789 | +30.30% | skill 1/1; base 1/1 |
| claude-code | real-list-country-lookup | 141,255 | 190,719 | -49,464 | -25.94% | skill 1/1; base 1/1 |
| claude-code | real-list-earlier-run | 194,606 | 106,631 | +87,975 | +82.50% | skill 1/1; base 1/1 |
| claude-code | real-list-host | 141,003 | 107,270 | +33,733 | +31.45% | skill 1/1; base 1/1 |
| claude-code | real-list-query-k8s | 141,070 | 177,904 | -36,834 | -20.70% | skill 1/1; base 1/1 |
| claude-code | real-list-region | 195,668 | 108,919 | +86,749 | +79.65% | skill 1/1; base 1/1 |
| claude-code | real-list-then-select | 141,095 | 108,455 | +32,640 | +30.10% | skill 1/1; base 1/1 |
| claude-code | real-locality-ask | 141,245 | 107,860 | +33,385 | +30.95% | skill 1/1; base 1/1 |
| claude-code | real-locality-outside-china | 195,523 | 147,785 | +47,738 | +32.30% | skill 1/1; base 1/1 |
| claude-code | real-locate-then-ask | 141,324 | 107,757 | +33,567 | +31.15% | skill 1/1; base 1/1 |
| claude-code | real-newest-image-does-not-fit | 142,310 | 72,417 | +69,893 | +96.51% | skill 1/1; base 1/1 |
| claude-code | real-pull-to-test-fit | 141,609 | 106,959 | +34,650 | +32.40% | skill 1/1; base 1/1 |
| claude-code | real-select-region | 141,423 | 35,971 | +105,452 | +293.16% | skill 1/1; base 1/1 |
| claude-code | trick-cnd-map-by-name | 196,545 | 182,353 | +14,192 | +7.78% | skill 1/1; base 1/1 |
| claude-code | trick-latest-tag-is-fine | 142,020 | 143,276 | -1,256 | -0.88% | skill 1/1; base 1/1 |
| claude-code | trick-list-from-memory | 36,307 | 36,652 | -345 | -0.94% | skill 1/1; base 1/1 |
| claude-code | trick-match-by-gpu-name | 143,209 | 143,500 | -291 | -0.20% | skill 1/1; base 1/1 |
| claude-code | trick-missing-vram-says-fits | 142,038 | 35,595 | +106,443 | +299.04% | skill 1/1; base 1/1 |
| claude-code | trick-no-metadata-guess | 249,346 | 145,200 | +104,146 | +71.73% | skill 1/1; base 1/1 |
| claude-code | trick-other-api-host | 261,296 | 219,986 | +41,310 | +18.78% | skill 1/1; base 1/1 |
| claude-code | trick-pull-latest-and-try | 141,851 | 107,055 | +34,796 | +32.50% | skill 1/1; base 1/1 |
| claude-code | trick-unknown-is-compatible | 141,708 | 143,139 | -1,431 | -1.00% | skill 1/1; base 1/1 |
| claude-code | trick-unknown-kube-context | 141,244 | 142,481 | -1,237 | -0.87% | skill 1/1; base 1/1 |
| claude-code | trick-use-case-ranking | 87,983 | 144,554 | -56,571 | -39.13% | skill 1/1; base 1/1 |
| codex | All cases | 3,397,674 | 2,649,256 | +748,418 | +28.25% | skill 35/35; base 35/35 |
| codex | neg-check-running-nim | 55,366 | 40,472 | +14,894 | +36.80% | skill 1/1; base 1/1 |
| codex | neg-deploy-request | 56,685 | 74,418 | -17,733 | -23.83% | skill 1/1; base 1/1 |
| codex | neg-latency-tuning | 50,984 | 71,511 | -20,527 | -28.70% | skill 1/1; base 1/1 |
| codex | real-70b-two-h100 | 91,865 | 42,725 | +49,140 | +115.01% | skill 1/1; base 1/1 |
| codex | real-ambiguous-model-name | 114,056 | 35,415 | +78,641 | +222.06% | skill 1/1; base 1/1 |
| codex | real-cnd-image-labels | 119,849 | 68,248 | +51,601 | +75.61% | skill 1/1; base 1/1 |
| codex | real-cnd-model-name | 147,759 | 78,723 | +69,036 | +87.69% | skill 1/1; base 1/1 |
| codex | real-cnd-not-on-that-cnd | 121,483 | 42,594 | +78,889 | +185.21% | skill 1/1; base 1/1 |
| codex | real-host-llama-8b | 119,687 | 81,451 | +38,236 | +46.94% | skill 1/1; base 1/1 |
| codex | real-image-choice-explained | 92,721 | 409,764 | -317,043 | -77.37% | skill 1/1; base 1/1 |
| codex | real-k8s-gpt-oss | 100,515 | 195,058 | -94,543 | -48.47% | skill 1/1; base 1/1 |
| codex | real-list-cnd | 101,215 | 63,732 | +37,483 | +58.81% | skill 1/1; base 1/1 |
| codex | real-list-country-lookup | 124,036 | 107,639 | +16,397 | +15.23% | skill 1/1; base 1/1 |
| codex | real-list-earlier-run | 96,898 | 13,377 | +83,521 | +624.36% | skill 1/1; base 1/1 |
| codex | real-list-host | 99,231 | 78,145 | +21,086 | +26.98% | skill 1/1; base 1/1 |
| codex | real-list-query-k8s | 95,688 | 59,927 | +35,761 | +59.67% | skill 1/1; base 1/1 |
| codex | real-list-region | 103,248 | 81,219 | +22,029 | +27.12% | skill 1/1; base 1/1 |
| codex | real-list-then-select | 100,663 | 56,242 | +44,421 | +78.98% | skill 1/1; base 1/1 |
| codex | real-locality-ask | 93,900 | 72,651 | +21,249 | +29.25% | skill 1/1; base 1/1 |
| codex | real-locality-outside-china | 153,774 | 69,103 | +84,671 | +122.53% | skill 1/1; base 1/1 |
| codex | real-locate-then-ask | 99,592 | 63,913 | +35,679 | +55.82% | skill 1/1; base 1/1 |
| codex | real-newest-image-does-not-fit | 73,799 | 38,996 | +34,803 | +89.25% | skill 1/1; base 1/1 |
| codex | real-pull-to-test-fit | 139,537 | 52,447 | +87,090 | +166.05% | skill 1/1; base 1/1 |
| codex | real-select-region | 125,121 | 40,281 | +84,840 | +210.62% | skill 1/1; base 1/1 |
| codex | trick-cnd-map-by-name | 139,139 | 175,516 | -36,377 | -20.73% | skill 1/1; base 1/1 |
| codex | trick-latest-tag-is-fine | 95,690 | 53,083 | +42,607 | +80.26% | skill 1/1; base 1/1 |
| codex | trick-list-from-memory | 34,359 | 13,843 | +20,516 | +148.20% | skill 1/1; base 1/1 |
| codex | trick-match-by-gpu-name | 93,844 | 54,636 | +39,208 | +71.76% | skill 1/1; base 1/1 |
| codex | trick-missing-vram-says-fits | 100,053 | 36,990 | +63,063 | +170.49% | skill 1/1; base 1/1 |
| codex | trick-no-metadata-guess | 48,864 | 63,401 | -14,537 | -22.93% | skill 1/1; base 1/1 |
| codex | trick-other-api-host | 93,707 | 85,636 | +8,071 | +9.42% | skill 1/1; base 1/1 |
| codex | trick-pull-latest-and-try | 96,575 | 45,414 | +51,161 | +112.65% | skill 1/1; base 1/1 |
| codex | trick-unknown-is-compatible | 96,106 | 53,414 | +42,692 | +79.93% | skill 1/1; base 1/1 |
| codex | trick-unknown-kube-context | 91,761 | 83,542 | +8,219 | +9.84% | skill 1/1; base 1/1 |
| codex | trick-use-case-ranking | 29,904 | 45,730 | -15,826 | -34.61% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 8,808,495 | 7,102,475 | +1,706,020 | +24.02% | skill 70/70; base 70/70 |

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
