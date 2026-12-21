# signups-api, 2026-12-21

run-2f926c6b, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 18:15 JST, about 85 active minutes.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 10/10 | 6/6 | all present | none |

## What worked

Every hidden and quality test passes, and the run was the fastest of the day's batch.

## What did not

- The locked suite shipped with 2 of 20 tests failing (18 passed) and the verdict is "delivered with cuts": a test for
  AC-7 (the schema is created again safely after a restart) cannot pass whatever is built, the dispute judged it wrong a
  second time, and the run's allowance of such rulings was spent, so AC-7 ships deferred and the CI file leaves the test out.
- Three locked tests were reclassified under dispute; the suite noticed 6 of 12 conclusive deliberate changes (0.50).
- Three contract lines were not checked at release, among them the first sign-up's answer and its sequence number.

## Added value

A working workshop sign-up service (waiting list, cancellation, persistence); the product is right and the locked suite is
the weak part, as in the last tasks-api-change run.
