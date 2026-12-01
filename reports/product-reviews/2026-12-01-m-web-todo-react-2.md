# Product review: M web-todo-react 2 (12-01, Measure batch)

run-964274a5-4d7a-425c-a30e-cf5bd2945af2. Qwen 3.6 35B on two llama.cpp servers, local model only, parallel
execution, harness frozen at 18602eb. 11:59 to 13:04 JST.

## Score
| Measure | Result |
|---|---|
| Hidden tests | 10/10 |
| Brief's edges | 6/6 |
| Verdict | delivered; locked suite 16 passed, 0 failed; handoff 1.0 |
| Mutation check | 0.50 over 12 conclusive changes (0.58 with the unit tests) |
| Release | completed with 10 gaps |
| Time | 64 min wall (round 1: 213 min) |

## What went wrong or cost time
- Three test rounds: 13 of 16 criteria passed in the first, all 16 in the third.
- The drafted `package.json` kept its test dependencies this time; round 1's manifest fault did not recur.
- The locked suite noticed only half of the deliberate changes tried.
