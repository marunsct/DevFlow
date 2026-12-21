# expenses-api, 2026-12-21 (second run)

run-aa98831f, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 21:28 JST, about 99 active minutes. The first run of this
family today scored 10/10, 6/6 as well.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 10/10 | 6/6 | all present | none |

## What worked

Every hidden and quality test passes and all 14 locked tests pass; verdict delivered.

## What did not

- The locked suite noticed 4 of 12 conclusive deliberate changes (0.33; 0.50 with the unit tests).
- Tool failures ran at 3.7% against a five-run mean of 0.2%.
- Locked tests pin more than the brief says: three refusal tests hard-code the 422 status and the code `validation_error`, and
  the totals test compares against what the product itself lists, so it cannot disagree with it. Deleting a category is
  accepted either as no entry or as a zero total.

## Added value

A working expense-tracking service with README.
