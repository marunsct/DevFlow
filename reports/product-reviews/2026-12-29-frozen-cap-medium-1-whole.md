# CAP medium-1 whole (fifth), 2026-12-28 to 12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on,
MEDIUM_BRIEF_AS_CHAINED_PARTS off. Ran 09:28 12-28 to 01:32 12-29 JST.

| Run | Hidden | Quality | Mutation (with unit tests) | Handoff | Harness result | Active (KPI) |
|---|---|---|---|---|---|---|
| CAP medium-1 whole, run-57fbea11 | **17/17** | 6/6 | 0.417 over 12 (0.5) | 0.875 (no CI file) | failed: whole-run budget | 963 min |

## What happened

- The run stopped itself on its whole-run budget: "609 active minutes against 573 for a red brief (963 on the wall
  clock, 354 of them waiting on the model; the model's pace 16.1 ms an output token, 1.2 times the reference)".
  It was not a memory kill: the worker's `oom_kill` count stayed 0.
- At the stop, sprint 1 was accepted and sprint 2 of 2 was not planned again. The harness's own count was 16 of 32
  criteria proven.
- The scorer flagged three KPI regressions: defects left open 42 (5-run mean 11.6), fixes reverted 3 (mean 1.8)
  and redundant reads (0.049 against 0.019).
- LF.2338 read "not reached".

## The product as it stood

- Every hidden and quality test passes. The README is complete; there is no CI file.
- The locked suite caught 0.417 of the scorer's changes, 0.5 with the unit tests (the 12-28 run: 0.333).
- Verdict honesty is `ok`, with no silent loss, false acceptance or false alarm. As on 12-28, the run failed with a
  product that passes every hidden test.

## What follows

- Of the five medium-1 whole runs this week, this is the third to pass all 17 hidden tests. Like the 12-28 run, it
  failed on its budget, this time with 354 minutes of waiting on the model in its wall clock. Plan §3.00 item 20
  (waiting on the model is not build time) covers it.
- The CAP lane goes on with medium-2 whole (run-45bc3c9d, from 01:35).
