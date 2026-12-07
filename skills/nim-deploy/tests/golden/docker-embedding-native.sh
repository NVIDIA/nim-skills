#!/usr/bin/env bash
# Rendered by nim-deploy for run golden. Starts one NIM container.
# HF_TOKEN or NGC_API_KEY is read from your environment (the first one set is passed); no value is written here.
# NGC_API_KEY alone also sets NIM_ENGINE_MODEL_DOWNLOAD_PROVIDER=ngc, so the weights come from NGC.
set -euo pipefail
KEY_ARGS=()
found=""
for key in HF_TOKEN NGC_API_KEY; do if [ -n "${!key:-}" ]; then KEY_ARGS+=(-e "$key"); [ "$key" != NGC_API_KEY ] || KEY_ARGS+=(-e NIM_ENGINE_MODEL_DOWNLOAD_PROVIDER=ngc); found=1; break; fi; done
[ -n "$found" ] || { echo "export one of: HF_TOKEN NGC_API_KEY" >&2; exit 1; }
mkdir -p "$HOME/.cache/nim"
docker run -d \
  --name nim-test \
  --label nim-deploy.run=golden \
  --gpus '"device=3"' \
  --shm-size=16g \
  -u "$(id -u)" \
  -e NIM_ENGINE_MODEL_NAME=nvidia/Nemotron-3.5-Embed-1B-BF16 \
  -e NIM_ENGINE_PRECISION=fp16 \
  "${KEY_ARGS[@]}" \
  -v "$HOME/.cache/nim:/opt/cache" \
  -p 127.0.0.1:18090:8000 \
  --restart on-failure:3 \
  nvcr.io/nim/nvidia/nemotron-embed:2.5
