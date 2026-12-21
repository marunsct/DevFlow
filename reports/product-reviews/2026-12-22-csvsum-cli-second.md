# csvsum-cli, 2026-12-22 (second run)

run-c70e2b30, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 02:26 JST, 85 active minutes (wall 87). Paused
once for the citron deploy (marked mixed versions).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 6/6 | all present | none |

## What worked

Every hidden and quality test passes and all 12 locked tests pass. This is the first csvsum-cli run whose mutation score
is readable (the earlier one read "everything broke" before the stale-bytecode fix): 0.5, six of 12 conclusive changes caught
(13 tried).

## What did not

- Verdict "delivered with known defects": three of six defects stayed open. One design-review finding of [major] severity
  was settled with the specification still holding a rounding bound the brief never states, now contradicting the rule
  the architect added to remove it; a code review's major finding about the product's own test file stayed open after an
  escalation.
- Three locked tests were set aside as disputed (JSON mode with an unreadable file, the short-error messages, running on a
  plain interpreter).
- The brief's open points (which columns count as numeric, rounding, ties for the most frequent value, an all-empty
  numeric column) were settled by assumption.

## Added value

A working CSV summary tool, and a first trustworthy detection figure for this family: half of the deliberate changes would
go unnoticed by the locked suite.
