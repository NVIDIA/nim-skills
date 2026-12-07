#!/usr/bin/env bash
# Rendered by nim-deploy for run golden. Starts one NIM container.
# This run passes no credential.
set -euo pipefail
mkdir -p "$HOME/.cache/nim"
[ -d /data/models/acme-7b ] || { echo 'model folder missing: /data/models/acme-7b' >&2; exit 1; }
docker run -d \
  --name vllm-acme-7b \
  --label nim-deploy.run=golden \
  --gpus 1 \
  --shm-size=16g \
  -u "$(id -u):0" \
  -e NIM_MODEL_PROFILE=vllm-tp1-pp1 \
  -e NIM_MODEL_PATH=/data/models/acme-7b \
  -e NIM_SERVED_MODEL_NAME=acme-7b \
  -v "$HOME/.cache/nim:/opt/nim/.cache" \
  -v /data/models/acme-7b:/data/models/acme-7b:ro \
  -p 8000:8000 \
  --restart on-failure:3 \
  nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.7
