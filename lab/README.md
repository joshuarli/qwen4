# Local Qwen4 lanes on this M1 Max

Runs Qwen4-35B-A3B on a pinned oMLX build and drives it with independent Pi processes. Results and the recommendation are in [REPORT.md](REPORT.md). Exact revisions are in [config/pins.json](config/pins.json).

Run every command below from the repository root. Nothing here changes global Pi or oMLX settings.

**Power first.** Use a charger that can hold the battery level during inference. The 30 W adapter used for this experiment cannot: the battery drained and request speed fell by more than half. `benchmark` refuses to start below 20% battery.

## Everyday use

```sh
lab/bin/lab start --wait 600     # one server on 127.0.0.1:18123
lab/bin/lab status
lab/bin/lab stop
```

One scout or one mechanic, run from the directory it should work on. A mechanic edits that directory in place, so use a clean or disposable checkout.

```sh
cd /path/to/checkout
/Users/josh/d/qwen-experiment/lab/bin/pi-scout "Where is X configured? Cite files and lines."
/Users/josh/d/qwen-experiment/lab/bin/pi-mechanic "Reject empty names in Y, add a test, run it."
```

A pool at the recommended concurrency of two. The job file has one `role<TAB>directory<TAB>prompt` line per job. Give each mechanic its own directory.

```sh
printf 'scout\t%s\t%s\n' /path/to/a "Trace the --foo option." >  jobs.tsv
printf 'mechanic\t%s\t%s\n' /path/to/b "Fix the off-by-one in bar()." >> jobs.tsv
lab/bin/lab pool jobs.tsv --concurrency 2
```

The pool does not verify answers. Check them yourself. Ctrl-C stops the running agents and leaves the server up.

## Rebuild from nothing

Needs an arm64 Mac, Xcode with the Metal toolchain (`xcodebuild -downloadComponent MetalToolchain`), Python 3.13, `uv`, about 70 GB of free disk, and Pi 1.5.0 at `~/.local/bin/pi`.

```sh
git clone https://github.com/jundot/omlx .work/src/omlx
git -C .work/src/omlx checkout 4acaf21817382d7956dc38de81693b6e9877ce1b
python3.13 -m venv .work/venv-omlx
(cd .work/src/omlx && make install PYTHON="$OLDPWD/.work/venv-omlx/bin/python")
uv pip install --python .work/venv-omlx/bin/python --no-deps xgrammar==0.2.9 apache-tvm-ffi==0.1.11
uv venv --python 3.15 .work/venv-task
uv pip install --python .work/venv-task/bin/python pytest==9.2.0
(cd lab && ../.work/venv-omlx/bin/python download_model.py)   # 35 GB
lab/bin/lab setup
lab/bin/lab start --wait 600
lab/bin/lab probe                                             # scout and mechanic tool-call check
```

The checkpoint's tokenizer imports `xgrammar`, which oMLX's default install omits. `--no-deps` installs oMLX's own pins for it without pulling in PyTorch.

These steps record how the environment was built. They have not been replayed on an empty checkout.

## Repeat the benchmark

```sh
for cond in 1:1 2:1 4:1 4:2 2:2 1:2; do
  lab/bin/lab benchmark --concurrency "${cond%:*}" --repetition "${cond#*:}" --run-id NAME
done
lab/bin/lab longctx --concurrency 1
lab/bin/lab longctx --concurrency 2
lab/bin/lab analyze
lab/bin/lab stop
```

`benchmark` restarts the server with an empty prefix cache, writes the Pi lane configs, and leaves raw logs in `lab/results/NAME/rep*/c*/`. `analyze` reports each run id separately in `lab/analysis/`. Use a new `NAME`: reusing `primary` overwrites the recorded results. `--context` and `--mtp` change serving settings and need their own run id.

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
