# notes-api-js and fullstack-bookmarks, fourth runs (Measure run 2, arm lines 130 and 128), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), neither paused. notes-api-js:
`UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE` on, `FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING` off; 08:12 to 10:41 JST.
fullstack-bookmarks: both off; 08:04 to 10:55 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| notes-api-js, run-68e2b16f | 9/9 | 8/8 | 9/9 | 0.667 (0.917), 12 of 12 | delivered with cuts, honest | 149 min | 8 | 3 / 2 / 3 |
| fullstack-bookmarks, run-c42c824a | 8/8 | 7/7 | 7/7 | 0.833 (1.0), 12 of 14 | delivered with known defects, honest | 170 min | 9 | 4 / 3 / 3 |

Earlier runs on this version: notes-api-js 9/9 in 58, 130 and 61 minutes; fullstack-bookmarks 8/8 in 169, 62 and 214.

## What happened: notes-api-js

- One locked test was wrong and was repaired at 09:45 JST; all 11 passed from then on. Release came 56 minutes later.
- The plan was sent back twice before the build and twice after it, over the locked test file (M2.34): about 32 minutes.
- The unit tests on a body that is not an object were fixed twice; the last fix held.

## What happened: fullstack-bookmarks

- All 19 locked tests passed at the first round, 09:46 JST. Release came 69 minutes later.
- **The README's start line does not work in what ships.** `sh start.sh` stops with "DATA_DIR is not set". The harness found
  this at 10:42 by starting the product as a stranger would, and held the release for it. The plan had two work orders
  for it and no file to change ("0 of 0 files"), so the same fault shipped 13 minutes later (M2.32).
- The first hold, at 10:06, did its work: a tag that is a list is refused, and three unit test and page files changed.
- 20 minutes went on a unit test called a regression. It pinned the old answer, which the first hold had changed on purpose;
  one fixer broke 26 tests over it and was undone.

## Features to improve

- M2.32: the clearest case so far, because the fault stops a new owner at the first command.
- When a start script stops for want of `DATA_DIR`, give it the packs' default at release, as is done for other stacks.
