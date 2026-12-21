# splitbill-cli, 2026-12-21

run-0f1af766, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 19:29 JST, about 152 active minutes (the deploy's pause taken
off). The second run of this family today; the first scored 10/10, 4/4 as well.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 10/10 | 4/4 | all present | none |

## What worked

Every hidden and quality test passes and all 30 locked tests pass; the locked suite noticed 9 of 12 conclusive deliberate
changes (0.75).

## What did not

- Verdict "delivered with known defects". Locked tests are loose where they should be tight and tight where the brief is loose:
  no test shows a text-mode balance carries cents, the tolerance for the people line and for `|` lists is untested, and the
  `NaN` and `Infinity` test requires the token echoed exactly as written, which the brief does not say.
- Identical calls (3.2% against 0.6%) ran above the mean.

## Added value

A working bill-splitting command with README.
