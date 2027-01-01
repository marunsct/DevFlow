# openhours-lib, fourth run (Measure run 2, arm line 120), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), not paused.
`FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING` and `UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE` both off; 04:29 to 07:28 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| openhours-lib, run-f79723fb | 10/10 | 5/5 | 6/8 | 0.5 (0.667), 12 of 12 | delivered with known defects, honest | 179 min | 11 | 9 / 4 / 9 |

Earlier runs on this version: run-ed4dbb6f 10/10 in 179 minutes (capability 8/8), run-af434eb7 10/10 in 207 (7/8), and
run-5d9eb950 in 198 (scored 0/10 by a miss of the scoring rig, not of the product).

## What happened

- **A shop that opens one day a week can be told it never opens again.** With `Mon 9:00-17:00`, asked on Monday at 18:00,
  `next_opening` returns `None`. Checked by running the shipped library. The search looks at seven days counting today, so
  it stops one day before the same weekday comes round. A comment beside it says the walk is "provably long enough".
  Both lost capability checks are this fault.
- The locked suite did not have this case, and passed 29 of 29 from 06:41 JST. Release came 47 minutes later.
- Of two disputed tests, one was found wrong. Two repairs of it were undone as worse before a third was kept (M2.38).
- The release hold answered one open review finding about `next_opening`, but the finding still ships as open (M2.36).
- The query code was copied from `schedule.py` into `__init__.py` rather than corrected where it was. The review named
  this (major), and it shipped.

## Features to improve

- Test design: when a rule repeats over a cycle (a week, a month), one test asks just after the only occurrence.
- M2.36 and M2.38, further cases.
