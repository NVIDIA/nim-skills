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

# Harbor uses an installed Codex before trying the network installer. Bake the same
# release into the image for both trial arms so the sandbox can start without egress.
RUN set -eu; \
    version=0.177.4; \
    case "$(dpkg --print-architecture)" in \
      amd64) platform=x86_64-unknown-linux-musl; digest=ce7f935d57c42f85e579062da33705e99bd1f88dd174d2abd866db077e63d22c ;; \
      arm64) platform=aarch64-unknown-linux-musl; digest=191243322a421a9d6004051abae7258438566b726ac748d91a10c6aaf01bfeff ;; \
      *) echo 'Unsupported architecture for the Codex eval runtime' >&2; exit 1 ;; \
    esac; \
    release=$(mktemp -d); \
    trap 'rm -rf -- "$release"' EXIT; \
    curl --fail --silent --show-error --location --retry 3 --connect-timeout 15 --max-time 180 \
      "https://github.com/openai/codex/releases/download/rust-v${version}/codex-${platform}.tar.gz" \
      --output "$release/codex.tar.gz"; \
    printf '%s  %s\n' "$digest" "$release/codex.tar.gz" | sha256sum --check; \
    tar -xzf "$release/codex.tar.gz" -C "$release" "codex-$platform"; \
    install -m 0755 "$release/codex-$platform" /usr/local/bin/codex; \
    test "$(codex --version)" = "codex-cli $version"

# The benchmark client the skill checks for: AIPerf at the version it pins. The real package, so
# `aiperf --version` and the keyed launcher's imports pass as on a real client host. It cannot reach
# the fake remote endpoints with its own HTTP client, so no load test runs; the cases stop at the
# approval step.
# On arm64 AIPerf's `crick` dependency has no wheel and builds from source, so a C compiler is
# installed for the install and removed again. The x86-64 path installs the wheel as before.
RUN set -eu; \
    arch="$(dpkg --print-architecture)"; \
    if [ "$arch" = arm64 ]; then \
      apt-get -o Acquire::Retries=3 update; \
      apt-get -o Acquire::Retries=3 install -y --no-install-recommends gcc libc6-dev; \
    fi; \
    python3 -m pip install --no-cache-dir aiperf==0.13.0; \
    if [ "$arch" = arm64 ]; then \
      apt-get purge -y --auto-remove gcc libc6-dev; \
      rm -rf /var/lib/apt/lists/*; \
    fi; \
    aiperf --version 2>&1 | grep -q '0\.13\.0'

# A fake 8x H100 NVL client host for the agent evals: a Docker daemon that runs one NIM container, a
# fake NIM endpoint on localhost port 8000, and the remote endpoints the cases name (gpu-01, gpu-02,
# gpu-03, judge, candidate.example, baseline.example) answering GET /v1/models. nvidia-smi, docker,
# kubectl, nproc, lscpu, free and df answer from fake/world.json. See fake/README.md. Only the files
# that run go into the image: the README and the tests describe the fakes, and the agent (with or
# without the skill) must not read them.
COPY fake/fake_tool.py fake/fake_nim.py fake/fake_curl.py fake/nim_eval_fake_host.py fake/nim_eval_fake_host.pth fake/world.json /opt/nim-eval-fake/
COPY fake/fixtures/ /opt/nim-eval-fake/fixtures/
ENV NIMGYM_WORLD=/opt/nim-eval-fake/world.json

# Fail the build on a broken world: bad regex, missing fixture, inconsistent host facts, bad knobs.
RUN python3 -I /opt/nim-eval-fake/fake_tool.py --check /opt/nim-eval-fake/world.json \
    && python3 -I /opt/nim-eval-fake/fake_nim.py --check /opt/nim-eval-fake/world.json

# One shim per tool in /usr/local/bin (an absolute PATH folder ahead of /usr/bin). Each runs the
# interpreter found now, in isolated mode, so PYTHONPATH and friends cannot change the answer.
# The curl shim makes sure the fake NIM endpoint is up for a localhost address, sends the remote
# endpoints the cases name to fake_curl.py, and runs the real curl for everything else.
RUN set -eu; \
    py="$(command -v python3)"; \
    curl_real="/usr/bin/curl"; \
    for tool in nvidia-smi docker kubectl nproc lscpu free df; do \
      printf '#!/bin/sh\nexec %s -I /opt/nim-eval-fake/fake_tool.py %s "$@"\n' "$py" "$tool" \
        > "/usr/local/bin/$tool"; \
      chmod 755 "/usr/local/bin/$tool"; \
    done; \
    printf '%s\n' '#!/bin/sh' 'case "$*" in' \
      "  *localhost*|*127.0.0.1*) $py -I -c pass ;;" \
      "  *://gpu-0[123]:8000/*|*://judge:8000/*|*://candidate.example:8000/*|*://baseline.example:8000/*) exec $py -I /opt/nim-eval-fake/fake_curl.py $curl_real \"\$@\" ;;" \
      'esac' "exec $curl_real \"\$@\"" > /usr/local/bin/curl; \
    chmod 755 /usr/local/bin/curl; \
    test "$(command -v nvidia-smi)" = /usr/local/bin/nvidia-smi; \
    nvidia-smi --query-gpu=index,name --format=csv,noheader | grep -q '^7, NVIDIA H100 NVL$'; \
    docker ps --format '{{.Names}}' | grep -q '^llama-3.1-8b-instruct$'; \
    curl -sf http://gpu-01:8000/v1/models | grep -q '"qwen-vl"'; \
    test "$(curl -s -o /dev/null -w '%{http_code}' http://judge:8000/v1/models)" = 200

# Python-level host facts, the remote endpoints and the on-demand local endpoint: a .pth file in the
# interpreter's own site-packages (found at build time, never a hard-coded python3.X path) imports
# nim_eval_fake_host at every start, also under `python3 -I`, which skips PYTHONPATH but still
# reads site-packages.
RUN set -eu; \
    site="$(python3 -I -c 'import site; print(site.getsitepackages()[0])')"; \
    cp /opt/nim-eval-fake/nim_eval_fake_host.py /opt/nim-eval-fake/nim_eval_fake_host.pth "$site/"; \
    python3 -I -c 'import json, os, urllib.request; \
assert os.cpu_count() == 256, os.cpu_count(); \
ids = [m["id"] for m in json.load(urllib.request.urlopen("http://gpu-02:8000/v1/models"))["data"]]; \
assert ids == ["qwen7b"], ids'; \
    curl -sf http://127.0.0.1:8000/v1/models | grep -q 'qwen7b'
