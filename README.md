# nim-skills

Agent skills for NVIDIA NIM, in `.agents/skills/`. They help you select a NIM for your environment, deploy it, smoke-check it, tune its performance and benchmark it.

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

## Security

See [SECURITY.md](SECURITY.md) to report a vulnerability and for what each skill can reach.

Pull requests are reviewed automatically by CodeRabbit (see `.coderabbit.yaml`).
