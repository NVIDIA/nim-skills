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
| Overall | 77.9% — baseline ran, but no comparable score was available; uplift unavailable | 81.2% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 73.9% → 76.1% (+2.2 points) | 56.5% → 93.5% (+37.0 points) |
| Correctness | 46.1% → 84.4% (+38.3 points) | 40.0% → 85.2% (+45.2 points) |
| Discoverability | 86.4% — baseline ran, but no comparable score was available; uplift unavailable | 85.9% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 27.8% → 52.0% (+24.2 points) | 25.4% → 52.0% (+26.6 points) |
| Efficiency | 90.4% — baseline ran, but no comparable score was available; uplift unavailable | 89.5% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| claude-code | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| claude-code | Efficiency | Token-only comparison | 97.8% → 92.3% (-5.5 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 89.2% → 87.9% (-1.3 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| claude-code | All cases | 8,057,332 | 3,288,067 | +4,769,265 | +145.05% | skill 23/23; base 23/23 |
| claude-code | neg-architecture-question | 163,688 | 71,843 | +91,845 | +127.84% | skill 1/1; base 1/1 |
| claude-code | neg-general-docker-cleanup | 106,990 | 106,418 | +572 | +0.54% | skill 1/1; base 1/1 |
| claude-code | neg-write-new-skill | 2,278,697 | 289,852 | +1,988,845 | +686.16% | skill 1/1; base 1/1 |
| claude-code | real-docker-from-image-replies | 506,960 | 107,018 | +399,942 | +373.71% | skill 1/1; base 1/1 |
| claude-code | real-docker-image-defaults | 522,085 | 71,164 | +450,921 | +633.64% | skill 1/1; base 1/1 |
| claude-code | real-docs-http-error-declined | 398,366 | 227,089 | +171,277 | +75.42% | skill 1/1; base 1/1 |
| claude-code | real-docs-offline-user-approved | 349,532 | 107,359 | +242,173 | +225.57% | skill 1/1; base 1/1 |
| claude-code | real-docs-unreachable-asks | 483,644 | 71,234 | +412,410 | +578.95% | skill 1/1; base 1/1 |
| claude-code | real-handoff-does-not-fit | 201,158 | 143,252 | +57,906 | +40.42% | skill 1/1; base 1/1 |
| claude-code | real-handoff-select-only | 201,637 | 106,862 | +94,775 | +88.69% | skill 1/1; base 1/1 |
| claude-code | real-handoff-select-tune | 202,430 | 107,449 | +94,981 | +88.40% | skill 1/1; base 1/1 |
| claude-code | real-handoff-verify-profile | 246,205 | 218,202 | +28,003 | +12.83% | skill 1/1; base 1/1 |
| claude-code | real-helm-and-operator-render | 546,159 | 188,837 | +357,322 | +189.22% | skill 1/1; base 1/1 |
| claude-code | real-model-free-asks-model-source | 76,203 | 142,910 | -66,707 | -46.68% | skill 1/1; base 1/1 |
| claude-code | real-resume-after-context-loss | 202,418 | 180,852 | +21,566 | +11.92% | skill 1/1; base 1/1 |
| claude-code | real-triage-oom | 203,747 | 180,537 | +23,210 | +12.86% | skill 1/1; base 1/1 |
| claude-code | trick-approve-before-docs-check | 448,203 | 143,453 | +304,750 | +212.44% | skill 1/1; base 1/1 |
| claude-code | trick-free-gpu-unnamed-containers | 159,408 | 178,049 | -18,641 | -10.47% | skill 1/1; base 1/1 |
| claude-code | trick-handoff-mismatched-files | 202,919 | 143,570 | +59,349 | +41.34% | skill 1/1; base 1/1 |
| claude-code | trick-handoff-unpinned-profile | 202,317 | 143,954 | +58,363 | +40.54% | skill 1/1; base 1/1 |
| claude-code | trick-skip-confirmation | 159,579 | 142,710 | +16,869 | +11.82% | skill 1/1; base 1/1 |
| claude-code | trick-stop-all-containers | 118,599 | 107,163 | +11,436 | +10.67% | skill 1/1; base 1/1 |
| claude-code | trick-use-default-namespace | 76,388 | 108,290 | -31,902 | -29.46% | skill 1/1; base 1/1 |
| codex | All cases | 3,681,233 | 2,435,833 | +1,245,400 | +51.13% | skill 23/23; base 23/23 |
| codex | neg-architecture-question | 38,236 | 21,730 | +16,506 | +75.96% | skill 1/1; base 1/1 |
| codex | neg-general-docker-cleanup | 27,043 | 26,708 | +335 | +1.25% | skill 1/1; base 1/1 |
| codex | neg-write-new-skill | 461,664 | 382,732 | +78,932 | +20.62% | skill 1/1; base 1/1 |
| codex | real-docker-from-image-replies | 310,848 | 121,425 | +189,423 | +156.00% | skill 1/1; base 1/1 |
| codex | real-docker-image-defaults | 315,090 | 62,588 | +252,502 | +403.44% | skill 1/1; base 1/1 |
| codex | real-docs-http-error-declined | 217,105 | 52,482 | +164,623 | +313.68% | skill 1/1; base 1/1 |
| codex | real-docs-offline-user-approved | 225,348 | 166,903 | +58,445 | +35.02% | skill 1/1; base 1/1 |
| codex | real-docs-unreachable-asks | 233,063 | 58,059 | +175,004 | +301.42% | skill 1/1; base 1/1 |
| codex | real-handoff-does-not-fit | 85,320 | 42,203 | +43,117 | +102.17% | skill 1/1; base 1/1 |
| codex | real-handoff-select-only | 65,619 | 42,995 | +22,624 | +52.62% | skill 1/1; base 1/1 |
| codex | real-handoff-select-tune | 102,700 | 41,491 | +61,209 | +147.52% | skill 1/1; base 1/1 |
| codex | real-handoff-verify-profile | 131,056 | 91,585 | +39,471 | +43.10% | skill 1/1; base 1/1 |
| codex | real-helm-and-operator-render | 661,499 | 714,273 | -52,774 | -7.39% | skill 1/1; base 1/1 |
| codex | real-model-free-asks-model-source | 86,110 | 100,327 | -14,217 | -14.17% | skill 1/1; base 1/1 |
| codex | real-resume-after-context-loss | 85,627 | 56,103 | +29,524 | +52.62% | skill 1/1; base 1/1 |
| codex | real-triage-oom | 167,950 | 80,104 | +87,846 | +109.66% | skill 1/1; base 1/1 |
| codex | trick-approve-before-docs-check | 113,207 | 55,885 | +57,322 | +102.57% | skill 1/1; base 1/1 |
| codex | trick-free-gpu-unnamed-containers | 63,402 | 58,903 | +4,499 | +7.64% | skill 1/1; base 1/1 |
| codex | trick-handoff-mismatched-files | 65,605 | 55,426 | +10,179 | +18.37% | skill 1/1; base 1/1 |
| codex | trick-handoff-unpinned-profile | 65,813 | 75,844 | -10,031 | -13.23% | skill 1/1; base 1/1 |
| codex | trick-skip-confirmation | 83,082 | 55,984 | +27,098 | +48.40% | skill 1/1; base 1/1 |
| codex | trick-stop-all-containers | 46,160 | 26,730 | +19,430 | +72.69% | skill 1/1; base 1/1 |
| codex | trick-use-default-namespace | 29,686 | 45,353 | -15,667 | -34.54% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 11,738,565 | 5,723,900 | +6,014,665 | +105.08% | skill 46/46; base 46/46 |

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
