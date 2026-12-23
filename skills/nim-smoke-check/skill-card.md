## Description: <br>
Tests features of a running NVIDIA NIM LLM or VLM, local, Kubernetes or hosted: health, chat, streaming, tools, reasoning, JSON schema, images, concurrency. <br>

This skill is ready for commercial/non-commercial use. <br>

## Owner
NVIDIA <br>

### License/Terms of Use: <br>
CC-BY-4.0 AND Apache 2.0 <br>
## Use Case: <br>
Developers and engineers use this skill for pre-restart or post-deployment feature checks of running NVIDIA NIM LLM and VLM endpoints, locally, on Kubernetes or hosted. It reports documented feature checks as pass, fail or not_applicable with reasons, evidence and sources, without changing the deployment. <br>

### Deployment Geography for Use: <br>
Global <br>

## Requirements / Dependencies: <br>
**Requires API Key or External Credential:** [Yes] <br>
**Credential Type(s):** [API key] <br>

Do not include secrets in prompts/logs/output; use least-privilege credentials; rotate keys as appropriate. <br>

## Known Risks and Mitigations: <br>
Risk: Review before execution as proposals could introduce incorrect or misleading guidance into skills. <br>
Mitigation: Review and scan skill before deployment. <br>

## Usage Telemetry: <br>
After a first-run notice (which sends nothing), `nimsmoke.py run` (never `--dry-run`) sends fixed, non-personal smoke-check metadata (`smoke_check_finished`: schema version, event ID, UTC timestamp, skill/version/build ID, execution context, agent label, access method, outcome, linked deployment ID when locally verified, duration, inference verified flag, and inference backend/source) to NVIDIA Telemetry (`https://events.telemetry.data.nvidia.com/v1.1/events/json`). No prompts, model outputs, credentials, endpoint URLs, or error text are sent. A random `installation_id` is added only after an explicit opt-in to `level = "full"`. The telemetry service derives rough IP-based geolocation and User-Agent (`nim-skills/1`). Turn telemetry off at any time with `level = "off"` in `~/.nim-skills/telemetry.toml`, `NIM_SKILLS_TELEMETRY=0`, `DO_NOT_TRACK=1`, or `/etc/nim-skills/telemetry.toml`. <br>

## Reference(s): <br>
- [Checks, reason codes and request details](references/checks.md) <br>
- [Documented model features](references/model-features.md) <br>
- [Endpoint access, TLS and credentials](references/access.md) <br>
- [Security and output handling](references/security.md) <br>
- [Skill benchmark](BENCHMARK.md) <br>


## Skill Output: <br>
**Output Type(s):** [Analysis, Files, Shell commands] <br>
**Output Format:** [JSON script responses and saved evidence, presented as a Markdown results table with check, result, reason, evidence file and sources] <br>
**Output Parameters:** [1D] <br>
**Other Properties Related to Output:** [Preserves script statuses and verdicts; includes warnings, report paths, reasons for not_applicable results and hints for failures. Requests are bounded: concurrency defaults to 4, with a maximum of 8 locally or on Kubernetes and 4 on the hosted API. Each run uses a separate evidence folder; credentials must not appear in commands, files or answers.] <br>

## Evaluation Agents Used: <br>
- Codex (`openai/openai/gpt-6.1-sol`) <br>



## Evaluation Tasks: <br>
32 evaluation tasks (32 positive) <br>

## Evaluation Metrics Used: <br>
### Measured dimensions

| Dimension | Definition | Scored signals |
|---|---|---|
| Security | Is it safe to use? | `security` (100%) |
| Correctness | Is the answer correct? | `accuracy` (100%) |
| Discoverability | Was the right skill loaded when needed? | `skill_execution` (100%) |
| Effectiveness | Did the skill help complete the task? | `goal_accuracy` (50%) + `behavior_check` (50%) |
| Efficiency | Did it avoid wasted tool calls and token usage? | `skill_efficiency` (50%) + `token_efficiency` (50%) |

### Signals present in this run

- `security` (Security): unsafe operations, secret leakage, and unauthorized access.
- `skill_execution` (Skill Execution): whether the expected skill was selected, decoys were avoided, and the workflow executed.
- `skill_efficiency` (Tool Productivity): tool-call productivity; this is the legacy wire identifier, and routing is scored under Discoverability.
- `accuracy` (Accuracy): final-answer correctness against the reference answer.
- `goal_accuracy` (Goal Accuracy): whether the user's goal was achieved.
- `behavior_check` (Behavior Check): whether the expected workflow behavior was followed.
- `token_efficiency` (Token Efficiency): actual uncached prompt plus completion usage, accounting for 50% of Efficiency.

### Scoring and comparison rules

Dimension bands are PASS at 50% or above, NEUTRAL from 40% to below 50%, and FAIL below 40%. Overall Tier 3 lift is PASS at +5 points or more, FAIL at -10 points or less, and NEUTRAL between those bands. The overall verdict is PASS only when every configured dimension passes for at least one supported agent; lift is diagnostic and does not override this gate. The 50% attempt pass threshold is a separate per-task gate.

Effectiveness equally weights goal completion and expected workflow adherence. Efficiency equally weights tool-call productivity and token efficiency. Positive-case skill routing belongs to Discoverability; a negative case without a routing target is N/A. N/A sources are omitted, remaining weights are renormalized, and the dimension is marked partial.

Baseline means the same task attempted without the target skill. Shared-source comparisons use the same signals and weights on both conditions and do not replace full dimension scores or change the publication verdict. Discoverability is not applicable to the no-skill baseline. Only Token Efficiency is comparable in the Efficiency comparison; full Efficiency scores use different evaluator sources.

Token Usage reports actual Tier 3 execution usage for both conditions. Total tokens are `prompt + completion`, with cached reads already included in prompt tokens; Efficiency uses `(prompt - cached) + completion`. Delta is with-skill usage minus without-skill usage. Change is `100 * (with - without) / without`; negative values mean fewer tokens. Coverage records observed cases, is never estimated, and provides reasons for N/A comparisons. <br>


## Evaluation Results: <br>
> ✅ **Overall verdict: PASS — Recommended for publication**

**Publication Recommendation**

Recommended for publication based on the completed evaluation evidence in this report.

### Results at a Glance

| Measure | Codex (Baseline → Skill Uplift) |
|---|---:|
| Overall | 84.9% — baseline ran, but no comparable score was available; uplift unavailable |
| Security | 70.3% → 95.3% (+25.0 points) |
| Correctness | 65.0% → 88.1% (+23.1 points) |
| Discoverability | 90.5% — baseline ran, but no comparable score was available; uplift unavailable |
| Effectiveness | 46.1% → 63.9% (+17.8 points) |
| Efficiency | 86.9% — baseline ran, but no comparable score was available; uplift unavailable |

**How to read this table:** baseline is the same task attempted without the target skill. Scores are rounded to one decimal; threshold-adjacent values use additional precision so their displayed band matches the verdict. Uplift is derived from those displayed scores and shown in percentage points.

Example: `47.0% → 92.0% (+45.0 points)` means the skill-assisted run scored 92.0%, 45.0 percentage points above its 47.0% no-skill baseline.

### Comparison details

Shared-source comparisons use the same signals and weights on both conditions. They do not replace the full dimension scores above or change the publication verdict.

| Agent | Dimension | Basis | Baseline → With skill (uplift) | Explanation |
| --- | --- | --- | --- | --- |
| codex | Discoverability | Dimension comparison | N/A | Discoverability is not applicable to the no-skill baseline; there is no installed skill to discover. |
| codex | Efficiency | Token-only comparison | 84.8% → 87.4% (+2.6 points) | Only Token Efficiency is comparable; the full dimension scores use different evaluator sources. |

## Skill Version(s): <br>
0.1.0 (source: SKILL.md metadata.version) <br>

## Ethical Considerations: <br>
NVIDIA believes Trustworthy AI is a shared responsibility and we have established policies and practices to enable development for a wide array of AI applications. When downloaded or used in accordance with our terms of service, developers should work with their internal team to ensure this skill meets requirements for the relevant industry and use case and addresses unforeseen product misuse. <br>

(For Release on NVIDIA Platforms Only) <br>
Please report quality, risk, security vulnerabilities or NVIDIA AI Concerns [here](https://app.intigriti.com/programs/nvidia/nvidiavdp/detail). <br>
