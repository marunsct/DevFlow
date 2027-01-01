# notes-api-change (Measure run 2, arm line 86), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Both arms on. Not paused.
16:28-21:32 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| notes-api-change, run-a6750c2f | 14/14 | 8/8 | none for this brief | 0.417 (0.417), 12 of 12 | delivered, honest | 304 min | 5 | 14 / 3 / 25 |

## What happened

- Full marks, in 304 active minutes against 71 for the run reviewed earlier today. The locked suite is the reason (M2.22):
  - It was locked at 17:32 JST with 39 of 41 tests unable to reach the service, because nothing started it.
  - At 20:08 a fixer added a `conftest.py` in the product's root that starts it, and 38 passed. A further fix gave each
    test a clean store. The dispute then corrected a test that could not pass, and at 21:24 all 41 passed.
  - The 25 open defects in the count are mostly the same unreachable service, raised once per criterion.
- The same fault ended tasks-api-change's run as failed. Here it cost about four hours instead.
- **What shipped is not clean.** `notes-api/data/notes.json` holds one note left by a test, and the release gave
  `start.sh` that folder as its default. Someone who starts the product without setting `DATA_DIR` finds a stranger's
  note in the list. Two probe reports, a debug log and three test reports were shipped too. The release said nothing
  about any of this.
- The product has no CI file, because no stack pack covers a seeded product.

## Features to improve

- M2.22 stays first in the Fix batch: both runs of a change to an existing product reviewed today with a model-written
  conftest met it.
- Before release, remove data and probe files that the run itself created.
