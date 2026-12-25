# openhours-lib (ARM 207), 2026-12-26

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 03:28 to 05:39
12-26 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Wall |
|---|---|---|---|---|---|---|---|---|
| openhours-lib, run-d287f94f | C, E | 10/10 | 5/5 | 7/8 | 0.917 over 12 (1.0) | 1.0 | delivered | 131 min |

## What worked

- Full marks on the hidden and quality sets. The locked suite ended 104 passed, 0 failed, and is strong without arm A:
  0.917 mutation over 12 conclusive changes, and 1.0 with the unit tests.

## What did not

- Capability 7/8. When the only open day of the week is a holiday, `next_opening` answers `None` instead of the same day
  two weeks on. The search for the next opening gives up after one week.
- 9 defects were left open, against a 5-run mean of 4.8, and one fix was reverted. None cost a hidden test.
