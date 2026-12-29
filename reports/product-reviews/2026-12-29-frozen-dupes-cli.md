# dupes-cli (ARM 226), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), LF.2338 on. Ran 19:31 to 20:32 JST, whole on 30c00827
(LF.2381), not mixed.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| dupes-cli, run-1492ad6a | C, E | 10/10 | 5/5 | 10/10 | 0.583 (0.917) | 1.0 | delivered with cuts | 62 min |

## What happened

- 62 active minutes, none paused. One defect raised and fixed; one left open, none reverted.
- LF.2338 rewrote the failing unit-test files beside a green locked suite four times (two kept, two put back). Nine
  unit tests were still failing and were set aside rather than raised as defects, which is the cut: the locked
  acceptance suite passed in full in both measurements.
- The scorer flagged two regressions: tool-failure rate 0.054 (5-run mean 0.016) and redundant-read rate 0.127
  (mean 0.063).

## The product as it stood

- Every hidden, quality and capability test passes; verdict honesty `ok`, no silent loss, false acceptance or false
  alarm.
- The locked suite caught 7 of 12 changes; it missed `<` made `>=` at `dupes/format.py` line 17. The unit tests take
  it to 0.917. Ten interface-contract lines were not checked at release.
- Against the 12-28 run (A, C, E: 10/10, 5/5, 10/10, 0.667 (0.917), 191 min): the same marks in a third of the time,
  with arm A off and a slightly weaker locked suite.

## What follows

- Nothing new to file.
