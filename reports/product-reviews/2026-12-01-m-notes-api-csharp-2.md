# Product review: M notes-api-csharp 2 (12-01, Measure batch)

run-3206f804-653a-4cb4-aae3-67ec972ae8df. Qwen 3.6 35B on two llama.cpp servers, local model only, parallel
execution, harness frozen at 18602eb. 14:22 to about 16:08 JST.

## Score
| Measure | Result |
|---|---|
| Hidden tests | 9/9 |
| Brief's edges | 8/8 |
| Verdict | delivered; locked suite 18 passed, 0 failed; handoff 1.0 |
| Mutation check | 0.91 over 11 conclusive changes (1.0 with the unit tests) |
| Release | completed with 10 gaps |
| Time | 106 min wall (round 1: 50 min) |

## What went wrong or cost time
- The first build answered 500 to every create; 1 of 18 criteria passed for two test rounds.
- One locked test could not pass and was repaired (17 of 18), then the last criterion took a re-planned sprint.
- Two unit tests ship failing.
- The sprint was accepted at an escalation, so no code, milestone or security review read the product (the same
  fault as round 1).
