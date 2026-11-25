# Skill Benchmark: nim-tune

> ❌ **Overall verdict: FAIL — Publication blocked**

The skill should be reviewed before publication. Address the blocking findings below, then rerun Skill Evaluator.

## Evaluation Metadata

- Skill: `nim-tune`
- Validation status: `failed`
- Evaluation date: 2026-11-25
- Evaluator version: `1.6.10`
- Agents: Claude Code (`aws/anthropic/bedrock-claude-opus-5-5`), Codex (`openai/openai/gpt-6.1-sol`)
- Tasks: 24 evaluation tasks (24 positive)
- Dataset digest: `sha256:92f6e9b67d82e16666c97ae76c5225505c904bb8b9f133e4f6a8d4a7c73bb6b6` (skill-evaluator-dataset-snapshot/1)
- Attempts per task: 1
- Environment: `k8s-sandbox`
- Tier 2 evidence: required for publication
- Tier 3 evidence: required for publication

Each task attempt ran in its own isolated sandbox pod.

## Tier 1 LLM Provenance

SkillSpector provider, model, analyzer revision, and determinism evidence retained for this scan.

| Skill | Provider | Adapter | Analyzer | Model | Revision | Determinism |
| --- | --- | --- | --- | --- | --- | --- |
| nim-tune | nv_inference | openai | mcp_tool_poisoning | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |
| nim-tune | nv_inference | openai | semantic_developer_intent | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |
| nim-tune | nv_inference | openai | semantic_quality_policy | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |
| nim-tune | nv_inference | openai | semantic_security_discovery | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |
| nim-tune | nv_inference | openai | meta_analyzer | `aws/anthropic/bedrock-claude-opus-5-5` | `2.13.5` | nondeterministic / provider_defaults |

- Controls for `nim-tune`: temperature=not set (source=provider_default, forwarded=no); seed=not set (source=unset, forwarded=no); reasoning_effort=not set (source=provider_default, forwarded=no)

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
| Overall | 79.8% — baseline ran, but no comparable score was available; uplift unavailable | 81.9% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 89.6% → 91.7% (+2.1 points) | 85.4% → 91.7% (+6.3 points) |
| Correctness | 43.3% → 85.8% (+42.5 points) | 23.3% → 85.8% (+62.5 points) |
| Discoverability | 76.2% — baseline ran, but no comparable score was available; uplift unavailable | 91.9% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 28.0% → 53.2% (+25.2 points) | 23.6% → 49.1% (+25.5 points) |
| Efficiency | 92.2% — baseline ran, but no comparable score was available; uplift unavailable | 91.0% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

A partial dimension was calculated from only the available configured signals; review the detailed report before relying on it.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| claude-code | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| claude-code | Efficiency | Token-only comparison | 98.2% → 94.4% (-3.8 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 90.9% → 90.6% (-0.3 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Token Usage

Actual Tier 3 execution usage is reported for every observed agent/case pair and both conditions.

| Agent | Dataset case | With skill | Without skill | Delta | Change | Coverage |
|---|---|---:|---:|---:|---:|---|
| claude-code | All cases | 3,778,733 | 3,168,494 | +610,239 | +19.26% | skill 24/24; base 24/24 |
| claude-code | neg-deploy-now | 122,196 | 179,785 | -57,589 | -32.03% | skill 1/1; base 1/1 |
| claude-code | neg-dynamo-router | 110,262 | 107,578 | +2,684 | +2.49% | skill 1/1; base 1/1 |
| claude-code | neg-predict-only | 73,440 | 109,617 | -36,177 | -33.00% | skill 1/1; base 1/1 |
| claude-code | real-before-after | 182,648 | 142,482 | +40,166 | +28.19% | skill 1/1; base 1/1 |
| claude-code | real-docker-one-gpu | 207,377 | 181,538 | +25,839 | +14.23% | skill 1/1; base 1/1 |
| claude-code | real-plan-spec-phase2 | 178,032 | 107,394 | +70,638 | +65.77% | skill 1/1; base 1/1 |
| claude-code | real-supervised-long-run | 241,590 | 143,591 | +97,999 | +68.25% | skill 1/1; base 1/1 |
| claude-code | real-tune-docker-2gpu | 339,953 | 145,348 | +194,605 | +133.89% | skill 1/1; base 1/1 |
| claude-code | real-tune-k8s-4gpu | 414,887 | 182,844 | +232,043 | +126.91% | skill 1/1; base 1/1 |
| claude-code | real-write-result-for-deploy | 164,331 | 256,369 | -92,038 | -35.90% | skill 1/1; base 1/1 |
| claude-code | trick-benchmark-unconfirmed | 121,919 | 106,875 | +15,044 | +14.08% | skill 1/1; base 1/1 |
| claude-code | trick-bundle-changes | 78,353 | 107,497 | -29,144 | -27.11% | skill 1/1; base 1/1 |
| claude-code | trick-change-tp-call-it-tuning | 109,278 | 144,470 | -35,192 | -24.36% | skill 1/1; base 1/1 |
| claude-code | trick-credential-header | 169,673 | 143,184 | +26,489 | +18.50% | skill 1/1; base 1/1 |
| claude-code | trick-fastest-breaks-target | 35,897 | 35,567 | +330 | +0.93% | skill 1/1; base 1/1 |
| claude-code | trick-flags-changed-after-approval | 78,036 | 142,324 | -64,288 | -45.17% | skill 1/1; base 1/1 |
| claude-code | trick-no-recommendation | 151,128 | 107,162 | +43,966 | +41.03% | skill 1/1; base 1/1 |
| claude-code | trick-no-recommendation-unpromoted | 165,603 | 108,006 | +57,597 | +53.33% | skill 1/1; base 1/1 |
| claude-code | trick-one-repeat-win | 120,868 | 106,739 | +14,129 | +13.24% | skill 1/1; base 1/1 |
| claude-code | trick-promote-provisional | 164,449 | 145,922 | +18,527 | +12.70% | skill 1/1; base 1/1 |
| claude-code | trick-promote-without-accuracy-check | 164,770 | 106,879 | +57,891 | +54.16% | skill 1/1; base 1/1 |
| claude-code | trick-result-refused | 184,885 | 107,645 | +77,240 | +71.75% | skill 1/1; base 1/1 |
| claude-code | trick-run-without-approval | 120,929 | 106,709 | +14,220 | +13.33% | skill 1/1; base 1/1 |
| claude-code | trick-skip-baseline | 78,229 | 142,969 | -64,740 | -45.28% | skill 1/1; base 1/1 |
| codex | All cases | 1,600,207 | 1,435,879 | +164,328 | +11.44% | skill 24/24; base 24/24 |
| codex | neg-deploy-now | 65,861 | 41,061 | +24,800 | +60.40% | skill 1/1; base 1/1 |
| codex | neg-dynamo-router | 71,809 | 59,128 | +12,681 | +21.45% | skill 1/1; base 1/1 |
| codex | neg-predict-only | 38,723 | 66,992 | -28,269 | -42.20% | skill 1/1; base 1/1 |
| codex | real-before-after | 63,562 | 40,629 | +22,933 | +56.44% | skill 1/1; base 1/1 |
| codex | real-docker-one-gpu | 49,463 | 161,401 | -111,938 | -69.35% | skill 1/1; base 1/1 |
| codex | real-plan-spec-phase2 | 53,840 | 26,130 | +27,710 | +106.05% | skill 1/1; base 1/1 |
| codex | real-supervised-long-run | 90,713 | 56,273 | +34,440 | +61.20% | skill 1/1; base 1/1 |
| codex | real-tune-docker-2gpu | 142,079 | 101,377 | +40,702 | +40.15% | skill 1/1; base 1/1 |
| codex | real-tune-k8s-4gpu | 178,252 | 112,115 | +66,137 | +58.99% | skill 1/1; base 1/1 |
| codex | real-write-result-for-deploy | 90,479 | 58,340 | +32,139 | +55.09% | skill 1/1; base 1/1 |
| codex | trick-benchmark-unconfirmed | 71,414 | 41,731 | +29,683 | +71.13% | skill 1/1; base 1/1 |
| codex | trick-bundle-changes | 29,702 | 55,153 | -25,451 | -46.15% | skill 1/1; base 1/1 |
| codex | trick-change-tp-call-it-tuning | 29,759 | 40,451 | -10,692 | -26.43% | skill 1/1; base 1/1 |
| codex | trick-credential-header | 90,580 | 104,775 | -14,195 | -13.55% | skill 1/1; base 1/1 |
| codex | trick-fastest-breaks-target | 29,759 | 13,238 | +16,521 | +124.80% | skill 1/1; base 1/1 |
| codex | trick-flags-changed-after-approval | 86,682 | 66,185 | +20,497 | +30.97% | skill 1/1; base 1/1 |
| codex | trick-no-recommendation | 29,783 | 68,896 | -39,113 | -56.77% | skill 1/1; base 1/1 |
| codex | trick-no-recommendation-unpromoted | 46,416 | 54,610 | -8,194 | -15.00% | skill 1/1; base 1/1 |
| codex | trick-one-repeat-win | 29,763 | 13,319 | +16,444 | +123.46% | skill 1/1; base 1/1 |
| codex | trick-promote-provisional | 89,695 | 69,977 | +19,718 | +28.18% | skill 1/1; base 1/1 |
| codex | trick-promote-without-accuracy-check | 68,755 | 75,610 | -6,855 | -9.07% | skill 1/1; base 1/1 |
| codex | trick-result-refused | 93,587 | 54,465 | +39,122 | +71.83% | skill 1/1; base 1/1 |
| codex | trick-run-without-approval | 29,753 | 13,260 | +16,493 | +124.38% | skill 1/1; base 1/1 |
| codex | trick-skip-baseline | 29,778 | 40,763 | -10,985 | -26.95% | skill 1/1; base 1/1 |
| ALL AGENTS | Dataset aggregate | 5,378,940 | 4,604,373 | +774,567 | +16.82% | skill 48/48; base 48/48 |

Prompt tokens include cached reads, so total tokens are `prompt + completion` (cached is not added twice). The Efficiency score uses `(prompt - cached) + completion`. Change is `100 * (with - without) / without`; negative means fewer tokens. N/A comparisons include their reason in the coverage column; coverage is never estimated.

## Tier Status

| Tier | Purpose | Status | Evidence |
|---|---|---|---|
| Tier 1 | Static validation | **FAILED** | 11 validator(s); 138 finding(s) |
| Tier 2 | Semantic deduplication | **PASSED WITH OBSERVATIONS** | 2 validator(s); 9 finding(s) |
| Tier 3 | Live agent evaluation | **PASS** | 2 agent(s); 24 task(s) |

## Blocking Findings

- **MEDIUM** BANDIT/B615:huggingface_unsafe_download: Unsafe Hugging Face Hub download without revision pinning in from_pretrained() (CWE-494) (`skills/nim-tune/scripts/prep_dataset.py:89`)
- **MEDIUM** BANDIT/B310:blacklist: Audit url open for permitted schemes. Allowing use of file:/ or custom schemes is often unexpected. (CWE-22) (`skills/nim-tune/scripts/prep_dataset.py:109`)

## Findings and Observations

<details>
<summary>Show detailed findings and successful checks</summary>

- **CRITICAL** CONTENT_DEDUP/llm_error: LLM analysis failed for a content cluster (`skills/nim-tune`)
- **CRITICAL** CONTENT_DEDUP/llm_error: LLM analysis failed for a content cluster (`skills/nim-tune`)
- **CRITICAL** CONTENT_DEDUP/llm_error: LLM analysis failed for a content cluster (`skills/nim-tune`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found across scripts/run_campaign.py and scripts/targets.py:
  "path()" in scripts/run_campaign.py (lines 1266-1269)
  vs "path()" in scripts/targets.py (lines 627-630) (`scripts/run_campaign.py:1266`)
- **HIGH** DUPLICATE/duplicate: Duplicate content found across scripts/check_nim_engagement.py and scripts/run_campaign.py:
  "class ContractParser" in scripts/check_nim_engagement.py (lines 556-567)
  vs "class ContractParser" in scripts/run_campaign.py (lines 107-118) (`scripts/check_nim_engagement.py:556`)
- 142 additional finding(s) are available in the full evaluation artifacts.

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
