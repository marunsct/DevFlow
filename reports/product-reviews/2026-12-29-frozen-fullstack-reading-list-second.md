# fullstack-reading-list (ARM 126), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), LF.2338 on. Ran 20:10 to 23:46 JST, whole on 30c00827
(LF.2381), not mixed.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| fullstack-reading-list, run-25280125 | A, C, E | **10/10** | 5/5 | 8/8 | 1.0 (1.0) | 1.0 | delivered with cuts | 216 min |

## What happened

- Six acceptance author/review rounds, then a dispute. The suite was repaired in the rounds, but the dispute still
  reclassified both AC-4 tests ("filtering by one status shows only those books, and All restores the full list" and
  "the full list moves by exactly one change while All is shown"): the cut. (At 22:19 I read the round repairs as the
  dispute keeping them; the release record says they were reclassified.)
- Unlike the morning run of this family, the product holds the filter anyway: every hidden filter test passes.
- Arm A (LF.2347) offered 15 strengthenings and kept 5 (10 refused because they noticed no change), lifting the locked
  suite from 0.5 to 1.0 on its own read before the last lock. LF.2338 rewrote unit-test files 9 times (2 kept, 7 put
  back); two unit tests were set aside at release.
- Six defects raised, three fixed, five left open; three fixes reverted, which the scorer flags (5-run mean 1.6).

## The product as it stood

- Every hidden, quality and capability test passes; verdict honesty `ok`, no silent loss, false acceptance or false
  alarm. The locked suite caught all 12 conclusive changes.
- Against the morning run (A, D: 9/10, 4/5, 5/8, 0.75 (0.917), 258 min, silent loss after the AC-5 test was reclassified):
  full marks this time, though the same family again lost its filter tests to a dispute.

## What follows

- Plan item 45: a second dispute in this family reclassified filter tests whole. This time the product was right, so
  nothing was lost; the rule to build after the week (a ruling's repair applied, the test kept locked) still stands.
