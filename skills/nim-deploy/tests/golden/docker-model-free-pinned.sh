#!/usr/bin/env bash
# Rendered by nim-deploy for run golden. Starts one NIM container.
# This run passes no credential.
set -euo pipefail
mkdir -p "$HOME/.cache/nim"
docker run -d \
  --name vllm-qwen-qwen3-8b \
  --label nim-deploy.run=golden \
  --gpus '"device=0,1"' \
  --shm-size=16g \
  -u "$(id -u):0" \
  -e NIM_MODEL_PROFILE=vllm-tp2-pp1 \
  -e NIM_MODEL_PATH=hf://Qwen/Qwen3-8B \
  -e NIM_SERVED_MODEL_NAME=Qwen/Qwen3-8B \
  -v "$HOME/.cache/nim:/opt/nim/.cache" \
  -p 8000:8000 \
  --restart on-failure:3 \
  nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.7 \
  --max-model-len \
  16384
