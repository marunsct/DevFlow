# numerals-lib, 2026-12-22 (third run)

run-5fed55ea, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 12:40 JST, 35 active minutes (wall 35), all on
65a3733c (not mixed).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 8/8 | 6/6 | all present | none |

## What worked

Every hidden and quality test passes. No defects were raised, and the locked suite caught all 12 deliberate changes
(1.0). This was the fastest run of the day.

## What did not

- Verdict "delivered with known defects": a milestone review's [major] finding stayed open at release. It said
  `tests/` was empty. The fix sprint then wrote four unit test files (67 tests, all passing), but the finding was still
  counted as open. It looks stale.
- The delivered project's `test-results/acceptance.xml` records 10 failures of 66 (for example, `from_roman` refusing
  valid text with "text must not be empty"). On the delivered code all 66 acceptance tests and all 67 unit tests pass,
  so the file does not describe the product. It was written at the moment of release, and the likeliest source is a
  deliberate change tried at release that left its own results behind. Filed for a check.
- The design review left two contradictions open (on the import statement and on the standard library).

## Added value

A small library built right in 35 minutes. Both problems are in the record of the run, not the product: a finding that
was fixed but still counted as open, and test results in the handoff that contradict the product.
