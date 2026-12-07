#!/usr/bin/env bash
# Rendered by nim-deploy for run golden. Starts one NIM container.
# NGC_API_KEY is read from your environment; its value is never written to this file.
set -euo pipefail
mkdir -p "$HOME/.cache/nim/bionemo/golden"
docker run -d \
  --name nim-test \
  --label nim-deploy.run=golden \
  --gpus '"device=5"' \
  --shm-size=16g \
  -e NGC_API_KEY \
  -v "$HOME/.cache/nim/bionemo/golden:/opt/nim/.cache" \
  -p 127.0.0.1:18090:8000 \
  --restart on-failure:3 \
  nvcr.io/nim/openfold/openfold2:2.7.0
