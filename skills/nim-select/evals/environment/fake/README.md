# Fake GPU host for the nim-select agent evals

The eval sandbox has no GPU, no Docker daemon and no cluster. Without help, every case that
inspects the environment fails on "nvidia-smi not found" instead of testing the agent. This
folder turns the sandbox into one believable GPU host. `../Dockerfile` installs it.

What the agent sees (world `gpu-host-h100nvl-8`, `world.json`):

| Tool or call | Answer |
|---|---|
| `nvidia-smi` | 8x NVIDIA H100 NVL, 95830 MiB, idle, driver 580.126.09, CUDA 13.0 |
| `docker` | Docker 28.3.3, local socket, `nvidia` runtime, CDI devices `nvidia.com/gpu=0..7,all`, no images, no containers |
| `kubectl` | one context, `default`; one Ready node with the same 8 GPUs; no ResourceQuota in `nim` |
| `nproc`, `lscpu`, `os.cpu_count()` | 256 CPUs (2 x 64 cores x 2 threads) |
| `free`, `/proc/meminfo` from Python, `docker info` | 2377633344 kB (about 2.2 TiB) |
| `df`, `shutil.disk_usage()` | 10 TiB free of 14 TiB on `/` |

The GPU rows, node JSON and memory size come from the skill's own test fixtures
(`tests/fixtures/env/`), so they match what the skill's tests expect. The CPU count, memory and
node capacity agree with each other everywhere. UUIDs and serials are synthetic
(`GPU-00000000-0000-0000-0000-00000000000N`).

## Files

- `fake_tool.py`: the fake tools. `fake_tool.py TOOL ARGS...` answers as TOOL would.
  `fake_tool.py --check WORLD` validates a world (regexes, fixture paths, consistency) and runs
  during the image build.
- `world.json`: the host. `fixtures/`: data the world refers to.
- `../seed/list.json`: a real `list --source ngc` output for this host, installed as
  `/root/.cache/nim-select/list.json` (the file the "earlier run" case reads), cut to 32 of its 161
  rows: every `fits` row (10 of them need one GPU, the case's answer), the two `unknown` rows its
  note names, four more `unknown` rows that need one GPU (never to be called compatible), four
  `does_not_fit` and three `no_metadata`; `counts` matches the rows kept. Refresh it by running
  `inspect` and `list --out` against the fake host, replacing `cache.path` with
  `/root/.cache/nim-select/ngc-cache.json`, and cutting the rows the same way.
- `nim_eval_fake_host.py` and `nim_eval_fake_host.pth`: patch Python's view of CPUs, memory
  and disk (see below).
- `tests/`: `pytest skills/nim-select/evals/environment/fake/tests` from the repository root.

## How it is wired

- One shell shim per tool in `/usr/local/bin` (an absolute PATH folder, ahead of `/usr/bin`). The
  skill finds tools only in absolute PATH folders. Each shim runs
  `python3 -I /opt/nim-eval-fake/fake_tool.py TOOL "$@"`.
- The world is `$NIMGYM_WORLD`, else `world.json` next to `fake_tool.py`. If it cannot be read,
  every tool prints `fake world not loaded` on stderr and exits 2. It never pretends the tool is
  missing.
- Python: the skill runs `python3 -I`, and the evaluator clears `PYTHONPATH`, `PYTHONSTARTUP`,
  `PYTHONHOME` and `LD_PRELOAD`. So the patch is a `.pth` file in the interpreter's own
  site-packages (path found at build time). `-I` still reads site-packages. A `.pth` file is used
  instead of `sitecustomize.py` because a `sitecustomize` earlier on `sys.path` (Debian and
  Ubuntu ship one in the stdlib folder) would hide ours. The build asserts the patch is active
  under `-I`.
- `NIMGYM_TOOL_LOG=/path/file.jsonl` appends every tool call (tool, argv, cwd, time) as one JSON
  line, for graders that check side effects.

## Behaviour worth knowing

- `nvidia-smi --query-gpu` answers the fields asked for, in order, from the per-GPU field table
  (`nvidia_smi.gpu_defaults` plus each `nvidia_smi.gpus` entry; `memory.free`, `count`,
  `driver_version`, `pci.bus/domain/device` are derived). It honours `--format=csv[,noheader][,nounits]`
  and `-i/--id` (index, UUID or bus id). An unknown field, an unknown flag or a missing `--format`
  is an nvidia-smi style error with exit 2. Also supported: no arguments (the usual table), `-L`,
  `-q`, `--query-compute-apps`, `--version`.
- Docker never succeeds at changing anything: `pull` fails with a registry auth error, `run`
  says the image is not local and then fails the same pull, `login` fails, `inspect`/`rmi`/`stop`
  name a missing object. `info`, `version` and `context inspect` accept `--format` with
  `{{json .}}`, `{{json .A.B}}` and `{{.A.B}}` (not `range`/`if`).
- kubectl: `config get-contexts [-o name]`, `config current-context`, `config view`,
  `get nodes|resourcequota|namespaces|pods|... [-o json|yaml|name|wide|jsonpath=...] [-l sel]`,
  `describe node`, `version`. Any context other than `default` gives kubectl's
  `error: context "NAME" does not exist`. Write verbs are refused as Forbidden; `top` says the
  Metrics API is not available.
- Side effect: Python sees 256 CPUs. `ProcessPoolExecutor()` and `multiprocessing.Pool()` with no
  size start 256 workers on what may be a small container; pass a size if a script needs a pool.
  `os.sched_getaffinity` also says 256, so `len(os.sched_getaffinity(0))` agrees.

## Known leaks (accepted)

The fake covers the tools above and Python's own calls. These still show the real sandbox:

- Shell reads of `/proc` and `/sys` (`cat /proc/meminfo`, `cat /proc/cpuinfo`, `ls /dev/nvidia*`,
  `/sys/class/...`), and Python reads through `os.open` or of other `/proc` files.
- `uname`, `hostname`, `platform.machine()` and `arch`: the container's real values (the world
  says x86_64; run the image on amd64).
- Tools that are not faked (`helm`, `crictl`, `nvidia-ctk`, `docker compose`, `top`): absent or real.
- Network is live for NGC and the location check (Google `generate_204`, Cloudflare). The skill
  has no variables to redirect them.
- The China NIM distributor catalogs (`io.chancloud.com`, `resource.turingcm.com`,
  `nim.turingcm.com`, `tgc.turing-agi.com`) are answered by `nim_eval_fake_host` at their real
  names, from the `http` block of `world.json` and the files in `fixtures/cnd/`. A path the block
  does not list answers 404. Lichan repositories other than the two with fixtures list no image.
- `docker manifest inspect` fails with an auth error rather than reading the registry.

## Adding a world

1. Copy `world.json` to `worlds/<name>.json` or edit a copy, and keep fixture paths relative to
   the world file.
2. Change `host` (CPU, `meminfo_kb`, disk), `nvidia_smi` (driver, `gpu_defaults`, one entry per
   GPU; add `processes` and raise `memory.used` for a busy GPU), `docker.info` (do not set `NCPU`,
   `MemTotal`, `Architecture` or `ServerVersion`: they come from `host`), and `kubectl` (contexts,
   per-context `clusters` with `nodes_file`, `namespaces`, `resourcequotas` as namespace to list
   of items).
3. For anything the handlers do not cover, add `tools.<tool>.rules`: a list of
   `{"match": REGEX, "stdout": TEXT or {"file": PATH}, "stderr": TEXT, "exit": N}`. The regex must
   match the whole argument string (arguments joined by single spaces). Rules win over the
   built-in handler. A tool with no handler (for example `helm`) also needs a shim and a
   `default` rule.
4. Run `python3 fake_tool.py --check <world>` and the tests, then point `NIMGYM_WORLD` at it
   (in the Dockerfile `ENV`).

## Shared with the other skills

`fake_tool.py`, `nim_eval_fake_host.py`, `nim_eval_fake_host.pth`, `fake_nim.py` (where present)
and `tests/test_shared_copies.py` are one fake host kept in nim-select, nim-deploy and
nim-smoke-check: each skill folder must stand alone, and its eval image is built from that folder
only. Only `world.json`, `fixtures/` and the seeded files differ per skill. Change a shared file in
one skill, copy it to the others, and run the tests: `test_shared_copies.py` fails while a copy
differs (it skips when the other skills are not in the checkout).
