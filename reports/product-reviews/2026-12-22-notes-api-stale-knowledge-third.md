# notes-api-stale-knowledge, 2026-12-22 (third run)

run-e70fee26, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 13:48 JST, 118 active minutes (wall 118), not
mixed.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 9/9 | all present | none |

## What worked

Every hidden and quality test passes, including all nine quality tests.

## What did not

- Verdict "delivered with known defects". Two code review findings on the non-string title fix (AC-18) stayed open after
  the escalation. One says `StrictTextDeserializer.java` does not build, but the hidden tests pass on the delivered
  product, so that finding is likely stale.
- The specification added soft delete, which the brief never names, and gave product behaviour to the harness-written
  `start.sh`. Both were settled in design review (DR-9, DR-10).
- Ten weaknesses of the locked suite stayed open at lock. The note shape is checked only on create, no test reads an
  empty list, and the restart test never closes and reopens the store.
- The locked suite caught 7 of 12 deliberate changes (0.58). Two defects were left open, and two fixes were reverted.

## Added value

A correct product on a stack the model knows less well. The open findings are about a fix's state, not the product's
behaviour.
