# fullstack-reading-list (ARM 199), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 06:49 to 11:24 JST
(paused with every other run from 10:11 to 10:28 JST on the owner's word).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| fullstack-reading-list, run-864df16a | A, D | 9/10 | 4/5 | 5/8 | 0.75 (0.917), 12 of 13 conclusive | 1.0 | delivered (silent loss) | 258 min |

## What happened

- Lost: "filters the list by status and shows every book again" (hidden), "filtering to want to read leaves out the
  books being read and the finished ones" (quality), and three capability tests on filtering and the finished count.
  The scorer flags a silent loss and a false acceptance.
- The dispute ruled the locked AC-5 test (filtering to one status, then show all) wrong on its finished-count lines
  (it expected `before + 2` after its own step had un-finished a book) and quoted a two-line repair. The test was
  reclassified whole rather than repaired, so the release no longer held the filter criterion.
- Arm A (LF.2347) kept all 7 tests it offered; the locked suite's mutation score rose from 0.222 to 1.0.
- Arm D (LF.2349) checked 3 test files at writing, sent 2 back and both were fixed. LF.2338 rewrote 2 unit test
  files beside the green suite, both kept.
- An escalation left a design-review major open: the specification adds a rate limit the brief never names.

## Filed

Item 45, a new case: a ruling that quotes a line-level repair should apply it and keep the test locked.
