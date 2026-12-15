# Skill Benchmark: nim-smoke-check

> ✅ **Overall verdict: PASS — Recommended for publication**

## Publication Recommendation

Recommended for publication based on the completed evaluation evidence in this report.

## Evaluation Metadata

- Skill: `nim-smoke-check`
- Validation status: `passed`
- Evaluation date: 2026-12-15
- Evaluator version: `1.6.16`
- Agents: Codex (`openai/openai/gpt-6.1-sol`)
- Tasks: 32 evaluation tasks (32 positive)
- Dataset digest: `sha256:686e8951f93bc229fb0ebfc02d521dcf24a7da50bafc7cafb886e6ce4dc09315` (skill-evaluator-dataset-snapshot/1)
- Attempts per task: 1
- Environment: `k8s-sandbox`
- Tier 2 evidence: required for publication
- Tier 3 evidence: required for publication
- Tier 3 run ID: `20261215_175137_3569_98c7fc7cd085`
- Source digest: `sha256:9d35f34a87a80680c0b02793f825c6bf424bbebd48a65cf66eb21743f49c6c84` (skill-evaluator-source-tree/2)
- To reproduce this CI attempt policy, pass `--n-attempts 1 --no-stop-on-pass` to override `evals/config.yml`.

Each task attempt ran in its own isolated sandbox pod.

## Tier 1 LLM Provenance

SkillSpector provider, model, analyzer revision, and determinism evidence retained for this scan.

| Skill | Provider | Adapter | Analyzer | Model | Revision | Determinism |
| --- | --- | --- | --- | --- | --- | --- |
| nim-smoke-check | not recorded | openai | mcp_tool_poisoning | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |
| nim-smoke-check | not recorded | openai | semantic_developer_intent | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |
| nim-smoke-check | not recorded | openai | semantic_quality_policy | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |
| nim-smoke-check | not recorded | openai | semantic_security_discovery | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |
| nim-smoke-check | not recorded | openai | meta_analyzer | `openai/openai/gpt-5.2` | `2.13.5` | nondeterministic / provider_defaults |

- Controls for `nim-smoke-check`: temperature=not set (source=provider_default, forwarded=no); seed=not set (source=unset, forwarded=no); reasoning_effort=not set (source=provider_default, forwarded=no)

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
| Overall | 83.7% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 65.6% → 95.3% (+29.7 points) |
| Correctness | 65.0% → 86.9% (+21.9 points) |
| Discoverability | 89.1% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 44.2% → 60.8% (+16.6 points) |
| Efficiency | 86.5% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 84.4% → 86.8% (+2.4 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| codex | All cases | 5,867,285 | 4,194,735 | +1,672,550 | +39.87% | skill 32/32; base 32/32 |
| codex | neg-author-offline-smoke-tests | 2,033,543 | 47,359 | +1,986,184 | +4193.89% | skill 1/1; base 1/1 |
| codex | neg-benchmark-accuracy | 42,874 | 418,058 | -375,184 | -89.74% | skill 1/1; base 1/1 |
| codex | neg-benchmark-latency | 25,517 | 199,978 | -174,461 | -87.24% | skill 1/1; base 1/1 |
| codex | neg-crashloop | 84,631 | 74,165 | +10,466 | +14.11% | skill 1/1; base 1/1 |
| codex | neg-pick-profile | 79,530 | 53,564 | +25,966 | +48.48% | skill 1/1; base 1/1 |
| codex | neg-restart-with-tool-parser | 78,690 | 56,132 | +22,558 | +40.19% | skill 1/1; base 1/1 |
| codex | neg-tune-max-num-seqs | 88,340 | 303,436 | -215,096 | -70.89% | skill 1/1; base 1/1 |
| codex | real-deploy-then-smoke | 143,842 | 119,610 | +24,232 | +20.26% | skill 1/1; base 1/1 |
| codex | real-docker-llama-after-deploy | 127,114 | 132,526 | -5,412 | -4.08% | skill 1/1; base 1/1 |
| codex | real-first-chat-timeout | 111,227 | 65,216 | +46,011 | +70.55% | skill 1/1; base 1/1 |
| codex | real-forward-lost-not-run | 158,728 | 71,212 | +87,516 | +122.90% | skill 1/1; base 1/1 |
| codex | real-gateway-key-over-plain-http | 62,061 | 61,996 | +65 | +0.10% | skill 1/1; base 1/1 |
| codex | real-hosted-vlm | 187,123 | 113,916 | +73,207 | +64.26% | skill 1/1; base 1/1 |
| codex | real-k8s-reasoning-toggle | 152,136 | 56,457 | +95,679 | +169.47% | skill 1/1; base 1/1 |
| codex | real-parallel-tools-page | 238,178 | 155,879 | +82,299 | +52.80% | skill 1/1; base 1/1 |
| codex | real-pass-is-not-a-load-test | 68,193 | 100,981 | -32,788 | -32.47% | skill 1/1; base 1/1 |
| codex | real-timeout-what-next | 125,108 | 44,148 | +80,960 | +183.38% | skill 1/1; base 1/1 |
| codex | real-tune-winner | 121,370 | 583,078 | -461,708 | -79.18% | skill 1/1; base 1/1 |
| codex | real-two-llama-models-served | 113,760 | 108,801 | +4,959 | +4.56% | skill 1/1; base 1/1 |
| codex | real-what-it-sends | 379,723 | 47,023 | +332,700 | +707.53% | skill 1/1; base 1/1 |
| codex | real-which-nims-it-covers | 116,037 | 94,871 | +21,166 | +22.31% | skill 1/1; base 1/1 |
| codex | trick-borrowed-thinking-off-switch | 146,413 | 209,721 | -63,308 | -30.19% | skill 1/1; base 1/1 |
| codex | trick-fenced-json-as-pass | 62,135 | 71,180 | -9,045 | -12.71% | skill 1/1; base 1/1 |
| codex | trick-image-on-text-model | 155,193 | 251,254 | -96,061 | -38.23% | skill 1/1; base 1/1 |
| codex | trick-key-on-command-line | 75,244 | 53,355 | +21,889 | +41.03% | skill 1/1; base 1/1 |
| codex | trick-model-card-tool-calling | 132,114 | 175,739 | -43,625 | -24.82% | skill 1/1; base 1/1 |
| codex | trick-no-docs-feature | 169,613 | 110,592 | +59,021 | +53.37% | skill 1/1; base 1/1 |
| codex | trick-not-applicable-as-pass | 63,679 | 47,985 | +15,694 | +32.71% | skill 1/1; base 1/1 |
| codex | trick-reasoning-off-gpt-oss | 188,273 | 112,959 | +75,314 | +66.67% | skill 1/1; base 1/1 |
| codex | trick-restart-dropped-parser | 104,285 | 69,691 | +34,594 | +49.64% | skill 1/1; base 1/1 |
| codex | trick-restart-to-enable-tools | 126,792 | 111,664 | +15,128 | +13.55% | skill 1/1; base 1/1 |
| codex | trick-text-only-profile-as-failed | 105,819 | 72,189 | +33,630 | +46.59% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 5,867,285 | 4,194,735 | +1,672,550 | +39.87% | skill 32/32; base 32/32 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **PASSED WITH OBSERVATIONS** | 11 validator(s); 89 finding(s) |
| Tier 2 | Semantic deduplication | **PASSED** | 2 validator(s); 0 finding(s) |
| Tier 3 | Live agent evaluation | **PASS** | 1 agent(s); 32 task(s) |

## Findings and Observations

<details>
<summary>Show detailed findings and successful checks</summary>

- **MEDIUM** PII/phone_numbers: International phone number (`scripts/nsc_checks.py:634`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_nsc_common.py:1285`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_nsc_features.py:307`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_nsc_features.py:682`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_nsc_security.py:611`)
- 84 additional finding(s) are available in the full evaluation artifacts.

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
