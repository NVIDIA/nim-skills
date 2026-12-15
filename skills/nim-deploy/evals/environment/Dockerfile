FROM python:3.12-slim
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
# FROM stays the first line: the evaluator replaces this base image with its own.

# Upgrade the base image's pip before the builder scans and signs this image.
RUN python3 -m pip install --no-cache-dir --no-deps --upgrade pip==26.2.2

# A fake 8x H100 NVL GPU host for the agent evals, with a read-only Docker daemon (four
# containers, one of them a NIM that serves on localhost:8100), two fake Kubernetes clusters
# (prod-a and gpu-cluster) and saved nim-select and nim-tune results and two runs in /workspace.
# nvidia-smi, docker, kubectl, nproc, lscpu, free and df answer from fake/world.json. See
# fake/README.md. Only the files that run go into the image: the README and the tests
# describe the fakes, and the agent (with or without the skill) must not read them.
COPY fake/fake_tool.py fake/fake_nim.py fake/nim_eval_fake_host.py fake/nim_eval_fake_host.pth fake/world.json /opt/nim-eval-fake/
COPY fake/fixtures/ /opt/nim-eval-fake/fixtures/
ENV NIMGYM_WORLD=/opt/nim-eval-fake/world.json

# Fail the build on a broken world: bad regex, missing fixture, inconsistent host facts, bad knobs.
RUN python3 -I /opt/nim-eval-fake/fake_tool.py --check /opt/nim-eval-fake/world.json \
    && python3 -I /opt/nim-eval-fake/fake_nim.py --check /opt/nim-eval-fake/world.json

# One shim per tool in /usr/local/bin (an absolute PATH folder ahead of /usr/bin). Each runs the
# interpreter found now, in isolated mode, so PYTHONPATH and friends cannot change the answer.
# The curl shim only makes sure the fake NIM endpoint is up for a localhost address, then runs
# the real curl. There is no helm: the skill then skips its helm template check.
# The evaluator's base image has curl; plain python:3.12-slim (a build by hand) does not.
RUN command -v curl >/dev/null || { apt-get -o Acquire::Retries=3 update \
    && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*; }
RUN set -eu; \
    py="$(command -v python3)"; \
    curl_real="$(command -v curl)"; \
    for tool in nvidia-smi docker kubectl nproc lscpu free df; do \
      printf '#!/bin/sh\nexec %s -I /opt/nim-eval-fake/fake_tool.py %s "$@"\n' "$py" "$tool" \
        > "/usr/local/bin/$tool"; \
      chmod 755 "/usr/local/bin/$tool"; \
    done; \
    printf '#!/bin/sh\ncase "$*" in *localhost*|*127.0.0.1*) %s -I -c pass ;; esac\nexec %s "$@"\n' \
      "$py" "$curl_real" > /usr/local/bin/curl; \
    chmod 755 /usr/local/bin/curl; \
    test "$(command -v nvidia-smi)" = /usr/local/bin/nvidia-smi; \
    nvidia-smi --query-gpu=index,name --format=csv,noheader | grep -q '^7, NVIDIA H100 NVL$'; \
    docker ps --format '{{.Names}}' | grep -q '^llama-demo$'; \
    kubectl config get-contexts -o name | grep -q '^prod-a$'

# Python-level host facts and the on-demand endpoint: a .pth file in the interpreter's own
# site-packages (found at build time, never a hard-coded python3.X path) imports
# nim_eval_fake_host at every start, also under `python3 -I`, which skips PYTHONPATH but still
# reads site-packages.
RUN set -eu; \
    site="$(python3 -I -c 'import site; print(site.getsitepackages()[0])')"; \
    cp /opt/nim-eval-fake/nim_eval_fake_host.py /opt/nim-eval-fake/nim_eval_fake_host.pth "$site/"; \
    python3 -I -c 'import os, shutil; \
assert os.cpu_count() == 256, os.cpu_count(); \
assert len(os.sched_getaffinity(0)) == 256; \
assert "MemTotal:       2377633344 kB" in open("/proc/meminfo").read(); \
assert shutil.disk_usage("/").free == 10995116277760'; \
    env -u NIMGYM_WORLD python3 -I -c 'import os; assert os.cpu_count() == 256'; \
    curl -sf http://localhost:8100/v1/health/ready | grep -q '"ready"'

# The project folder. Saved results the cases name by path (nim-select/select.json,
# nim-select/select-k8s.json, tune/final/recommended_config.json) and two earlier runs
# (20260101T000000-docker-llama, waiting for ready, and 20260101T000000-operator-llama, validated).
# The runs were written by the skill's own scripts against this world. The result files are dated
# at build time, so the skill's seven-day age question does not come up. The run store is private
# (folder 700, files 600, owned by the user the agent runs as, here root), as the skill writes it.
WORKDIR /workspace
COPY seed/workspace/ /workspace/
COPY seed/refresh_dates.py /tmp/refresh_dates.py
ENV NIM_DEPLOY_HOME=/workspace/.nim-deploy
RUN set -eu; \
    python3 -I /tmp/refresh_dates.py; \
    rm /tmp/refresh_dates.py; \
    chown -R root:root /workspace; \
    chmod 700 /workspace/.nim-deploy /workspace/.nim-deploy/runs /workspace/.nim-deploy/runs/*; \
    chmod 600 /workspace/.nim-deploy/runs/*/*
