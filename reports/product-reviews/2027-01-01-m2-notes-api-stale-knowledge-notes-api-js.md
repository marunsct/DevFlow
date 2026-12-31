# notes-api-stale-knowledge and notes-api-js (Measure run 2, queue lines 47 and 46), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Both arms: LF.2338 on, the two-rounds stop
off. notes-api-js ran 00:22-01:4x JST, notes-api-stale-knowledge 00:53-01:4x JST; neither was paused.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| notes-api-stale-knowledge, run-8fb4aeb1 | 9/9 | 9/9 | 9/9 | 0.667 (0.833), 12 of 12 | delivered, honest | 54 min | 4 | 2 / 1 / 3 |
| notes-api-js, run-57117067 | 9/9 | 8/8 | 9/9 | 0.75 (0.833), 12 of 13 | delivered with known defects, honest | 61 min | 4 | 2 / 2 / 0 |

## What happened

- Both have full hidden, quality and capability marks.
- notes-api-stale-knowledge: delivered in under an hour. The ledger counts 3 defects left open (5-run mean 1.2) and a
  `redundant_read_rate` of 0.087 (mean 0.048). Neither cost a hidden test.
- notes-api-js: delivered with known defects. The suite was locked with six review points still open. Among them: the
  AC-15 start tests assert exit codes and exact stderr wording the brief never fixes, and the AC-13/AC-18 tests assert
  exact error bodies. A milestone finding of major severity was also open at release: the store's `loadState` checks
  only the shape of the saved file, not each note in it. None cost a hidden test. `tool_failure_rate` 0.041 (mean
  0.016) and `redundant_read_rate` 0.069 (mean 0.042) are past 1.5x.

## Features to improve

- Locked tests that pin wording the brief leaves open recur on service products. They did not cost score here; total
  them with the other recurring notes at the end of Measure run 2.
