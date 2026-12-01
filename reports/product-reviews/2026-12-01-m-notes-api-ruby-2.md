# Product review: M notes-api-ruby 2 (12-01, Measure batch)

run-c054b081-e625-4e19-beeb-cce35870cbae. Qwen 3.6 35B on two llama.cpp servers, local model only, parallel
execution, harness frozen at 18602eb. 18:38 to 21:17 JST.

## Score
| Measure | Result |
|---|---|
| Hidden tests | 9/9 |
| Brief's edges | 8/8 |
| Verdict | delivered; locked suite 24 passed, 0 failed; handoff 1.0 |
| Mutation check | 0.67 over 6 conclusive changes (0.83 with the unit tests) |
| Release | completed with 9 gaps |
| Time | 159 min wall (round 1: 55 min) |

## What went wrong or cost time
- The acceptance suite passed 24/24 from 19:37, apart from one break at 20:05 that the harness undid.
- The rest went on unit tests: requests for tests that notice a deliberate change rewrote the spec file, earlier unit
  tests failed as regressions, the sprint was planned again three times and was accepted at an escalation.
- One deliberate change still has no unit test that notices it.
