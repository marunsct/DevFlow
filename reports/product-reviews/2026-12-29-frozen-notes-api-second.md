# notes-api (ARM 292), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), LF.2338 on. Ran 18:49 to 20:09 JST, the first run
whole on 30c00827 (LF.2381), not mixed.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| notes-api, run-f68f39d5 | E | 9/9 | 8/8 | 9/9 | 0.556 over 9 (1.0) | 1.0 | delivered | 80 min |

## What happened

- 80 active minutes, none paused or waiting at a gate. Five defects raised, five fixed, one left open, none reverted.
- The first build's foundation smoke failed and was fixed in `app.py`; the unit-test file then failed beside a green
  locked suite and LF.2338 rewrote it on its own (one rewrite kept, one put back).
- The scorer flagged three regressions: mutation 0.556 against a 5-run mean of 0.711, tool-failure rate 0.042 (mean
  0.019) and identical-call rate 0.034 (mean 0.023).

## The product as it stood

- Every hidden, quality and capability test passes; verdict honesty `ok`, no silent loss, false acceptance or false
  alarm.
- The locked suite is weak on its own (0.556); the unit tests take it to 1.0. Seven gaps were named at lock and left
  open: the list test checks its notes are present, never the count (`expected <= listed`); the 404 tests accept any
  `error` string where the specification fixes two bodies; refused writes never compare the list before and after;
  the health test passes on the scaffold stub. It missed `or` made `and` at `store.py` line 48.
- Against the morning run (A, D, E: 9/9, 8/8, 9/9, 0.75 (0.917), 258 min): the same marks in under a third of the
  time, with a weaker locked suite and arm A (which strengthens the suite before its last lock) off.

## What follows

- Nothing new to file. The gaps named at lock and left open are what arm A exists to close; this run is one more
  off-arm point for it.
