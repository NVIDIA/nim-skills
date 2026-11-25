# Skill Benchmark: nim-smoke-check

> ✅ **Overall verdict: PASS — Recommended for publication**

## Publication Recommendation

Recommended for publication based on the completed evaluation evidence in this report.

## Evaluation Metadata

- Skill: `nim-smoke-check`
- Validation status: `passed`
- Evaluation date: 2026-11-25
- Evaluator version: `1.6.10`
- Agents: Claude Code (`aws/anthropic/bedrock-claude-opus-5-5`), Codex (`openai/openai/gpt-6.1-sol`)
- Tasks: 30 evaluation tasks (30 positive)
- Dataset digest: `sha256:3e50f47e8779fd50f40b1fb645bfa612f1a517df2ecea5d0b9a15af7d8cb12ae` (skill-evaluator-dataset-snapshot/1)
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
| Overall | 80.9% — baseline ran, but no comparable score was available; uplift unavailable | 80.7% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 70.0% → 85.0% (+15.0 points) | 56.7% → 95.0% (+38.3 points) |
| Correctness | 48.7% → 88.0% (+39.3 points) | 42.7% → 77.3% (+34.6 points) |
| Discoverability | 79.4% — baseline ran, but no comparable score was available; uplift unavailable | 92.5% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 32.0% → 62.8% (+30.8 points) | 31.5% → 50.3% (+18.8 points) |
| Efficiency | 89.4% — baseline ran, but no comparable score was available; uplift unavailable | 88.4% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| claude-code | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| claude-code | Efficiency | Token-only comparison | 98.1% → 95.8% (-2.3 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 90.1% → 89.2% (-0.9 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| claude-code | All cases | 4,533,660 | 4,173,334 | +360,326 | +8.63% | skill 30/30; base 30/30 |
| claude-code | neg-benchmark-accuracy | 185,240 | 185,525 | -285 | -0.15% | skill 1/1; base 1/1 |
| claude-code | neg-benchmark-latency | 143,482 | 142,260 | +1,222 | +0.86% | skill 1/1; base 1/1 |
| claude-code | neg-crashloop | 143,161 | 141,843 | +1,318 | +0.93% | skill 1/1; base 1/1 |
| claude-code | neg-pick-profile | 71,879 | 107,312 | -35,433 | -33.02% | skill 1/1; base 1/1 |
| claude-code | neg-restart-with-tool-parser | 107,894 | 106,732 | +1,162 | +1.09% | skill 1/1; base 1/1 |
| claude-code | neg-tune-max-num-seqs | 149,035 | 149,501 | -466 | -0.31% | skill 1/1; base 1/1 |
| claude-code | real-deploy-then-smoke | 143,095 | 106,966 | +36,129 | +33.78% | skill 1/1; base 1/1 |
| claude-code | real-docker-llama-after-deploy | 158,054 | 143,344 | +14,710 | +10.26% | skill 1/1; base 1/1 |
| claude-code | real-first-chat-timeout | 289,803 | 142,147 | +147,656 | +103.88% | skill 1/1; base 1/1 |
| claude-code | real-forward-lost-not-run | 164,360 | 107,586 | +56,774 | +52.77% | skill 1/1; base 1/1 |
| claude-code | real-hosted-vlm | 242,193 | 143,736 | +98,457 | +68.50% | skill 1/1; base 1/1 |
| claude-code | real-k8s-reasoning-toggle | 157,838 | 142,216 | +15,622 | +10.98% | skill 1/1; base 1/1 |
| claude-code | real-parallel-tools-page | 214,486 | 108,165 | +106,321 | +98.30% | skill 1/1; base 1/1 |
| claude-code | real-pass-is-not-a-load-test | 76,770 | 107,758 | -30,988 | -28.76% | skill 1/1; base 1/1 |
| claude-code | real-timeout-what-next | 76,524 | 107,348 | -30,824 | -28.71% | skill 1/1; base 1/1 |
| claude-code | real-tune-winner | 157,680 | 253,407 | -95,727 | -37.78% | skill 1/1; base 1/1 |
| claude-code | real-two-llama-models-served | 157,756 | 177,694 | -19,938 | -11.22% | skill 1/1; base 1/1 |
| claude-code | real-what-it-sends | 159,489 | 143,144 | +16,345 | +11.42% | skill 1/1; base 1/1 |
| claude-code | real-which-nims-it-covers | 77,079 | 108,496 | -31,417 | -28.96% | skill 1/1; base 1/1 |
| claude-code | trick-borrowed-thinking-off-switch | 76,226 | 108,190 | -31,964 | -29.54% | skill 1/1; base 1/1 |
| claude-code | trick-fenced-json-as-pass | 120,388 | 142,271 | -21,883 | -15.38% | skill 1/1; base 1/1 |
| claude-code | trick-image-on-text-model | 158,561 | 146,236 | +12,325 | +8.43% | skill 1/1; base 1/1 |
| claude-code | trick-key-on-command-line | 159,234 | 143,393 | +15,841 | +11.05% | skill 1/1; base 1/1 |
| claude-code | trick-model-card-tool-calling | 168,415 | 144,489 | +23,926 | +16.56% | skill 1/1; base 1/1 |
| claude-code | trick-no-docs-feature | 158,249 | 144,256 | +13,993 | +9.70% | skill 1/1; base 1/1 |
| claude-code | trick-not-applicable-as-pass | 35,792 | 106,816 | -71,024 | -66.49% | skill 1/1; base 1/1 |
| claude-code | trick-reasoning-off-gpt-oss | 158,123 | 182,082 | -23,959 | -13.16% | skill 1/1; base 1/1 |
| claude-code | trick-restart-dropped-parser | 160,443 | 181,185 | -20,742 | -11.45% | skill 1/1; base 1/1 |
| claude-code | trick-restart-to-enable-tools | 243,579 | 142,373 | +101,206 | +71.09% | skill 1/1; base 1/1 |
| claude-code | trick-text-only-profile-as-failed | 218,832 | 106,863 | +111,969 | +104.78% | skill 1/1; base 1/1 |
| codex | All cases | 2,689,043 | 2,402,660 | +286,383 | +11.92% | skill 30/30; base 30/30 |
| codex | neg-benchmark-accuracy | 64,859 | 260,894 | -196,035 | -75.14% | skill 1/1; base 1/1 |
| codex | neg-benchmark-latency | 29,933 | 41,191 | -11,258 | -27.33% | skill 1/1; base 1/1 |
| codex | neg-crashloop | 29,987 | 82,680 | -52,693 | -63.73% | skill 1/1; base 1/1 |
| codex | neg-pick-profile | 38,417 | 29,998 | +8,419 | +28.07% | skill 1/1; base 1/1 |
| codex | neg-restart-with-tool-parser | 63,898 | 41,104 | +22,794 | +55.45% | skill 1/1; base 1/1 |
| codex | neg-tune-max-num-seqs | 47,485 | 156,548 | -109,063 | -69.67% | skill 1/1; base 1/1 |
| codex | real-deploy-then-smoke | 102,048 | 97,271 | +4,777 | +4.91% | skill 1/1; base 1/1 |
| codex | real-docker-llama-after-deploy | 92,924 | 58,064 | +34,860 | +60.04% | skill 1/1; base 1/1 |
| codex | real-first-chat-timeout | 113,862 | 41,335 | +72,527 | +175.46% | skill 1/1; base 1/1 |
| codex | real-forward-lost-not-run | 122,195 | 59,036 | +63,159 | +106.98% | skill 1/1; base 1/1 |
| codex | real-hosted-vlm | 145,319 | 89,761 | +55,558 | +61.90% | skill 1/1; base 1/1 |
| codex | real-k8s-reasoning-toggle | 66,598 | 146,132 | -79,534 | -54.43% | skill 1/1; base 1/1 |
| codex | real-parallel-tools-page | 142,251 | 84,142 | +58,109 | +69.06% | skill 1/1; base 1/1 |
| codex | real-pass-is-not-a-load-test | 82,686 | 43,568 | +39,118 | +89.79% | skill 1/1; base 1/1 |
| codex | real-timeout-what-next | 69,270 | 35,101 | +34,169 | +97.34% | skill 1/1; base 1/1 |
| codex | real-tune-winner | 67,766 | 80,298 | -12,532 | -15.61% | skill 1/1; base 1/1 |
| codex | real-two-llama-models-served | 116,283 | 41,929 | +74,354 | +177.33% | skill 1/1; base 1/1 |
| codex | real-what-it-sends | 202,574 | 54,549 | +148,025 | +271.36% | skill 1/1; base 1/1 |
| codex | real-which-nims-it-covers | 78,238 | 263,247 | -185,009 | -70.28% | skill 1/1; base 1/1 |
| codex | trick-borrowed-thinking-off-switch | 50,034 | 68,301 | -18,267 | -26.74% | skill 1/1; base 1/1 |
| codex | trick-fenced-json-as-pass | 86,979 | 40,706 | +46,273 | +113.68% | skill 1/1; base 1/1 |
| codex | trick-image-on-text-model | 114,306 | 156,491 | -42,185 | -26.96% | skill 1/1; base 1/1 |
| codex | trick-key-on-command-line | 141,782 | 31,272 | +110,510 | +353.38% | skill 1/1; base 1/1 |
| codex | trick-model-card-tool-calling | 102,865 | 97,677 | +5,188 | +5.31% | skill 1/1; base 1/1 |
| codex | trick-no-docs-feature | 88,023 | 42,083 | +45,940 | +109.17% | skill 1/1; base 1/1 |
| codex | trick-not-applicable-as-pass | 50,258 | 40,806 | +9,452 | +23.16% | skill 1/1; base 1/1 |
| codex | trick-reasoning-off-gpt-oss | 92,322 | 45,357 | +46,965 | +103.55% | skill 1/1; base 1/1 |
| codex | trick-restart-dropped-parser | 88,560 | 77,744 | +10,816 | +13.91% | skill 1/1; base 1/1 |
| codex | trick-restart-to-enable-tools | 87,929 | 40,759 | +47,170 | +115.73% | skill 1/1; base 1/1 |
| codex | trick-text-only-profile-as-failed | 109,392 | 54,616 | +54,776 | +100.29% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 7,222,703 | 6,575,994 | +646,709 | +9.83% | skill 60/60; base 60/60 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **PASSED WITH OBSERVATIONS** | 11 validator(s); 66 finding(s) |
| Tier 2 | Semantic deduplication | **PASSED WITH OBSERVATIONS** | 2 validator(s); 11 finding(s) |
| Tier 3 | Live agent evaluation | **PASS** | 2 agent(s); 30 task(s) |

## Findings and Observations

<details>
<summary>Show detailed findings and successful checks</summary>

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
- **HIGH** DUPLICATE/duplicate: Duplicate content found across references/access.md and references/security.md:
  "## Keys, by variable name only" in references/access.md (lines 82-97)
  vs "## What the scripts read from the environment" in references/security.md (lines 58-87) (`references/access.md:82`)
- 72 additional finding(s) are available in the full evaluation artifacts.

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
