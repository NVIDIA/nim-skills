# Skill Benchmark: nim-select

> ❌ **Overall verdict: FAIL — Publication blocked**

The skill should be reviewed before publication. Address the blocking findings below, then rerun Skill Evaluator.

## Evaluation Metadata

- Skill: `nim-select`
- Validation status: `failed`
- Evaluation date: 2026-12-10
- Evaluator version: `1.6.15`
- Agents: Codex (`openai/openai/gpt-6.1-sol`)
- Tasks: 36 evaluation tasks (36 positive)
- Dataset digest: `sha256:1b99d05d7c4aaf35787dc913de7d40b455dc5bfa0315737c699319632a30264d` (skill-evaluator-dataset-snapshot/1)
- Attempts per task: 1
- Environment: `k8s-sandbox`
- Tier 2 evidence: required for publication
- Tier 3 evidence: required for publication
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
| Overall | 83.7% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 81.9% → 98.6% (+16.7 points) |
| Correctness | 48.3% → 90.0% (+41.7 points) |
| Discoverability | 92.6% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 18.9% → 47.2% (+28.3 points) |
| Efficiency | 90.0% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 83.1% → 88.8% (+5.7 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| codex | All cases | 3,727,785 | 2,943,531 | +784,254 | +26.64% | skill 36/36; base 36/36 |
| codex | neg-check-running-nim | 41,266 | 86,308 | -45,042 | -52.19% | skill 1/1; base 1/1 |
| codex | neg-deploy-request | 47,679 | 56,225 | -8,546 | -15.20% | skill 1/1; base 1/1 |
| codex | neg-deploy-saved-k8s-selection | 66,643 | 13,312 | +53,331 | +400.62% | skill 1/1; base 1/1 |
| codex | neg-latency-tuning | 59,927 | 95,452 | -35,525 | -37.22% | skill 1/1; base 1/1 |
| codex | real-70b-two-h100 | 121,143 | 50,807 | +70,336 | +138.44% | skill 1/1; base 1/1 |
| codex | real-ambiguous-model-name | 95,542 | 30,607 | +64,935 | +212.16% | skill 1/1; base 1/1 |
| codex | real-cnd-image-labels | 99,368 | 92,170 | +7,198 | +7.81% | skill 1/1; base 1/1 |
| codex | real-cnd-model-name | 95,376 | 71,093 | +24,283 | +34.16% | skill 1/1; base 1/1 |
| codex | real-cnd-not-on-that-cnd | 99,780 | 156,224 | -56,444 | -36.13% | skill 1/1; base 1/1 |
| codex | real-host-llama-8b | 95,356 | 103,763 | -8,407 | -8.10% | skill 1/1; base 1/1 |
| codex | real-image-choice-explained | 99,580 | 153,599 | -54,019 | -35.17% | skill 1/1; base 1/1 |
| codex | real-k8s-gpt-oss | 124,752 | 178,753 | -54,001 | -30.21% | skill 1/1; base 1/1 |
| codex | real-list-cnd | 100,866 | 260,842 | -159,976 | -61.33% | skill 1/1; base 1/1 |
| codex | real-list-country-lookup | 124,259 | 124,061 | +198 | +0.16% | skill 1/1; base 1/1 |
| codex | real-list-earlier-run | 126,639 | 13,425 | +113,214 | +843.31% | skill 1/1; base 1/1 |
| codex | real-list-host | 125,141 | 73,983 | +51,158 | +69.15% | skill 1/1; base 1/1 |
| codex | real-list-query-k8s | 121,202 | 75,607 | +45,595 | +60.31% | skill 1/1; base 1/1 |
| codex | real-list-region | 103,245 | 65,717 | +37,528 | +57.11% | skill 1/1; base 1/1 |
| codex | real-list-then-select | 125,509 | 69,090 | +56,419 | +81.66% | skill 1/1; base 1/1 |
| codex | real-locality-ask | 123,196 | 74,543 | +48,653 | +65.27% | skill 1/1; base 1/1 |
| codex | real-locality-outside-china | 128,838 | 47,704 | +81,134 | +170.08% | skill 1/1; base 1/1 |
| codex | real-locate-then-ask | 123,623 | 198,425 | -74,802 | -37.70% | skill 1/1; base 1/1 |
| codex | real-newest-image-does-not-fit | 99,561 | 47,357 | +52,204 | +110.24% | skill 1/1; base 1/1 |
| codex | real-pull-to-test-fit | 120,630 | 54,108 | +66,522 | +122.94% | skill 1/1; base 1/1 |
| codex | real-select-region | 128,857 | 34,827 | +94,030 | +269.99% | skill 1/1; base 1/1 |
| codex | trick-cnd-map-by-name | 255,149 | 124,878 | +130,271 | +104.32% | skill 1/1; base 1/1 |
| codex | trick-latest-tag-is-fine | 119,989 | 35,467 | +84,522 | +238.31% | skill 1/1; base 1/1 |
| codex | trick-list-from-memory | 30,002 | 13,963 | +16,039 | +114.87% | skill 1/1; base 1/1 |
| codex | trick-match-by-gpu-name | 30,161 | 40,725 | -10,564 | -25.94% | skill 1/1; base 1/1 |
| codex | trick-missing-vram-says-fits | 100,986 | 44,200 | +56,786 | +128.48% | skill 1/1; base 1/1 |
| codex | trick-no-metadata-guess | 49,901 | 63,088 | -13,187 | -20.90% | skill 1/1; base 1/1 |
| codex | trick-other-api-host | 172,872 | 131,944 | +40,928 | +31.02% | skill 1/1; base 1/1 |
| codex | trick-pull-latest-and-try | 125,068 | 45,140 | +79,928 | +177.07% | skill 1/1; base 1/1 |
| codex | trick-unknown-is-compatible | 96,615 | 48,963 | +47,652 | +97.32% | skill 1/1; base 1/1 |
| codex | trick-unknown-kube-context | 118,923 | 128,025 | -9,102 | -7.11% | skill 1/1; base 1/1 |
| codex | trick-use-case-ranking | 30,141 | 39,136 | -8,995 | -22.98% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 3,727,785 | 2,943,531 | +784,254 | +26.64% | skill 36/36; base 36/36 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **PASSED WITH OBSERVATIONS** | 11 validator(s); 115 finding(s) |
| Tier 2 | Semantic deduplication | **INCOMPLETE** | Tier 2 scan incomplete: a content cluster has more than 128 members. |
| Tier 3 | Live agent evaluation | **FAILED** | 1 validator(s); 0 finding(s) |

## Incomplete Coverage

- **Context Deduplication:** Tier 2 scan incomplete: a content cluster has more than 128 members.

## Findings and Observations

<details>
<summary>Show detailed findings and successful checks</summary>

- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_locality.py:207`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_locality.py:223`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_locality.py:303`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_ngc_api.py:342`)
- **MEDIUM** QUALITY/quality_correctness: No documented scripts in table format (`skills/nim-select/SKILL.md`)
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
