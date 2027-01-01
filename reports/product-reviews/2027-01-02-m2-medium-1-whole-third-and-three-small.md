# medium-1 whole (third), fullstack-bookmarks, notes-api-stale-knowledge, wordstats-cli (Measure run 2), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), none paused. Arms: LF.2338 is
`UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE`, "the stop" is `FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING`. Times are JST.

| Run | Arm | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|---|
| medium-1 whole, run-e5e5946c | capability lane | 17/17 | 6/6 | - | 0.25 (0.333), 12 of 12 | delivered with known defects, honest | 673 min | 16 | 28 / 6 / 27 |
| fullstack-bookmarks, run-5873a019 | line 101, both on | 8/8 | 7/7 | 7/7 | 0.417 (0.667), 12 of 12 | delivered with known defects, honest | 214 min | 13 | 22 / 2 / 18 |
| notes-api-stale-knowledge, run-a3e9ad4a | line 103, LF.2338 on | 9/9 | 9/9 | 9/9 | 0.833 (0.917), 12 of 12 | delivered with known defects, honest | 168 min | 9 | 6 / 2 / 3 |
| wordstats-cli, run-70e1ea35 | line 109, LF.2338 on | 8/8 | 6/6 | 6/6 | 1.0, 3 of 4 (thin) | delivered, honest | 44 min | 2 | 0 / 0 / 0 |

## medium-1 whole: full marks, and six hours on five tests

- Third whole medium-1 on this SHA, and the third 17/17. The chained attempts that reached part 2 ended at 16/17 and
  15/17 of the whole brief, both unfinished.
- The locked suite stood at 52 of 57 at 19:17 and 55 of 57 at the end, 01:34. The six hours between moved it by three
  tests, and the hidden tests pass in full. It shipped six criteria as deferred.
- The reviewer had named the faults of these tests before the lock: a title looked up by text that also stands in the
  reminders view, a heading name that matches two elements. Two later disputes called no test wrong (M2.21).
- The same product measured 55 and then 54 of 57, so at least one test is not stable.
- One plan of five work orders was recorded as done without a builder (M2.32). The closing review found the sprint's own
  diff empty.
- Seven fixes were put back because they broke a passing test (five-run mean 0.6).

## fullstack-bookmarks: one wrong import, then an hour of planning

- The product did not start: `import { promises as fs } from 'node:fs/promises'` names an export that module does not
  have. The fix at 00:02 was one line, and 14 of 22 tests passed at once.
- The lead then spent 00:10-00:44 on a plan that was sent back twice because no work order listed `bookmarks.spec.js`
  (M2.34). All 22 tests passed at 01:07.
- After that the fixers worked on unit tests that want the Delete control to be named exactly "Delete", while the
  specification asks for `Delete "<title>"`. Three of these tests were set aside at release.
- The first run (both arms off) took 62 minutes for the same marks.

## notes-api-stale-knowledge: pushed away from its own specification

- The specification and the README say that a `body` that is not text is stored as "". The harness's edge check asked for
  a refusal, and the product was changed to answer 400 at 00:33 (M2.30).
- The milestone review called that change blocking, because it contradicts the fixed interface. The release was held at
  01:08, the work order to undo it was written, the file was kept and nobody built it (M2.32). The product shipped with a
  README that describes another behaviour. No hidden, quality or capability test covers this.
- The first run took 54 minutes for the same marks.

## wordstats-cli: clean

- No defect was raised. This is the brief that lost a hidden test in this Measure run (7/8, M2.12); this time the word
  count of `it's` is right.

## Features to improve

- M2.30 and M2.32 together ship a known contradiction. Fix both in the same batch.
- M2.21: three more hours can be saved on a medium brief when the faults the reviewer names are repaired before the lock.
- M2.34: the plan check's price on fullstack-bookmarks was about 30 minutes.
