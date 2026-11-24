# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
#
# Eval image for nim-smoke-check: SkillEvaluator's default image, plus the skill's fake NIMs,
# which fake-nim/start.sh starts on the localhost ports that the eval questions name.
# fake-nim/nsc_testkit.py is a byte-identical copy of tests/nsc_testkit.py, because this build
# context cannot reach tests/; test_nsc_testkit.py fails when the two differ.
FROM python:3.12-slim
RUN apt-get -o Acquire::Retries=3 update \
    && apt-get -o Acquire::Retries=3 install -y --no-install-recommends \
        bash curl git jq procps ripgrep \
    && rm -rf /var/lib/apt/lists/*
RUN mkdir -p /workspace/skills /logs/agent /logs/verifier
WORKDIR /workspace
COPY fake-nim/ /opt/fake-nim/
RUN chmod 0755 /opt/fake-nim/start.sh
ENTRYPOINT ["/opt/fake-nim/start.sh"]
CMD ["sleep", "infinity"]
