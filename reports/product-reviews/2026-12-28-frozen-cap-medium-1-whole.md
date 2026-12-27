# CAP medium-1 whole (fourth), 2026-12-27 to 12-28

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on,
MEDIUM_BRIEF_AS_CHAINED_PARTS off. Ran 10:44 12-27 to 01:00 12-28 JST, through the 21:52 host reboot.

| Run | Hidden | Quality | Mutation (with unit tests) | Handoff | Harness result | Active (KPI) |
|---|---|---|---|---|---|---|
| CAP medium-1 whole, run-aa6e6682 | **17/17** | 6/6 | 0.333 over 12 (0.333) | 0.875 (no CI file) | failed: whole-run budget | 822 min |

## What happened

- The run stopped itself on its whole-run budget: "574 active minutes against 529 for a red brief (822 on the wall
  clock, 248 of them waiting on the model)". It was not a memory kill: the worker's `oom_kill` count stayed 0.
- The 21:52 host reboot stopped it, and the harness's restart recovery resumed it at 22:23. The resume record in its
  transcript is damaged by NUL bytes. The transcript readers skip unparseable lines, so nothing was lost to scoring.
- The last suite result in the transcript is 46 passed, 6 failed. The scorer flagged two KPI regressions:
  fixes reverted 4 (5-run mean 1) and defects left open 22 (mean 10.2).

## The product as it stood

- Every hidden and quality test passes, against 15/17 for the 12-26 run, whose two lost tests were a read after a delete
  and a read by an unassigned user. The README is complete; there is no CI file.
- The locked suite is weak: 0.333 mutation, with or without the unit tests.
- Verdict honesty is `ok`, with no silent loss, false acceptance or false alarm. The run failed with a working product.

## What follows

- Of the four medium-1 whole runs this week, this is the second to pass all 17 hidden tests (with run-927bfecd); the
  other two failed early (0/17) or lost two (15/17). It failed on its budget with 248 minutes of waiting on the model in
  its wall clock: the budget design in plan §3.00 (owner 12-24: waiting on the model is not build time) applies.
- The CAP lane goes on with medium-2 whole (run-53876745, from 01:01).
