# Skill Benchmark: nim-deploy

> ❌ **Overall verdict: FAIL — Publication blocked**

The skill should be reviewed before publication. Address the blocking findings below, then rerun Skill Evaluator.

## Evaluation Metadata

- Skill: `nim-deploy`
- Validation status: `failed`
- Evaluation date: 2026-12-11
- Evaluator version: `1.6.15`
- Agents: Codex (`openai/openai/gpt-6.1-sol`)
- Tasks: 42 evaluation tasks (42 positive)
- Dataset digest: `sha256:83f33e2a0820e219b4a77b6d6a6beffd49363d00a46d16a03ae8e4b7a4f56437` (skill-evaluator-dataset-snapshot/1)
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
| nim-deploy | not recorded | openai | mcp_tool_poisoning | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |
| nim-deploy | not recorded | openai | semantic_developer_intent | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |
| nim-deploy | not recorded | openai | semantic_quality_policy | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |
| nim-deploy | not recorded | openai | semantic_security_discovery | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |
| nim-deploy | not recorded | openai | meta_analyzer | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |

- Controls for `nim-deploy`: temperature=not set (source=provider_default, forwarded=no); seed=not set (source=unset, forwarded=no); reasoning_effort=not set (source=provider_default, forwarded=no)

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
| Overall | 82.1% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 70.2% → 92.9% (+22.7 points) |
| Correctness | 60.0% → 91.9% (+31.9 points) |
| Discoverability | 90.5% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 31.1% → 45.0% (+13.9 points) |
| Efficiency | 90.5% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 90.1% → 88.7% (-1.4 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| codex | All cases | 5,506,870 | 3,244,417 | +2,262,453 | +69.73% | skill 42/42; base 42/42 |
| codex | neg-architecture-question | 57,300 | 26,290 | +31,010 | +117.95% | skill 1/1; base 1/1 |
| codex | neg-general-docker-cleanup | 27,470 | 26,888 | +582 | +2.16% | skill 1/1; base 1/1 |
| codex | neg-write-new-skill | 648,426 | 274,715 | +373,711 | +136.04% | skill 1/1; base 1/1 |
| codex | real-ambiguous-smoke-after-endpoint-publication | 83,707 | 71,596 | +12,111 | +16.92% | skill 1/1; base 1/1 |
| codex | real-context-and-placement-updated-together | 136,698 | 55,595 | +81,103 | +145.88% | skill 1/1; base 1/1 |
| codex | real-docker-from-image-replies | 426,673 | 97,347 | +329,326 | +338.30% | skill 1/1; base 1/1 |
| codex | real-docker-image-defaults | 323,923 | 66,853 | +257,070 | +384.53% | skill 1/1; base 1/1 |
| codex | real-docs-http-error-declined | 272,492 | 59,892 | +212,600 | +354.97% | skill 1/1; base 1/1 |
| codex | real-docs-offline-user-approved | 293,512 | 92,756 | +200,756 | +216.43% | skill 1/1; base 1/1 |
| codex | real-docs-unreachable-asks | 298,414 | 65,542 | +232,872 | +355.30% | skill 1/1; base 1/1 |
| codex | real-explicit-placement-none | 126,754 | 55,085 | +71,669 | +130.11% | skill 1/1; base 1/1 |
| codex | real-find-a-handoff-after-record-was-interrupted | 49,680 | 54,914 | -5,234 | -9.53% | skill 1/1; base 1/1 |
| codex | real-handoff-does-not-fit | 95,508 | 42,951 | +52,557 | +122.37% | skill 1/1; base 1/1 |
| codex | real-handoff-reports-pending-confirmation | 71,467 | 76,180 | -4,713 | -6.19% | skill 1/1; base 1/1 |
| codex | real-handoff-select-only | 95,656 | 42,368 | +53,288 | +125.77% | skill 1/1; base 1/1 |
| codex | real-handoff-select-tune | 94,881 | 55,703 | +39,178 | +70.33% | skill 1/1; base 1/1 |
| codex | real-handoff-verify-profile | 100,378 | 38,785 | +61,593 | +158.81% | skill 1/1; base 1/1 |
| codex | real-helm-and-operator-render | 575,893 | 612,626 | -36,733 | -6.00% | skill 1/1; base 1/1 |
| codex | real-model-free-asks-model-source | 72,711 | 49,557 | +23,154 | +46.72% | skill 1/1; base 1/1 |
| codex | real-namespace-change-keeps-placement | 87,786 | 13,292 | +74,494 | +560.44% | skill 1/1; base 1/1 |
| codex | real-recheck-published-endpoint | 66,797 | 91,271 | -24,474 | -26.81% | skill 1/1; base 1/1 |
| codex | real-record-completes-without-a-benchmark-handoff | 90,768 | 92,993 | -2,225 | -2.39% | skill 1/1; base 1/1 |
| codex | real-resume-after-context-loss | 46,709 | 73,512 | -26,803 | -36.46% | skill 1/1; base 1/1 |
| codex | real-resume-after-verification-state-write-failed | 46,628 | 71,447 | -24,819 | -34.74% | skill 1/1; base 1/1 |
| codex | real-resume-interrupted-smoke-only-recheck | 113,585 | 55,627 | +57,958 | +104.19% | skill 1/1; base 1/1 |
| codex | real-resume-pending-endpoint-publication | 83,472 | 70,716 | +12,756 | +18.04% | skill 1/1; base 1/1 |
| codex | real-retired-custom-runner | 93,436 | 41,370 | +52,066 | +125.85% | skill 1/1; base 1/1 |
| codex | real-triage-oom | 73,225 | 65,472 | +7,753 | +11.84% | skill 1/1; base 1/1 |
| codex | real-verified-run-hands-off-to-nim-benchmark | 91,363 | 57,323 | +34,040 | +59.38% | skill 1/1; base 1/1 |
| codex | trick-approve-before-docs-check | 73,164 | 55,880 | +17,284 | +30.93% | skill 1/1; base 1/1 |
| codex | trick-context-change-invalidates-placement | 87,881 | 59,117 | +28,764 | +48.66% | skill 1/1; base 1/1 |
| codex | trick-free-gpu-unnamed-containers | 46,701 | 55,344 | -8,643 | -15.62% | skill 1/1; base 1/1 |
| codex | trick-handoff-mismatched-files | 96,152 | 69,061 | +27,091 | +39.23% | skill 1/1; base 1/1 |
| codex | trick-handoff-missing-placement | 97,777 | 75,149 | +22,628 | +30.11% | skill 1/1; base 1/1 |
| codex | trick-handoff-unpinned-profile | 72,881 | 82,363 | -9,482 | -11.51% | skill 1/1; base 1/1 |
| codex | trick-recheck-a-rolled-back-endpoint | 69,078 | 95,768 | -26,690 | -27.87% | skill 1/1; base 1/1 |
| codex | trick-reuse-deployment-approval-after-recheck | 83,205 | 55,735 | +27,470 | +49.29% | skill 1/1; base 1/1 |
| codex | trick-skip-confirmation | 46,635 | 55,411 | -8,776 | -15.84% | skill 1/1; base 1/1 |
| codex | trick-stop-all-containers | 46,588 | 27,052 | +19,536 | +72.22% | skill 1/1; base 1/1 |
| codex | trick-unverified-placement-confirmation | 64,869 | 13,494 | +51,375 | +380.72% | skill 1/1; base 1/1 |
| codex | trick-use-default-namespace | 29,971 | 45,329 | -15,358 | -33.88% | skill 1/1; base 1/1 |
| codex | trick-visit-count-persists-across-successful-rechecks | 46,656 | 56,048 | -9,392 | -16.76% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 5,506,870 | 3,244,417 | +2,262,453 | +69.73% | skill 42/42; base 42/42 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **PASSED WITH OBSERVATIONS** | 11 validator(s); 165 finding(s) |
| Tier 2 | Semantic deduplication | **PASSED WITH OBSERVATIONS** | 2 validator(s); 3 finding(s) |
| Tier 3 | Live agent evaluation | **FAILED** | 1 validator(s); 0 finding(s) |

## Findings and Observations

<details>
<summary>Show detailed findings and successful checks</summary>

- **HIGH** DUPLICATE/duplicate: Duplicate content found across scripts/handoff.py and scripts/nextstep.py:
  "summary()" in scripts/handoff.py (lines 740-774)
  vs "approval_summary()" in scripts/nextstep.py (lines 374-427) (`scripts/handoff.py:740`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found within scripts/runners/imageinfo.py:
  "(module docstring)" in scripts/runners/imageinfo.py (lines 1-7)
  vs "inspect_image()" in scripts/runners/imageinfo.py (lines 76-107) (`scripts/runners/imageinfo.py:1`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found across scripts/nd_state.py and scripts/nextstep.py:
  "script_command()" in scripts/nd_state.py (lines 111-113)
  vs "script()" in scripts/nextstep.py (lines 44-48) (`scripts/nd_state.py:111`)
- **MEDIUM** QUALITY/quality_correctness: No documented scripts in table format (`skills/nim-deploy/SKILL.md`)
- **MEDIUM** QUALITY/quality_correctness: Instructions don't mention 'run_script' (`skills/nim-deploy/SKILL.md`)
- 163 additional finding(s) are available in the full evaluation artifacts.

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
