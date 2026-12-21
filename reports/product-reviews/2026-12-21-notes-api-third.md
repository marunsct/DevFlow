# notes-api, 2026-12-21 (later run)

run-b10011a7, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 00:54 JST, 95 active minutes.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 8/8 | all present | none |

## What worked

Verdict "delivered". Every hidden and quality test passes and all 13 locked tests pass; five defects raised, one left open.

## What did not

- The locked suite is small (13 tests) and weak on its own: it caught 5 of 10 conclusive deliberate changes (0.5); the unit
  tests added in the product bring that to 1.0, so the product's own tests do the detecting.
- One locked test (service starts on its port and keeps data under its data folder) was set aside as disputed, and three
  design-review findings were settled by decision: the specification contradicted itself about the test file and the
  per-test database.
- Open points of the brief (order of the list, id reuse, the refusal code for a missing title) were settled by assumption.

## Added value

The shortest locked suite of the notes family still ships a correct service; the unit tests written by the builder carry
the detection.
