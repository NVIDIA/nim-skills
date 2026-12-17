# Model-free goldens

The whole `select.json` that `nimselect.py model-free` writes for four requests on the 8 x H100 NVL
host of `../env-host.json`, from the recorded answers of NGC and Hugging Face in `../ngc` and `../hf`:

| file | request |
|---|---|
| `select-hf-qwen3-0.6b.json` | `model-free hf://Qwen/Qwen3-0.6B`: vLLM, profile `vllm-tp1-pp1`, one GPU |
| `select-local-acme-7b.json` | `model-free /data/models/acme-7b` with the folder read faked to the file sizes and `config.json` of a recorded repository |
| `select-ngc-llama-ft.json` | `model-free ngc://acme/team/llama-ft:v2 --tensor-parallel-size 2`: not sized, `unknown`, `NGC_API_KEY` by name |
| `select-sglang-qwen3-0.6b.json` | `model-free hf://Qwen/Qwen3-0.6B --engine sglang`: mode `args`, no profile name, `tunable` false |

`tests/test_modelfree.py::test_goldens_are_regenerated_from_recorded_answers` rebuilds each file and
compares it byte for byte, so a change of the hand-off shows there first. nim-deploy keeps byte-equal
copies (`select-model-free-hf.json`, `-local.json`, `-ngc.json`, `-sglang.json`); the equality tests
skip when that skill is not installed. `../env-host.json` is the same file as nim-deploy's.
