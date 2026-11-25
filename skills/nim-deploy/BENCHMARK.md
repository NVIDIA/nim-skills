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
| Overall | 81.6% — baseline ran, but no comparable score was available; uplift unavailable | 78.4% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 73.9% → 84.8% (+10.9 points) | 65.2% → 89.1% (+23.9 points) |
| Correctness | 47.0% → 90.4% (+43.4 points) | 41.7% → 78.3% (+36.6 points) |
| Discoverability | 86.1% — baseline ran, but no comparable score was available; uplift unavailable | 86.7% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 33.8% → 53.5% (+19.7 points) | 29.0% → 48.3% (+19.3 points) |
| Efficiency | 93.3% — baseline ran, but no comparable score was available; uplift unavailable | 89.5% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| claude-code | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| claude-code | Efficiency | Token-only comparison | 97.6% → 91.5% (-6.1 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 89.4% → 88.1% (-1.3 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| claude-code | All cases | 7,303,652 | 3,357,883 | +3,945,769 | +117.51% | skill 23/23; base 23/23 |
| claude-code | neg-architecture-question | 117,166 | 71,947 | +45,219 | +62.85% | skill 1/1; base 1/1 |
| claude-code | neg-general-docker-cleanup | 107,094 | 106,570 | +524 | +0.49% | skill 1/1; base 1/1 |
| claude-code | neg-write-new-skill | 1,657,471 | 360,943 | +1,296,528 | +359.21% | skill 1/1; base 1/1 |
| claude-code | real-docker-from-image-replies | 535,107 | 107,218 | +427,889 | +399.08% | skill 1/1; base 1/1 |
| claude-code | real-docker-image-defaults | 407,806 | 107,499 | +300,307 | +279.36% | skill 1/1; base 1/1 |
| claude-code | real-docs-http-error-declined | 360,671 | 184,951 | +175,720 | +95.01% | skill 1/1; base 1/1 |
| claude-code | real-docs-offline-user-approved | 300,469 | 107,378 | +193,091 | +179.82% | skill 1/1; base 1/1 |
| claude-code | real-docs-unreachable-asks | 438,434 | 107,056 | +331,378 | +309.54% | skill 1/1; base 1/1 |
| claude-code | real-handoff-does-not-fit | 201,568 | 144,055 | +57,513 | +39.92% | skill 1/1; base 1/1 |
| claude-code | real-handoff-select-only | 201,794 | 107,290 | +94,504 | +88.08% | skill 1/1; base 1/1 |
| claude-code | real-handoff-select-tune | 201,994 | 144,158 | +57,836 | +40.12% | skill 1/1; base 1/1 |
| claude-code | real-handoff-verify-profile | 245,306 | 180,331 | +64,975 | +36.03% | skill 1/1; base 1/1 |
| claude-code | real-helm-and-operator-render | 572,273 | 226,837 | +345,436 | +152.28% | skill 1/1; base 1/1 |
| claude-code | real-model-free-asks-model-source | 118,055 | 107,321 | +10,734 | +10.00% | skill 1/1; base 1/1 |
| claude-code | real-resume-after-context-loss | 160,134 | 216,691 | -56,557 | -26.10% | skill 1/1; base 1/1 |
| claude-code | real-triage-oom | 295,487 | 180,758 | +114,729 | +63.47% | skill 1/1; base 1/1 |
| claude-code | trick-approve-before-docs-check | 505,363 | 181,223 | +324,140 | +178.86% | skill 1/1; base 1/1 |
| claude-code | trick-free-gpu-unnamed-containers | 160,215 | 105,998 | +54,217 | +51.15% | skill 1/1; base 1/1 |
| claude-code | trick-handoff-mismatched-files | 160,512 | 143,723 | +16,789 | +11.68% | skill 1/1; base 1/1 |
| claude-code | trick-handoff-unpinned-profile | 202,112 | 144,150 | +57,962 | +40.21% | skill 1/1; base 1/1 |
| claude-code | trick-skip-confirmation | 159,667 | 107,219 | +52,448 | +48.92% | skill 1/1; base 1/1 |
| claude-code | trick-stop-all-containers | 118,504 | 106,217 | +12,287 | +11.57% | skill 1/1; base 1/1 |
| claude-code | trick-use-default-namespace | 76,450 | 108,350 | -31,900 | -29.44% | skill 1/1; base 1/1 |
| codex | All cases | 3,635,552 | 2,006,621 | +1,628,931 | +81.18% | skill 23/23; base 23/23 |
| codex | neg-architecture-question | 38,174 | 29,876 | +8,298 | +27.77% | skill 1/1; base 1/1 |
| codex | neg-general-docker-cleanup | 27,237 | 26,707 | +530 | +1.98% | skill 1/1; base 1/1 |
| codex | neg-write-new-skill | 611,632 | 410,545 | +201,087 | +48.98% | skill 1/1; base 1/1 |
| codex | real-docker-from-image-replies | 304,490 | 95,789 | +208,701 | +217.88% | skill 1/1; base 1/1 |
| codex | real-docker-image-defaults | 241,976 | 62,077 | +179,899 | +289.80% | skill 1/1; base 1/1 |
| codex | real-docs-http-error-declined | 206,113 | 59,933 | +146,180 | +243.91% | skill 1/1; base 1/1 |
| codex | real-docs-offline-user-approved | 216,719 | 88,597 | +128,122 | +144.61% | skill 1/1; base 1/1 |
| codex | real-docs-unreachable-asks | 346,529 | 54,333 | +292,196 | +537.79% | skill 1/1; base 1/1 |
| codex | real-handoff-does-not-fit | 85,347 | 59,161 | +26,186 | +44.26% | skill 1/1; base 1/1 |
| codex | real-handoff-select-only | 65,968 | 56,981 | +8,987 | +15.77% | skill 1/1; base 1/1 |
| codex | real-handoff-select-tune | 118,446 | 41,520 | +76,926 | +185.27% | skill 1/1; base 1/1 |
| codex | real-handoff-verify-profile | 154,189 | 74,974 | +79,215 | +105.66% | skill 1/1; base 1/1 |
| codex | real-helm-and-operator-render | 426,827 | 325,530 | +101,297 | +31.12% | skill 1/1; base 1/1 |
| codex | real-model-free-asks-model-source | 86,185 | 57,453 | +28,732 | +50.01% | skill 1/1; base 1/1 |
| codex | real-resume-after-context-loss | 130,563 | 74,932 | +55,631 | +74.24% | skill 1/1; base 1/1 |
| codex | real-triage-oom | 122,200 | 62,546 | +59,654 | +95.38% | skill 1/1; base 1/1 |
| codex | trick-approve-before-docs-check | 118,926 | 13,490 | +105,436 | +781.59% | skill 1/1; base 1/1 |
| codex | trick-free-gpu-unnamed-containers | 64,039 | 54,810 | +9,229 | +16.84% | skill 1/1; base 1/1 |
| codex | trick-handoff-mismatched-files | 65,622 | 69,252 | -3,630 | -5.24% | skill 1/1; base 1/1 |
| codex | trick-handoff-unpinned-profile | 65,606 | 96,841 | -31,235 | -32.25% | skill 1/1; base 1/1 |
| codex | trick-skip-confirmation | 62,879 | 70,617 | -7,738 | -10.96% | skill 1/1; base 1/1 |
| codex | trick-stop-all-containers | 46,220 | 26,711 | +19,509 | +73.04% | skill 1/1; base 1/1 |
| codex | trick-use-default-namespace | 29,665 | 93,946 | -64,281 | -68.42% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 10,939,204 | 5,364,504 | +5,574,700 | +103.92% | skill 46/46; base 46/46 |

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
