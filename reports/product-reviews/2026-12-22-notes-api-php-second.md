# notes-api-php, 2026-12-22 (second run)

run-bf5aeb8d, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 05:30 JST, 132 active minutes. Started after the
01:49 deploy and ran on it throughout (not marked mixed).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 8/8 | all present | none |

## What worked

Verdict "delivered". Every hidden and quality test passes and all 14 locked tests pass.

## What did not

- The locked suite caught only 3 of 12 conclusive deliberate changes (0.25), tied with notes-api-stale-knowledge for the
  weakest of the stretch. One locked test asserts only when the product answered well, so a product with no route at all
  passes it.
- Nine defects raised, eight left open at the end, the most open defects of the notes family this stretch.
- Three escalations stayed open because the specification said opposite things about the data folder (in scope for
  persistence, yet described otherwise elsewhere).
- The storage format, the refusal code (400 or 422), whitespace-only titles and a required body were settled by assumption.

## Added value

A working PHP service that hidden tests pass, with the thinnest protection and the longest defect list of the family: the
score cannot tell this run from the best of the family; the open defects and the 0.25 are what separate them.
