#!/usr/bin/env bash
# Rendered by nim-deploy for run golden. Starts one NIM container.
# NGC_API_KEY is read from your environment; its value is never written to this file.
set -euo pipefail
: "${NGC_API_KEY:?export NGC_API_KEY before running this script}"
mkdir -p "$HOME/.cache/nim"
docker run -d \
  --name nim-test \
  --label nim-deploy.run=golden \
  --gpus '"device=3"' \
  --shm-size=16g \
  -u "$(id -u):0" \
  -e NGC_API_KEY \
  -e NIM_MODEL_PROFILE=789c4f4841658860f276d310c6b405d5b11371df795aa8f2adbcf6050fe692a0 \
  -v "$HOME/.cache/nim:/opt/nim/.cache" \
  -p 127.0.0.1:18090:8000 \
  --restart on-failure:3 \
  nvcr.io/nim/nvidia/llama-nemotron-embed-300m-v2:1.13.0
