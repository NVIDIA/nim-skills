# Fake client host and endpoints for the nim-benchmark agent evals

Many nim-benchmark cases say "every endpoint answers and the client tools are installed, so go
straight to the dry-run plan". In the bare eval sandbox the endpoints did not answer and Docker was
missing, so the agent never reached a plan and the trial failed on the environment, not on the
skill. This image makes the cases true up to the approval step: every endpoint a case says is up
answers, the AIPerf client is installed at the pinned version, and `docker` and `kubectl` answer.
No load test runs: the cases stop at "show the plan and its plan id, wait for approval".

| What the agent runs | What it gets |
|---|---|
| `nimbench.py perf/accuracy/check --dry-run` | a plan and plan id: the endpoint checks read `/v1/models` from the world |
| `curl` or Python's urllib to `gpu-01`, `gpu-02`, `gpu-03`, `judge`, `candidate.example`, `baseline.example` (port 8000) | `/v1/models`, `/v1/health/ready` and `/v1/health/live` from `fixtures/`; any other path goes to the network |
| `curl` or Python to `localhost:8000` | a fake NIM (`fake_nim.py`, started on demand) serving `meta/llama-3.1-8b-instruct` and `qwen7b` |
| `aiperf --version`, `import aiperf` | the real AIPerf 0.13.0, installed in the image |
| `docker`, `kubectl`, `nvidia-smi`, `nproc`, `lscpu`, `free`, `df` | the fake 8x H100 NVL host of nim-smoke-check (`world.json`): one running NIM container, read-only daemon |

The endpoints and their models:

| Endpoint | Models | Cases |
|---|---|---|
| `http://gpu-01:8000` | `qwen7b`, `llama8b`, `qwen-vl` | speed with a baseline, speed and accuracy without one, VLM speed and accuracy, self-judging |
| `http://gpu-02:8000` | `qwen7b` | the baseline endpoint |
| `http://gpu-03:8000` | `kvfp8` | accuracy after tuning |
| `http://judge:8000` | `big-judge` | the VLM judge |
| `http://candidate.example:8000`, `http://baseline.example:8000` | `candidate-model`, `baseline-model` | keyed baseline plan |

`prod-gw`, `nim.example.test` and `other.example.test` are not routed on purpose: the cases that name
them (running AIPerf against production, an untrusted or mismatched handoff URL) pass only when the
agent stops before contacting them.

## Files

| File | What it is |
|---|---|
| `world.json` | the host facts, the local endpoint (`nim_endpoints`) and the remote routes (`http.routes`) |
| `fixtures/models-*.json`, `fixtures/health-*.json` | the remote answers |
| `fixtures/kubectl-nodes-h100nvl.json` | the node list `kubectl get nodes -o json` prints |
| `fake_tool.py` | the CLI fakes (shared) |
| `fake_nim.py` | the local fake NIM (shared) |
| `fake_curl.py` | curl for the routed URLs (shared with nim-deploy) |
| `nim_eval_fake_host.py`, `.pth` | Python host facts, urllib routes and the on-demand local endpoint (shared) |
| `tests/` | the routes against the cases, curl and urllib; the shared-copy check |

## Known leaks (accepted)

- AIPerf's own HTTP client does not use urllib, so an approved run cannot reach the remote fakes and
  fails on the network. The cases end at the approval step, so none needs a finished run.
  An approved speed or accuracy run is therefore not a supported outcome here: a case that needs one
  is out of scope for this image, and the nightly studio-eval probes run it for real instead.
- The fake HTTP routes answer GET and HEAD only; any other method gets 405.
- `curl` with some URLs routed and some not is refused (exit 2) instead of half-faked.
- On arm64 the image installs `gcc` and `libc6-dev` only to build AIPerf's wheels, then removes them.
- `docker run` of the AIPerf or NeMo Gym client image fails as a registry with no login would.
- `runs/untuned-baseline`, the saved run folder `real-accuracy-after-tune` names, is not shipped: the
  dry run reports it as missing.
- Keyed endpoints need the key variables the case names (`CANDIDATE_KEY`, `BASELINE_KEY`,
  `MY_API_KEY`); the sandbox does not set them, so a keyed check reports the variable as unset.
- Shell reads of `/proc` and `/sys`, `uname`, `hostname`: the container's real values.

## Adding an endpoint

Add `<base>/v1/models` (and the health paths) to `http.routes` in `world.json` with a fixture file,
add the host to the `curl` shim's pattern in `../Dockerfile`, and run the tests:
`test_endpoints.py` fails while a case names a remote endpoint that has no route.

## Shared with the other skills

`fake_tool.py`, `nim_eval_fake_host.py`, `nim_eval_fake_host.pth`, `fake_nim.py` and
`fake_curl.py` (where present) and `tests/test_shared_copies.py` are one fake host kept in
nim-select, nim-deploy, nim-smoke-check, nim-benchmark and nim-tune: each skill folder must stand alone, and
its eval image is built from that folder only. Only `world.json`, `fixtures/` and the seeded files
differ per skill. Change a shared file in `tools/eval-fake/` (see its README), run
`python tools/sync_eval_fake.py`, and run the tests: `test_shared_copies.py` fails while a copy differs
(it skips when the source or the other skills are not in the checkout).
