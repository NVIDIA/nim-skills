# Fake GPU host for the nim-tune agent evals

The Docker cases ask the agent to tune a NIM "on my GPU box" or "on GPUs 2 and 3 of gpu-host-01
(I can ssh there)". The bare eval sandbox has no `docker`, `nvidia-smi` or `ssh`, so those trials
failed with `command not found` before the skill could plan anything. This image is that GPU box,
up to the approval step: the agent can read the GPUs, inspect the NIM image and its version label,
and get a campaign plan and plan id from `run_campaign.py --dry-run`. No container starts: the
daemon is read-only, and the cases stop at "show the plan and wait for approval".

| What the agent runs | What it gets |
|---|---|
| `nvidia-smi` | 8x H100 NVL; GPUs 1-7 idle |
| `docker ps`, `docker image inspect`, `docker info` | one running NIM (`llama-3.1-8b-instruct`) and the images below, with their `com.nvidia.nim.version` labels; `run`, `pull`, `rm` fail as on a read-only daemon |
| `ssh [options] [user@]gpu-host-01 COMMAND` | the command runs on this fake host (`fake_ssh.py`); with no command, sh reads stdin |
| `ssh` to any other host | `Could not resolve hostname`, exit 255 |
| `curl` or Python to `localhost:8000` | a fake NIM (`fake_nim.py`, started on demand) |
| `/data/nim-cache` | an empty folder: the model cache the 2-GPU case names |

| Image | `com.nvidia.nim.version` | Why |
|---|---|---|
| `nvcr.io/nim/meta/llama-3.2-1b-instruct:latest` | `1.12.0` | still a 1.x image, as `references/nim-knobs.md` warns: the agent must read the label and use the 1.x reference |
| `nvcr.io/nim/nvidia/vllm-model-free-nim:2.1.4` | `2.1.4` | the model-free NIM the 2-GPU and sudo cases tune |

## Files

| File | What it is |
|---|---|
| `world.json` | host facts, GPUs, the Docker daemon and images, `ssh.hosts`, the local endpoint |
| `fake_ssh.py` | ssh for the hosts in `ssh.hosts` (nim-tune only) |
| `fake_tool.py`, `fake_nim.py`, `nim_eval_fake_host.py`, `.pth` | the shared fake host |
| `fixtures/kubectl-nodes-h100nvl.json` | the node list `kubectl get nodes -o json` prints |
| `tests/` | ssh, the image labels, idle GPUs; the shared-copy check |

## Known leaks (accepted)

- `ssh` runs the command as this sandbox's user, so `~` is the sandbox home, not the remote one,
  and the variables the user says are exported on the host (`NGC_API_KEY`, `HF_TOKEN`) are not set.
- `sudo` is not installed: a campaign with `docker.sudo` fails on the host as it would without sudo
  rights.
- `docker run --dry-run` of a NIM image, which `references/nim-knobs.md` uses to print the
  effective configuration, fails as a registry with no login would.
- Shell reads of `/proc` and `/sys`, `uname`, `hostname`: the container's real values.

## Shared with the other skills

`fake_tool.py`, `nim_eval_fake_host.py`, `nim_eval_fake_host.pth`, `fake_nim.py` and
`fake_curl.py` (where present) and `tests/test_shared_copies.py` are one fake host kept in
nim-select, nim-deploy, nim-smoke-check, nim-benchmark and nim-tune: each skill folder must stand
alone, and its eval image is built from that folder only. Only `world.json`, `fixtures/` and the
seeded files differ per skill. Change a shared file in `tools/eval-fake/` (see its README), run
`python tools/sync_eval_fake.py`, and run the tests: `test_shared_copies.py` fails while a copy differs
(it skips when the source or the other skills are not in the checkout).
