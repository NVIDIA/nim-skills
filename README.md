# nim-skills

Agent skills for NVIDIA NIM, in `skills/`. They help you select a NIM for your environment, deploy it, smoke-check it, tune its performance and benchmark it.

| Skill | Purpose |
|---|---|
| `nim-select` | Pick a NIM that fits your hardware and needs |
| `nim-deploy` | Deploy a NIM with Docker, Helm or the NIM Operator |
| `nim-smoke-check` | Test which features of a running NIM work (chat, streaming, tools, reasoning, images) |
| `nim-tune` | Tune a deployed NIM and write a recommended configuration |
| `nim-benchmark` | Measure speed (AIPerf) and accuracy (NeMo Gym) of a running NIM |

## Optional usage reporting

`nim-deploy` and `nim-smoke-check` can send one metadata event per completed operation.
Reporting is off by default. To opt in, set both variables in the environment that runs the
skill scripts. Replace the example URL with a trusted HTTPS collector.

```sh
export NIM_SKILLS_TELEMETRY=1
export NIM_SKILLS_TELEMETRY_URL=https://collector.example/events
# Optional. Supported values are codex, claude-code, and cursor.
export NIM_SKILLS_AGENT=codex
```

The collector receives a JSON POST over HTTPS. Each event includes a schema version, random
event ID, timestamp, skill and version, random installation ID, agent, deployment target,
and outcome. Deployment duration, when available, starts when the run entered the approved
apply phase. Smoke checks report their own duration, the observed inference backend and how
it was identified, and whether a chat inference check passed in an overall passing run.
Unknown backends are reported as `unknown`. The collector can use the event ID to deduplicate
events and count distinct installation IDs over 7 or 30 days.

When a deployment is recorded with reporting enabled, the command returns
`facts.telemetry_deployment_id`. Pass it as `--telemetry-deployment-id UUID` on the smoke check
for that deployment. Count the first linked passing inference check once per deployment ID.
Use its timestamp and the deployment event's timestamp and duration to measure time to the
first passing check.

Requests use a short deadline and never follow redirects. Failed sends are dropped. The JSON
omits prompts, responses, credentials, endpoint and model names, and raw errors. The
collector can see normal connection metadata such as the source IP. Disable reporting by
unsetting `NIM_SKILLS_TELEMETRY`. The local random ID is stored in
`~/.nim-skills/telemetry-id` and can be deleted to reset it. Dry runs send no telemetry.

## License

This code is dual-licensed: documentation and skills (`SKILL.md`, `references/`) under CC-BY-4.0 AND source code under Apache-2.0. See [LICENSE](LICENSE). Third-party software and data that the skills use at run time are listed in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

## Contributing

Contributions are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md); every commit must be signed off under the Developer Certificate of Origin (`git commit -s`).

## Security

See [SECURITY.md](SECURITY.md) to report a vulnerability and for what each skill can reach.
