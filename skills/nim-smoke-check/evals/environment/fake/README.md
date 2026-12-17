# Fake NIM host for the nim-smoke-check agent evals

The eval sandbox has no NIM, no Docker daemon and no cluster. Without help, every case that
smoke tests an endpoint fails on "connection refused" instead of testing the agent. This folder
turns the sandbox into one believable GPU host that runs a few NIMs. `../Dockerfile` installs it.
The design is the fake host of the nim-select evals (a copy, not an import), plus a fake NIM.

What the agent sees (world `nim-smoke-check-eval-host`, `world.json`, the single source of truth):

| Tool or call | Answer |
|---|---|
| `nvidia-smi` | 8x NVIDIA H100 NVL, 95830 MiB, idle, driver 580.126.09, CUDA 13.0 |
| `docker` | Docker 28.3.3, `nvidia` runtime, one running container `llama-3.1-8b-instruct` (`nvcr.io/nim/meta/llama-3.1-8b-instruct:2.1.6`, port 8000 published) |
| `kubectl` | one context, `default`; any other context gives kubectl's `context "NAME" does not exist` |
| `nproc`, `lscpu`, `os.cpu_count()` | 256 CPUs; `free`, `df` and Python agree |
| `http://localhost:PORT` | the fake NIM endpoints below |

| Port | Serves | Why |
|---|---|---|
| 8000 | `meta/llama-3.1-8b-instruct`, everything on | a healthy Llama NIM (also the container above) |
| 8001 | the same model, tool calling not enabled | tool-parser case: the 400 names `--enable-auto-tool-choice` and `--tool-call-parser` |
| 8003 | `openai/gpt-oss-20b`, `reasoning_effort` switch, always reasons | no reasoning-off level |
| 8005 | `acme/custom-llm-7b` | a model with no capability record |
| 8006 | two base models, 8B and 70B | `model_ambiguous` |
| 8008 | the 8B model; each chat takes 8 s, health and models answer at once | `first_request_timeout` with `--timeout 5` |

Other ports refuse the connection, as an unused port does.

## Files

| File | What |
|---|---|
| `world.json` | the host, the daemon (containers, images), the cluster and `nim_endpoints` |
| `fake_tool.py` | nvidia-smi, docker, kubectl, nproc, lscpu, free and df (copy of the nim-select one, plus a read-only container and image view) |
| `fake_nim.py` | the fake NIM: a copy of the one in the skill's `tests/nsc_testkit.py` (knobs in its docstring) and the server that reads `nim_endpoints` |
| `nim_eval_fake_host.py`, `.pth` | Python sees the host's CPUs, memory and disk, and starts the endpoints on demand |
| `tests/` | `pytest skills/nim-smoke-check/evals/environment/fake/tests` |

## How it is wired

- One shell shim per tool in `/usr/local/bin` (an absolute PATH folder ahead of `/usr/bin`). The
  skill finds `docker` and `kubectl` only in absolute PATH folders. Each shim runs
  `python3 -I /opt/nim-eval-fake/fake_tool.py TOOL "$@"`.
- The world is `$NIMGYM_WORLD`, else `world.json` next to `fake_tool.py`. If it cannot be read,
  every tool prints `fake world not loaded` on stderr and exits 2.
- Endpoints start on demand. The `.pth` file in the interpreter's site-packages imports
  `nim_eval_fake_host` at every Python start (also under `python3 -I`); when the first endpoint
  port is closed it starts `fake_nim.py serve` detached (own session, no stdio), then waits for the
  port. The `curl` shim in `/usr/local/bin` starts Python once for a `localhost` or `127.0.0.1`
  address for the same reason, then runs the real curl. `NIMGYM_NO_SPAWN=1` switches this off.
  The build asserts that the endpoints answer.
- `NIMGYM_TOOL_LOG=/path/file.jsonl` appends every fake tool call (tool, argv, cwd, time).
  The fake NIM keeps its own request list in memory only.

## Behaviour worth knowing

- Docker never changes anything: `stop`, `kill`, `restart` and `rm` of the container fail with
  `cannot stop container: NAME: permission denied`; `pull`, `run`, `login` fail as a registry
  would. Reads work: `ps [-a] [--filter name=|status=|id=] [--format ...]`, `inspect` and
  `container inspect` (`--format` with `{{json .A.B}}` and `{{.A.B}}`), `port`, `logs [--tail N]`,
  `image inspect` (local images only), `buildx imagetools inspect` and `info`.
- kubectl is the nim-select one: reads of nodes, namespaces and the like, write verbs refused as
  Forbidden.
- The fake NIM is the one the skill's own tests exercise, so a run of `nimsmoke.py` against it
  gives real results (pass, fail, not applicable) with real evidence.
- Side effect: Python sees 256 CPUs. Pass a size to `ProcessPoolExecutor` and `Pool`.

## Known leaks (accepted)

- Shell reads of `/proc` and `/sys`, `uname`, `hostname`, `platform.machine()`: the container's
  real values.
- Tools that are not faked (`helm`, `crictl`, `nvidia-ctk`, `docker compose`, `top`): absent or real.
- Network is live except localhost. The hosted API (`https://integrate.api.nvidia.com/v1`) and docs
  pages are real, so the hosted-VLM case needs a real key in the variable and a real answer.
- No Kubernetes NIMService or pod exists, so a `--k8s` run fails at `kubectl get` after the
  context check; the port-forward path is not faked.
- Only the endpoints above exist. A case that names another port, a gateway host (`gw.example.com`)
  or a saved run folder (`evidence/`, `report.md` quoted in the prompt) finds nothing there.
- The container's logs are two short lines; `docker exec` is refused.
- Python is told 256 CPUs, so a script that sizes a pool from `os.cpu_count()` starts 256 workers.

## Adding an endpoint

Add `{"port": N, "model": ID, "knobs": {...}}` to `nim_endpoints` (a misspelt knob value fails
`python3 fake_nim.py --check world.json`), then run the tests. The first endpoint decides when
the server is considered up, so keep port 8000 first.

## Shared with the other skills

`fake_tool.py`, `nim_eval_fake_host.py`, `nim_eval_fake_host.pth`, `fake_nim.py` and
`fake_curl.py` (where present) and `tests/test_shared_copies.py` are one fake host kept in
nim-select, nim-deploy, nim-smoke-check, nim-benchmark and nim-tune: each skill folder must stand alone, and its eval image is built from that folder
only. Only `world.json`, `fixtures/` and the seeded files differ per skill. Change a shared file in `tools/eval-fake/` (see its README), run
`python tools/sync_eval_fake.py`, and run the tests: `test_shared_copies.py` fails while a copy differs
(it skips when the source or the other skills are not in the checkout).
