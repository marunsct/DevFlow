# notes-api-rust, 2026-12-21 (second run)

run-2fc21f30, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 23:05 JST, about 135 active minutes. The first run of this
family today scored 9/9, 8/8 as well.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 8/8 | all present | none |

## What worked

Every hidden and quality test passes and all 17 locked tests pass; the locked suite noticed 8 of 9 conclusive deliberate
changes (0.89), the strongest Rust result of the day.

## What did not

- Verdict "delivered with known defects": seven defects left open (mean 3.4). A milestone-review finding of [major] was
  recorded as minor and left open: `src/handlers.rs` (157 lines) is in the sprint's file list but is not part of the crate.
  This is the fifth run today where a finding's severity was filtered down (see notes-api-php).
- Five interface-contract lines were not checked; `>` made `<=` at `handlers.rs` line 147 went unnoticed; the port test never
  asserts that the port comes from `PORT`, and the delete test does not read the 404 body.

## Added value

A working Rust notes service with README; one source file ships outside the build.
