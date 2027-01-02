# league-api, fourth run (Measure run 2, arm line 131), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), not paused.
`FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING` on, `UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE` off; 09:38 to 11:19 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| league-api, run-7babec8a | 9/9 | 6/6 | 7/8 | 0.5 (0.75), 12 of 13 | delivered with cuts, honest | 101 min | 3 | 4 / 0 / 2 |

Earlier runs on this version: 9/9 in 139, 162 and 75 minutes; capability 8/8, 8/8 and 7/8.

## What happened

- The product passed 13 of 16 locked tests at the first round, 11:08 JST. The other three were wrong. One dispute said so
  for all three, they were repaired in under a minute, and all 16 passed at 11:13. A good example of the dispute working.
- A failing unit test was wrong as well: its fixture does not produce the table its comments describe. One attempt at it
  failed, and the release marked the test as skipped.
- Lost capability check: teams level on everything are sorted with capitals first, so "Zebras" comes before "ants". The
  brief says A to Z. `src/league.js` does it on purpose, so that the order does not depend on the locale. An earlier run
  on this version lost the same check (M2.44).
- The plan was sent back twice over the locked test file, about 21 minutes of the 101 (M2.34).

## Features to improve

- M2.34, as filed.
- M2.44 (new): an order from A to Z ignores capitals, and one test uses names that differ in them.
