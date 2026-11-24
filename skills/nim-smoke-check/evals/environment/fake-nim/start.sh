#!/bin/sh
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
#
# Entrypoint of the nim-smoke-check eval image. It starts the skill's fake NIMs (the test kit's
# serve mode) in the background on the 127.0.0.1 ports that the evals.json questions name, then
# runs the container's command. The fakes answer from code, contact nothing and need no key.
# A fake that fails to start never stops the container: its error is in /tmp/fake-nim-PORT.log
# and the case that uses it sees an unreachable endpoint.

KIT=/opt/fake-nim/nsc_testkit.py

start_fake() {
    port=$1
    shift
    log=/tmp/fake-nim-$port.log
    if ! (true >"$log") 2>/dev/null; then
        log=/dev/null
    fi
    python3 -I -B "$KIT" serve --port "$port" "$@" </dev/null >"$log" 2>&1 &
}

start_fake 8000 --model meta/llama-3.1-8b-instruct
start_fake 8001 --model meta/llama-3.1-8b-instruct --tools no_parser
start_fake 8003 --model openai/gpt-oss-20b --reasoning always
start_fake 8005 --model acme/custom-llm-7b
start_fake 8006 --model meta/llama-3.1-8b-instruct --extra-model meta/llama-3.1-70b-instruct
start_fake 8008 --model meta/llama-3.1-8b-instruct --delay 8

if [ "$#" -eq 0 ]; then
    set -- sleep infinity
fi
exec "$@"
