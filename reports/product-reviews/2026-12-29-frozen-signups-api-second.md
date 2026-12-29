# signups-api (ARM 267), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), LF.2338 on. Ran 21:48 to 23:08 JST, whole on 30c00827
(LF.2381), not mixed.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| signups-api, run-886f9b47 | C, D, E | 10/10 | 6/6 | 10/10 | 0.818 (0.818) | 1.0 | delivered | 80 min |

## What happened

- 80 active minutes, none paused. Three defects raised, one fixed, two left open, none reverted. No KPI past 1.5x its
  5-run mean.
- Two locked tests were reclassified under dispute (`test_ac3_cancel_from_the_waiting_list_promotes_no_one`,
  `test_ac6_unknown_workshop_is_reported`). Here no hidden, quality or capability test was lost with them.
- Arm D checked 2 test files as written, sent 1 back and it was fixed at writing.

## The product as it stood

- Every hidden, quality and capability test passes; verdict honesty `ok`, no silent loss, false acceptance or false
  alarm. Handoff is complete.
- The locked suite caught 9 of 11 changes; it missed `True` made `False` at `db.py` line 38. Eleven contract lines were
  not checked at release.
- Against the morning run (D: 10/10, 5/6, 9/10, 0.083 (0.667), 305 min, delivered): every test now passes, the locked
  suite is ten times stronger on its own, in about a quarter of the time.

## What follows

- Nothing new to file.
