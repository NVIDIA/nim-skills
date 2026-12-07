#!/usr/bin/env bash
# Rendered by nim-deploy for run golden. Starts one NIM container.
# This run passes no credential.
set -euo pipefail
mkdir -p "$HOME/.cache/nim"
[ -d /data/nim-weights ] || { echo 'weights folder missing: /data/nim-weights' >&2; exit 1; }
docker run -d \
  --name nim-test \
  --label nim-deploy.run=golden \
  --gpus '"device=3"' \
  --shm-size=16g \
  -u "$(id -u)" \
  -e NIM_ENGINE_MODEL_NAME=nvidia/Nemotron-3.5-Rerank-1B-BF16 \
  -v "$HOME/.cache/nim:/opt/cache" \
  -v /data/nim-weights:/model:ro \
  -p 127.0.0.1:18090:8000 \
  --restart on-failure:3 \
  nvcr.io/nim/nvidia/nemotron-rerank:2.5
