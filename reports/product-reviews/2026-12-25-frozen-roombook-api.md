# roombook-api (ARM 248, arm A), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), harness cba9b18e throughout. LF.2338 on; arm A on, arms
C, D and E off. Ran 14:36 to 19:22 JST beside four to nine other runs.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Active |
|---|---|---|---|---|---|---|
| roombook-api, run-f2664e95 (this run) | A | 10/10 | 5/5 | 6/6 | 0.583 (0.75), 12 of 12 conclusive | 286 min |
| roombook-api, run-520aca7a | A, C, D, E | 10/10 | 5/5 | 6/6 | 0.917 (0.917) | 161 min |
| roombook-api, run-4b7d8091 | none | 10/10 | 5/5 | 6/6 | 0.5 (0.75) | 119 min |
| roombook-api, run-f49eeea1 | D | 10/10 | 5/5 | 6/6 | 0.083 (0.25) | 409 min |

## What worked

- Full marks on every hidden set. Handoff 1.0, locked suite 59/0, visible 1.0 against hidden 1.0. The verdict
  (delivered with known defects) was honest.
- **Arm A did its work:** it offered 4 tests and kept all 4, refusing 1 more because that test changed the product.
  Its own read rose from 0.6 to 0.9 over 10 conclusive changes. The scorer read 0.583 on the locked suite (item 24:
  arm A's read and the scorer's differ).

## What did not

- **286 active minutes, the second-longest of the week's four runs** of this brief. The time went into fix rounds on
  two acceptance criteria: data kept across a restart (a fix was reverted) and checks that report pass or fail by
  themselves. Both ended fixed or deferred, and the hidden tests found no fault.
- The release named 18 gaps it did not prove.
