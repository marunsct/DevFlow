# Product review: M notes-api-php 1 (12-01, Measure batch)

run-f7b6aaf0-ab57-459c-9133-68c45f1931dc. Qwen 3.6 35B on two llama.cpp servers, local model only, parallel
execution, harness frozen at 18602eb. 05:11 to about 06:35 JST.

## Score
| Measure | Result |
|---|---|
| Hidden tests | 9/9 |
| Brief's edges | 8/8 |
| Verdict | delivered; locked suite 18 passed, 0 failed |
| Mutation check | 0.42 over 12 conclusive changes (0.75 with the unit tests) |

## What went wrong
- The service answered 200 where a create answers 201; the first sprint's tests failed together and took several fix
  rounds.
- One unit test set aside; the sprint was accepted at an escalation. Failed tool calls 8.0% against 4.6%.
