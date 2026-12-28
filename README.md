# nim-skills

Agent skills for NVIDIA NIM, in `skills/`. They help you select a NIM for your environment, deploy it, smoke-check it, tune its performance and benchmark it.

| Skill | Purpose |
|---|---|
| `nim-select` | Pick a NIM that fits your hardware and needs |
| `nim-deploy` | Deploy a NIM with Docker, Helm or the NIM Operator |
| `nim-smoke-check` | Test which features of a running NIM work (chat, streaming, tools, reasoning, images) |
| `nim-tune` | Tune a deployed NIM and write a recommended configuration |
| `nim-benchmark` | Measure speed (AIPerf) and accuracy (NeMo Gym) of a running NIM |

## License

This code is dual-licensed: documentation and skills (`SKILL.md`, `references/`) under CC-BY-4.0 AND source code under Apache-2.0. See [LICENSE](LICENSE). Third-party software and data that the skills use at run time are listed in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

## Contributing

Contributions are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md); every commit must be signed off under the Developer Certificate of Origin (`git commit -s`).

## Usage Telemetry

`nim-deploy` and `nim-smoke-check` include usage telemetry that sends fixed, non-personal event metadata to NVIDIA Telemetry (`https://events.telemetry.data.nvidia.com/v1.1/events/json`).

- **First run sends nothing.** The skill outputs a `telemetry_notice` explaining what is collected, what the telemetry service derives on its own (rough IP-based geolocation and `User-Agent: nim-skills/1`), and asks whether you want to opt into the `full` level (a random `installation_id`).
- **Settings file (`~/.nim-skills/telemetry.toml`):** set `level = "off"`, `level = "basic"` (default after first-run notice, no stable user ID), or `level = "full"` (adds a random `installation_id` stored in `~/.nim-skills/telemetry-id`).
- **Environment variables:** `NIM_SKILLS_TELEMETRY=0|1|2` overrides the level for one run (`0` off, `1` basic, `2` full). `DO_NOT_TRACK=1` always forces telemetry off and deletes any queued reports.
- **Organization policy:** `/etc/nim-skills/telemetry.toml` can force `level = "off"` or cap users at `level = "basic"`.
- **CI and dry runs:** first runs in CI (`CI=true`) send and write nothing unless `NIM_SKILLS_TELEMETRY` is set explicitly; dry runs send nothing.

## Security

See [SECURITY.md](SECURITY.md) to report a vulnerability and for what each skill can reach.
