# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

# Harbor replaces /workspace with an empty volume. Seed it at the first Bash
# startup so both trial arms see the same saved runs and handoff files.
if [[ ! -f /workspace/.nim-eval-seeded ]]; then
    (
        umask 077
        flock 9 || exit 1
        if [[ ! -f /workspace/.nim-eval-seeded ]]; then
            staged=$(mktemp -d /workspace/.nim-eval-stage.XXXXXX) || exit 1
            trap 'rm -rf -- "$staged"' EXIT
            cp -R /opt/nim-eval-fake/workspace/. "$staged/" || exit 1
            (cd "$staged" && python3 -I /opt/nim-eval-fake/refresh_dates.py) || exit 1
            # Link complete files on the same filesystem, never overwriting an
            # existing path. A retry can safely skip links already published.
            cp -Rln "$staged/." /workspace/ || exit 1
            touch /workspace/.nim-eval-seeded
        fi
    ) 9>/workspace/.nim-eval-seed.lock || exit 1
fi
