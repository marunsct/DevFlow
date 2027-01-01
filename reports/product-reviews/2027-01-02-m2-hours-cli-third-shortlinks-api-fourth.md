# hours-cli, third run, and shortlinks-api, fourth run (Measure run 2, arm lines 117 and 121), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), neither paused. hours-cli:
`FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING` and `UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE` both on; 04:09 to 06:38 JST.
shortlinks-api: the first on, the second off; 05:28 to 06:31 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| hours-cli, run-2666f4fd | 9/9 | 6/6 | 8/8 | 0.75 (0.833), 12 of 12 | delivered with known defects, honest | 149 min | 7 | 9 / 1 / 5 |
| shortlinks-api, run-83d55845 | 8/8 | 4/4 | 7/7 | 0.625 (1.0), 8 of 9 | delivered, honest | 62 min | 2 | 3 / 2 / 0 |

Earlier runs on this version: hours-cli 9/9 in 137 and 68 minutes; shortlinks-api 8/8 in 113, 79 and 64 minutes.

## What happened: hours-cli

- **The shipped product can lose hours, and the hidden tests do not see it.** A file with `acme` (2.5 h), `birchwood`
  (1.0 h) and `Acme` (1.0 h) reports a total of 3.5, not 4.5, with no warning. Checked by running the shipped program.
  `hours/src/aggregate.js` skips a line whose client differs only in case from one already seen.
- The product was right until the last rounds. One locked test, `--month 2026-11 reports only that month's lines`, has an
  `Acme` line in its own fixture but expects only `acme` and `birchwood`.
- The repair of two other tests corrected this one as well. The harness put the wrong version back three times, because
  the repair had not been sent for it (05:40, 05:51 and 05:54 JST).
- At 06:31 the dispute ruled that the brief supports the other side. The ruling was past the cap, so the suite stayed
  locked. Four minutes later a fixer changed the product to satisfy the test, and the suite passed 26 of 26.
- The code review then found the lost hours (major). Its fix was undone because it broke the wrong test. Two unit tests
  that were right about this were marked as skipped at release.

## What happened: shortlinks-api

- 15 of 17 locked tests passed in the first round, all 17 at 06:21 JST. Two real faults were fixed: links created at the
  same moment were not all kept, and AC-16. There was no dispute and no release hold.
- The locked suite alone caught fewer planted faults than before (0.625, against an average of 0.857 over three runs).
  With the unit tests it caught all of them.

## Features to improve

- M2.42 (new): once a test is ruled wrong, no fixer may change the product to satisfy it, even when the ruling is past
  the cap. A wrong expectation the repair corrects along the way should be judged, not put back unseen.
