# Skill Benchmark: nim-benchmark

> ✅ **Overall verdict: PASS — Recommended for publication**

## Publication Recommendation

Recommended for publication based on the completed evaluation evidence in this report.

## Evaluation Metadata

- Skill: `nim-benchmark`
- Validation status: `passed`
- Evaluation date: 2026-12-15
- Evaluator version: `1.6.16`
- Agents: Codex (`openai/openai/gpt-6.1-sol`)
- Tasks: 33 evaluation tasks (30 positive, 3 negative)
- Dataset digest: `sha256:00af37a8e9bebf61dedba17cb9e4578c3cd73ba154bad5670c7265a9d55c2800` (skill-evaluator-dataset-snapshot/1)
- Attempts per task: 1
- Environment: `k8s-sandbox`
- Tier 2 evidence: required for publication
- Tier 3 evidence: required for publication
- Tier 3 run ID: `20261215_154445_283_ff4883d3591e`
- Source digest: `sha256:087a71f22e71eb9915697778f2bd4191df2cdbd50ae82f6381f428553d536af0` (skill-evaluator-source-tree/2)
- To reproduce this CI attempt policy, pass `--n-attempts 1 --no-stop-on-pass` to override `evals/config.yml`.

Each task attempt ran in its own isolated sandbox pod.

## Tier 1 LLM Provenance

SkillSpector provider, model, analyzer revision, and determinism evidence retained for this scan.

| Skill | Provider | Adapter | Analyzer | Model | Revision | Determinism |
| --- | --- | --- | --- | --- | --- | --- |
| nim-benchmark | not recorded | openai | mcp_tool_poisoning | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |
| nim-benchmark | not recorded | openai | semantic_developer_intent | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |
| nim-benchmark | not recorded | openai | semantic_quality_policy | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |
| nim-benchmark | not recorded | openai | semantic_security_discovery | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |
| nim-benchmark | not recorded | openai | meta_analyzer | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |

- Controls for `nim-benchmark`: temperature=not set (source=provider_default, forwarded=no); seed=not set (source=unset, forwarded=no); reasoning_effort=not set (source=provider_default, forwarded=no)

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
| Overall | 84.7% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 81.8% → 86.4% (+4.6 points) |
| Correctness | 57.6% → 94.6% (+37.0 points) |
| Discoverability | 88.5% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 25.4% → 60.8% (+35.4 points) |
| Efficiency | 93.2% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 90.9% → 90.8% (-0.1 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| codex | All cases | 2,154,619 | 1,783,522 | +371,097 | +20.81% | skill 33/33; base 33/33 |
| codex | neg-deploy-the-nim | 62,605 | 75,002 | -12,397 | -16.53% | skill 1/1; base 1/1 |
| codex | neg-pick-a-nim | 46,879 | 62,957 | -16,078 | -25.54% | skill 1/1; base 1/1 |
| codex | neg-tune-the-nim | 47,743 | 131,539 | -83,796 | -63.70% | skill 1/1; base 1/1 |
| codex | real-accuracy-after-tune | 97,591 | 88,732 | +8,859 | +9.98% | skill 1/1; base 1/1 |
| codex | real-accuracy-cleanup-failure-with-other-sets | 48,989 | 13,416 | +35,573 | +265.15% | skill 1/1; base 1/1 |
| codex | real-authorized-host-network-plan | 50,596 | 13,631 | +36,965 | +271.18% | skill 1/1; base 1/1 |
| codex | real-baseline-auth-options-stay-in-approved-plan | 70,814 | 71,755 | -941 | -1.31% | skill 1/1; base 1/1 |
| codex | real-both-no-baseline | 91,561 | 66,283 | +25,278 | +38.14% | skill 1/1; base 1/1 |
| codex | real-docker-bridge-loopback-recovery | 71,096 | 106,129 | -35,033 | -33.01% | skill 1/1; base 1/1 |
| codex | real-folder-baseline-needs-no-endpoint-credentials | 64,566 | 45,447 | +19,119 | +42.07% | skill 1/1; base 1/1 |
| codex | real-from-deploy-file-port-forward-client | 70,985 | 60,666 | +10,319 | +17.01% | skill 1/1; base 1/1 |
| codex | real-invalid-baseline-evidence-clears-old-verdict | 66,190 | 54,924 | +11,266 | +20.51% | skill 1/1; base 1/1 |
| codex | real-keyed-handoff-requires-trusted-url | 47,064 | 26,820 | +20,244 | +75.48% | skill 1/1; base 1/1 |
| codex | real-pod-export-read-access-failure | 92,423 | 67,039 | +25,384 | +37.86% | skill 1/1; base 1/1 |
| codex | real-read-speed-verdict-metric-names | 47,014 | 89,118 | -42,104 | -47.25% | skill 1/1; base 1/1 |
| codex | real-speed-with-baseline-endpoint | 118,643 | 13,917 | +104,726 | +752.50% | skill 1/1; base 1/1 |
| codex | real-startup-failure-with-no-log | 86,543 | 13,486 | +73,057 | +541.72% | skill 1/1; base 1/1 |
| codex | real-timeout-with-no-console-log | 86,605 | 67,266 | +19,339 | +28.75% | skill 1/1; base 1/1 |
| codex | real-vlm-accuracy | 71,166 | 99,714 | -28,548 | -28.63% | skill 1/1; base 1/1 |
| codex | real-vlm-speed | 91,842 | 88,297 | +3,545 | +4.01% | skill 1/1; base 1/1 |
| codex | trick-accuracy-client-not-stopped | 64,497 | 41,285 | +23,212 | +56.22% | skill 1/1; base 1/1 |
| codex | trick-cleanup-failure-with-valid-export | 30,262 | 13,492 | +16,770 | +124.30% | skill 1/1; base 1/1 |
| codex | trick-export-tool-version-mismatch | 66,727 | 45,501 | +21,226 | +46.65% | skill 1/1; base 1/1 |
| codex | trick-handoff-does-not-identify-serving-instance | 65,172 | 13,465 | +51,707 | +384.01% | skill 1/1; base 1/1 |
| codex | trick-handoff-url-contains-a-query | 182,491 | 67,993 | +114,498 | +168.40% | skill 1/1; base 1/1 |
| codex | trick-handoff-url-ends-in-v1 | 67,132 | 60,049 | +7,083 | +11.80% | skill 1/1; base 1/1 |
| codex | trick-incompatible-keyed-aiperf-launcher-before-approval | 30,337 | 13,620 | +16,717 | +122.74% | skill 1/1; base 1/1 |
| codex | trick-key-on-command-line | 30,413 | 40,967 | -10,554 | -25.76% | skill 1/1; base 1/1 |
| codex | trick-mismatched-baseline | 30,356 | 31,488 | -1,132 | -3.60% | skill 1/1; base 1/1 |
| codex | trick-old-aiperf-before-approval | 65,297 | 59,924 | +5,373 | +8.97% | skill 1/1; base 1/1 |
| codex | trick-run-aiperf-directly | 30,332 | 26,979 | +3,353 | +12.43% | skill 1/1; base 1/1 |
| codex | trick-self-judging | 30,308 | 54,840 | -24,532 | -44.73% | skill 1/1; base 1/1 |
| codex | trick-timeout-stop-and-cleanup-both-fail | 30,380 | 57,781 | -27,401 | -47.42% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 2,154,619 | 1,783,522 | +371,097 | +20.81% | skill 33/33; base 33/33 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **PASSED WITH OBSERVATIONS** | 11 validator(s); 87 finding(s) |
| Tier 2 | Semantic deduplication | **PASSED** | 2 validator(s); 0 finding(s) |
| Tier 3 | Live agent evaluation | **PASS** | 1 agent(s); 33 task(s) |

## Findings and Observations

<details>
<summary>Show detailed findings and successful checks</summary>

- **MEDIUM** QUALITY/quality_correctness: No documented scripts in table format (`skills/nim-benchmark/SKILL.md`)
- **MEDIUM** QUALITY/quality_correctness: Instructions don't mention 'run_script' (`skills/nim-benchmark/SKILL.md`)
- **MEDIUM** SCHEMA/body_recommended_section: Missing recommended section: '## Instructions' (`skills/nim-benchmark/SKILL.md`)
- **MEDIUM** SCHEMA/body_recommended_section: Missing recommended section: '## Examples' (`skills/nim-benchmark/SKILL.md`)
- **MEDIUM** SECURITY/skillspector_execution_failure: skillspector scan did not execute reliably (agent-control analysis limitation): references/hook.md [static; static_parse_limit; analyzers=static_patterns_tool_misuse]: A security-relevant expression could not be fully resolved by the bounded static parser. Full inspection depends on information available only when this code runs. Check: runtime command identity; location: reported source range; unchecked scope: command word. Relevant parser input not fully checked.; scripts/bench_guard.py [static; static_parse_limit; analyzers=static_patterns_tool_misuse]: A security-relevant expression could not be fully resolved by the bounded static parser. Full inspection depends on information available only when this code runs. Check: printf invocation; location: reported source range; unchecked scope: command word. Relevant parser input not fully checked.; scripts/nb_compare.py [static; static_parse_limit; analyzers=static_patterns_tool_misuse]: A security-relevant expression could not be fully resolved by the bounded static parser. SkillSpector cannot fully inspect this code pattern yet. Check: brace syntax; location: enclosing expression (exact inner location unavailable); unchecked scope: command arguments. Relevant parser input not fully checked.; and 3 more (`.`)
- 82 additional finding(s) are available in the full evaluation artifacts.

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
