# notes-api-rust, 2026-12-22 (second run)

run-827c91f4, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 11:41 JST, 157 active minutes (wall 157). Paused
once for the 11:03 deploy (marked mixed versions).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 8/8 | all present | none |

## What worked

Every hidden and quality test passes. With the unit tests included, 11 of 12 deliberate changes were caught (0.92).

## What did not

- Verdict "delivered with cuts". One unit test file, `tests/json_store_test.rs`, did not compile: it calls
  `Permissions::from_mode` without importing the `PermissionsExt` trait. It was set aside at release so the other unit
  tests could run, and the sprint used up its three remediation attempts on it.
- A code review's major finding stayed open: a storage failure maps to 400, while the specification says 500.
- The design review left three contradictions open (on DATA_DIR, the acceptance runner and DATABASE_URL), and the
  specification gave `app` an argument the stack's own declaration does not take (settled by DR-9).
- The locked suite alone caught 7 of 12 deliberate changes (0.58). Seven defects were left open, above the five-run
  mean of 4.2.

## Added value

The product is right, but it ships with a broken unit test file and a wrong 400 on storage failure. A missing trait
import should be cheap to fix, yet it took three remediation attempts.
