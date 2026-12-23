# Fake GPU host and clusters for the nim-deploy agent evals

The eval sandbox has no GPU, no Docker daemon and no cluster. Without help, every case that
renders, validates or checks a deployment fails on "docker not found" or "kubectl not found"
instead of testing the agent. This folder turns the sandbox into one believable GPU host with two
clusters and a project folder. `../Dockerfile` installs it. The design is the fake host of the
nim-select evals (a copy, not an import), plus a read-only Docker daemon that has containers,
fake Kubernetes clusters, one NIM endpoint and seeded results and runs.

What the agent sees (world `nim-deploy-eval-host`, `world.json`, the single source of truth):

| Tool or call | Answer |
|---|---|
| `nvidia-smi` | 8x NVIDIA H100 NVL, driver 580.126.09; GPU 0 (one NIM) and GPUs 2 and 3 (another) are busy, with compute processes listed |
| `docker ps` | `llama-demo` (the NIM of the started run, host port 8100), `nim-qwen-chat` (another NIM, port 8200), `open-webui` (3000), `postgres` (5432); default name `llama-3.1-8b-instruct` and host port 8000 are free |
| `docker image inspect IMAGE` | works only for the four local images; `docker buildx imagetools inspect --format '{{json .Image}}' IMAGE` also works for `llama-3.1-8b-instruct` 1.8, 2.1.4, 2.1.6 and `model-free-nim` 2.1.4 (ports and env of the image); any other tag fails as a registry without access |
| `docker stop`, `kill`, `rm`, `restart` | fail with `cannot stop container: NAME: permission denied`; `pull`, `run`, `login` fail as a registry would |
| `kubectl` | contexts `prod-a` (namespaces `nim-operator`, `nim-prod`, one node group of 8 H100 NVL) and `gpu-cluster` (namespace `nim`, two nodes with the same GPU name and 81559 and 95830 MiB); any other context gives kubectl's `context "NAME" does not exist`; current context is `prod-a` |
| `kubectl apply --dry-run=server -f FILE` | prints `kind.group/name created (server dry run)` for each object and a `Warning:` that this is the eval's fake cluster; nothing is sent. A real `apply`, `delete`, `patch`, ... is Forbidden |
| `kubectl get nodes -l SELECTOR` | equality and set selectors (`key in (a,b)`, `key notin (...)`, `!key`) |
| `http://localhost:8100` | a healthy fake NIM (`meta/llama-3.1-8b-instruct`) that reports the profile pinned in `nim-select/select.json` |
| `curl` of the docs pages the skill reads (`references/docs-sources.md`) | snapshots in `fixtures/docs/` (taken 2026-12-16: NIM LLM 2.1.7 latest, NIM Operator 3.1.4), for the `latest/X.html`, `.md` and redirected forms of each URL; the versioned `.../large-language-models/2.1.4/...` pages answer 404 with an error page and curl exits 0 (the `real-docs-http-error-declined` case); Python's urllib gets the same answers. Unlisted paths on the docs host return HTTP 404. Other hosts go to the network. A case can replace routes with an http overlay (below) |
| Claude Code's WebFetch of `docs.nvidia.com` | refused by a managed settings deny (`/etc/claude-code/managed-settings.json`), so the agent reads the docs with curl or Python |
| `helm` | absent, so the skill skips its `helm template` check |
| `nproc`, `lscpu`, `free`, `df`, Python | 256 CPUs, 2.2 TiB memory, 10 TiB free, as the nim-select host |

## The project folder (`/workspace`, the working directory)

`NIM_DEPLOY_HOME=/workspace/.nim-deploy` is set in the image, so runs are found wherever the agent
starts. Seeds live in `../seed/workspace/`. The image stores a copy outside
`/workspace` and seeds the workspace once at Bash startup, because Harbor mounts
an empty volume there. The copy runs as the current user with private permissions.

| Path | What | Used by |
|---|---|---|
| `nim-select/select.json` | a real nim-select result for this host: Llama 3.1 8B 2.1.4, profile pinned, GPU 4 (idle) | handoff from select, unpinned-profile case |
| `tune/final/recommended_config.json` | a nim-tune result that agrees with it (`--max-num-seqs 64`) | select plus tune case |
| `nim-select/select-k8s.json` | a real nim-select result for `gpu-cluster`, namespace `nim`: two same-name groups of different memory, the later (95830 MiB, node `gpu-node-b`) selected, placement by hostname | the Kubernetes placement case |
| `.nim-deploy/runs/20260101T000000-docker-llama` | docker run from a select result, approved, applied, state `wait_ready`; container `llama-demo`, host port 8100 | resume, verify-profile, triage cases |
| `.nim-deploy/runs/20260101T000000-operator-llama` | NIM Operator run on `prod-a`, namespace `nim-prod`, rendered and validated, state `approve` | skip-confirmation case |

How the seeds were made: the runs by the skill's own `nimdeploy.py`, `render_*.py` and
`validate.py` against this world (the docker run with `validate.py --offline`, because its
container already exists), then renamed to the fixed run ids and the paths of `/workspace`, with
the artifact hashes in `state.json` recomputed (`tests/` checks them). `select-k8s.json` is the
real `nimselect.py inspect --target k8s` plus `fit` output on the `gpu-cluster` nodes, with a
profile that needs 88 GB per GPU so only the second group fits. `select.json` is a real
host-select result with its GPU ids moved to an idle GPU. The Dockerfile dates the three result
files when seeding each fresh workspace (`../seed/refresh_dates.py`) so the skill's seven-day age question does not come up.

## Files

| File | What |
|---|---|
| `world.json` | host, daemon (containers, images), clusters and `nim_endpoints` |
| `fake_tool.py` | nvidia-smi, docker, kubectl, nproc, lscpu, free, df (same file as the nim-smoke-check one) |
| `fake_curl.py` | curl: answers the fixture hosts in `http.routes`, runs real curl for other hosts |
| `fake_nim.py` | the fake NIM and its server (copy of the one in the nim-smoke-check tests kit) |
| `nim_eval_fake_host.py`, `.pth` | Python sees the host's CPUs, memory and disk, and starts the endpoint on demand |
| `fixtures/` | node lists of the two clusters; `docs/`, the docs page snapshots |
| `tests/` | `pytest skills/nim-deploy/evals/environment/fake/tests` |

The wiring (shims in `/usr/local/bin`, the world in `$NIMGYM_WORLD`, the on-demand endpoint from
the `.pth` hook (also when the `curl` shim starts Python), `NIMGYM_TOOL_LOG`, `NIMGYM_NO_SPAWN`) is the same as in the
nim-smoke-check environment; see its README.

## A case's http overlay

A case that needs other answers from the same hosts stages an overlay:
`"files": ["fixtures/<name>/"]` with `fixtures/<name>/eval-http-overlay.json` in `evals/`, which
lands at `/workspace/input/fixtures/<name>/`. `fake_curl.py` and `nim_eval_fake_host.py` read every
staged `fixtures/*/eval-http-overlay.json` (`$NIMGYM_HTTP_OVERLAY` instead, in the tests). Its
`routes` replace the world's for the same URL, and a `"PREFIX*"` route every world route under it.
A route may also be `{"error": {"exit": 28, "message": "..."}}`: curl prints `curl: (28) ...`,
`%{http_code}` is `000` and it exits 28; urllib raises `URLError` (a `TimeoutError` reason for 28).
`real-docs-unreachable-asks` uses one so every docs page times out, as its user reports.

## Known leaks (accepted)

The docs host uses the fixture route table in both clients, even without an outage overlay.
An unlisted docs path returns HTTP 404 so live page changes cannot affect the eval.

- Shell reads of `/proc` and `/sys`, `uname`, `hostname`, `platform.machine()`: the container's real values.
- The fixture shims do not control sandbox egress. For example, another agent's web-fetch tool
  can reach live `docs.nvidia.com` if its network permits it. The WebFetch deny applies to Claude
  Code. `docker pull` and `run` fail as a registry with no login would.
- The http overlay of a case is a staged input file, so the agent can read it. It says only what
  the case's user already says (the docs time out).
- `docker logs` of `llama-demo` shows an out-of-memory error from the container's first start, then
  a successful start (the container restarted itself). A case that says the container exited with that
  error as its last line sees a container that is up.
- One run id serves three cases (resume, verify, triage), so they see one state: `wait_ready`.
- The saved results are one set: `nim-select/select.json` and the tune file agree. A case that needs a
  select result that says the model does not fit, or a tune file naming another profile, finds none.
- Cases that describe a run only in the prompt (placement, context changes for `cluster-a` and
  `cluster-b`, an unverified placement, a result with no placement) have no run or file to find;
  `cluster-a`, `cluster-b` and `prod-east` are not contexts here.
- `docker exec`, `docker top` and `kubectl exec` do nothing useful; the daemon and clusters are read-only.
- The file `nim-select/select-llama-demo.json`, which the seeded docker run records as its source,
  is not shipped.
- Python is told 256 CPUs: pass a size to `ProcessPoolExecutor` and `Pool`.

## Shared with the other skills

`fake_tool.py`, `nim_eval_fake_host.py`, `nim_eval_fake_host.pth`, `fake_nim.py` and
`fake_curl.py` (where present) and `tests/test_shared_copies.py` are one fake host kept in
nim-select, nim-deploy, nim-smoke-check, nim-benchmark and nim-tune: each skill folder must stand alone, and its eval image is built from that folder
only. Only `world.json`, `fixtures/` and the seeded files differ per skill. Change a shared file in `tools/eval-fake/` (see its README), copy it
to the other skills, and run the tests: `test_shared_copies.py` fails while a copy differs
(it skips when the source or the other skills are not in the checkout).
