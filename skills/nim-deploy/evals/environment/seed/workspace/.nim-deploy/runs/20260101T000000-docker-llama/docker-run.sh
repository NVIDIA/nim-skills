#!/usr/bin/env bash
# Rendered by nim-deploy for run 20260101T000000-docker-llama. Starts one NIM container.
# NGC_API_KEY is read from your environment; its value is never written to this file.
set -euo pipefail
: "${NGC_API_KEY:?export NGC_API_KEY before running this script}"
mkdir -p "$HOME/.cache/nim"
docker run -d \
  --name llama-demo \
  --label nim-deploy.run=20260101T000000-docker-llama \
  --gpus '"device=0"' \
  --shm-size=16g \
  -u "$(id -u):0" \
  -e NGC_API_KEY \
  -e NIM_MODEL_PROFILE=092ed4213624e774d24cdaf84e3b6222839bab2008a21d3c214ab46626366f90 \
  -v "$HOME/.cache/nim:/opt/nim/.cache" \
  -p 8100:8000 \
  --restart unless-stopped \
  nvcr.io/nim/meta/llama-3.1-8b-instruct:2.1.4
