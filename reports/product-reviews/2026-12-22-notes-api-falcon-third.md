# notes-api-falcon, 2026-12-22 (third run)

run-4c0bf083, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 11:53 JST, 152 active minutes (wall 153). Paused
once for the 11:03 deploy (marked mixed versions).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 8/8 | all present | none |

## What worked

Every hidden and quality test passes, and every locked test passes at release. The locked suite caught 4 of 5 deliberate
changes (0.8).

## What did not

- Verdict "delivered with known defects". The product's own unit suite was the problem: a code review recorded it at 10
  errors and 73 failures before the fix batch, and the batch did not repair it. Seven unit tests were set aside at release
  (marked skipped) so the CI file could run the rest. The sprint was re-planned once and used up its remediation attempts
  on unit tests alone.
- A code review found that the unit-suite fix batch edited a product file (`app.py`) under a work order that allowed no
  product changes, and that the edit went against the specification's fixed error messages. The finding stayed open after
  the escalation.
- The specification gave two different refusal messages for a whitespace-only title (settled by DR-13).
- The product serves through `wsgiref`, a development server.
- Eight defects were left open (five-run mean 3.4).

## Added value

The product behaves right, but its unit suite was badly broken, and the fix batch both failed to repair it and stepped
outside its work order. With notes-api-rust's uncompiled test file, this is the second run finished today where
repairing the product's own unit tests used up the sprint's attempts.
