# roombook-api, 2026-12-19

run-77a8c05d, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed versions** (started on 0aedd58c's deployed code
about 15:25 JST; several later deploys). Completed about 18:45 JST.

| Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|
| 10/10 | 5/5 | not deliverable | 1.0 | none (the run claims less than it did) |

## What went wrong

The product passes everything the scorer asks, but the run called it not deliverable: a sprint was re-planned after
running out of fix attempts, a code review's major finding stayed open, two unit tests were set aside, and the CI
file's test command failed once at release. The suite caught 5 of 12 deliberate changes (0.417), 9 of 12 with the unit
tests.

## Added value

A working room booking service; its acceptance tests pass (25 of 25).
