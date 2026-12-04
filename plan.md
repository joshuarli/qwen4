# Qwen4 + oMLX tip + Pi: M1 Max concurrency experiment

You are working on my MacBook Pro with an Apple M1 Max and 64 GB unified memory.

Set up Qwen4-35B-A3B on the latest upstream tip of oMLX, connect the Pi coding agent, and RUN a small, reproducible experiment answering:

Can this laptop usefully run two to four concurrent local scout/mechanic lanes, and what concurrency, context limit, and serving settings should I actually use?

A scout reads code and returns a precise, evidence-backed finding. A mechanic implements a small, well-specified change and verifies it. I want reliable assistants for easy delegated work. Evaluate correctness, completed tasks per hour, individual latency, and memory behavior.

Execute the work, resolve routine setup problems, and finish with measured results and runnable launch commands. Keep this a bounded experiment, not a new orchestration platform.

## 1. Inspect the host and establish an isolated experiment

Use ~/qwen4-pi-lab, or an equivalent existing experiment directory. Keep the server environment, configuration, runner, fixtures, transcripts, results, and report together.

Inspect applicable instructions and, if available, the scout/mechanic definitions and relevant Pi configuration in ~/usr. Preserve the intent of these roles while keeping benchmark prompts small. Do not re-enable pi-subagent-bridge. Use independent Pi processes for concurrency.

Record the exact chip/GPU core count, RAM, macOS, architecture, available disk, power mode, Python, Node, existing Pi/oMLX installations, and competing local inference processes. Run native arm64. Keep the Mac on AC power during measurement; note any condition you cannot establish.

Preserve existing working trees and global Pi/oMLX settings. Use disposable checkouts or snapshots for tasks and experiment-specific agent directories. Do not terminate unrelated processes, perform an OS upgrade, change GPU wired-memory/swap limits, or install a login service to make a benchmark work.

Reuse appropriate existing tooling. Install dependencies in isolated environments where practical. Pre-fetch test dependencies so evaluated tasks can run without downloads.

## 2. Resolve and pin the actual upstream software and model

Consult current primary sources and the installed CLI help; do not assume earlier chat examples contain valid flags, package names, quant names, or reasoning settings.

- oMLX: https://github.com/jundot/omlx
- Qwen model: https://huggingface.co/Qwen/Qwen4-35B-A3B
- Candidate quant to verify: https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ4e-mtp
- Pi: https://github.com/earendil-works/pi
- Pi docs: packages/coding-agent/docs/{cli,models,models-configuration,json,rpc}.md in that repository.

Fetch oMLX's default branch, record its full HEAD SHA, and build that exact revision. Pin it for the entire experiment. Use its supported Python/dependency versions and documented build procedure, including native Metal/custom kernels where supported. Inspect kernel status and startup logs: explicitly report any relevant fallback. Do not mistake an existing app or Homebrew executable for the source build you just installed.

Resolve a real, downloadable MLX quantization of the official Qwen4-35B-A3B. Start with a supported approximately 4-bit quant; prefer the candidate above only if its files and this oMLX revision are compatible. Record repository ID, revision, actual download size, quantization metadata, chat template, and required auxiliary/MTP weights.

Estimate fit from all resident weights and runtime allocations, not the active-parameter count. If embeddings or other model data are offloaded, record that separately from KV-cache offload.

Use the native MLX inference path. If Qwen4 cannot load on the checked-out tip, diagnose against upstream source and documented dependencies. Report the exact blocker if unresolved. Do not silently substitute another Qwen generation, a cloud model, a release build, or a Transformers backend and label it the requested experiment.

Install or reuse a compatible current Pi release and record its package, version, and executable. Freeze its version too.

## 3. Bring up one shared server and prove Pi integration

Run ONE oMLX server with ONE resident Qwen4 model, bound to an unused loopback port. All Pi workers must share it.

Use experiment-specific oMLX state/cache paths and an explicit SSD-cache size limit. Verify actual configuration precedence and the running server's settings.

Start with these experimental budgets, adjusting downward if measurements require:

- Context ceiling: 32K per request, inclusive of output allowance.
- Main tasks: naturally occurring contexts around 8–16K where warranted; smaller tasks can stay smaller.
- Output allowance: up to 8K tokens per model response, accounting for reasoning as the runtime defines it.
- An initial server memory ceiling around 48 GB, if the current memory guard supports an equivalent limit; inspect its semantics and actual host headroom.
- Server request concurrency at least four, held constant across the main sweep.
- Explicit, bounded hot-cache and SSD-cache budgets.

These are starting budgets, not claims about model requirements. Do not fill context with padding or immediately run four 64K sessions. Record actual context and memory use.

Create an isolated Pi provider such as omlx-qwen4-local using the loopback /v1 endpoint and the exact ID returned by /v1/models. Verify the OpenAI-compatible API mode and current models.json schema. Set model context/output limits explicitly; local API price fields can be zero.

Use a distinct agent/config directory and session directory per worker, with identical settings. Select provider/model explicitly, exclude cloud credentials and fallbacks, and disable ambient extensions, MCP, skills, and unrelated project configuration. Preserve necessary repository instructions as fixed, explicit benchmark context. Verify current options such as --agent-dir, --mode json, --offline, --no-extensions, --no-mcp, and related resource controls with pi --help. Offline mode is not a network sandbox.

Use a small documented reasoning setting that works for these tasks. Verify how Pi's thinking controls map to oMLX and Qwen4's template; do not assume that a generic high/xhigh or enable_thinking flag has the intended effect. Follow the model's sampling guidance and record the actual outgoing request parameters.

Before timing anything, prove both:

1. A scout can search/read several files and return a grounded answer.
2. A mechanic can read a file, perform a real edit through a tool call, run a test, consume the tool result, and finish.

Check streaming tool-call arguments/IDs, assistant/tool message replay, finish reasons, reasoning handling, and token usage. A successful chat completion is insufficient. Repair integration defects before scoring model quality.

Test MTP off/on briefly on separate calibration work if supported. Keep it only if correct and helpful on this M1 Max; verify behavior under concurrent requests too. Record whether it is genuinely active and whether batching changes that. Fix the chosen configuration before the main sweep. Avoid an extensive quantization or sampler search.

## 4. Prepare eight small, objectively checkable tasks

Choose four scout tasks and four mechanic tasks from one to three locally available repositories with fast checks. Prefer real Python/CLI/configuration helpers and, where convenient, a small Rust module with already available dependencies.

Avoid heavyweight compilation. Existing focused checks should usually finish within 30 seconds. Tasks should require actual repository navigation, typically a few files and several tool calls.

Suggested scout task shapes:

- Trace a real CLI entrypoint through implementation to persisted configuration.
- Locate the implementation and tests for a specific configuration-precedence rule.
- Explain a short reproducible error using the repository, with exact paths/symbols.
- Identify affected call sites and regression checks for a proposed small behavior change.

Suggested mechanic task shapes:

- Fix an input-validation or boundary-condition defect and add a regression test.
- Repair a realistic path-with-spaces or escaping bug.
- Correct deterministic serialization/output ordering.
- Fix duplicate handling or a configuration-precedence edge case.

These are selection examples, not assertions that my repositories contain these bugs. Prefer real historical defects or small specified changes. If necessary, plant plausible defects ONLY in disposable snapshots and label them clearly. Report planted and historical tasks separately.

For every task, freeze the prompt, role, starting snapshot/revision, tool permissions, and acceptance criteria in a manifest BEFORE evaluation. Give all repetitions identical starting content. Use fresh sessions; do not expose prior answers, reference patches, future fix history, or other workers' results.

Prepare an independent evaluator:

- Scouts: required source locations/symbols and factual conclusions; verify citations against the snapshot. Grade accuracy and scope, not eloquence.
- Mechanics: evaluator-owned regression checks plus relevant existing tests, with the reference checks kept outside the agent's normal workspace. Demonstrate the intended red/green behavior before evaluation.
- Reject unrelated behavioral damage, test removal/weakening, hardcoded fixtures, and unsupported claims of completion.

The setup agent may prepare tasks and evaluators, but must not solve, rescue, or edit the evaluated agent's submission. All evaluated inference must be local Qwen4 through Pi.

Use two additional tiny calibration tasks if needed; do not tune on the scored eight tasks.

## 5. Run the same workload at concurrency 1, 2, and 4

Use a small runner launching independent Pi processes. Each attempt gets its own clean checkout, session, and logs. Scouts should have read/search tools; mechanics should have read/edit/write/shell tools. Keep each role's toolset fixed across conditions.

Run the SAME eight-task queue through a work-conserving pool of:

- One Pi worker.
- Two Pi workers.
- Four Pi workers.

Use a balanced task order so overlapping work includes scouts and mechanics. Each condition performs eight total tasks. Start the first workers together; dispatch the next task whenever a slot frees up.

Perform two repetitions per concurrency: 48 scored attempts total, if the host remains stable. Use condition order 1→2→4 for the first repetition and 4→2→1 for the second. Use one frozen task order within each repetition, optionally a second fixed order for the second repetition.

For every attempt use identical budgets across concurrency levels: initially eight minutes wall time from dispatch and at most twenty model turns. Count natural self-repair and API retries within those budgets. Stop stalled processes and cancel their outstanding server requests before reusing the worker slot. Do not provide corrective hints.

Keep quantization, reasoning, sampling, output limits, server configuration, tools, prompts, test parallelism, and background conditions fixed. Do not tune separate settings for each concurrency in the primary comparison.

Separate download/build/model-load/kernel-warmup times from steady-state task timings. Start each measured condition with the model loaded and runtime warmed, but no previously cached scored conversations. Use supported clearing of both RAM and SSD prefix caches, or fresh experiment cache directories. Allow ordinary prefix reuse within a running task. If exact cache control is unavailable, document that limitation and avoid overstating comparisons.

Record the actual overlap of inference requests and tool execution. Four running Pi processes do not prove four simultaneously decoding requests. Verify that server-side settings or a client semaphore have not accidentally serialized the experiment.

Pre-warm build dependencies consistently, isolate mutable build artifacts to prevent cross-worker locks, and record test CPU time separately from inference where observable. Do not run unrelated large builds or downloads during measurement.

Stop a condition on OOM, sustained severe memory pressure, or uncontrolled swap growth. Mark it failed/incomplete with its observations, then restore the last stable setup. Do not repeatedly force an unusable condition.

## 6. Record enough evidence to explain the result

Retain raw Pi JSONL, stderr, server logs, scout answers, patches, evaluator output, and machine-readable per-attempt results.

For JSON mode, continuously drain stdout/stderr and wait for process completion. If using RPC, follow the current lifecycle through agent_settled rather than treating prompt acceptance or agent_end as final. Count final per-response usage once; do not sum cumulative streaming usage updates.

Measure:

- Correctness by task and role, timeout/error categories, malformed tool calls, retries, and compactions.
- Queue wait before dispatch, per-task elapsed time after dispatch, and total queue makespan.
- Time to first real generated event, first actionable tool call, and completed model turn where observable. Exclude SSE keepalives; distinguish queueing from prefill when server data permits.
- Input/output/cache/reasoning tokens as reported, with missing counts marked unavailable.
- Tool/test elapsed time and model turns.
- Aggregate generated tokens per second, clearly labeled and including reasoning if counted.
- Peak server/runtime memory, system memory pressure, compression, swap delta and paging activity, cache/offload I/O, and relevant thermal/load signals.

Use lightweight macOS monitoring at a sensible interval. Distinguish pre-existing swap from new swapping. Do not double-count shared/unified memory by blindly adding process RSS and GPU allocations.

Primary throughput metric:

verified tasks per hour = accepted tasks / complete batch elapsed hours

Use end-to-end batch elapsed time, from first dispatch through the last fixed external check, for throughput and its acceptance gates. Include failures, retries, and timeouts. Keep evaluator scheduling/concurrency identical across conditions and do not put a model-based judge inside timed verification. Report agent-loop makespan separately as a diagnostic. Report all task durations, medians and worst cases; this sample is too small for confident task-level tail percentiles. Keep success-only latency separate from all-attempt latency.

## 7. Check longer contexts at the promising concurrency

After the primary sweep, run a compact paired check at concurrency one and the recommended concurrent setting, using relevant 24–32K input histories or source context.

Raise the request/context ceiling enough to leave output headroom, only for this separate check and only if memory allows. Keep that check's settings identical between serial and concurrent runs.

Use real code/tool history, not repeated filler. Include a fresh prefix and continuing tool turns that reuse it. If assembling a representative long-history case would take excessive work, run a clearly labeled serving stress probe and do not call it a coding-quality result.

Report any change in latency, memory, or correctness. Do not extrapolate success at short contexts to four 64K agents.

## 8. Make a concrete deployment recommendation

Use these provisional practical acceptance targets. Freeze them before scoring; report misses honestly rather than moving targets afterward.

- Quality: at least 14/16 accepted attempts per concurrency across the two repetitions, at least 6/8 within each role, and no more than one additional failure relative to serial.
- Responsiveness: median scout time at most two minutes and median mechanic time at most five minutes. Also show the worst cases and timeout counts.
- Two workers: at least 1.25× serial verified-task throughput.
- Four workers: at least 1.5× serial throughput and 1.15× two-worker throughput.
- Host behavior: no OOM, serving crashes, persistent memory-pressure warning, sustained new swapping, or prolonged worker starvation.

These are decision thresholds for this small pilot, not statistical proof. Inspect apparent quality regressions with matched reruns when necessary. Do not claim the model is generally reliable based on eight task types.

If quality fails at concurrency one, say so: batching cannot repair that capability limitation. If two workers are useful but four mostly add latency, recommend two. Distinguish an interactive recommendation from an acceptable background-batch setting.

If a concrete bottleneck suggests one cheap adjustment, make it, label it separately, and rerun the affected comparison. Keep the primary results. Do not expand into a multi-day tuning campaign.

## 9. Deliver a usable setup and a candid report

Leave behind a small reproducible runner with setup/start/status/stop/benchmark commands, pinned versions/configuration, the task manifest, raw logs, results.json/CSV, and REPORT.md. Provide a launch command for one scout and one mechanic plus a pool command for the recommended concurrency.

The report must lead with:

1. Whether Qwen4 was useful on the selected easy tasks.
2. Whether two concurrent lanes were worthwhile.
3. Whether four were worthwhile.
4. The recommended quant, reasoning setting, MTP state, concurrency, and per-lane context budget.
5. The limiting factor and what remains unmeasured.

Include a table comparing concurrency, accepted scout/mechanic tasks, verified tasks/hour, median/worst latency by role, memory pressure, swap growth, and errors. Include exact software/model revisions and explain every skipped condition.

Keep ordinary Pi defaults intact and provide explicit commands for opting into this local setup. No cloud baseline or paid inference is required for this experiment.

Finish with actual observations, not predicted performance from an M5 Ultra benchmark.
