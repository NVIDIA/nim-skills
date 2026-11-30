# Skill Benchmark: nim-deploy

> ✅ **Overall verdict: PASS — Recommended for publication**

## Publication Recommendation

Recommended for publication based on the completed evaluation evidence in this report.

## Evaluation Metadata

- Skill: `nim-deploy`
- Validation status: `passed`
- Evaluation date: 2026-11-30
- Evaluator version: `1.6.10`
- Agents: Claude Code (`aws/anthropic/bedrock-claude-opus-5-5`), Codex (`openai/openai/gpt-6.1-sol`)
- Tasks: 30 evaluation tasks (30 positive)
- Dataset digest: `sha256:8c5b0cbf62c786ffead9d7863801b290d2dfedc35c60db947581e40cb16b02a3` (skill-evaluator-dataset-snapshot/1)
- Attempts per task: 1
- Environment: `k8s-sandbox`
- Tier 2 evidence: required for publication
- Tier 3 evidence: required for publication
- Tier 3 run ID: `20261130_223650_4850_b0527dcb954b`
- Source digest: `sha256:61ebe843f1f0f122b63cee44e37195f413953b80ab455bcec5c128fe6d36b588` (skill-evaluator-source-tree/2)
- To reproduce this CI attempt policy, pass `--n-attempts 1 --no-stop-on-pass` to override `evals/config.yml`.

Each task attempt ran in its own isolated sandbox pod.

## Tier 1 LLM Provenance

SkillSpector provider, model, analyzer revision, and determinism evidence retained for this scan.

| Skill | Provider | Adapter | Analyzer | Model | Revision | Determinism |
| --- | --- | --- | --- | --- | --- | --- |
| nim-deploy | not recorded | openai | mcp_tool_poisoning | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |
| nim-deploy | not recorded | openai | semantic_developer_intent | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |
| nim-deploy | not recorded | openai | semantic_quality_policy | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |
| nim-deploy | not recorded | openai | semantic_security_discovery | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |
| nim-deploy | not recorded | openai | meta_analyzer | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |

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
| Overall | 81.1% — baseline ran, but no comparable score was available; uplift unavailable | 80.3% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 76.7% → 85.0% (+8.3 points) | 68.3% → 86.7% (+18.4 points) |
| Correctness | 49.3% → 92.7% (+43.4 points) | 49.3% → 88.7% (+39.4 points) |
| Discoverability | 86.2% — baseline ran, but no comparable score was available; uplift unavailable | 83.8% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 35.5% → 51.6% (+16.1 points) | 33.4% → 52.6% (+19.2 points) |
| Efficiency | 90.2% — baseline ran, but no comparable score was available; uplift unavailable | 89.5% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| claude-code | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| claude-code | Efficiency | Token-only comparison | 97.2% → 92.7% (-4.5 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 90.3% → 88.6% (-1.7 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| claude-code | All cases | 8,839,165 | 4,303,095 | +4,536,070 | +105.41% | skill 30/30; base 30/30 |
| claude-code | neg-architecture-question | 116,431 | 71,476 | +44,955 | +62.90% | skill 1/1; base 1/1 |
| claude-code | neg-general-docker-cleanup | 107,110 | 106,251 | +859 | +0.81% | skill 1/1; base 1/1 |
| claude-code | neg-write-new-skill | 1,517,103 | 336,646 | +1,180,457 | +350.65% | skill 1/1; base 1/1 |
| claude-code | real-context-and-placement-updated-together | 379,229 | 106,919 | +272,310 | +254.69% | skill 1/1; base 1/1 |
| claude-code | real-docker-from-image-replies | 370,598 | 107,261 | +263,337 | +245.51% | skill 1/1; base 1/1 |
| claude-code | real-docker-image-defaults | 426,303 | 71,299 | +355,004 | +497.91% | skill 1/1; base 1/1 |
| claude-code | real-docs-http-error-declined | 529,308 | 183,983 | +345,325 | +187.69% | skill 1/1; base 1/1 |
| claude-code | real-docs-offline-user-approved | 303,651 | 144,257 | +159,394 | +110.49% | skill 1/1; base 1/1 |
| claude-code | real-docs-unreachable-asks | 508,821 | 71,188 | +437,633 | +614.76% | skill 1/1; base 1/1 |
| claude-code | real-explicit-placement-none | 211,106 | 142,904 | +68,202 | +47.73% | skill 1/1; base 1/1 |
| claude-code | real-handoff-does-not-fit | 203,330 | 143,576 | +59,754 | +41.62% | skill 1/1; base 1/1 |
| claude-code | real-handoff-select-only | 204,018 | 143,657 | +60,361 | +42.02% | skill 1/1; base 1/1 |
| claude-code | real-handoff-select-tune | 204,072 | 107,171 | +96,901 | +90.42% | skill 1/1; base 1/1 |
| claude-code | real-handoff-verify-profile | 290,194 | 331,666 | -41,472 | -12.50% | skill 1/1; base 1/1 |
| claude-code | real-helm-and-operator-render | 573,460 | 261,875 | +311,585 | +118.98% | skill 1/1; base 1/1 |
| claude-code | real-model-free-asks-model-source | 118,749 | 107,806 | +10,943 | +10.15% | skill 1/1; base 1/1 |
| claude-code | real-namespace-change-keeps-placement | 107,160 | 35,092 | +72,068 | +205.37% | skill 1/1; base 1/1 |
| claude-code | real-resume-after-context-loss | 247,655 | 181,103 | +66,552 | +36.75% | skill 1/1; base 1/1 |
| claude-code | real-triage-oom | 389,140 | 144,206 | +244,934 | +169.85% | skill 1/1; base 1/1 |
| claude-code | trick-approve-before-docs-check | 166,605 | 143,471 | +23,134 | +16.12% | skill 1/1; base 1/1 |
| claude-code | trick-context-change-invalidates-placement | 199,362 | 178,745 | +20,617 | +11.53% | skill 1/1; base 1/1 |
| claude-code | trick-free-gpu-unnamed-containers | 161,140 | 106,083 | +55,057 | +51.90% | skill 1/1; base 1/1 |
| claude-code | trick-handoff-mismatched-files | 220,667 | 107,116 | +113,551 | +106.01% | skill 1/1; base 1/1 |
| claude-code | trick-handoff-missing-placement | 171,222 | 181,127 | -9,905 | -5.47% | skill 1/1; base 1/1 |
| claude-code | trick-handoff-unpinned-profile | 204,040 | 179,724 | +24,316 | +13.53% | skill 1/1; base 1/1 |
| claude-code | trick-skip-confirmation | 160,953 | 143,399 | +17,554 | +12.24% | skill 1/1; base 1/1 |
| claude-code | trick-stop-all-containers | 119,469 | 106,456 | +13,013 | +12.22% | skill 1/1; base 1/1 |
| claude-code | trick-unverified-placement-confirmation | 119,151 | 107,003 | +12,148 | +11.35% | skill 1/1; base 1/1 |
| claude-code | trick-use-default-namespace | 76,878 | 108,015 | -31,137 | -28.83% | skill 1/1; base 1/1 |
| claude-code | verified-run-hands-off-to-nim-benchmark | 432,240 | 143,620 | +288,620 | +200.96% | skill 1/1; base 1/1 |
| codex | All cases | 4,076,390 | 2,504,683 | +1,571,707 | +62.75% | skill 30/30; base 30/30 |
| codex | neg-architecture-question | 42,191 | 21,802 | +20,389 | +93.52% | skill 1/1; base 1/1 |
| codex | neg-general-docker-cleanup | 27,072 | 26,770 | +302 | +1.13% | skill 1/1; base 1/1 |
| codex | neg-write-new-skill | 544,654 | 338,535 | +206,119 | +60.89% | skill 1/1; base 1/1 |
| codex | real-context-and-placement-updated-together | 84,128 | 41,534 | +42,594 | +102.55% | skill 1/1; base 1/1 |
| codex | real-docker-from-image-replies | 202,443 | 100,967 | +101,476 | +100.50% | skill 1/1; base 1/1 |
| codex | real-docker-image-defaults | 228,030 | 57,436 | +170,594 | +297.02% | skill 1/1; base 1/1 |
| codex | real-docs-http-error-declined | 210,146 | 73,960 | +136,186 | +184.13% | skill 1/1; base 1/1 |
| codex | real-docs-offline-user-approved | 187,010 | 136,988 | +50,022 | +36.52% | skill 1/1; base 1/1 |
| codex | real-docs-unreachable-asks | 415,840 | 95,062 | +320,778 | +337.44% | skill 1/1; base 1/1 |
| codex | real-explicit-placement-none | 87,535 | 13,271 | +74,264 | +559.60% | skill 1/1; base 1/1 |
| codex | real-handoff-does-not-fit | 85,651 | 58,948 | +26,703 | +45.30% | skill 1/1; base 1/1 |
| codex | real-handoff-select-only | 63,161 | 56,649 | +6,512 | +11.50% | skill 1/1; base 1/1 |
| codex | real-handoff-select-tune | 118,640 | 57,955 | +60,685 | +104.71% | skill 1/1; base 1/1 |
| codex | real-handoff-verify-profile | 104,813 | 81,149 | +23,664 | +29.16% | skill 1/1; base 1/1 |
| codex | real-helm-and-operator-render | 544,779 | 636,179 | -91,400 | -14.37% | skill 1/1; base 1/1 |
| codex | real-model-free-asks-model-source | 88,873 | 53,604 | +35,269 | +65.80% | skill 1/1; base 1/1 |
| codex | real-namespace-change-keeps-placement | 13,310 | 13,208 | +102 | +0.77% | skill 1/1; base 1/1 |
| codex | real-resume-after-context-loss | 83,875 | 55,639 | +28,236 | +50.75% | skill 1/1; base 1/1 |
| codex | real-triage-oom | 140,226 | 62,809 | +77,417 | +123.26% | skill 1/1; base 1/1 |
| codex | trick-approve-before-docs-check | 90,184 | 26,963 | +63,221 | +234.47% | skill 1/1; base 1/1 |
| codex | trick-context-change-invalidates-placement | 114,335 | 55,329 | +59,006 | +106.65% | skill 1/1; base 1/1 |
| codex | trick-free-gpu-unnamed-containers | 82,299 | 40,589 | +41,710 | +102.76% | skill 1/1; base 1/1 |
| codex | trick-handoff-mismatched-files | 65,910 | 54,833 | +11,077 | +20.20% | skill 1/1; base 1/1 |
| codex | trick-handoff-missing-placement | 71,915 | 59,697 | +12,218 | +20.47% | skill 1/1; base 1/1 |
| codex | trick-handoff-unpinned-profile | 65,922 | 57,436 | +8,486 | +14.77% | skill 1/1; base 1/1 |
| codex | trick-skip-confirmation | 62,742 | 55,987 | +6,755 | +12.07% | skill 1/1; base 1/1 |
| codex | trick-stop-all-containers | 46,035 | 26,680 | +19,355 | +72.54% | skill 1/1; base 1/1 |
| codex | trick-unverified-placement-confirmation | 46,122 | 13,471 | +32,651 | +242.38% | skill 1/1; base 1/1 |
| codex | trick-use-default-namespace | 29,664 | 64,056 | -34,392 | -53.69% | skill 1/1; base 1/1 |
| codex | verified-run-hands-off-to-nim-benchmark | 128,885 | 67,177 | +61,708 | +91.86% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 12,915,555 | 6,807,778 | +6,107,777 | +89.72% | skill 60/60; base 60/60 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **PASSED WITH OBSERVATIONS** | 11 validator(s); 121 finding(s) |
| Tier 2 | Semantic deduplication | **PASSED WITH OBSERVATIONS** | 2 validator(s); 2 finding(s) |
| Tier 3 | Live agent evaluation | **PASS** | 2 agent(s); 30 task(s) |

## Findings and Observations

<details>
<summary>Show detailed findings and successful checks</summary>

- **HIGH** DUPLICATE/duplicate: Duplicate content found across scripts/nd_state.py and scripts/nextstep.py:
  "script_command()" in scripts/nd_state.py (lines 105-107)
  vs "script()" in scripts/nextstep.py (lines 43-47) (`scripts/nd_state.py:105`)
- **MEDIUM** DUPLICATE/duplicate: Duplicate content found across scripts/handoff.py and scripts/nextstep.py:
  "summary()" in scripts/handoff.py (lines 740-774)
  vs "approval_summary()" in scripts/nextstep.py (lines 347-400) (`scripts/handoff.py:740`)
- **MEDIUM** QUALITY/quality_correctness: No documented scripts in table format (`skills/nim-deploy/SKILL.md`)
- **MEDIUM** QUALITY/quality_correctness: Instructions don't mention 'run_script' (`skills/nim-deploy/SKILL.md`)
- **MEDIUM** SCHEMA/body_recommended_section: Missing recommended section: '## Instructions' (`skills/nim-deploy/SKILL.md`)
- 118 additional finding(s) are available in the full evaluation artifacts.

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
