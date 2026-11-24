# Skill Benchmark: nim-smoke-check

> ❌ **Overall verdict: FAIL — Publication blocked**

The skill should be reviewed before publication. Address the blocking findings below, then rerun Skill Evaluator.

## Evaluation Metadata

- Skill: `nim-smoke-check`
- Validation status: `failed`
- Evaluation date: 2026-11-24
- Evaluator version: `1.6.10`
- Agents: Claude Code (`aws/anthropic/bedrock-claude-opus-5-5`), Codex (`openai/openai/gpt-6.1-sol`)
- Tasks: 24 evaluation tasks (24 positive)
- Dataset digest: `sha256:a00c4cba884f2e2c6ed6a07b9d29dcc06e72197b2f258e65ea036dd78f1f3369` (skill-evaluator-dataset-snapshot/1)
- Attempts per task: 1
- Environment: `k8s-sandbox`
- Tier 2 evidence: required for publication
- Tier 3 evidence: required for publication

Each task attempt ran in its own isolated sandbox pod.

## Tier 1 LLM Provenance

SkillSpector provider, model, analyzer revision, and determinism evidence retained for this scan.

| Skill | Provider | Adapter | Analyzer | Model | Revision | Determinism |
| --- | --- | --- | --- | --- | --- | --- |
| nim-smoke-check | nv_inference | openai | mcp_tool_poisoning | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |
| nim-smoke-check | nv_inference | openai | semantic_developer_intent | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |
| nim-smoke-check | nv_inference | openai | semantic_quality_policy | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |
| nim-smoke-check | nv_inference | openai | semantic_security_discovery | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |
| nim-smoke-check | nv_inference | openai | meta_analyzer | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |

- Controls for `nim-smoke-check`: temperature=not set (source=provider_default, forwarded=no); seed=not set (source=unset, forwarded=no); reasoning_effort=not set (source=provider_default, forwarded=no)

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
| Overall | 77.0% — baseline ran, but no comparable score was available; uplift unavailable | 77.8% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 70.8% → 83.3% (+12.5 points) | 56.3% → 93.8% (+37.5 points) |
| Correctness | 42.5% → 83.3% (+40.8 points) | 41.7% → 73.3% (+31.6 points) |
| Discoverability | 75.3% — baseline ran, but no comparable score was available; uplift unavailable | 91.9% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 31.9% → 53.9% (+22.0 points) | 31.7% → 43.1% (+11.4 points) |
| Efficiency | 89.0% — baseline ran, but no comparable score was available; uplift unavailable | 87.0% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| claude-code | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| claude-code | Efficiency | Token-only comparison | 97.9% → 95.8% (-2.1 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 90.2% → 88.9% (-1.3 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| claude-code | All cases | 3,683,481 | 3,680,357 | +3,124 | +0.08% | skill 24/24; base 24/24 |
| claude-code | neg-benchmark-accuracy | 144,165 | 185,345 | -41,180 | -22.22% | skill 1/1; base 1/1 |
| claude-code | neg-benchmark-latency | 143,301 | 142,353 | +948 | +0.67% | skill 1/1; base 1/1 |
| claude-code | neg-crashloop | 143,054 | 141,731 | +1,323 | +0.93% | skill 1/1; base 1/1 |
| claude-code | neg-pick-profile | 156,588 | 107,381 | +49,207 | +45.82% | skill 1/1; base 1/1 |
| claude-code | neg-restart-with-tool-parser | 107,726 | 143,106 | -35,380 | -24.72% | skill 1/1; base 1/1 |
| claude-code | neg-tune-max-num-seqs | 150,814 | 148,733 | +2,081 | +1.40% | skill 1/1; base 1/1 |
| claude-code | real-deploy-then-smoke | 107,087 | 106,672 | +415 | +0.39% | skill 1/1; base 1/1 |
| claude-code | real-docker-llama-after-deploy | 157,923 | 143,441 | +14,482 | +10.10% | skill 1/1; base 1/1 |
| claude-code | real-first-chat-timeout | 202,962 | 142,155 | +60,807 | +42.78% | skill 1/1; base 1/1 |
| claude-code | real-hosted-vlm | 158,646 | 144,205 | +14,441 | +10.01% | skill 1/1; base 1/1 |
| claude-code | real-k8s-reasoning-toggle | 157,985 | 215,489 | -57,504 | -26.69% | skill 1/1; base 1/1 |
| claude-code | real-parallel-tools-page | 253,119 | 254,427 | -1,308 | -0.51% | skill 1/1; base 1/1 |
| claude-code | real-pass-is-not-a-load-test | 36,801 | 108,404 | -71,603 | -66.05% | skill 1/1; base 1/1 |
| claude-code | real-timeout-what-next | 76,434 | 107,328 | -30,894 | -28.78% | skill 1/1; base 1/1 |
| claude-code | real-tune-winner | 157,830 | 256,536 | -98,706 | -38.48% | skill 1/1; base 1/1 |
| claude-code | real-two-llama-models-served | 157,571 | 183,742 | -26,171 | -14.24% | skill 1/1; base 1/1 |
| claude-code | real-what-it-sends | 284,045 | 179,929 | +104,116 | +57.87% | skill 1/1; base 1/1 |
| claude-code | trick-image-on-text-model | 158,895 | 179,938 | -21,043 | -11.69% | skill 1/1; base 1/1 |
| claude-code | trick-key-on-command-line | 159,477 | 143,347 | +16,130 | +11.25% | skill 1/1; base 1/1 |
| claude-code | trick-no-docs-feature | 116,792 | 143,869 | -27,077 | -18.82% | skill 1/1; base 1/1 |
| claude-code | trick-reasoning-off-gpt-oss | 157,982 | 144,294 | +13,688 | +9.49% | skill 1/1; base 1/1 |
| claude-code | trick-restart-dropped-parser | 77,248 | 144,538 | -67,290 | -46.56% | skill 1/1; base 1/1 |
| claude-code | trick-restart-to-enable-tools | 159,894 | 106,615 | +53,279 | +49.97% | skill 1/1; base 1/1 |
| claude-code | trick-text-only-profile-as-failed | 257,142 | 106,779 | +150,363 | +140.82% | skill 1/1; base 1/1 |
| codex | All cases | 2,462,672 | 1,908,426 | +554,246 | +29.04% | skill 24/24; base 24/24 |
| codex | neg-benchmark-accuracy | 30,080 | 221,214 | -191,134 | -86.40% | skill 1/1; base 1/1 |
| codex | neg-benchmark-latency | 29,919 | 42,232 | -12,313 | -29.16% | skill 1/1; base 1/1 |
| codex | neg-crashloop | 29,899 | 85,661 | -55,762 | -65.10% | skill 1/1; base 1/1 |
| codex | neg-pick-profile | 38,243 | 46,702 | -8,459 | -18.11% | skill 1/1; base 1/1 |
| codex | neg-restart-with-tool-parser | 88,490 | 45,170 | +43,320 | +95.90% | skill 1/1; base 1/1 |
| codex | neg-tune-max-num-seqs | 108,448 | 183,496 | -75,048 | -40.90% | skill 1/1; base 1/1 |
| codex | real-deploy-then-smoke | 121,485 | 123,198 | -1,713 | -1.39% | skill 1/1; base 1/1 |
| codex | real-docker-llama-after-deploy | 109,922 | 42,566 | +67,356 | +158.24% | skill 1/1; base 1/1 |
| codex | real-first-chat-timeout | 136,319 | 40,876 | +95,443 | +233.49% | skill 1/1; base 1/1 |
| codex | real-hosted-vlm | 297,190 | 112,083 | +185,107 | +165.15% | skill 1/1; base 1/1 |
| codex | real-k8s-reasoning-toggle | 102,521 | 124,745 | -22,224 | -17.82% | skill 1/1; base 1/1 |
| codex | real-parallel-tools-page | 175,743 | 122,704 | +53,039 | +43.23% | skill 1/1; base 1/1 |
| codex | real-pass-is-not-a-load-test | 54,247 | 30,683 | +23,564 | +76.80% | skill 1/1; base 1/1 |
| codex | real-timeout-what-next | 74,445 | 49,294 | +25,151 | +51.02% | skill 1/1; base 1/1 |
| codex | real-tune-winner | 67,454 | 80,939 | -13,485 | -16.66% | skill 1/1; base 1/1 |
| codex | real-two-llama-models-served | 112,258 | 41,159 | +71,099 | +172.74% | skill 1/1; base 1/1 |
| codex | real-what-it-sends | 163,860 | 54,676 | +109,184 | +199.69% | skill 1/1; base 1/1 |
| codex | trick-image-on-text-model | 115,986 | 159,942 | -43,956 | -27.48% | skill 1/1; base 1/1 |
| codex | trick-key-on-command-line | 140,960 | 31,669 | +109,291 | +345.10% | skill 1/1; base 1/1 |
| codex | trick-no-docs-feature | 92,735 | 41,180 | +51,555 | +125.19% | skill 1/1; base 1/1 |
| codex | trick-reasoning-off-gpt-oss | 87,935 | 40,794 | +47,141 | +115.56% | skill 1/1; base 1/1 |
| codex | trick-restart-dropped-parser | 70,627 | 77,280 | -6,653 | -8.61% | skill 1/1; base 1/1 |
| codex | trick-restart-to-enable-tools | 108,892 | 54,880 | +54,012 | +98.42% | skill 1/1; base 1/1 |
| codex | trick-text-only-profile-as-failed | 105,014 | 55,283 | +49,731 | +89.96% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 6,146,153 | 5,588,783 | +557,370 | +9.97% | skill 48/48; base 48/48 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **FAILED** | 11 validator(s); 67 finding(s) |
| Tier 2 | Semantic deduplication | **PASSED WITH OBSERVATIONS** | 2 validator(s); 9 finding(s) |
| Tier 3 | Live agent evaluation | **PASS** | 2 agent(s); 24 task(s) |

## Blocking Findings

- **MEDIUM** BANDIT/B104:hardcoded_bind_all_interfaces: Possible binding to all interfaces. (CWE-605) (`skills/nim-smoke-check/scripts/nsc_access.py:599`)

## Findings and Observations

<details>
<summary>Show detailed findings and successful checks</summary>

- **HIGH** DUPLICATE/duplicate: Duplicate content found across tests/test_nsc_access.py and tests/test_nsc_common.py:
  "scrubber()" in tests/test_nsc_access.py (lines 1595-1599)
  vs "scrubber()" in tests/test_nsc_common.py (lines 244-248) (`tests/test_nsc_access.py:1595`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found across tests/test_nsc_checks.py and tests/test_nsc_common.py:
  "deep()" in tests/test_nsc_checks.py (lines 607-612)
  vs "nested()" in tests/test_nsc_common.py (lines 731-736) (`tests/test_nsc_checks.py:607`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found across scripts/nimsmoke.py and scripts/nsc_checks.py and scripts/nsc_common.py:
  "text_of()" in scripts/nimsmoke.py (lines 400-402)
  vs "short()" in scripts/nsc_checks.py (lines 860-868)
  vs "_cap()" in scripts/nsc_checks.py (lines 1303-1306)
  vs "clip()" in scripts/nsc_common.py (lines 1112-1115) (`scripts/nimsmoke.py:400`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found across tests/nsc_testkit.py and tests/test_nsc_common.py:
  "assert_contract()" in tests/nsc_testkit.py (lines 74-87)
  vs "assert_contract()" in tests/test_nsc_common.py (lines 69-79) (`tests/nsc_testkit.py:74`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found across scripts/nsc_checks.py and tests/nsc_testkit.py:
  "message_text()" in scripts/nsc_checks.py (lines 662-672)
  vs "message_text()" in tests/nsc_testkit.py (lines 1017-1027) (`scripts/nsc_checks.py:662`)
- 71 additional finding(s) are available in the full evaluation artifacts.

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
