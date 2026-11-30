# Product review: M notes-api-csharp 1 (12-01, Measure batch)

run-b983bf2a-a46e-4e28-b983-f7590c271596. Qwen 3.6 35B on two llama.cpp servers, local model only, parallel
execution, harness frozen at 18602eb. 01:26 to about 02:20 JST.

## Score
| Measure | Result |
|---|---|
| Hidden tests | 9/9 |
| Brief's edges | 8/8 |
| Verdict | delivered; locked suite 24 passed, 0 failed; handoff 1.0 |
| Mutation check | 0.75 over 8 conclusive changes |
| Release | completed with 7 gaps |
| Time | 50 min wall |

## What went wrong
- Three of the product's own unit tests ship failing.
- One locked test about surviving a restart was reclassified under dispute.
- The sprint was accepted at an escalation and no code, milestone or security review ran at all, although
  LF.1644 was meant to run reviews before such a release.
