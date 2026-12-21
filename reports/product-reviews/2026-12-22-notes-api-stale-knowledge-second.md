# notes-api-stale-knowledge, 2026-12-22 (second run)

run-e3eb810e, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 03:20 JST, 140 active minutes. Paused once for the
citron deploy (marked mixed versions).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 9/9 | all present | none |

## What worked

Every hidden and quality test passes and all 20 locked tests pass.

## What did not

- Verdict "delivered with cuts". The locked suite caught only 3 of 12 conclusive deliberate changes (0.25), the weakest
  figure of the stretch for a Java service.
- Four weaknesses of the locked suite stayed open at lock: neither the port nor the data folder is proved through the
  running product, "nothing is stored" is checked only through the service that saw the refusal, and the invalid-input
  test sends two forms where the criterion speaks of a kind. One of the 1 defect raised was left open.
- Six of the product's own unit tests were set aside because they failed in two measurements while the locked suite passed
  in full.
- The specification contradicted itself on the data folder and on how the service is started (three design-review findings
  settled by decision, one of them [major]).

## Added value

A working Java service, but the suite protects it far less than the 20 passing tests suggest; this family's fixed
brief again leaves the start file and storage statements in conflict in the specification.
