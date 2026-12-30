# openhours-lib (Measure run 2, queue line 4), 2026-12-30

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Arms: LF.2338 off,
`FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING` off (the both-off cell). Ran 13:16 to 16:34 JST, alongside five other runs.

| Run | Hidden | Quality | Capability | Mutation | Handoff | Verdict | Active (paced / waited) |
|---|---|---|---|---|---|---|---|
| openhours-lib, run-5d9eb950, as scored | 0/10 (rig miss) | 0/5 | 0/8 | 0.583 (12 of 12) | 0.833 | delivered with known defects | 198 min (160 / 38) |
| the same, rig fixed (side record, LF.2455) | 10/10 | 5/5 | 8/8 | - | - | - | - |

## What happened

- The library is right: with the rig fixed it passes every hidden, quality and capability test. The 0/10 was the rig's:
  this library parses the week into the days alone (`parse_week(text) -> dict`), a class holds them with the holidays
  (`Shop(by_day=..., holidays=...)`), and the functions take the shop and one `datetime`. The rig never built a class
  from a parser's output. It now does, last, after every shape it found before (LF.2455; the fifth proven shape).
  The run's own record stays as scored; the side record is `data/bench/rig-fixed/run-5d9eb950-...json`.
- The run was long and churned: 12 test rounds, 10 defects raised, 3 closed, 2 fixes reverted, one re-plan, 15.0M
  input tokens (76% from cache), 325 model calls. AC-6 (hand-typed variations such as `10:0`) never passed the locked
  suite and shipped deferred; 9 locked AC-6 tests were reclassified under dispute. The hidden tests of those variations
  pass, so the deferral under-claims.
- A harness false finding cost part of that: schema conformance read the spec's example `Interval(time(9, 0), ...)` as a
  field of `Shop` and raised "Shop lacks field(s) Interval"; the fixer added a meaningless `Interval` field to `Shop`.
  Filed as M2.3 (`docs/improvement-plan.md`).
- The README never shows how to use the library (handoff 0.833).

## Features to improve

- M2.3: a constructor call in a record's example is not a field; read a backticked `name: type[...]` pair whole.
- AC-6's nine disputed tests and the deferral, against hidden tests that pass, suggest the locked suite held the
  product to stricter readings of "small differences" than the brief; worth a look with the dispute records in the
  Fix batch.
