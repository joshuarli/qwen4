# Local Qwen4 lanes on this M1 Max

Runs Qwen4-35B-A3B on a pinned oMLX build and drives it with independent Pi processes. Results and the recommendation are in [REPORT.md](REPORT.md). Exact revisions are in [config/pins.json](config/pins.json).

Run every command below from the repository root. Nothing here changes global Pi or oMLX settings.

**Power first.** Use a charger that can hold the battery level during inference. The 30 W adapter used for the first sweep could not: the battery drained and request speed fell by more than half. `benchmark` refuses to start below 20% battery.

**Profiles.** `--profile` selects every serving and lane setting that experiments vary: reasoning effort, scout thinking, MTP, context, FP16 activations, n-gram table offload and scheduler policy. They are defined in `PROFILES` in `lab.py`; `benchmark` records the full profile and `config/pins.json` with each result. `lab start` rewrites the oMLX settings from the profile, so change settings there, not in the oMLX admin page. `pool`, `lane` and `probe` use the profile the running server was started with.

| Profile | Differs from `baseline` |
| --- | --- |
| `baseline` | Pi `qwen-chat-template` format: thinking on, no effort sent, so Qwen4 renders **high** effort; 2048-token thinking budget |
| `low` | sends `reasoning_effort: "low"`, which renders "Reasoning effort is set to low." ([evidence](evidence/effort-render.json)) |
| `low-scout-nothink` | `low`, and scouts run with thinking off |
| `low-fp16` | `low`, FP16 activations |
| `low-ple-resident` | `low`, n-gram table kept in memory instead of offloaded to SSD |
| `low-mtp` | `low`, MTP on |
| `low-chunked-prefill` | `low`, chunked prefill |
| `low-decode-priority` | `low`, scheduler gives decode priority over prefill |

**Pinned stack.** Lanes run the Pi release named in `config/pins.json` from `~/.local/share/pi-runtime/releases/`, never the mutable `~/.local/bin/pi`. `start` refuses to run when that Pi or the oMLX checkout does not match the pins.

## Everyday use

```sh
lab/bin/lab start --profile low --wait 600     # one server on 127.0.0.1:18123
lab/bin/lab status
lab/bin/lab stop
```

One scout or one mechanic, run from the directory it should work on. A mechanic edits that directory in place, so use a clean or disposable checkout.

```sh
cd /path/to/checkout
/Users/josh/d/qwen4/lab/bin/pi-scout "Where is X configured? Cite files and lines."
/Users/josh/d/qwen4/lab/bin/pi-mechanic "Reject empty names in Y, add a test, run it."
```

A pool at the recommended concurrency of two. The job file has one `role<TAB>directory<TAB>prompt` line per job. Give each mechanic its own directory.

```sh
printf 'scout\t%s\t%s\n' /path/to/a "Trace the --foo option." >  jobs.tsv
printf 'mechanic\t%s\t%s\n' /path/to/b "Fix the off-by-one in bar()." >> jobs.tsv
lab/bin/lab pool jobs.tsv --concurrency 2
```

The pool does not verify answers. Check them yourself. Ctrl-C stops the running agents and leaves the server up.

## Rebuild from nothing

Needs an arm64 Mac, Xcode with the Metal toolchain (`xcodebuild -downloadComponent MetalToolchain`), Python 3.13, `uv`, `gh`, about 70 GB of free disk, and the Pi release pinned in `config/pins.json` (1.8.0) installed under `~/.local/share/pi-runtime/releases/`.

oMLX is upstream `main` at `020e17c` with the open pull request [jundot/omlx#5981](https://github.com/jundot/omlx/pull/5981) (deferred logprob commit on the Qwen4 decode path) merged in. The merge commit lives on branch `qwen4-lab/main-020e17c-pr5981` of `laputa-systems/omlx`. Its kernels need CMake, taken from the `laputa-systems/cmake-build` release named in the pins.

```sh
gh release download release-973009dec3f690c9d41122d27c6e8f93ef7f7e70 -R laputa-systems/cmake-build \
  -p 'cmake-4.4.5-aarch64-apple-darwin.tar.xz' -p SHA256SUMS -D .work/dl/cmake
(cd .work/dl/cmake && grep aarch64-apple-darwin.tar.xz SHA256SUMS | shasum -a 256 -c)
mkdir -p .work/tools/cmake && tar -xJf .work/dl/cmake/cmake-4.4.5-aarch64-apple-darwin.tar.xz -C .work/tools/cmake
git clone -b qwen4-lab/main-020e17c-pr5981 https://github.com/laputa-systems/omlx .work/src/omlx
git -C .work/src/omlx checkout 77f71f3afd7631a16eb5a94b433b42f70f4a65fd
python3.13 -m venv .work/venv-omlx
(cd .work/src/omlx && PATH="$OLDPWD/.work/tools/cmake/usr/bin:$PATH" make install PYTHON="$OLDPWD/.work/venv-omlx/bin/python")
uv pip install --python .work/venv-omlx/bin/python --no-deps xgrammar==0.2.9 apache-tvm-ffi==0.1.11
uv venv --python 3.15 .work/venv-task
uv pip install --python .work/venv-task/bin/python pytest==9.2.0
(cd lab && ../.work/venv-omlx/bin/python download_model.py)   # 35 GB
lab/bin/lab setup
lab/bin/lab start --wait 600
lab/bin/lab probe                                             # scout and mechanic tool-call check
```

The checkpoint's tokenizer imports `xgrammar`, which oMLX's default install omits. `--no-deps` installs oMLX's own pins for it without pulling in PyTorch.

`lab setup` also registers the task repository's pytest plugin in `.work/venv-task`; without it, 14 of the task repository's tests fail on unmodified code. These steps were replayed on 2026-12-04 after `.work/` was lost, except the model download, which was still present.

## Repeat the benchmark

```sh
for cond in 1:1 2:1 4:1 4:2 2:2 1:2; do
  lab/bin/lab benchmark --concurrency "${cond%:*}" --repetition "${cond#*:}" --run-id NAME --profile PROFILE
done
lab/bin/lab longctx --concurrency 1
lab/bin/lab longctx --concurrency 2
lab/bin/lab analyze
lab/bin/lab stop
```

`benchmark` restarts the server with an empty prefix cache, writes the Pi lane configs, and leaves raw logs in `lab/results/NAME/rep*/c*/`. `analyze` reports each run id separately in `lab/analysis/`. Use a new `NAME`: reusing `primary` overwrites the recorded results. Give each profile its own run id.

## Fast checks

`lab/bin/lab speed --profile PROFILE` measures serving speed alone in about six minutes: prefill, cached follow-up and decode at one and two lanes, from an empty cache. Use it to screen serving settings before spending an agent condition on them. `lab/bin/lab regrade RUN_ID` regrades a run's recorded patches and answers with the current grader. `lab/bin/lab analyze` also reports per-condition token rates from the server log.

Other GPU work, such as a game, cuts decode speed by half or more. Run measurements on an otherwise idle machine.

## Layout

| Path | Contents |
| --- | --- |
| `lab.py` | Server control, Pi lanes, benchmark, pool, long-context probe, analysis |
| `grading.py`, `mechanic_check.py` | External evaluators |
| `telemetry.py` | Memory, battery and request-overlap summaries |
| `tasks/` | Frozen manifest and base snapshot of the task repository |
| `analysis/` | `summary.json`, `results.csv`, and per-condition result files |
| `evidence/` | Host record, model checksums, preflights, integration probe, MTP calibration |
| `results/` (not in Git) | Raw Pi JSONL, server logs, monitor samples, patches, evaluator logs |

Tests: `cd lab && ../.work/venv-task/bin/python -m pytest -q`.
