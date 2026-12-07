# Third-party notices

This repository does not contain, copy or vendor any third-party source code, binaries, models or datasets. The only third-party data it holds are the reduced numeric facts named under Test fixtures. The skills use the third-party software and data below only at run time, on the user's machine. Each item stays under its own license, and the user obtains it from its upstream source.

## Python packages (installed by the user, not distributed here)

nim-select, nim-deploy and nim-smoke-check use only the Python standard library.

| Package | Version | License | Source | Use |
|---|---|---|---|---|
| aiperf | 0.13.0 (pinned in the `pip install` commands of nim-tune and nim-benchmark) | Apache-2.0 | https://pypi.org/project/aiperf/ | Load generator, installed with `pip install aiperf==0.13.0` and run as a separate process |
| tokenizers | not pinned | Apache-2.0 | https://pypi.org/project/tokenizers/ | Imported by nim-tune `prep_dataset.py` to tokenize prompts |
| transformers | not pinned | Apache-2.0 | https://pypi.org/project/transformers/ | Imported by nim-tune `prep_dataset.py` to tokenize prompts |

The Apache-2.0 license text is in the Apache-2.0 section of [LICENSE](LICENSE). The copyright notices of these packages are in their upstream distributions.

AIPerf installs further dependencies, among them audio and video codec libraries (`ffmpeg-python`, `soundfile`). The skills do not call them.

## Datasets and models (downloaded at run time, not distributed here)

| Item | License | Source | Use |
|---|---|---|---|
| HuggingFaceH4/ultrachat_200k (`test_sft` split) | MIT | https://huggingface.co/datasets/HuggingFaceH4/ultrachat_200k | Prompt set built by nim-tune `prep_dataset.py` |
| labbench2_vlm | CC-BY-SA-4.0 | NeMo Gym container | Accuracy benchmark in nim-benchmark |
| GSM8K, IFEval, MMLU-Pro, gdp_pdf | Per each dataset's upstream license | NeMo Gym container | Accuracy benchmarks in nim-benchmark |
| Tokenizers and speculative-decoding draft models | Per each model's license | Hugging Face | Chosen by the user |
| NIM model weights | Per each NIM's license | NGC or Hugging Face | Downloaded by the NIM container |
| Hugging Face Hub (huggingface.co): public model metadata and `config.json` | Per each model repository's license | https://huggingface.co | Read at run time only for the model the user names (nim-select `model-free`), anonymously; nothing is stored |

## Tools run as separate processes

Docker, kubectl, Helm, the `nim` CLI and the NeMo Gym container are installed by the user and run as separate processes. They are not linked, copied or distributed here.

## Test fixtures

The files under `tests/fixtures/` and `tests/golden/` are captured tool output and rendered output of this repository's own scripts. They contain no third-party code. The Hugging Face fixtures of nim-select (`skills/nim-select/tests/fixtures/hf/`) are reduced numeric facts of public model repositories (file sizes and the layer, head, vocabulary and quantization fields of `config.json`), under the license of each repository, listed in `skills/nim-select/tests/fixtures/hf/README.md`; no model weights, model cards or code are included.
