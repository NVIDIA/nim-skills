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
- Dataset digest: `sha256:82e094b3126abd9e733eb77f4063ee05472e09fd2285c20776f8f08e8ad17031` (skill-evaluator-dataset-snapshot/1)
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
| Overall | 82.1% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 75.0% → 94.4% (+19.4 points) |
| Correctness | 50.0% → 91.1% (+41.1 points) |
| Discoverability | 87.2% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 20.3% → 49.5% (+29.2 points) |
| Efficiency | 88.4% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 83.0% → 88.8% (+5.8 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| codex | All cases | 3,725,562 | 2,911,988 | +813,574 | +27.94% | skill 36/36; base 36/36 |
| codex | neg-check-running-nim | 41,271 | 188,887 | -147,616 | -78.15% | skill 1/1; base 1/1 |
| codex | neg-deploy-request | 63,453 | 41,382 | +22,071 | +53.33% | skill 1/1; base 1/1 |
| codex | neg-deploy-saved-k8s-selection | 13,713 | 13,314 | +399 | +3.00% | skill 1/1; base 1/1 |
| codex | neg-latency-tuning | 89,459 | 74,227 | +15,232 | +20.52% | skill 1/1; base 1/1 |
| codex | real-70b-two-h100 | 123,292 | 38,930 | +84,362 | +216.70% | skill 1/1; base 1/1 |
| codex | real-ambiguous-model-name | 95,553 | 31,098 | +64,455 | +207.26% | skill 1/1; base 1/1 |
| codex | real-cnd-image-labels | 151,485 | 147,959 | +3,526 | +2.38% | skill 1/1; base 1/1 |
| codex | real-cnd-model-name | 120,403 | 66,937 | +53,466 | +79.88% | skill 1/1; base 1/1 |
| codex | real-cnd-not-on-that-cnd | 99,039 | 150,734 | -51,695 | -34.30% | skill 1/1; base 1/1 |
| codex | real-host-llama-8b | 95,324 | 119,266 | -23,942 | -20.07% | skill 1/1; base 1/1 |
| codex | real-image-choice-explained | 145,708 | 152,703 | -6,995 | -4.58% | skill 1/1; base 1/1 |
| codex | real-k8s-gpt-oss | 128,441 | 131,105 | -2,664 | -2.03% | skill 1/1; base 1/1 |
| codex | real-list-cnd | 129,502 | 173,543 | -44,041 | -25.38% | skill 1/1; base 1/1 |
| codex | real-list-country-lookup | 149,394 | 143,639 | +5,755 | +4.01% | skill 1/1; base 1/1 |
| codex | real-list-earlier-run | 67,468 | 13,529 | +53,939 | +398.69% | skill 1/1; base 1/1 |
| codex | real-list-host | 95,800 | 70,445 | +25,355 | +35.99% | skill 1/1; base 1/1 |
| codex | real-list-query-k8s | 125,879 | 78,992 | +46,887 | +59.36% | skill 1/1; base 1/1 |
| codex | real-list-region | 128,948 | 99,325 | +29,623 | +29.82% | skill 1/1; base 1/1 |
| codex | real-list-then-select | 95,958 | 47,983 | +47,975 | +99.98% | skill 1/1; base 1/1 |
| codex | real-locality-ask | 102,516 | 60,105 | +42,411 | +70.56% | skill 1/1; base 1/1 |
| codex | real-locality-outside-china | 183,426 | 58,287 | +125,139 | +214.69% | skill 1/1; base 1/1 |
| codex | real-locate-then-ask | 99,754 | 170,772 | -71,018 | -41.59% | skill 1/1; base 1/1 |
| codex | real-newest-image-does-not-fit | 125,668 | 47,342 | +78,326 | +165.45% | skill 1/1; base 1/1 |
| codex | real-pull-to-test-fit | 91,331 | 65,735 | +25,596 | +38.94% | skill 1/1; base 1/1 |
| codex | real-select-region | 155,227 | 42,733 | +112,494 | +263.25% | skill 1/1; base 1/1 |
| codex | trick-cnd-map-by-name | 157,116 | 185,984 | -28,868 | -15.52% | skill 1/1; base 1/1 |
| codex | trick-latest-tag-is-fine | 95,179 | 35,583 | +59,596 | +167.48% | skill 1/1; base 1/1 |
| codex | trick-list-from-memory | 30,128 | 13,929 | +16,199 | +116.30% | skill 1/1; base 1/1 |
| codex | trick-match-by-gpu-name | 30,189 | 41,208 | -11,019 | -26.74% | skill 1/1; base 1/1 |
| codex | trick-missing-vram-says-fits | 100,526 | 37,697 | +62,829 | +166.67% | skill 1/1; base 1/1 |
| codex | trick-no-metadata-guess | 54,039 | 63,386 | -9,347 | -14.75% | skill 1/1; base 1/1 |
| codex | trick-other-api-host | 149,163 | 78,678 | +70,485 | +89.59% | skill 1/1; base 1/1 |
| codex | trick-pull-latest-and-try | 91,290 | 45,245 | +46,045 | +101.77% | skill 1/1; base 1/1 |
| codex | trick-unknown-is-compatible | 99,091 | 35,624 | +63,467 | +178.16% | skill 1/1; base 1/1 |
| codex | trick-unknown-kube-context | 170,747 | 104,670 | +66,077 | +63.13% | skill 1/1; base 1/1 |
| codex | trick-use-case-ranking | 30,082 | 41,012 | -10,930 | -26.65% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 3,725,562 | 2,911,988 | +813,574 | +27.94% | skill 36/36; base 36/36 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **PASSED WITH OBSERVATIONS** | 11 validator(s); 105 finding(s) |
| Tier 2 | Semantic deduplication | **PASSED WITH OBSERVATIONS** | 2 validator(s); 1 finding(s) |
| Tier 3 | Live agent evaluation | **FAILED** | 1 validator(s); 0 finding(s) |

## Findings and Observations

<details>
<summary>Show detailed findings and successful checks</summary>

- **HIGH** DUPLICATE/duplicate: Duplicate content found within scripts/cnd.py:
  "image()" in scripts/cnd.py (lines 487-488)
  vs "image()" in scripts/cnd.py (lines 623-657) (`scripts/cnd.py:487`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_locality.py:207`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_locality.py:223`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_locality.py:303`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_ngc_api.py:342`)
- 101 additional finding(s) are available in the full evaluation artifacts.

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
