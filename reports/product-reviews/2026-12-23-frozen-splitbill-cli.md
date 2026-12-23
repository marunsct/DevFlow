# splitbill-cli (ARM 29), 2026-12-23

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 57de4b64, then 1c95d483 from 19:23 JST (LF.2368;
`mixed_versions`). LF.2338 on. Ran at ten runs at once (17:52-21:32 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| splitbill-cli, run-0c4e1229 | A, E | 10/10 | 4/4 | 7/7 | 0.833 (0.917) | 220 min |

## What worked

- Every hidden, quality and capability test passes.
- Arm A offered 4 tests and kept 3 (1 refused as noticing no change), moving the locked suite's own measure from 0.8
  to 1.0; the scorer's 0.833 for the locked suite is shared with two other runs, behind only two (0.917) this week.

## What did not

- The run failed at 19:05 JST: Node's JUnit reporter escaped the `"` in two test titles twice (`&amp;quot;`), the
  parsed names kept `&quot;`, and the harness sent two tests that ran as "never collected" back to the suite author
  five times. The harness's own bug: fixed in general (LF.2368), deployed 19:23 and the run resumed 19:29.
- Handoff 0.833; two defects were left open; tool failures (3.6%) and identical calls (3.6%) were above the five-run
  mean (1.7%, 1.1%).

## Added value

A correct CLI with a strong locked suite. The one failure was the harness misreading a test report, now fixed for
every stack whose reporter escapes twice.
