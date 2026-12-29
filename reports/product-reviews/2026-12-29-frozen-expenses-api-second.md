# expenses-api (ARM 143), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), LF.2338 on. Ran 15:15 to 19:30 JST. Mixed versions:
built on cba9b18e, paused 16:21 by the RAM guard, resumed 18:47 on 30c00827 (LF.2381, which this run did not reach).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| expenses-api, run-27277949 | C | 10/10 | 6/6 | 7/7 | 0.333 (0.667) | 1.0 | delivered with cuts | 102 min |

## What happened

- 102 active minutes of 248 on the wall clock; 147 of them were the guard's pause while host memory dipped.
- One locked test was reclassified under dispute (`test_ac1_amount_written_as_a_number_and_as_a_string_is_the_same_amount`),
  the only cut the record names. Two unit tests were set aside because the locked suite passed in full while they failed.
- The scorer flagged two KPI regressions: fixes reverted 1 (5-run mean 0.2) and defects left open 3 (mean 1).

## The product as it stood

- Every hidden, quality and capability test passes; verdict honesty `ok`, no silent loss, false acceptance or false
  alarm.
- The locked suite is weak: 0.333 mutation. It did not notice `==` made `!=` at `main.py` line 201, or `and` made `or`
  at line 223. The unit tests lift it to 0.667. Five interface-contract lines (AC-4's 404 and 422 for a bad id among
  them) were not checked at release.
- Against the 12-29 04:20 run (D, E: 10/10, 6/6, 6/7, 0.667 (0.917), 275 min): the same hidden marks, one more
  capability test, a weaker locked suite, in under half the active time.

## What follows

- Nothing new for the plan. The disputed test that was reclassified whole is item 45's shape. The weak locked suite is
  what arm A strengthens; it was off here.
