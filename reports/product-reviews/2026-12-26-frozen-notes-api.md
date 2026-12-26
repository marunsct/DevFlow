# notes-api (ARM 99), 2026-12-26

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 12:59 to 13:47
12-26 JST, one of four live runs.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Wall |
|---|---|---|---|---|---|---|---|---|
| notes-api, run-73f4cd61 | C | 9/9 | 8/8 | 9/9 | 0.583 over 12 (0.667) | 1.0 | delivered | 48 min (47.7 active) |

## What worked

- Full marks on every hidden set and a full handoff, in 48 minutes. The locked suite ended 11 passed, 0 failed.

## What did not

- The suite's own mutation read was 0.583: it missed `True` made `False` at `notes_api/main.py` line 58 and `or` made
  `and` at `notes_api/storage.py` line 154. Arm A (strengthen the locked suite before its last lock) was off for this
  run.
- One locked test was reclassified under dispute (`test_ac16_full_sequence_works_as_the_interface_says`).
- Two defects were left open, against a 5-run mean of 1.2. Neither cost a hidden test.
- LF.2338, LF.2349 and LF.2347 were not reached.
