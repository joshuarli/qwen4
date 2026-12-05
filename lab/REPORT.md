# Qwen4-35B-A3B on an M1 Max: local scout and mechanic lanes

Measured 2026-12-03 and 2026-12-04. 48 scored attempts in the primary comparison.

## Answers

1. **Was Qwen4 useful on these easy tasks? Yes, with limits.** Serial acceptance was 15/16 and two-lane acceptance 16/16. The tasks are easy: one small repository, and every mechanic task is a planted one-line defect that existing tests already catch. Scouts are slow: the median is over three minutes.
2. **Were two lanes worthwhile? Yes, for background work.** Verified throughput was 1.44× serial (31.9 against 22.2 tasks/hour) and clears the 1.25× target. Each mechanic takes about twice as long (median 196 s against 88 s). The gain does not extend to large fresh contexts: with 22–27K of new input per request, two lanes were 8% slower than one ([long-context probe](#long-context-stress-probe)).
3. **Were four lanes worthwhile? No.** Throughput was 1.10× serial and 0.77× two lanes, three attempts timed out, and acceptance fell to 12/16.
4. **Recommended settings:** profile `low` on the pinned stack: native low effort, BF16 activations, two lanes, 32K context per lane ([Follow-up](#follow-up-pinned-stack-effort-and-serving-settings)). Superseded original: `mlx-community/Qwen4-35B-A3B-oQ4e-mtp`, thinking `low` (2048-token budget; Pi sent no effort, so the model actually ran at **high** effort), MTP **off**, **two lanes**, **32K context per lane**, 8K output limit. Run one lane when you are waiting on a single mechanic.
5. **Limiting factor:** the one GPU. Median decode speed per request was about 53 tok/s with one lane, 30 with two and 14 with four. Memory was not the limit. On this setup power is a second limit: the 30 W adapter cannot sustain the load.

**No configuration met the two-minute median scout target.** Treat scouts as background work at any concurrency.

## Follow-up: pinned stack, effort and serving settings

Measured 2026-12-04 on a new stack: oMLX `main` at `020e17c` with [jundot/omlx#5981](https://github.com/jundot/omlx/pull/5981) merged (`laputa-systems/omlx` @ `77f71f3`) and Pi 1.8.0 (`config/pins.json`). Power was a 61 W adapter. It held the battery level at first, then drained it about 1% every 9 minutes under load (80% to 76% in 37 minutes) while reporting "not charging". From 17:31 the laptop was charging in High Power mode. Every result in this section is a single run.

**Effort.** The primary sweep's "low" lanes ran at **high** effort. Pi's `qwen-chat-template` format sends only `enable_thinking`, and Qwen4's template renders that as "Reasoning effort is set to high." The `low` profile sends `reasoning_effort: "low"`, which renders as "…set to low." ([evidence](evidence/effort-render.json)). At two lanes, before the switch to High Power, both profiles accepted 8/8. `low` took 855 s against 1026 s and produced 33.7 against 28.1 accepted tasks/hour. It generated 22K against 29K output tokens, with the same per-request decode speed (27 tok/s median). Scout answers ran 530–710 words at low effort and 780–900 at high. **Use `low`.** The runs are in `results-superseded/s2-before-high-power/`, regraded with the corrected grader.

**Grader defect, now fixed.** The new mechanic check runs only the newly added tests against the defective code. It first ran pytest inside `lab/`, so pytest adopted `lab/pytest.ini`, and the IDs it gave the new tests no longer resolved. As a result, every mechanic in the first follow-up runs was rejected. The fix pins the staged tree's own config and rootdir. `lab regrade RUN_ID` regrades recorded patches.

**Serving settings.** `lab speed` restarts with an empty cache. It sends about 8K and 28K tokens of the frozen task source, each followed by a cached follow-up. It runs at one lane and then at two lanes at once, with thinking off, in about 6 minutes per profile. Each profile changes one setting from `low`; `low` was run first and last.

| Profile | Prefill, 28K fresh (tok/s) | First token, 28K fresh (s) | Decode, 1 lane (tok/s) | Two lanes, worst first token at 28K (s) |
| --- | --- | --- | --- | --- |
| `low` (second run) | 483 | 48 | 47–50 | 127 |
| `low-fp16` | **620** | **37** | 50–51 | **104** |
| `low-ple-resident` | 492 | 47 | 48–50 | 121 |
| `low-chunked-prefill` | 483 | 48 | 47–48 | 114, but the other lane waited 92 instead of 48 |
| `low-decode-priority` | 484 | 48 | 46–48 | 126 |
| `low-mtp` | 457 | 50 | 36–51 | 131 |

- **Prefill is the two-lane bottleneck.** While one lane prefills a fresh prompt, the other decodes at 10–13 tok/s. Cached follow-ups return their first token in about 1.5 s.
- **Only FP16 activations helped.** The server log confirms the recast (`activation dtype: bfloat16 -> float16 (2071 tensors)`). The other settings fall within the run-to-run spread. The first `low` run decoded the 28K requests at only 24–26 tok/s; the second, like every other profile, reached about 47.
- **FP16 does not pay off in agent work; keep BF16.** See [FP16 matched pair](#fp16-matched-pair).

### FP16 matched pair

Measured 2026-12-05 on an idle machine, charged, in High Power mode: `low` and then `low-fp16`, two lanes each, from an empty cache (`results/s2-low/rep1`, `results/s2-low-fp16/rep2`).

| | `low` | `low-fp16` |
| --- | --- | --- |
| Accepted (automatic grader) | 8/8 | 8/8 |
| Batch time (s) | 616 | 617 |
| Accepted tasks/hour | 46.7 | 46.6 |
| Mechanic times (s) | 81–135 | 106–144 |
| Scout times (s) | 141–269 | 99–183 |
| Generated tokens | 18.4K | 21.5K |
| Median decode per request (tok/s) | 28.3 | 30.2 |
| Median first token (s) | 3.8 | 2.5 |

FP16's faster prefill shortens first tokens, but FP16 also generated 17% more tokens, and the batch finished in the same time. The two runs agree on acceptance, so no reverse-order pair was run.

**Scout rubric.** Scout answers were graded by hand against `tasks/scout-rubric.json`. An answer fails if it omits a required claim, states a listed wrong claim, or contradicts the source.

| Run | s1 | s2 | s3 | s4 | Words |
| --- | --- | --- | --- | --- | --- |
| High effort (`s2-before-high-power/s2-baseline`) | pass | pass | pass | pass | 779–897 |
| `low` (`s2-before-high-power/s2-low` rep 1) | pass | pass | pass | pass | 529–711 |
| `low` (matched pair) | pass | pass | pass | pass | 601–804 |
| `low-fp16` (`s2-low-fp16` rep 1) | fail | fail | pass | pass | 642–794 |
| `low-fp16` (matched pair) | fail | pass | pass | pass | 572–841 |

- FP16 rep 1, s1: line numbers off by 9 to 60 (`_build_plan` given as about 155; it is at 216). It also leaves out that `pytest_runtestloop` hands control back to pytest's serial loop when the job count is 0 or less.
- FP16 rep 1, s2: no answer; it reached the 20-turn limit.
- FP16 matched pair, s1: leaves out the job count of 0 or less, the fourth condition for returning to the serial loop. Both `low` s1 answers state it.
- Every answer, at every setting, is 2–4 times the 200–350-word target, and repeats its body in a closing `FINAL ANSWER` section.

FP16 failed 3 of 8 scouts on the rubric; `low` failed none. Some FP16 misses are narrow, and two runs per profile is a small sample. With no throughput gain, that still decides it.

**Earlier contended pair.** A pair run on 2026-12-04 from 21:33 ran beside other GPU work: the load average was 15, and its batches took 2.2× (`low`) and 2.7× (`low-fp16`) as long as the matched pair. `low` accepted 7/8 and `low-fp16` 5/8, both with m2 at the time or turn limit. Those results are in `results-superseded/s2-pair-contended/` and are not used.

**Primary sweep regraded.** `lab regrade primary` with the current grader leaves every one of the 48 accept-or-reject decisions unchanged, so the primary table stands.

Open steps are in [TODO.md](../TODO.md).

## Primary comparison

Eight frozen tasks, each condition run twice (order 1, 2, 4, then 4, 2, 1). Limits per attempt: 8 minutes and 20 model turns.

| | 1 lane | 2 lanes | 4 lanes |
| --- | --- | --- | --- |
| Accepted, all | 15/16 | 16/16 | 12/16 |
| Accepted scouts / mechanics | 7/8, 8/8 | 8/8, 8/8 | 6/8, 6/8 |
| Verified tasks/hour (rep 1, rep 2) | 22.2 (22.6, 21.7) | 31.9 (32.1, 31.6) | 24.4 (24.4, 24.5) |
| Against serial | 1.00× | 1.44× | 1.10× |
| Scout median / worst, all attempts (s) | 206 / 364 | 188 / 380 | 361 / 480 |
| Scout median, successes only (s) | 203 | 188 | 343 |
| Mechanic median / worst, all attempts (s) | 88 / 103 | 196 / 321 | 324 / 480 |
| Mechanic median, successes only (s) | 88 | 196 | 324 |
| Agent-loop makespan (s, per rep) | 1218, 1104 | 841, 854 | 831, 851 |
| Peak memory pressure level | 1 (normal) | 1 | 1 |
| Peak server footprint (GiB) | 26 | 26 | 27, 29 |
| New swap / swap-outs | 0 / 0 | 0 / 0 | 0 / 0 |
| Timeouts / turn limit / API retries | 0 / 0 / 0 | 0 / 0 / 0 | 3 / 0 / 0 |
| Compactions | 7 | 2 | 4 |
| Failures | one rubric miss | none | three timeouts, one missing test |

Throughput is accepted tasks divided by batch time from first dispatch to the last external check. External checks added about 57 s per batch in every condition. The 480 s values are timeouts.

### Frozen targets

| Target | 1 | 2 | 4 |
| --- | --- | --- | --- |
| At least 14/16 accepted | pass | pass | **miss** |
| At least 6/8 in each role | pass | pass | pass |
| At most one more failure than serial | pass | pass | **miss** |
| Median scout at most 120 s | **miss** | **miss** | **miss** |
| Median mechanic at most 300 s | pass | pass | **miss** |
| Throughput (2: 1.25×; 4: 1.5×) | n/a | pass | **miss** |
| 4 lanes at least 1.15× 2 lanes | n/a | n/a | **miss** |
| No OOM, crash, pressure warning, new swap or starvation | pass | pass | pass |

### Failures

- **1 lane, rep 2, scout s1:** the answer cited `coordinator.py` without the required literal `src/pytest_parallel/coordinator.py`. The rubric is strict. Counting it as accepted would make serial 16/16 and two lanes 1.34× serial; no decision changes.
- **4 lanes, rep 1, mechanic m2 and scout s1:** timed out. s1 spent about 200 s in one compaction.
- **4 lanes, rep 2, scout s4:** timed out, with a compaction of about 180 s.
- **4 lanes, rep 2, mechanic m1:** fixed the defect but added no test, which the prompt required. The agent said an existing parametrized test already covers zero. That is true.

### Overlap, tokens and tools

Requests did run concurrently. Seconds spent with N requests in flight, from Pi events (rep 1; rep 2):

| Lanes | Rep 1 | Rep 2 |
| --- | --- | --- |
| 1 | 1: 906 | 1: 889 |
| 2 | 1: 146, 2: 683 | 1: 139, 2: 667 |
| 4 | 1: 140, 2: 115, 3: 260, 4: 279 | 1: 145, 2: 82, 3: 256, 4: 354 |

| Condition | Input | Cache read | Output | Reasoning | Turns | Tool time (s) |
| --- | --- | --- | --- | --- | --- | --- |
| 1 lane, rep 1 | 180,145 | 740,880 | 26,321 | 6,149 | 93 | 19 |
| 1 lane, rep 2 | 169,138 | 723,615 | 26,917 | 6,162 | 88 | 29 |
| 2 lanes, rep 1 | 135,059 | 694,794 | 25,339 | 6,860 | 86 | 44 |
| 2 lanes, rep 2 | 117,379 | 656,712 | 27,033 | 8,394 | 84 | 74 |
| 4 lanes, rep 1 | 132,791 | 596,235 | 22,462 | 4,933 | 78 | 67 |
| 4 lanes, rep 2 | 135,132 | 754,171 | 25,597 | 7,972 | 94 | 50 |

- Aggregate output over the agent loop, including reasoning: 22–24 tok/s with one lane, 30–32 with two, 27–30 with four.
- First generated event after dispatch: 3.9–6.7 s with one lane, 1.7–12 s with two, 1.7–29 s with four. The first tool call took up to 8 s, 19 s and 37 s. Queueing and prefill were not separated.
- Pi reported no malformed events. Four tool calls returned errors, all shell commands (three with one lane, one with two).
- Serial runs compacted more often than two-lane runs on the same tasks. With sampling at temperature 1.0 and two repetitions, part of the two-lane gain may be this variation. Treat 1.44× as approximate.

## Power

The adapter is 30 W. Battery level at the start of each primary condition fell from 69% (23:10) to 48% (c4 rep 1), 38% (c4 rep 2) and 21% (c1 rep 2, 00:33). The preflight then checked only for AC power, so it passed.

The primary results hold: median decode per request was 52.6 and 53.0 tok/s in the two serial repetitions, and 29.2 and 30.6 in the two-lane ones. The slowdown began around 01:00 on 2026-12-04, with the battery near empty. That power starvation caused it is an inference from the adapter rating, the battery record and the timing; no throttling counter was read, and `pmset -g therm` recorded no thermal warning.

The runner now records battery and adapter state and refuses to benchmark below 20% charge.

## Long-context stress probe

A serving stress probe, not a measure of coding quality. Four distinct lanes each send a block of oMLX source (21,722–26,712 input tokens) and one follow-up, with thinking disabled, 1024 maximum output tokens and a 48K ceiling. Lanes 2 and 4 (23,722 and 21,722 tokens) fall short of the plan's 24K lower bound. Each condition ran once, from an empty cache.

| | 1 lane | 2 lanes |
| --- | --- | --- |
| Time for all four lanes (s) | 211 | 228 |
| Requests completed | 8/8 | 8/8 |
| First token, fresh request (s) | 42–53 | 47–111 |
| First token, follow-up (s) | 0.9–1.1 | 17–25 for three lanes, 1.0 for the last |
| Decode (tok/s per request) | 51 | about 11 for six requests, 52 for the last lane's two |
| Follow-up input served from cache | all but 157–200 tokens | all but 170–197 tokens |
| Peak footprint (GiB) / pressure level / new swap | 26 / 1 / 0 | 27 / 1 / 0 |
| Battery, start to end | 30% to 29% | 29% to 26% |

- **Two lanes did not help here:** the batch took 8% longer than serial. In the two-lane run, fresh prefills took turns. While one lane prefilled, the other lane's decode fell to about 11 tok/s, and a short follow-up could wait about 25 s for its first token. The last lane ran with nothing else in flight and decoded at full speed.
- This workload is almost all fresh prefill. The agent tasks mostly reuse cached input and spend time decoding and running tools, which is where two lanes gained.
- Serial prefill ran at about 500–515 tok/s. Both runs finished at full speed.
- Answers were not graded.

An earlier pair ran during the power slowdown and is in `results-superseded/`; its two-lane run took 404 s. The results above are the rerun, in [analysis/longctx-c1.json](analysis/longctx-c1.json) and [analysis/longctx-c2.json](analysis/longctx-c2.json).

## Adjustment: 48K context (invalid)

One adjustment was run, labelled `adjust-ctx48k`: two lanes, both repetitions, context ceiling 48K, aimed at compaction cost. It ran entirely during the power slowdown, with median decode of 11.4 and 12.9 tok/s. It accepted 12/16 (four timeouts) at 12.4 and 14.6 tasks/hour. **It says nothing about 48K against 32K.** It was not repeated: it needs about an hour of full load, more than this adapter can supply. The recommendation stays at 32K.

## Tasks and evaluation

All tasks use a snapshot of `pytest-parallel` at `e978e89`. [tasks/manifest.json](tasks/manifest.json) holds prompts and required scout evidence.

| Kind | Tasks | Acceptance |
| --- | --- | --- |
| Scout (on the unmodified snapshot) | s1 entry to worker assignment, s2 scheduling and group merging, s3 network isolation, s4 worker failure reconciliation | Every required path and symbol present, at least one citation, every cited file and line exists |
| Mechanic, **planted** | m1 zero weight, m2 scheduling order, m3 group merging, m4 whitespace group names | Only task files changed, external behavior check, test added without lowering assertion counts, original and agent tests pass, agent tests fail on the defect |
| Mechanic or scout from a historical defect | none | |

- **The planted defects are easy.** Existing tests already fail on each (m1: 2 tests, m2: 6, m3: 4, m4: 1), so an agent is pointed at the fault.
- **Scout grading is shallow.** It checks presence and citation validity, not conclusions. I read 2 of the 24 primary answers against the source (s2 and s4, two lanes, rep 2). Their substantive claims held; several line numbers were off by up to about 10 lines, and one condition lacked a qualifier.
- **Reference material was reachable in principle.** Agents had no network or filesystem sandbox. No tool call referred to the evaluator, base snapshot or plan.

### Changes made before the primary sweep

- The first serial condition was **discarded and the whole sweep restarted**. Its task environment did not register the repository's pytest plugin, so 30 tests failed on unmodified code, and the grader rejected correct regression tests placed in `tests/test_campaign.py`. It originally scored 5/8; regrading the retained patches and answers with the fixed grader gives 7/8. It is in `results-superseded/`.
- The s4 required strings were corrected before any scored run.

## Setup observations

- **Outgoing request**, recorded by pointing the lane commands at a stub ([evidence/outgoing-request.json](evidence/outgoing-request.json)): `chat_template_kwargs` with `enable_thinking` and `preserve_thinking` true, `thinking_budget` 2048, `max_tokens` 8192, temperature 1, top_p 0.95, top_k 20.
- **Integration probe passed** on the real model: a scout listed and read files in parallel with distinct call IDs (12.0 s), and a mechanic read, wrote and ran a command with exact output (13.0 s).
- **MTP calibration**, four separate coding prompts per mode: off, 55.7 tok/s serial and 94.9 aggregate over four requests; on, 62.1 and 81.8. MTP was active and batched (about 73–89% acceptance) and skipped exact hybrid projections. It was fixed off for aggregate speed. The sample says nothing about correctness differences.
- **Memory:** the checkpoint is 35.2 GB on disk. With the n-gram embedding table offloaded to disk by memory mapping, oMLX loaded 20.8 GB of 34.4 GB, and the idle footprint was about 13 GB. This is separate from the KV cache offload. The Metal cap stayed at Apple's default of 51.8 GB.
- **Kernels:** all five native kernel groups built and loaded ([evidence/native-kernels.json](evidence/native-kernels.json)).
- **Warnings in the server log:** RMSNorm checkpoint centering reported as ambiguous (weights left unchanged); Metal cap below the oMLX static ceiling; an occasional settle-barrier timeout on unload.
- **Missing dependency:** the model did not load until `xgrammar==0.2.9` and `apache-tvm-ffi==0.1.11` were installed.
- **Background load:** an unrelated process from another project used one CPU core throughout and was left running. Load average was about 2.6–4.1 during the sweep.

## Revisions and configuration

| Item | Value |
| --- | --- |
| Host | MacBook Pro, M1 Max, 8P+2E CPU, 24-core GPU, 64 GB; macOS 27.2.1 (26B131), arm64 |
| oMLX | `4acaf21817382d7956dc38de81693b6e9877ce1b` (0.8.5 development tip), source build |
| MLX / mlx-lm / mlx-vlm / transformers | 0.32.5 / `0d4d3d04` / `36494b42` / 5.25.1 ([full list](evidence/omlx-pip-freeze.txt)) |
| Model | `mlx-community/Qwen4-35B-A3B-oQ4e-mtp` @ `1818a053e7a73515b84be7661dd628c4db7e375f`, 35,221,034,290 bytes, 4.958 effective bits/weight (backbone 4.797), shard hashes verified |
| Base model | `Qwen/Qwen4-35B-A3B` @ `849378c8db0d4537b7c6731738147378729d8920` |
| Pi | 1.5.0, runtime release `63d4796fa623ae95f40f93f207388093e82d48990b3b45bd200547d147994345` (`config/pins.json` now pins the follow-up stack) |
| Python / Node / uv | server 3.13.17, tasks 3.15 with pytest 9.2.0 / 26.14.0 / 0.13.12 |
| Server | 127.0.0.1:18123, 4 concurrent requests, 48 GB memory guard, 2 GB hot cache, 12 GB SSD cache |
| Sampling | temperature 1.0, top_p 0.95, top_k 20, max 8192 output tokens |
| Pi lanes | thinking `low` (budget 2048), context 32768, compaction reserve 6144 and keep 8192, 2 retries; offline, no extensions, MCP, skills or context files |
| Tools | scout: read, grep, find, ls; mechanic: those plus bash, edit, write |

## Not measured

- Quality on historical defects, larger changes, other repositories or Rust.
- Any run on an adapter that holds the battery level, or a session longer than about two hours.
- 48K context (see above), 64K, or four long-context agents. Nothing here supports four 64K lanes.
- MTP on in the scored tasks, other reasoning settings, other quantizations, three lanes.
- SSD cache I/O, test CPU time apart from tool wall time, and queueing apart from prefill.
- No condition in the primary sweep was skipped.

## Using the lanes

From the repository root, with `lab/bin/lab start` first and `lab/bin/lab stop` afterwards. The lane commands act on the current directory.

```sh
lab/bin/pi-scout "Where is X configured? Cite files and lines."
lab/bin/pi-mechanic "Reject empty names in Y, add a test, run it."
lab/bin/lab pool jobs.tsv --concurrency 2
```

After the benchmarks, one two-job pool and one run of each single-lane command completed against the real server on throwaway directories.

## Reproducing

[README.md](README.md) has setup, launch and benchmark commands. `analysis/results.csv` has one row per attempt, `analysis/summary.json` the aggregates and target checks for each run id. Raw transcripts, server logs and patches are in `results/` on this machine and are not in Git.
