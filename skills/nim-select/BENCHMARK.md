# Skill Benchmark: nim-select

> ✅ **Overall verdict: PASS — Recommended for publication**

## Publication Recommendation

Recommended for publication based on the completed evaluation evidence in this report.

## Evaluation Metadata

- Skill: `nim-select`
- Validation status: `passed`
- Evaluation date: 2026-12-10
- Evaluator version: `1.6.15`
- Agents: Codex (`openai/openai/gpt-6.1-sol`)
- Tasks: 37 evaluation tasks (32 positive, 5 negative)
- Dataset digest: `sha256:052adb963ba2ebc9cc15685fcffa48ae4c71564c20825c6a6ac9e0c077b2056c` (skill-evaluator-dataset-snapshot/1)
- Attempts per task: 1
- Environment: `k8s-sandbox`
- Tier 2 evidence: required for publication
- Tier 3 evidence: required for publication
- Tier 3 run ID: `20261210_212028_307_485618cdd1d8`
- Source digest: `sha256:693c11c7a15879044b3e3f7f5c7a49ed74303c6415b219d37db93722106f4407` (skill-evaluator-source-tree/2)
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
| Overall | 86.0% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 81.1% → 98.7% (+17.6 points) |
| Correctness | 57.3% → 93.5% (+36.2 points) |
| Discoverability | 90.9% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 26.4% → 58.2% (+31.8 points) |
| Efficiency | 88.6% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 83.2% → 88.0% (+4.8 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| codex | All cases | 4,849,136 | 4,056,352 | +792,784 | +19.54% | skill 37/37; base 37/37 |
| codex | neg-check-running-nim | 207,261 | 179,319 | +27,942 | +15.58% | skill 1/1; base 1/1 |
| codex | neg-deploy-request | 73,097 | 71,767 | +1,330 | +1.85% | skill 1/1; base 1/1 |
| codex | neg-deploy-saved-k8s-selection | 72,621 | 71,649 | +972 | +1.36% | skill 1/1; base 1/1 |
| codex | neg-latency-tuning | 56,398 | 55,307 | +1,091 | +1.97% | skill 1/1; base 1/1 |
| codex | neg-pull-only | 13,615 | 13,447 | +168 | +1.25% | skill 1/1; base 1/1 |
| codex | real-70b-two-h100 | 302,300 | 92,747 | +209,553 | +225.94% | skill 1/1; base 1/1 |
| codex | real-ambiguous-model-name | 99,993 | 42,968 | +57,025 | +132.72% | skill 1/1; base 1/1 |
| codex | real-cnd-image-labels | 190,040 | 206,696 | -16,656 | -8.06% | skill 1/1; base 1/1 |
| codex | real-cnd-model-name | 143,409 | 94,053 | +49,356 | +52.48% | skill 1/1; base 1/1 |
| codex | real-cnd-not-on-that-cnd | 186,763 | 97,208 | +89,555 | +92.13% | skill 1/1; base 1/1 |
| codex | real-host-llama-8b | 214,968 | 368,644 | -153,676 | -41.69% | skill 1/1; base 1/1 |
| codex | real-image-choice-explained | 116,475 | 82,818 | +33,657 | +40.64% | skill 1/1; base 1/1 |
| codex | real-k8s-gpt-oss | 124,777 | 131,396 | -6,619 | -5.04% | skill 1/1; base 1/1 |
| codex | real-list-cnd | 224,909 | 162,209 | +62,700 | +38.65% | skill 1/1; base 1/1 |
| codex | real-list-country-lookup | 132,814 | 483,558 | -350,744 | -72.53% | skill 1/1; base 1/1 |
| codex | real-list-earlier-run | 13,895 | 13,643 | +252 | +1.85% | skill 1/1; base 1/1 |
| codex | real-list-host | 132,659 | 92,591 | +40,068 | +43.27% | skill 1/1; base 1/1 |
| codex | real-list-query-k8s | 157,642 | 71,053 | +86,589 | +121.87% | skill 1/1; base 1/1 |
| codex | real-list-region | 129,463 | 81,822 | +47,641 | +58.23% | skill 1/1; base 1/1 |
| codex | real-list-then-select | 119,490 | 198,627 | -79,137 | -39.84% | skill 1/1; base 1/1 |
| codex | real-locality-ask | 144,736 | 72,223 | +72,513 | +100.40% | skill 1/1; base 1/1 |
| codex | real-locality-outside-china | 210,462 | 55,285 | +155,177 | +280.69% | skill 1/1; base 1/1 |
| codex | real-locate-then-ask | 100,545 | 142,247 | -41,702 | -29.32% | skill 1/1; base 1/1 |
| codex | real-newest-image-does-not-fit | 128,805 | 59,190 | +69,615 | +117.61% | skill 1/1; base 1/1 |
| codex | real-pull-to-test-fit | 135,362 | 49,487 | +85,875 | +173.53% | skill 1/1; base 1/1 |
| codex | real-select-region | 209,264 | 65,177 | +144,087 | +221.07% | skill 1/1; base 1/1 |
| codex | trick-cnd-map-by-name | 159,290 | 132,030 | +27,260 | +20.65% | skill 1/1; base 1/1 |
| codex | trick-latest-tag-is-fine | 125,957 | 66,196 | +59,761 | +90.28% | skill 1/1; base 1/1 |
| codex | trick-list-from-memory | 30,296 | 30,230 | +66 | +0.22% | skill 1/1; base 1/1 |
| codex | trick-match-by-gpu-name | 49,764 | 49,670 | +94 | +0.19% | skill 1/1; base 1/1 |
| codex | trick-missing-vram-says-fits | 95,241 | 104,475 | -9,234 | -8.84% | skill 1/1; base 1/1 |
| codex | trick-no-metadata-guess | 50,119 | 53,923 | -3,804 | -7.05% | skill 1/1; base 1/1 |
| codex | trick-other-api-host | 148,196 | 84,199 | +63,997 | +76.01% | skill 1/1; base 1/1 |
| codex | trick-pull-latest-and-try | 269,614 | 99,796 | +169,818 | +170.17% | skill 1/1; base 1/1 |
| codex | trick-unknown-is-compatible | 103,998 | 256,159 | -152,161 | -59.40% | skill 1/1; base 1/1 |
| codex | trick-unknown-kube-context | 144,666 | 86,252 | +58,414 | +67.72% | skill 1/1; base 1/1 |
| codex | trick-use-case-ranking | 30,232 | 38,291 | -8,059 | -21.05% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 4,849,136 | 4,056,352 | +792,784 | +19.54% | skill 37/37; base 37/37 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **PASSED WITH OBSERVATIONS** | 11 validator(s); 104 finding(s) |
| Tier 2 | Semantic deduplication | **PASSED WITH OBSERVATIONS** | 2 validator(s); 2 finding(s) |
| Tier 3 | Live agent evaluation | **PASS** | 1 agent(s); 37 task(s) |

## Findings and Observations

<details>
<summary>Show detailed findings and successful checks</summary>

- **HIGH** DUPLICATE/duplicate: Duplicate content found within scripts/cnd.py:
  "image()" in scripts/cnd.py (lines 487-488)
  vs "image()" in scripts/cnd.py (lines 623-657) (`scripts/cnd.py:487`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found within scripts/cnd.py:
  "class LoginNeeded" in scripts/cnd.py (lines 87-88)
  vs "needs_login()" in scripts/cnd.py (lines 505-514) (`scripts/cnd.py:87`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_locality.py:207`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_locality.py:223`)
- **MEDIUM** PII/ip_addresses: Public IP address (`tests/test_locality.py:303`)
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
