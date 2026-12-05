# Open work

Follows the review plan in the follow-up section of [lab/REPORT.md](lab/REPORT.md). Run measurements on an idle machine on the charger in High Power mode.

FP16 activations, the hand-graded scout rubric and the primary regrade are settled in the report: keep `low` with BF16 activations.

1. **Tighten the scout contract:** 200–350 words, 3–6 file:line references, no repeated summary. Every scout answer so far runs 530–900 words and repeats its body in a closing `FINAL ANSWER` section. Then compare 32K and 48K context for scouts only. Paused 2026-12-05: an untested first cut is parked on branch `lab/scout-contract`. Its commit message lists what to check before merging. Then run scouts alone, in the order 32K, 48K, 48K, 32K: `lab/bin/lab benchmark --concurrency 2 --repetition 1 --run-id scout-32k --profile low --role scout --context 32768`. To free disk, everything untracked was deleted: the model, `.work/`, and the raw results in `lab/results*`. Run `lab/bin/lab setup` (it needs about 70 GB free) and download the model again before measuring.
2. **PR #5981:** the stack includes it. A stock-against-patched comparison needs an unpatched `020e17c` build and a `lab speed` run on each; look at the 28K and cached follow-up rows.
3. **`low-scout-nothink`:** one agent condition, if scout quality allows it.
4. **Four lanes:** retry only after the above, judged by accepted tasks/hour and tail latency.
5. **Harder tasks:** a historical bug, a two-module change, a task that needs a new test file, and a subtle scout question.
