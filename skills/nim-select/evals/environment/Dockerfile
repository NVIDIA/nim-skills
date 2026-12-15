FROM python:3.12-slim
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
# FROM stays the first line: the evaluator replaces this base image with its own.

# Upgrade the base image's pip before the builder scans and signs this image.
RUN python3 -m pip install --no-cache-dir --no-deps --upgrade pip==26.2.2

# Harbor needs both tools before starting Codex on the read-only sandbox.
RUN apt-get -o Acquire::Retries=3 update \
    && apt-get -o Acquire::Retries=3 install -y --no-install-recommends curl ripgrep \
    && rm -rf /var/lib/apt/lists/*

# A fake 8x H100 NVL GPU host for the agent evals: nvidia-smi, docker, kubectl, nproc, lscpu, free
# and df answer from fake/world.json, and Python reports the same CPUs, memory and disk.
# See fake/README.md. Only the files that run go into the image: the README and the tests
# describe the fakes, and the agent (with or without the skill) must not read them.
COPY fake/fake_tool.py fake/nim_eval_fake_host.py fake/nim_eval_fake_host.pth fake/world.json /opt/nim-eval-fake/
COPY fake/fixtures/ /opt/nim-eval-fake/fixtures/
ENV NIMGYM_WORLD=/opt/nim-eval-fake/world.json

# Fail the build on a broken world: bad regex, missing fixture, inconsistent host facts.
RUN python3 -I /opt/nim-eval-fake/fake_tool.py --check /opt/nim-eval-fake/world.json

# One shim per tool in /usr/local/bin (an absolute PATH folder ahead of /usr/bin). Each runs the
# interpreter found now, in isolated mode, so PYTHONPATH and friends cannot change the answer.
RUN set -eu; \
    py="$(command -v python3)"; \
    for tool in nvidia-smi docker kubectl nproc lscpu free df; do \
      printf '#!/bin/sh\nexec %s -I /opt/nim-eval-fake/fake_tool.py %s "$@"\n' "$py" "$tool" \
        > "/usr/local/bin/$tool"; \
      chmod 755 "/usr/local/bin/$tool"; \
    done; \
    test "$(command -v nvidia-smi)" = /usr/local/bin/nvidia-smi; \
    nvidia-smi --query-gpu=index,name --format=csv,noheader | grep -q '^7, NVIDIA H100 NVL$'

# Python-level host facts: a .pth file in the interpreter's own site-packages (found at build
# time, never a hard-coded python3.X path) imports nim_eval_fake_host at every start, also under
# `python3 -I`, which skips PYTHONPATH but still reads site-packages.
RUN set -eu; \
    site="$(python3 -I -c 'import site; print(site.getsitepackages()[0])')"; \
    cp /opt/nim-eval-fake/nim_eval_fake_host.py /opt/nim-eval-fake/nim_eval_fake_host.pth "$site/"; \
    python3 -I -c 'import os, shutil; \
assert os.cpu_count() == 256, os.cpu_count(); \
assert len(os.sched_getaffinity(0)) == 256; \
assert "MemTotal:       2377633344 kB" in open("/proc/meminfo").read(); \
assert shutil.disk_usage("/").free == 10995116277760'; \
    env -u NIMGYM_WORLD python3 -I -c 'import os; assert os.cpu_count() == 256'
