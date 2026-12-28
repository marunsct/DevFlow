# numerals-lib (ARM 278), 2026-12-28

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 15:47 to 18:23
12-28 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| numerals-lib, run-a4312367 | A, C, D | 7/8 | 6/6 | 6/6 | 1.0 (1.0) | 1.0 | delivered with known defects | 156 min |

## What happened

- **Silent loss and false acceptance.** The product reads mixed-case numerals wrongly: `from_roman("MmXxIv")`
  answers 1014, not 2024.
  - Its case fold drops the second of two adjacent same letters written in different cases. The locked suite never
    posts such a numeral, and it stood at 122 passed, 0 failed at the milestone review.
- The milestone review found this. It gave the finding [blocking], quoted the line in `_canonical.py`, and named AC-2.
  The finding was recorded minor and shipped open. The release names it as a known defect, and the scorer marks the
  run a false acceptance. Added to plan item 23, the first such finding there with a hidden test lost.
- The locked suite caught all 9 conclusive deliberate changes. Arm A (LF.2347) had nothing to add. A full mutation
  score did not show the case rule was held.
- Arm D (LF.2349) checked 1 test file as it was written. It was sent back 3 times and fixed each time.
- One fix was reverted. The scorer flags this and the identical call rate as regressions.

## Filed

- Plan §3.00 item 23 extended: a filtered blocking finding with a hidden test lost.
