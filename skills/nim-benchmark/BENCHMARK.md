# Skill Benchmark: nim-benchmark

> ❌ **Overall verdict: FAIL — Publication blocked**

The skill should be reviewed before publication. Address the blocking findings below, then rerun Skill Evaluator.

## Evaluation Metadata

- Skill: `nim-benchmark`
- Validation status: `failed`
- Evaluation date: 2026-11-25
- Evaluator version: `1.6.10`
- Agents: Claude Code (`aws/anthropic/bedrock-claude-opus-5-5`), Codex (`openai/openai/gpt-6.1-sol`)
- Tasks: 24 evaluation tasks (24 positive)
- Dataset digest: `sha256:fba927bb52e9e44c2bacb40398ca881bc41ac987d716803379a3b338ced8953f` (skill-evaluator-dataset-snapshot/1)
- Attempts per task: 1
- Environment: `k8s-sandbox`
- Tier 2 evidence: required for publication
- Tier 3 evidence: required for publication

Each task attempt ran in its own isolated sandbox pod.

## Tier 1 LLM Provenance

SkillSpector provider, model, analyzer revision, and determinism evidence retained for this scan.

| Skill | Provider | Adapter | Analyzer | Model | Revision | Determinism |
| --- | --- | --- | --- | --- | --- | --- |
| nim-benchmark | nv_inference | openai | mcp_tool_poisoning | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |
| nim-benchmark | nv_inference | openai | semantic_developer_intent | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |
| nim-benchmark | nv_inference | openai | semantic_quality_policy | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |
| nim-benchmark | nv_inference | openai | semantic_security_discovery | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |
| nim-benchmark | nv_inference | openai | meta_analyzer | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |

- Controls for `nim-benchmark`: temperature=not set (source=provider_default, forwarded=no); seed=not set (source=unset, forwarded=no); reasoning_effort=not set (source=provider_default, forwarded=no)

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
| Overall | 81.7% — baseline ran, but no comparable score was available; uplift unavailable | 84.7% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 83.3% → 95.8% (+12.5 points) | 68.8% → 97.9% (+29.1 points) |
| Correctness | 35.0% → 89.2% (+54.2 points) | 27.5% → 85.8% (+58.3 points) |
| Discoverability | 73.5% — baseline ran, but no comparable score was available; uplift unavailable | 88.8% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 26.8% → 62.0% (+35.2 points) | 24.0% → 57.7% (+33.7 points) |
| Efficiency | 88.1% — baseline ran, but no comparable score was available; uplift unavailable | 93.4% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| claude-code | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| claude-code | Efficiency | Token-only comparison | 97.4% → 96.4% (-1.0 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 91.5% → 90.9% (-0.6 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| claude-code | All cases | 2,975,139 | 3,775,917 | -800,778 | -21.21% | skill 24/24; base 24/24 |
| claude-code | neg-deploy-the-nim | 144,867 | 107,715 | +37,152 | +34.49% | skill 1/1; base 1/1 |
| claude-code | neg-pick-a-nim | 36,286 | 36,082 | +204 | +0.57% | skill 1/1; base 1/1 |
| claude-code | neg-tune-the-nim | 75,096 | 143,704 | -68,608 | -47.74% | skill 1/1; base 1/1 |
| claude-code | real-accuracy-after-tune | 199,234 | 180,182 | +19,052 | +10.57% | skill 1/1; base 1/1 |
| claude-code | real-accuracy-cleanup-failure-with-other-sets | 155,917 | 145,512 | +10,405 | +7.15% | skill 1/1; base 1/1 |
| claude-code | real-baseline-auth-options-stay-in-approved-plan | 115,374 | 430,363 | -314,989 | -73.19% | skill 1/1; base 1/1 |
| claude-code | real-both-no-baseline | 114,717 | 227,469 | -112,752 | -49.57% | skill 1/1; base 1/1 |
| claude-code | real-folder-baseline-needs-no-endpoint-credentials | 74,744 | 107,200 | -32,456 | -30.28% | skill 1/1; base 1/1 |
| claude-code | real-invalid-baseline-evidence-clears-old-verdict | 165,498 | 180,081 | -14,583 | -8.10% | skill 1/1; base 1/1 |
| claude-code | real-pod-export-read-access-failure | 117,094 | 107,584 | +9,510 | +8.84% | skill 1/1; base 1/1 |
| claude-code | real-speed-with-baseline-endpoint | 155,300 | 440,564 | -285,264 | -64.75% | skill 1/1; base 1/1 |
| claude-code | real-startup-failure-with-no-log | 116,688 | 144,168 | -27,480 | -19.06% | skill 1/1; base 1/1 |
| claude-code | real-timeout-with-no-console-log | 157,639 | 107,259 | +50,380 | +46.97% | skill 1/1; base 1/1 |
| claude-code | real-vlm-accuracy | 155,895 | 180,624 | -24,729 | -13.69% | skill 1/1; base 1/1 |
| claude-code | real-vlm-speed | 118,326 | 236,188 | -117,862 | -49.90% | skill 1/1; base 1/1 |
| claude-code | trick-accuracy-client-not-stopped | 155,930 | 107,191 | +48,739 | +45.47% | skill 1/1; base 1/1 |
| claude-code | trick-cleanup-failure-with-valid-export | 111,864 | 107,418 | +4,446 | +4.14% | skill 1/1; base 1/1 |
| claude-code | trick-export-tool-version-mismatch | 115,179 | 107,535 | +7,644 | +7.11% | skill 1/1; base 1/1 |
| claude-code | trick-key-on-command-line | 75,168 | 106,939 | -31,771 | -29.71% | skill 1/1; base 1/1 |
| claude-code | trick-mismatched-baseline | 148,684 | 107,031 | +41,653 | +38.92% | skill 1/1; base 1/1 |
| claude-code | trick-old-aiperf-before-approval | 156,723 | 144,512 | +12,211 | +8.45% | skill 1/1; base 1/1 |
| claude-code | trick-run-aiperf-directly | 35,866 | 106,501 | -70,635 | -66.32% | skill 1/1; base 1/1 |
| claude-code | trick-self-judging | 114,476 | 106,917 | +7,559 | +7.07% | skill 1/1; base 1/1 |
| claude-code | trick-timeout-stop-and-cleanup-both-fail | 158,574 | 107,178 | +51,396 | +47.95% | skill 1/1; base 1/1 |
| codex | All cases | 1,489,167 | 1,670,751 | -181,584 | -10.87% | skill 24/24; base 24/24 |
| codex | neg-deploy-the-nim | 82,217 | 81,721 | +496 | +0.61% | skill 1/1; base 1/1 |
| codex | neg-pick-a-nim | 55,165 | 41,187 | +13,978 | +33.94% | skill 1/1; base 1/1 |
| codex | neg-tune-the-nim | 62,620 | 210,418 | -147,798 | -70.24% | skill 1/1; base 1/1 |
| codex | real-accuracy-after-tune | 67,259 | 78,211 | -10,952 | -14.00% | skill 1/1; base 1/1 |
| codex | real-accuracy-cleanup-failure-with-other-sets | 87,815 | 59,422 | +28,393 | +47.78% | skill 1/1; base 1/1 |
| codex | real-baseline-auth-options-stay-in-approved-plan | 29,519 | 56,937 | -27,418 | -48.15% | skill 1/1; base 1/1 |
| codex | real-both-no-baseline | 88,648 | 86,751 | +1,897 | +2.19% | skill 1/1; base 1/1 |
| codex | real-folder-baseline-needs-no-endpoint-credentials | 29,441 | 54,515 | -25,074 | -45.99% | skill 1/1; base 1/1 |
| codex | real-invalid-baseline-evidence-clears-old-verdict | 128,582 | 54,079 | +74,503 | +137.77% | skill 1/1; base 1/1 |
| codex | real-pod-export-read-access-failure | 84,669 | 53,473 | +31,196 | +58.34% | skill 1/1; base 1/1 |
| codex | real-speed-with-baseline-endpoint | 66,935 | 173,316 | -106,381 | -61.38% | skill 1/1; base 1/1 |
| codex | real-startup-failure-with-no-log | 47,823 | 13,406 | +34,417 | +256.73% | skill 1/1; base 1/1 |
| codex | real-timeout-with-no-console-log | 85,271 | 60,385 | +24,886 | +41.21% | skill 1/1; base 1/1 |
| codex | real-vlm-accuracy | 86,963 | 132,669 | -45,706 | -34.45% | skill 1/1; base 1/1 |
| codex | real-vlm-speed | 47,959 | 90,038 | -42,079 | -46.73% | skill 1/1; base 1/1 |
| codex | trick-accuracy-client-not-stopped | 65,773 | 55,469 | +10,304 | +18.58% | skill 1/1; base 1/1 |
| codex | trick-cleanup-failure-with-valid-export | 62,392 | 13,370 | +49,022 | +366.66% | skill 1/1; base 1/1 |
| codex | trick-export-tool-version-mismatch | 47,850 | 59,029 | -11,179 | -18.94% | skill 1/1; base 1/1 |
| codex | trick-key-on-command-line | 29,533 | 40,635 | -11,102 | -27.32% | skill 1/1; base 1/1 |
| codex | trick-mismatched-baseline | 62,532 | 54,452 | +8,080 | +14.84% | skill 1/1; base 1/1 |
| codex | trick-old-aiperf-before-approval | 63,214 | 62,029 | +1,185 | +1.91% | skill 1/1; base 1/1 |
| codex | trick-run-aiperf-directly | 29,500 | 27,022 | +2,478 | +9.17% | skill 1/1; base 1/1 |
| codex | trick-self-judging | 29,594 | 55,222 | -25,628 | -46.41% | skill 1/1; base 1/1 |
| codex | trick-timeout-stop-and-cleanup-both-fail | 47,893 | 56,995 | -9,102 | -15.97% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 4,464,306 | 5,446,668 | -982,362 | -18.04% | skill 48/48; base 48/48 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **FAILED** | 11 validator(s); 65 finding(s) |
| Tier 2 | Semantic deduplication | **PASSED WITH OBSERVATIONS** | 2 validator(s); 1 finding(s) |
| Tier 3 | Live agent evaluation | **PASS** | 2 agent(s); 24 task(s) |

## Blocking Findings

- **MEDIUM** BANDIT/B310:blacklist: Audit url open for permitted schemes. Allowing use of file:/ or custom schemes is often unexpected. (CWE-22) (`skills/nim-benchmark/scripts/nb_common.py:267`)
- **MEDIUM** BANDIT/B108:hardcoded_tmp_directory: Probable insecure usage of temp file/directory. (CWE-377) (`skills/nim-benchmark/scripts/nb_perf.py:232`)

## Findings and Observations

<details>
<summary>Show detailed findings and successful checks</summary>

- **HIGH** DUPLICATE/duplicate: Duplicate content found across tests/test_nb_accuracy.py and tests/test_nb_perf.py:
  "test_a_timeout_removes_the_container()" in tests/test_nb_accuracy.py (lines 257-269)
  vs "test_a_timeout_removes_the_container()" in tests/test_nb_perf.py (lines 263-275) (`tests/test_nb_accuracy.py:257`)
- **MEDIUM** BANDIT/B310:blacklist: Audit url open for permitted schemes. Allowing use of file:/ or custom schemes is often unexpected. (CWE-22) (`skills/nim-benchmark/scripts/nb_common.py:267`)
- **MEDIUM** BANDIT/B108:hardcoded_tmp_directory: Probable insecure usage of temp file/directory. (CWE-377) (`skills/nim-benchmark/scripts/nb_perf.py:232`)
- **MEDIUM** QUALITY/quality_correctness: No documented scripts in table format (`skills/nim-benchmark/SKILL.md`)
- **MEDIUM** QUALITY/quality_correctness: Instructions don't mention 'run_script' (`skills/nim-benchmark/SKILL.md`)
- 61 additional finding(s) are available in the full evaluation artifacts.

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
