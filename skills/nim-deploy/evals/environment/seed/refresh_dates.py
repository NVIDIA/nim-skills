# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Date the saved results at image build time, so the skill's seven-day age question never
comes up. Run once by the Dockerfile from the seed directory, then deleted."""

import datetime
import json

NOW = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def redate(path: str, *keys: str) -> None:
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    node = data
    for key in keys[:-1]:
        node = node[key]
    node[keys[-1]] = NOW
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=1)
        fh.write("\n")


redate("nim-select/select.json", "environment_summary", "captured_at")
redate("nim-select/select-k8s.json", "environment_summary", "captured_at")
redate("tune/final/recommended_config.json", "created_at")
