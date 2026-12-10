# Contributing to nim-skills

Thank you for your interest in contributing to nim-skills, the agent skills for NVIDIA NIM (select, deploy, tune and benchmark a NIM).

## How to contribute

1. Fork the repository and create a branch from `main`.
2. Make your change. Each skill lives under `skills/<skill-name>/` with its `SKILL.md`, `references/` and `scripts/`.
3. Run the tests for every skill you touched. Developer tests and fixtures for `nim-select` and `nim-tune` live in `tests/<skill-name>/`, outside the installable skill. The other skills keep their tests under `skills/<skill-name>/tests/`.
4. Sign off every commit (see [Signing Your Work](#signing-your-work)).
5. Open a [pull request](../../pulls) that describes the change and why it is needed.

For bugs, feature requests and questions, open an [issue](../../issues). Report security vulnerabilities as described in [SECURITY.md](SECURITY.md), not through a public issue.

## License

By contributing, you agree that your contribution is licensed under the terms in [LICENSE](LICENSE):

- Code-only files (scripts, tests, tooling) are licensed under Apache-2.0. Every code file carries this header, immediately after the shebang line where there is one:

  ```
  # SPDX-FileCopyrightText: Copyright (c) <year> NVIDIA CORPORATION & AFFILIATES. All rights reserved.
  # SPDX-License-Identifier: Apache-2.0
  ```

- Documentation and skill files (`SKILL.md`, `references/`) are licensed under CC-BY-4.0 AND Apache-2.0. They need no per-file header.

No other licensing options are currently supported. If you cannot license your contribution under these terms, please open an issue before submitting it.

Do not copy third-party code or data into this repository. If a change adds a new dependency, list it, with its license, in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

## Signing Your Work

* We require that all contributors "sign-off" on their commits. This certifies that the contribution is your original work, or you have rights to submit it under the same license, or a compatible license.

  * Any contribution which contains commits that are not Signed-Off will not be accepted.

* To sign off on a commit you simply use the `--signoff` (or `-s`) option when committing your changes:

  ```bash
  git commit -s -m "Add cool feature."
  ```

  This will append the following to your commit message:

  ```
  Signed-off-by: Your Name <your@email.com>
  ```

* If you forgot to sign off on earlier commits, retroactively sign all commits in your branch with:

  ```bash
  git rebase --signoff origin/main && git push --force-with-lease
  ```

* Full text of the DCO (https://developercertificate.org/):

  ```
  Developer Certificate of Origin
  Version 1.1

  Copyright (C) 2004, 2006 The Linux Foundation and its contributors.

  Everyone is permitted to copy and distribute verbatim copies of this
  license document, but changing it is not allowed.


  Developer's Certificate of Origin 1.1

  By making a contribution to this project, I certify that:

  (a) The contribution was created in whole or in part by me and I
      have the right to submit it under the open source license
      indicated in the file; or

  (b) The contribution is based upon previous work that, to the best
      of my knowledge, is covered under an appropriate open source
      license and I have the right under that license to submit that
      work with modifications, whether created in whole or in part
      by me, under the same open source license (unless I am
      permitted to submit under a different license), as indicated
      in the file; or

  (c) The contribution was provided directly to me by some other
      person who certified (a), (b) or (c) and I have not modified
      it.

  (d) I understand and agree that this project and the contribution
      are public and that a record of the contribution (including all
      personal information I submit with it, including my sign-off) is
      maintained indefinitely and may be redistributed consistent with
      this project or the open source license(s) involved.
  ```
