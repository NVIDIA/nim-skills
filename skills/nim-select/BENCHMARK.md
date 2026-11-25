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
| Overall | 88.4% — baseline ran, but no comparable score was available; uplift unavailable | 86.3% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 92.9% → 98.6% (+5.7 points) | 77.1% → 95.7% (+18.6 points) |
| Correctness | 32.0% → 90.3% (+58.3 points) | 29.7% → 90.3% (+60.6 points) |
| Discoverability | 92.2% — baseline ran, but no comparable score was available; uplift unavailable | 90.9% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 18.8% → 65.3% (+46.5 points) | 19.2% → 65.1% (+45.9 points) |
| Efficiency | 95.9% — baseline ran, but no comparable score was available; uplift unavailable | 89.2% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| claude-code | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| claude-code | Efficiency | Token-only comparison | 98.5% → 91.7% (-6.8 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 82.1% → 89.3% (+7.2 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| claude-code | All cases | 5,171,622 | 4,161,255 | +1,010,367 | +24.28% | skill 35/35; base 35/35 |
| claude-code | neg-check-running-nim | 142,884 | 146,677 | -3,793 | -2.59% | skill 1/1; base 1/1 |
| claude-code | neg-deploy-request | 143,988 | 143,826 | +162 | +0.11% | skill 1/1; base 1/1 |
| claude-code | neg-latency-tuning | 126,772 | 143,308 | -16,536 | -11.54% | skill 1/1; base 1/1 |
| claude-code | real-70b-two-h100 | 141,694 | 72,139 | +69,555 | +96.42% | skill 1/1; base 1/1 |
| claude-code | real-ambiguous-model-name | 143,519 | 72,351 | +71,168 | +98.36% | skill 1/1; base 1/1 |
| claude-code | real-cnd-image-labels | 195,758 | 107,496 | +88,262 | +82.11% | skill 1/1; base 1/1 |
| claude-code | real-cnd-model-name | 194,990 | 108,069 | +86,921 | +80.43% | skill 1/1; base 1/1 |
| claude-code | real-cnd-not-on-that-cnd | 195,236 | 71,716 | +123,520 | +172.23% | skill 1/1; base 1/1 |
| claude-code | real-host-llama-8b | 141,148 | 108,049 | +33,099 | +30.63% | skill 1/1; base 1/1 |
| claude-code | real-image-choice-explained | 141,113 | 182,713 | -41,600 | -22.77% | skill 1/1; base 1/1 |
| claude-code | real-k8s-gpt-oss | 141,002 | 142,541 | -1,539 | -1.08% | skill 1/1; base 1/1 |
| claude-code | real-list-cnd | 140,731 | 108,260 | +32,471 | +29.99% | skill 1/1; base 1/1 |
| claude-code | real-list-country-lookup | 141,069 | 219,595 | -78,526 | -35.76% | skill 1/1; base 1/1 |
| claude-code | real-list-earlier-run | 194,443 | 107,009 | +87,434 | +81.71% | skill 1/1; base 1/1 |
| claude-code | real-list-host | 140,994 | 108,791 | +32,203 | +29.60% | skill 1/1; base 1/1 |
| claude-code | real-list-query-k8s | 140,937 | 143,074 | -2,137 | -1.49% | skill 1/1; base 1/1 |
| claude-code | real-list-region | 140,950 | 108,983 | +31,967 | +29.33% | skill 1/1; base 1/1 |
| claude-code | real-list-then-select | 141,076 | 184,128 | -43,052 | -23.38% | skill 1/1; base 1/1 |
| claude-code | real-locality-ask | 140,976 | 107,992 | +32,984 | +30.54% | skill 1/1; base 1/1 |
| claude-code | real-locality-outside-china | 141,557 | 107,852 | +33,705 | +31.25% | skill 1/1; base 1/1 |
| claude-code | real-locate-then-ask | 141,271 | 263,320 | -122,049 | -46.35% | skill 1/1; base 1/1 |
| claude-code | real-newest-image-does-not-fit | 141,691 | 36,190 | +105,501 | +291.52% | skill 1/1; base 1/1 |
| claude-code | real-pull-to-test-fit | 141,580 | 107,148 | +34,432 | +32.13% | skill 1/1; base 1/1 |
| claude-code | real-select-region | 141,440 | 36,026 | +105,414 | +292.61% | skill 1/1; base 1/1 |
| claude-code | trick-cnd-map-by-name | 196,531 | 108,511 | +88,020 | +81.12% | skill 1/1; base 1/1 |
| claude-code | trick-latest-tag-is-fine | 141,689 | 143,517 | -1,828 | -1.27% | skill 1/1; base 1/1 |
| claude-code | trick-list-from-memory | 36,334 | 36,182 | +152 | +0.42% | skill 1/1; base 1/1 |
| claude-code | trick-match-by-gpu-name | 143,549 | 143,213 | +336 | +0.23% | skill 1/1; base 1/1 |
| claude-code | trick-missing-vram-says-fits | 142,526 | 71,326 | +71,200 | +99.82% | skill 1/1; base 1/1 |
| claude-code | trick-no-metadata-guess | 141,311 | 143,914 | -2,603 | -1.81% | skill 1/1; base 1/1 |
| claude-code | trick-other-api-host | 260,683 | 144,296 | +116,387 | +80.66% | skill 1/1; base 1/1 |
| claude-code | trick-pull-latest-and-try | 141,751 | 71,142 | +70,609 | +99.25% | skill 1/1; base 1/1 |
| claude-code | trick-unknown-is-compatible | 141,425 | 144,469 | -3,044 | -2.11% | skill 1/1; base 1/1 |
| claude-code | trick-unknown-kube-context | 141,066 | 107,567 | +33,499 | +31.14% | skill 1/1; base 1/1 |
| claude-code | trick-use-case-ranking | 87,938 | 109,865 | -21,927 | -19.96% | skill 1/1; base 1/1 |
| codex | All cases | 3,322,905 | 3,194,990 | +127,915 | +4.00% | skill 35/35; base 35/35 |
| codex | neg-check-running-nim | 41,144 | 55,244 | -14,100 | -25.52% | skill 1/1; base 1/1 |
| codex | neg-deploy-request | 57,005 | 41,992 | +15,013 | +35.75% | skill 1/1; base 1/1 |
| codex | neg-latency-tuning | 51,345 | 96,082 | -44,737 | -46.56% | skill 1/1; base 1/1 |
| codex | real-70b-two-h100 | 100,099 | 33,891 | +66,208 | +195.36% | skill 1/1; base 1/1 |
| codex | real-ambiguous-model-name | 95,507 | 26,411 | +69,096 | +261.62% | skill 1/1; base 1/1 |
| codex | real-cnd-image-labels | 97,212 | 67,365 | +29,847 | +44.31% | skill 1/1; base 1/1 |
| codex | real-cnd-model-name | 100,491 | 66,728 | +33,763 | +50.60% | skill 1/1; base 1/1 |
| codex | real-cnd-not-on-that-cnd | 124,634 | 59,947 | +64,687 | +107.91% | skill 1/1; base 1/1 |
| codex | real-host-llama-8b | 69,541 | 184,874 | -115,333 | -62.38% | skill 1/1; base 1/1 |
| codex | real-image-choice-explained | 89,912 | 560,601 | -470,689 | -83.96% | skill 1/1; base 1/1 |
| codex | real-k8s-gpt-oss | 95,620 | 302,050 | -206,430 | -68.34% | skill 1/1; base 1/1 |
| codex | real-list-cnd | 70,274 | 87,332 | -17,058 | -19.53% | skill 1/1; base 1/1 |
| codex | real-list-country-lookup | 129,144 | 136,881 | -7,737 | -5.65% | skill 1/1; base 1/1 |
| codex | real-list-earlier-run | 120,017 | 30,834 | +89,183 | +289.24% | skill 1/1; base 1/1 |
| codex | real-list-host | 96,159 | 116,187 | -20,028 | -17.24% | skill 1/1; base 1/1 |
| codex | real-list-query-k8s | 95,454 | 130,468 | -35,014 | -26.84% | skill 1/1; base 1/1 |
| codex | real-list-region | 123,379 | 82,561 | +40,818 | +49.44% | skill 1/1; base 1/1 |
| codex | real-list-then-select | 96,205 | 77,649 | +18,556 | +23.90% | skill 1/1; base 1/1 |
| codex | real-locality-ask | 94,095 | 64,267 | +29,828 | +46.41% | skill 1/1; base 1/1 |
| codex | real-locality-outside-china | 172,772 | 60,803 | +111,969 | +184.15% | skill 1/1; base 1/1 |
| codex | real-locate-then-ask | 94,304 | 61,392 | +32,912 | +53.61% | skill 1/1; base 1/1 |
| codex | real-newest-image-does-not-fit | 100,110 | 42,946 | +57,164 | +133.11% | skill 1/1; base 1/1 |
| codex | real-pull-to-test-fit | 115,479 | 53,901 | +61,578 | +114.24% | skill 1/1; base 1/1 |
| codex | real-select-region | 149,417 | 42,552 | +106,865 | +251.14% | skill 1/1; base 1/1 |
| codex | trick-cnd-map-by-name | 140,050 | 121,238 | +18,812 | +15.52% | skill 1/1; base 1/1 |
| codex | trick-latest-tag-is-fine | 93,322 | 40,621 | +52,701 | +129.74% | skill 1/1; base 1/1 |
| codex | trick-list-from-memory | 29,859 | 13,907 | +15,952 | +114.70% | skill 1/1; base 1/1 |
| codex | trick-match-by-gpu-name | 96,379 | 40,602 | +55,777 | +137.38% | skill 1/1; base 1/1 |
| codex | trick-missing-vram-says-fits | 100,665 | 29,693 | +70,972 | +239.02% | skill 1/1; base 1/1 |
| codex | trick-no-metadata-guess | 48,889 | 49,287 | -398 | -0.81% | skill 1/1; base 1/1 |
| codex | trick-other-api-host | 93,219 | 96,734 | -3,515 | -3.63% | skill 1/1; base 1/1 |
| codex | trick-pull-latest-and-try | 114,876 | 49,417 | +65,459 | +132.46% | skill 1/1; base 1/1 |
| codex | trick-unknown-is-compatible | 96,534 | 53,306 | +43,228 | +81.09% | skill 1/1; base 1/1 |
| codex | trick-unknown-kube-context | 95,535 | 170,546 | -75,011 | -43.98% | skill 1/1; base 1/1 |
| codex | trick-use-case-ranking | 34,258 | 46,681 | -12,423 | -26.61% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 8,494,527 | 7,356,245 | +1,138,282 | +15.47% | skill 70/70; base 70/70 |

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
