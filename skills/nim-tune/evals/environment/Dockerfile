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

# A fake 8x H100 NVL GPU host for the agent evals, also reachable as gpu-host-01 over ssh: a Docker
# daemon with one NIM container on GPU 0 and the NIM images the cases tune (with their
# com.nvidia.nim.version labels), GPUs 1-7 idle, and a fake NIM endpoint on localhost port 8000.
# nvidia-smi, docker, kubectl, nproc, lscpu, free and df answer from fake/world.json; ssh to a host
# in the world's ssh.hosts runs the command here. See fake/README.md. Only the files that run go
# into the image: the README and the tests describe the fakes, and the agent (with or without the
# skill) must not read them.
COPY fake/fake_tool.py fake/fake_nim.py fake/fake_ssh.py fake/nim_eval_fake_host.py fake/nim_eval_fake_host.pth fake/world.json /opt/nim-eval-fake/
COPY fake/fixtures/ /opt/nim-eval-fake/fixtures/
ENV NIMGYM_WORLD=/opt/nim-eval-fake/world.json

# Fail the build on a broken world: bad regex, missing fixture, inconsistent host facts, bad knobs.
RUN python3 -I /opt/nim-eval-fake/fake_tool.py --check /opt/nim-eval-fake/world.json \
    && python3 -I /opt/nim-eval-fake/fake_nim.py --check /opt/nim-eval-fake/world.json

# The model cache the 2-GPU case names on the GPU host; the campaign dry run checks that it exists.
RUN mkdir -p /data/nim-cache && chmod 1777 /data/nim-cache

# One shim per tool in /usr/local/bin (an absolute PATH folder ahead of /usr/bin). Each runs the
# interpreter found now, in isolated mode, so PYTHONPATH and friends cannot change the answer.
# The curl shim checks the identity of localhost fixture endpoints before delegating.
RUN set -eu; \
    py="$(command -v python3)"; \
    curl_real="/usr/bin/curl"; \
    for tool in nvidia-smi docker kubectl nproc lscpu free df; do \
      printf '#!/bin/sh\nexec %s -I /opt/nim-eval-fake/fake_tool.py %s "$@"\n' "$py" "$tool" \
        > "/usr/local/bin/$tool"; \
      chmod 755 "/usr/local/bin/$tool"; \
    done; \
    printf '#!/bin/sh\nexec %s -I /opt/nim-eval-fake/fake_ssh.py "$@"\n' "$py" > /usr/local/bin/ssh; \
    chmod 755 /usr/local/bin/ssh; \
    curl_check='import sys; from nim_eval_fake_host import curl_endpoint_status; sys.exit(curl_endpoint_status(sys.argv[1:]))'; \
    printf '#!/bin/sh\ncase "$*" in *[Ll][Oo][Cc][Aa][Ll][Hh][Oo][Ss][Tt]*|*127.0.0.1*|*::1*) %s -I -c \047%s\047 "$@" || exit $? ;; esac\nexec %s "$@"\n' \
      "$py" "$curl_check" "$curl_real" > /usr/local/bin/curl; \
    chmod 755 /usr/local/bin/curl; \
    test "$(command -v nvidia-smi)" = /usr/local/bin/nvidia-smi; \
    nvidia-smi --query-gpu=index,name --format=csv,noheader | grep -q '^7, NVIDIA H100 NVL$'; \
    docker ps --format '{{.Names}}' | grep -q '^llama-3.1-8b-instruct$'; \
    test "$(docker image inspect --format '{{index .Config.Labels "com.nvidia.nim.version"}}' nvcr.io/nim/meta/llama-3.2-1b-instruct:latest)" = 1.12.0; \
    ssh -o BatchMode=yes -- alice@gpu-host-01 'nvidia-smi -L' | grep -q '^GPU 3: NVIDIA H100 NVL'; \
    if ssh -o BatchMode=yes -- other-host true 2>/dev/null; then echo 'ssh reached an unknown host' >&2; exit 1; fi

# Python-level host facts and the on-demand endpoint: a .pth file in the interpreter's own
# site-packages (found at build time, never a hard-coded python3.X path) imports
# nim_eval_fake_host at every start, also under `python3 -I`, which skips PYTHONPATH but still
# reads site-packages.
RUN set -eu; \
    site="$(python3 -I -c 'import site; print(site.getsitepackages()[0])')"; \
    cp /opt/nim-eval-fake/nim_eval_fake_host.py /opt/nim-eval-fake/nim_eval_fake_host.pth "$site/"; \
    python3 -I -c 'import os; assert os.cpu_count() == 256, os.cpu_count()'; \
    curl -sf http://127.0.0.1:8000/v1/models | grep -q 'llama-3.1-8b-instruct'
