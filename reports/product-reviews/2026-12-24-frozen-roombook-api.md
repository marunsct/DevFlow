# roombook-api (ARM 68), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at ten runs at once
(06:47-09:28 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| roombook-api, run-520aca7a | A, C, D, E | 10/10 | 5/5 | 6/6 | 0.917 (0.917) | 161 min |

## What worked

- Full marks on every hidden set, and handoff 1.0.
- Arm A offered 6 tests before the last lock and kept all 6. On 10 conclusive changes of 11 tried, the suite went
  from catching 0.5 of them to all of them. That is the eighth such lift tonight.

## What did not

- Only one unit test file was written (the time helpers, 8 tests). The plan also named test files for the storage
  and the service. A milestone review raised that as major, but it was recorded as minor and was still open at
  release. Arm D checked the one file at writing; with no storage or service unit tests, the unit tests add nothing to
  mutation (0.917 with and without them).
- Six notes on the locked suite were still open at the lock, for example an unknown room picked by adding a million
  to a real id, and a store-in-DATA_DIR check that any non-empty file would pass. None cost a hidden test.
- The two start-script lines of the interface contract were not checked at release: the testing role may not run
  `sh`.

## Added value

A correct service. Arm A again lifted the suite strength; the review-severity filter let a missing-tests finding
through to release.
