# tasks-api-change, 2026-12-21 (second run)

run-1f670361, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 00:32 JST, 86 active minutes.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 15/15 | 7/7 | 0.875 | none |

## What worked

Every hidden and quality test passes, including the change-request half of the brief; all 23 locked tests pass; the locked
suite caught 10 of 12 conclusive deliberate changes (0.83). Two defects raised, none left open.

## What did not

- Verdict "delivered with known defects". Two locked tests were set aside as disputed (the signed-in-person summary and the
  stats counts).
- The handoff is not complete (0.875): at release the start file was given the data-folder default, because the product's
  README start line and its own start file disagreed about it.
- Several behaviours the brief leaves open were settled by assumption at intake (bad due date refusal code, whether the done
  filter narrows the stats, an invalid done filter).

## Added value

A fast change-request run that kept the old behaviour and added the new one without a regression. The remaining gap is the
start file and README disagreeing, a handoff detail a user meets on first start.
