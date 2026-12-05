# Open work

Follows the review plan in the follow-up section of [lab/REPORT.md](lab/REPORT.md). Run measurements on an idle machine on the charger in High Power mode.

1. **Settle FP16 quality.** Run a matched pair at two lanes, `low` then `low-fp16`, and add a second pair in reverse order if they disagree:
   `lab/bin/lab benchmark --concurrency 2 --repetition 1 --run-id s2-low --profile low`
   `lab/bin/lab benchmark --concurrency 2 --repetition 2 --run-id s2-low-fp16 --profile low-fp16`
   The single existing `low-fp16` run (`lab/results/s2-low-fp16`, 6/8) was clean. Adopt FP16 if scouts hold up under the rubric.
2. **Grade scouts by hand** against `lab/tasks/scout-rubric.json`: both rep 1 runs in `lab/results-superseded/s2-before-high-power/`, plus the FP16 runs. Scout answers are 530–900 words; the review's target is 200–350.
3. **Regrade the primary sweep** with `lab/bin/lab regrade primary`. This shows how lenient the old mechanic check was. Update the primary table, or note the difference.
4. **Tighten the scout contract:** 200–350 words, 3–6 file:line references, no repeated summary. Then compare 32K and 48K context for scouts only.
5. **PR #5981:** the stack includes it. A stock-against-patched comparison needs an unpatched `020e17c` build and a `lab speed` run on each; look at the 28K and cached follow-up rows.
6. **`low-scout-nothink`:** one agent condition, if scout quality allows it.
7. **Four lanes:** retry only after the above, judged by accepted tasks/hour and tail latency.
8. **Harder tasks:** a historical bug, a two-module change, a task that needs a new test file, and a subtle scout question.
