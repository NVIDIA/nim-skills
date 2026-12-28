# Hugging Face fixtures

Reduced records of public Hugging Face model repositories, used by the offline tests of
`nimselect.py model-free` (the estimate and the Hub reader). Recorded on 2026-12-07 from the public Hub
API without a token, then cut down by a small script to the fields the estimator reads:

- `ORG__NAME.info.json`: the model record (`/api/models/ORG/NAME?blobs=true`) reduced to `id`, `sha`,
  `gated`, the `siblings` that are weight files, Python files, `config.json` or an index (name and size
  only), and `safetensors.parameters` and `total`. No model card, tags, description, author, dates, user
  ids or download counts.
- `ORG__NAME.config.json`: `config.json` reduced to the numeric and structural fields of the model
  (layer, head, hidden, vocabulary and feed-forward sizes, context length, rope scaling, expert counts,
  sliding-window and hybrid layer patterns, the quantization method and its group and block sizes, the
  data type) and the names of the keys that say a vision or audio tower or custom code exists (their
  values are emptied). No strings that name tokenizers, files or people. A repository whose
  `config.json` needs an account has no `.config.json` here: the tests serve a 401 for it.

No weights, no code and no model card text is stored. Each repository is under its own license, which
stays with the repository; the facts here are file sizes and architecture numbers.

| repository | revision | license of the repository |
|---|---|---|
| `deepseek-ai/DeepSeek-V2-Lite` | `604d5664dddd88a0433dbae533b7fe9472482de0` | other (deepseek) |
| `deepseek-ai/DeepSeek-V3` | `e815299b0bcbac849fa540c768ef21845365c9eb` | not stated in the record read; see the repository |
| `ibm-granite/granite-4.0-h-small` | `b8c0982bab7fde4eb48110f5a069527c008fab39` | apache-2.0 |
| `meta-llama/Llama-3.1-8B-Instruct` | `0e9e39f249a16976918f6564b8830bc894c89659` | llama3.1 (gated: the model record is public, config.json is not) |
| `mistralai/Mistral-7B-v0.1` | `27d67f1b5f57dc0953326b2601d68371d40ea8da` | apache-2.0 |
| `mistralai/Mixtral-8x7B-v0.1` | `fc7ac94680e38d7348cfa806e51218e6273104b0` | apache-2.0 |
| `NousResearch/Meta-Llama-3.1-8B-Instruct` | `d10aef7999a2b5ba950ab3974312feeedbfe0b77` | llama3.1 |
| `nvidia/Llama-3.1-8B-Instruct-FP8` | `42d9515ebd69eea3a87351d079c671c3c5ff0a31` | llama3.1 |
| `nvidia/Llama-3.1-8B-Instruct-NVFP4` | `bdb54e24298451af785c0ac63c1b485e9b7400a2` | other (nvidia-open-model-license) |
| `nvidia/Llama-3.3-70B-Instruct-FP8` | `fde04ee76a27704c88f569542ef023b57d4d0362` | not stated in the record read; see the repository |
| `nvidia/Llama-3.3-70B-Instruct-NVFP4` | `f792b707002f2c613e0729c6b37bbcedc4efa94e` | llama3.3 |
| `nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B-BF16` | `bf77c3174f68ad409e1c2aa60daeb46e32d1c606` | other (nvidia-nemotron-open-model-license) |
| `openai/gpt-oss-120b` | `b5c939de8f754692c1647ca79fbf85e8c1e70f8a` | apache-2.0 |
| `openai/gpt-oss-20b` | `6cee5e81ee83917806bbde320786a8fb61efebee` | apache-2.0 |
| `Qwen/Qwen2.5-VL-7B-Instruct` | `cc594898137f460bfe9f0759e9844b3ce807cfb5` | apache-2.0 |
| `Qwen/Qwen3-0.6B` | `c1899de289a04d12100db370d81485cdf75e47ca` | apache-2.0 |
| `Qwen/Qwen3-235B-A22B-FP8` | `39eb2b067ea6b8e3e1dd97d3cd0c7ffeaf3e1a35` | apache-2.0 |
| `Qwen/Qwen3-30B-A3B` | `ad44e777bcd18fa416d9da3bd8f70d33ebb85d39` | apache-2.0 |
| `Qwen/Qwen3-32B-AWQ` | `0499c3ac83fdef8810b907a23894ba91e95eddd8` | apache-2.0 |
| `Qwen/Qwen3-32B-FP8` | `aa55da1ecc13d006e8b8e4f54579b1ea8c3db2df` | apache-2.0 |
| `Qwen/Qwen3-8B` | `b968826d9c46dd6066d109eabc6255188de91218` | apache-2.0 |
| `Qwen/Qwen3-Next-80B-A3B-Instruct` | `9c7f2fbe84465e40164a94cc16cd30b6999b0cc7` | apache-2.0 |
| `TheBloke/Llama-2-7B-GPTQ` | `60b5c75d47a7d925782e74d16b6686cf0abbd052` | llama2 |
| `unsloth/gemma-3-27b-it` | `7a5a3053dbd5d1d58e48159e87b9df2fc545a49a` | gemma |
| `unsloth/Llama-3.3-70B-Instruct` | `99cd0d2c829e92a67c844f9144c2509632e5c87f` | llama3.3 |

The NGC fixtures of the model-free repositories (`../ngc/repo-*model-free-nim.json`,
`../ngc/images-*model-free-nim.json`) are the public repository records and image lists of NGC,
recorded on 2026-12-07 and cut down to the fields `nimselect.py` reads: name, display name, labels,
tags, the latest tag and its CPU architectures, and per tag the digest, the CPU architectures and the
size in bytes. The 10-digit numbers in them are image sizes in bytes.
