# Experiment state

Date: 2026-12-03/04. Repo: `/Users/josh/d/qwen-experiment` (no git remote). User asked to execute `plan.md`: bounded Qwen4-35B-A3B + latest upstream oMLX tip + Pi local concurrency experiment on this M1 Max 64 GB MacBook. Keep everything in this repo under `lab/`; `.work/` only disposable clones/venvs/scratch. Do not alter global Pi/oMLX settings or stop unrelated processes.

## Fixed upstream/model facts

- Host observed: Darwin 27.2.0/ macOS 27.2.1, arm64, AC power, 64 GiB RAM, ~126 GiB free at start, no competing oMLX/MLL/llama/Ollama/LM Studio processes. Xcode 27.2 and Metal toolchain exist. Python3 default 3.15.1 lacks working venv; use `uv venv` + `uv pip`.
- oMLX default HEAD pinned: `4acaf21817382d7956dc38de81693b6e9877ce1b` (2026-12-04, version 0.8.5 development tip). Clone: `.work/src/omlx`. Build running in bg shell `d7c49c`, log `lab/evidence/omlx-build.log`, command created `.work/venv-omlx` with python3.13 and ran `make install PYTHON=/Users/josh/d/qwen-experiment/.work/venv-omlx/bin/python` in clone. Xcode/custom kernels should build.
- Pi upstream HEAD at clone time: `203feefb97725c489576acdab3669b173778442d`, but evaluated executable is existing pinned Pi 1.5.0 at `/Users/josh/.local/bin/pi` -> `~/.local/share/pi-runtime/current`; do not modify it. Pi 1.5.0 supports `PI_CODING_AGENT_DIR` (there is no `--agent-dir` in the installed CLI), `--session-dir`, `--mode json`, `--offline`, `--no-extensions`, `--no-mcp`, `--no-skills`, `--no-context-files`, `--tools`, `--thinking`, models.json `samplingParamsByThinkingLevel`, `thinkingFormat: qwen-chat-template`, and `thinkingTokenBudgetField: thinking_budget` (verified in installed bundled dist).
- Model: `mlx-community/Qwen4-35B-A3B-oQ4e-mtp`, revision `1818a053e7a73515b84be7661dd628c4db7e375f`, official base `Qwen/Qwen4-35B-A3B` revision `849378c8db0d4537b7c6731738147378729d8920`. Candidate total download 35,221,034,290 bytes = 32.802 GiB. README says resident weights 35.2 GB/32.8 GiB with ngram resident, or 22.4 GB/20.9 GiB with SSD ngram offload; KV/runtime extra. Quant metadata: complete checkpoint 4.958 effective bits/weight; language backbone 4.797; files include MTP head. Requires trust_remote_code. Download running in bg shell `44ab55`, log `lab/evidence/model-download.log`, into `lab/models/Qwen4-35B-A3B-oQ4e-mtp` using huggingface_hub snapshot_download pinned revision.
- generation_config: temperature 1.0, top_p 0.95, top_k 20, eos `[248046,248044]`, do_sample true.
- Qwen4 config: `qwen4_moe`, VLM conditional generation, 40 layers, 256 experts/8 active, max positions 1,048,576, MTP one layer, PLE ngram table. oMLX model_settings has `qwen4_ple_ssd_offload` exactly for this table.

## Intended server/Pi config (not yet proven)

Use one server only, loopback port probably 18123. Planned command through lab runner: `.work/venv-omlx/bin/omlx serve --model-dir lab/models --host 127.0.0.1 --port 18123 --max-concurrent-requests 4 --memory-guard-gb 48 --paged-ssd-cache-dir lab/omlx-state/cache --paged-ssd-cache-max-size 12GB --hot-cache-max-size 2GB --initial-cache-blocks 256 --log-level info` with `OMLX_BASE_PATH=lab/omlx-state`. CLI takes precedence. oMLX memory guard custom ceiling is process memory ceiling, custom static reserve 2 GiB; dynamic ceiling is pinned value, Metal cap can lower. Use trust_remote_code=true, qwen4_ple_ssd_offload=true, max_context_window=32768, max_tokens=8192, temperature/top_p/top_k as above, mtp initially calibration-dependent. Per-model settings live at `$OMLX_BASE_PATH/model_settings.json` format `{version:3,models:{MODEL_ID:{...}}}`. oMLX accepts request `chat_template_kwargs`, top-level `thinking_budget`, and aliases max_tokens/max_completion_tokens.

Pi custom provider planned: provider `omlx-qwen4-local`, baseUrl `http://127.0.0.1:18123/v1`, api `openai-completions`, dummy apiKey, model id exact `/v1/models` id. contextWindow 32768, maxTokens 8192, cost zero, reasoning true, compat `thinkingFormat: qwen-chat-template`, `thinkingTokenBudgetField: thinking_budget`, explicit conservative compatibility only after probing. Sampling params temperature 1.0/top_p .95/top_k 20. Pi thinking `low` gives default budget 2048 and qwen-chat-template sends `chat_template_kwargs={enable_thinking:true,preserve_thinking:true}`; top-level `thinking_budget` is accepted by oMLX. Pi `--thinking off` sends enable false. Need verify outgoing params in server trace/log or probe evidence.

Pi role intent inspected in `~/.pi/agent/agents/{scout,mechanic}.md`: scout read-only inventory/evidence, no edits; mechanic applies specified change, runs named check, reports proof. Existing definitions include subagent/bridge policy; plan explicitly says do not re-enable bridge and use independent Pi processes, so benchmark roles must preserve read-only vs implementation intent but omit subagent tools/permissions. Use `--no-extensions --no-mcp --no-skills --no-context-files --offline`, separate agent/session dirs per worker. Scout tools `read,grep,find,ls`; mechanic `read,bash,edit,write,grep,find,ls`.

## Task selection decision

Use one locally available repo, `~/repos/pytest-parallel`, clean at commit `e978e89` (small Python repo; original must not be modified). One repo is allowed by plan (“one to three”). Copy without `.git` as frozen base fixture. Use injected, clearly labeled planted defects for mechanics. Keep evaluator/reference checks outside evaluated workspaces. Python task venv: `.work/venv-task` created by `uv venv --python 3.15`; install pytest 9.2.0 (version in pytest-parallel uv.lock) via `uv pip --python`, because python3.15 lacks pip/venv. Tests can run with `PYTHONPATH=src .work/venv-task/bin/python -m pytest ...`.

Planned scouts (all factual, require several files/tools):
- S1 trace `pytest -j 2` from CLI registration through planning to worker assignment; exact files/symbols/tests.
- S2 locate count-balanced LPT scheduling and file-group merging implementation/tests; explain tie-breaking.
- S3 explain worker-only network isolation and loopback exceptions; exact files/symbols/tests.
- S4 identify malformed/truncated worker JSONL and premature-exit reconciliation; exact files/symbols/tests.

Planned mechanics (planted defects in copies):
- M1 `validate_weight` zero accepted due planted `< 0.0` instead of `<= 0.0`; fix validation and regression.
- M2 LPT ordering planted ascending rather than descending weight; restore count-balanced LPT and regression.
- M3 group merging planted broken by overwriting first group index rather than union; restore transitive merge and regression.
- M4 whitespace-only group names accepted due planted validation; fix validation and regression. (May improve/change if too trivial; all mechanics must include real edit + run test.)

## New implementation state

- `lab/lab.py` + `lab/bin/lab` now implement server start/status/stop, Pi lane config, frozen fixture preparation, benchmark execution, external evaluation, monitoring, integration probe, and analysis. `lab/mechanic_check.py` is the independent mechanic oracle. Red/green verified: all four planted defects fail and pristine fixture passes. Committed as c0d6dfd plus a later uncommitted analyze/PI_CODING_AGENT_DIR correction.
- Important correction: installed Pi 1.5.0 has no `--agent-dir`; use env `PI_CODING_AGENT_DIR=/Users/josh/d/qwen-experiment/lab/pi-agents/wN`. A no-server CLI test proved custom provider config is read: failure was `Connection error`, not unknown provider. Pi `--mode json` implies print mode when noninteractive (upstream main.ts lines around mode selection).
- `pytest==9.2.0` installed in `.work/venv-task` using `uv pip`; use `PYTHONPATH=src .work/venv-task/bin/python -m pytest`.

## Important process state and next steps

1. Wait for kernel build retry `5d9abb` and download `44ab55`; Metal toolchain download `e996cd` is in progress because kernel compile failed with `cannot execute tool 'metal' due to missing Metal Toolchain`; inspect logs, kernel status with `.work/venv-omlx/bin/python -c "from omlx.custom_kernels import native_kernel_status; print(native_kernel_status())"`; record versions/revisions/files/sizes.
2. Create runner scripts in `lab/bin` / `lab/lab.py`: setup config, start/status/stop server, write isolated Pi agent dirs, prepare frozen fixture/attempt copies, probe integration, benchmark work-conserving pools, monitor memory, evaluate, analyze/report. Commit as you go. Repo has no remote, so pushes impossible unless user adds one.
3. Start server, inspect `/v1/models`; set exact model id in generated Pi `models.json`; configure per-model settings. Prove simple chat plus scout and mechanic integration, including streaming tool-call args/ids, replay, finish_reasons, usage, thinking behavior. Test MTP off/on briefly and fix choice.
4. Prepare manifest/evaluators, demonstrate red/green on planted/reference copies, freeze acceptance gates before scoring.
5. Run 8 tasks x concurrency {1,2,4} x 2 reps (order rep1 1,2,4; rep2 4,2,1), 8min/20 turns each, identical settings. Monitor memory/swap/pressure. Analyze verified tasks/hour. Then long-context paired probe. Write REPORT.md.

## Host/instructions constraints

- Do not use pi-subagent-bridge. Do not edit `~/usr` or original repos. Do not commit secrets. No cloud baseline. Do not terminate unrelated processes. Use POSIX shell, `rg`/`fd`, `jaq` for JSON/YAML if needed.
- Must run `standards select --base <revision before work>` and apply coding standards gate before reporting done. Initial commit before experiment work was `39dd4e9`.
- Commit as you go with Conventional Commits. No remote is configured, so note unpushed state.

## Download/kernel status update

- `hf_transfer` is not supported by huggingface-hub 2.5 (`HF_HUB_ENABLE_HF_TRANSFER` constant absent). `aria2c` is installed at `/opt/homebrew/bin/aria2c`; a bounded one-file test is in `.work/tmp/aria-test` to decide whether to replace the slow xet snapshot download. Current unauthenticated xet snapshot is very slow: about 7 GiB of 32.8 GiB after ~35 minutes. Incomplete data is under `lab/models/Qwen4-35B-A3B-oQ4e-mtp/.cache/huggingface/download`.
- Direct single-range urllib speed test was only ~1.38 MB/s per connection, so parallel ranged download is necessary.
- Metal toolchain download is `e996cd`, log `lab/evidence/metal-toolchain.log`, about 230/839 MiB when last checked. After it finishes retry `cd .work/src/omlx && PATH=/Users/josh/d/qwen-experiment/.work/venv-omlx/bin:$PATH make kernels PYTHON=/Users/josh/d/qwen-experiment/.work/venv-omlx/bin/python`; capture `native_kernel_status()`.
- Pi custom-provider configuration is proven parseable; no-server attempts produce connection errors and retries. Use `PI_CODING_AGENT_DIR` env, not CLI.
- Restarted model download as background `15a464` with `HF_XET_HIGH_PERFORMANCE=1`, log `lab/evidence/model-download-highperf.log`, after stopping only the experiment-owned prior downloader pid 32822. huggingface_hub/xet documents high-performance mode as the supported replacement for removed hf_transfer; partial xet files are intended to resume. Removed only self-created `.work/tmp/aria-test` sparse test download.
- Mock OpenAI-compatible end-to-end Pi validation passed before model download completed: scout process used a read tool, replayed the tool result, exited 0, emitted JSON events/finish reasons, and runner extracted final text. Captured outgoing Pi requests exactly include `stream:true`, `stream_options.include_usage:true`, `max_tokens:8192`, `temperature:1`, `top_p:.95`, `top_k:20`, `thinking_budget:2048`, and `chat_template_kwargs:{enable_thinking:true,preserve_thinking:true}` for `--thinking low`. No reasoning_effort/store field. This validates the conservative Pi compatibility configuration shape; oMLX acceptance still must be proven. Mock was stopped and lane configs restored to port 18123.
