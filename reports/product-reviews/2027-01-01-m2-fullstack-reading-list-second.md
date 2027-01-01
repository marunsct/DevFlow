# fullstack-reading-list, second run (Measure run 2, arm line 80), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). LF.2338 on, the two-rounds stop off.
Not paused. 15:23-17:33 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| fullstack-reading-list, run-8344e76c | 10/10 | 5/5 | 8/8 | 0.583 (0.833), 12 of 14 | delivered with known defects, honest | 130 min | 4 | 4 / 2 / 0 |

## What happened

- Full marks, in 130 active minutes against 85 for the first run. The page was accepted at 16:47 JST; the remaining
  46 minutes went on a second attempt.
- The second attempt began because a stranger following the README could not install, start or test the product. It
  changed the install, but the README still offers plain `npm start`, which stops with "DATA_DIR is required." The
  README's other start line, which sets `PORT` and `DATA_DIR`, gives both settings. This is a real, small fault.
- During that attempt a locked test (AC-2) failed. The dispute called the test wrong: it compared the second client's
  count with a value read too early. It was repaired.
- One locked test never passed, and no product could pass it: AC-10 types a valid title, adds the book, and expects
  "Title is required." AC-10 is not a criterion of this product, and the harness said so when it locked the suite. It
  did not hold the sprint back, because no criterion depends on it.

## Features to improve

- M2.21, two more cases: a page test that reads a value too early, and one that contradicts itself. A test named for no
  known criterion should be removed before the lock, not locked with a remark.
- When the README replay fails, give the fixer the exact failing line and run that line again after the fix.
