#!/usr/bin/env bash
# Rendered by nim-deploy for run golden. Starts one NIM container.
# NGC_API_KEY is read from your environment; its value is never written to this file.
set -euo pipefail
: "${NGC_API_KEY:?export NGC_API_KEY before running this script}"
mkdir -p "$HOME/.cache/nim/bionemo/golden"
[ -d /data/boltz-out ] || { echo 'output folder missing: /data/boltz-out' >&2; exit 1; }
docker run -d \
  --name nim-test \
  --label nim-deploy.run=golden \
  --gpus '"device=5"' \
  --shm-size=16g \
  -e NGC_API_KEY \
  -e NIM_OUTPUT_PATH=/opt/nim/output \
  -v "$HOME/.cache/nim/bionemo/golden:/opt/nim/.cache" \
  -v /data/boltz-out:/opt/nim/output:rw \
  -p 127.0.0.1:18090:8000 \
  --restart on-failure:3 \
  nvcr.io/nim/mit/boltz2:1.10.0
