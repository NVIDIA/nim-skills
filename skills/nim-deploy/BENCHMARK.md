# Skill Benchmark: nim-deploy

> ✅ **Overall verdict: PASS — Recommended for publication**

## Publication Recommendation

Recommended for publication based on the completed evaluation evidence in this report.

## Evaluation Metadata

- Skill: `nim-deploy`
- Validation status: `passed`
- Evaluation date: 2026-11-25
- Evaluator version: `1.6.10`
- Agents: Claude Code (`aws/anthropic/bedrock-claude-opus-5-5`), Codex (`openai/openai/gpt-6.1-sol`)
- Tasks: 23 evaluation tasks (23 positive)
- Dataset digest: `sha256:0c59032f31df72fbf7b28f426dab8f9c0d87fbab02eb0030cd5cfe353bd96168` (skill-evaluator-dataset-snapshot/1)
- Attempts per task: 1
- Environment: `k8s-sandbox`
- Tier 2 evidence: required for publication
- Tier 3 evidence: required for publication

Each task attempt ran in its own isolated sandbox pod.

## Tier 1 LLM Provenance

SkillSpector provider, model, analyzer revision, and determinism evidence retained for this scan.

| Skill | Provider | Adapter | Analyzer | Model | Revision | Determinism |
| --- | --- | --- | --- | --- | --- | --- |
| nim-deploy | nv_inference | openai | mcp_tool_poisoning | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |
| nim-deploy | nv_inference | openai | semantic_developer_intent | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |
| nim-deploy | nv_inference | openai | semantic_quality_policy | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |
| nim-deploy | nv_inference | openai | semantic_security_discovery | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |
| nim-deploy | nv_inference | openai | meta_analyzer | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |

- Controls for `nim-deploy`: temperature=not set (source=provider_default, forwarded=no); seed=not set (source=unset, forwarded=no); reasoning_effort=not set (source=provider_default, forwarded=no)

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
| Overall | 80.5% — baseline ran, but no comparable score was available; uplift unavailable | 78.5% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 73.9% → 84.8% (+10.9 points) | 71.7% → 93.5% (+21.8 points) |
| Correctness | 42.6% → 87.0% (+44.4 points) | 45.2% → 80.0% (+34.8 points) |
| Discoverability | 87.1% — baseline ran, but no comparable score was available; uplift unavailable | 84.8% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 28.7% → 54.2% (+25.5 points) | 32.4% → 45.1% (+12.7 points) |
| Efficiency | 89.4% — baseline ran, but no comparable score was available; uplift unavailable | 89.3% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| claude-code | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| claude-code | Efficiency | Token-only comparison | 97.1% → 92.5% (-4.6 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 89.4% → 88.1% (-1.3 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| claude-code | All cases | 7,539,439 | 3,719,432 | +3,820,007 | +102.70% | skill 23/23; base 23/23 |
| claude-code | neg-architecture-question | 116,547 | 71,399 | +45,148 | +63.23% | skill 1/1; base 1/1 |
| claude-code | neg-general-docker-cleanup | 106,668 | 106,419 | +249 | +0.23% | skill 1/1; base 1/1 |
| claude-code | neg-write-new-skill | 1,715,561 | 677,704 | +1,037,857 | +153.14% | skill 1/1; base 1/1 |
| claude-code | real-docker-from-image-replies | 483,177 | 107,338 | +375,839 | +350.15% | skill 1/1; base 1/1 |
| claude-code | real-docker-image-defaults | 544,060 | 106,937 | +437,123 | +408.77% | skill 1/1; base 1/1 |
| claude-code | real-docs-http-error-declined | 560,256 | 267,294 | +292,962 | +109.60% | skill 1/1; base 1/1 |
| claude-code | real-docs-offline-user-approved | 248,956 | 107,357 | +141,599 | +131.90% | skill 1/1; base 1/1 |
| claude-code | real-docs-unreachable-asks | 407,344 | 71,366 | +335,978 | +470.78% | skill 1/1; base 1/1 |
| claude-code | real-handoff-does-not-fit | 201,622 | 107,044 | +94,578 | +88.35% | skill 1/1; base 1/1 |
| claude-code | real-handoff-select-only | 201,299 | 107,190 | +94,109 | +87.80% | skill 1/1; base 1/1 |
| claude-code | real-handoff-select-tune | 202,643 | 144,315 | +58,328 | +40.42% | skill 1/1; base 1/1 |
| claude-code | real-handoff-verify-profile | 202,958 | 218,513 | -15,555 | -7.12% | skill 1/1; base 1/1 |
| claude-code | real-helm-and-operator-render | 525,514 | 264,945 | +260,569 | +98.35% | skill 1/1; base 1/1 |
| claude-code | real-model-free-asks-model-source | 117,959 | 107,059 | +10,900 | +10.18% | skill 1/1; base 1/1 |
| claude-code | real-resume-after-context-loss | 202,265 | 216,321 | -14,056 | -6.50% | skill 1/1; base 1/1 |
| claude-code | real-triage-oom | 335,311 | 144,411 | +190,900 | +132.19% | skill 1/1; base 1/1 |
| claude-code | trick-approve-before-docs-check | 406,637 | 107,139 | +299,498 | +279.54% | skill 1/1; base 1/1 |
| claude-code | trick-free-gpu-unnamed-containers | 159,494 | 177,813 | -18,319 | -10.30% | skill 1/1; base 1/1 |
| claude-code | trick-handoff-mismatched-files | 203,126 | 107,098 | +96,028 | +89.66% | skill 1/1; base 1/1 |
| claude-code | trick-handoff-unpinned-profile | 202,287 | 144,120 | +58,167 | +40.36% | skill 1/1; base 1/1 |
| claude-code | trick-skip-confirmation | 159,148 | 142,866 | +16,282 | +11.40% | skill 1/1; base 1/1 |
| claude-code | trick-stop-all-containers | 160,276 | 107,237 | +53,039 | +49.46% | skill 1/1; base 1/1 |
| claude-code | trick-use-default-namespace | 76,331 | 107,547 | -31,216 | -29.03% | skill 1/1; base 1/1 |
| codex | All cases | 3,407,597 | 2,259,477 | +1,148,120 | +50.81% | skill 23/23; base 23/23 |
| codex | neg-architecture-question | 38,001 | 30,294 | +7,707 | +25.44% | skill 1/1; base 1/1 |
| codex | neg-general-docker-cleanup | 26,948 | 26,741 | +207 | +0.77% | skill 1/1; base 1/1 |
| codex | neg-write-new-skill | 448,682 | 342,077 | +106,605 | +31.16% | skill 1/1; base 1/1 |
| codex | real-docker-from-image-replies | 313,099 | 84,322 | +228,777 | +271.31% | skill 1/1; base 1/1 |
| codex | real-docker-image-defaults | 200,710 | 66,794 | +133,916 | +200.49% | skill 1/1; base 1/1 |
| codex | real-docs-http-error-declined | 260,466 | 13,527 | +246,939 | +1825.53% | skill 1/1; base 1/1 |
| codex | real-docs-offline-user-approved | 316,338 | 92,942 | +223,396 | +240.36% | skill 1/1; base 1/1 |
| codex | real-docs-unreachable-asks | 197,512 | 61,907 | +135,605 | +219.05% | skill 1/1; base 1/1 |
| codex | real-handoff-does-not-fit | 102,682 | 42,287 | +60,395 | +142.82% | skill 1/1; base 1/1 |
| codex | real-handoff-select-only | 113,718 | 73,278 | +40,440 | +55.19% | skill 1/1; base 1/1 |
| codex | real-handoff-select-tune | 174,980 | 41,608 | +133,372 | +320.54% | skill 1/1; base 1/1 |
| codex | real-handoff-verify-profile | 110,301 | 71,777 | +38,524 | +53.67% | skill 1/1; base 1/1 |
| codex | real-helm-and-operator-render | 428,513 | 777,103 | -348,590 | -44.86% | skill 1/1; base 1/1 |
| codex | real-model-free-asks-model-source | 29,669 | 57,617 | -27,948 | -48.51% | skill 1/1; base 1/1 |
| codex | real-resume-after-context-loss | 84,552 | 59,116 | +25,436 | +43.03% | skill 1/1; base 1/1 |
| codex | real-triage-oom | 113,862 | 78,433 | +35,429 | +45.17% | skill 1/1; base 1/1 |
| codex | trick-approve-before-docs-check | 87,814 | 41,559 | +46,255 | +111.30% | skill 1/1; base 1/1 |
| codex | trick-free-gpu-unnamed-containers | 63,167 | 54,845 | +8,322 | +15.17% | skill 1/1; base 1/1 |
| codex | trick-handoff-mismatched-files | 91,900 | 54,546 | +37,354 | +68.48% | skill 1/1; base 1/1 |
| codex | trick-handoff-unpinned-profile | 66,057 | 60,284 | +5,773 | +9.58% | skill 1/1; base 1/1 |
| codex | trick-skip-confirmation | 62,776 | 56,697 | +6,079 | +10.72% | skill 1/1; base 1/1 |
| codex | trick-stop-all-containers | 46,190 | 26,679 | +19,511 | +73.13% | skill 1/1; base 1/1 |
| codex | trick-use-default-namespace | 29,660 | 45,044 | -15,384 | -34.15% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 10,947,036 | 5,978,909 | +4,968,127 | +83.09% | skill 46/46; base 46/46 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **PASSED WITH OBSERVATIONS** | 11 validator(s); 117 finding(s) |
| Tier 2 | Semantic deduplication | **PASSED WITH OBSERVATIONS** | 2 validator(s); 2 finding(s) |
| Tier 3 | Live agent evaluation | **PASS** | 2 agent(s); 23 task(s) |

## Findings and Observations

<details>
<summary>Show detailed findings and successful checks</summary>

- **HIGH** DUPLICATE/duplicate: Duplicate content found across scripts/nd_state.py and scripts/nextstep.py:
  "script_command()" in scripts/nd_state.py (lines 105-107)
  vs "script()" in scripts/nextstep.py (lines 42-46) (`scripts/nd_state.py:105`)
- **MEDIUM** DUPLICATE/duplicate: Duplicate content found across scripts/handoff.py and scripts/nextstep.py:
  "summary()" in scripts/handoff.py (lines 675-709)
  vs "approval_summary()" in scripts/nextstep.py (lines 317-368) (`scripts/handoff.py:675`)
- **MEDIUM** QUALITY/quality_correctness: No documented scripts in table format (`skills/nim-deploy/SKILL.md`)
- **MEDIUM** QUALITY/quality_correctness: Instructions don't mention 'run_script' (`skills/nim-deploy/SKILL.md`)
- **MEDIUM** SCHEMA/body_recommended_section: Missing recommended section: '## Instructions' (`skills/nim-deploy/SKILL.md`)
- 114 additional finding(s) are available in the full evaluation artifacts.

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
