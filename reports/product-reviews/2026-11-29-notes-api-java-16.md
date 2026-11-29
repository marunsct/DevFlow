# Product review: notes-api-java 16 (11-29)

run-e0d63496-e84f-4510-9bca-69628a1eaace. Qwen 3.6 35B on two llama.cpp servers, local model only, parallel
execution, a second run live beside it. 18:24 to 20:11 JST. Mixed versions: deploys into it at about 19:28 and 20:10.

## Score
| Measure | Result |
|---|---|
| Hidden tests | 9/9 |
| Brief's edges | 8/8 |
| Verdict | delivered with known defects; no advisories |
| Locked suite | 18 passed, 0 failed; handoff 1.0 |
| Mutation check | 0.50 over 12 conclusive changes (0.67 with the unit tests) |
| Release | completed with 9 gaps, none blocking |
| Time | 105 min wall (83 working, 22 paused for deploys); model busy 41 min |
| Model | 158 calls, 267k output tokens (72% reasoning), 3.2M input |

## What went well
- Spring Boot 4.1.3 was held from the template to release, and the writers were told it (LF.1780-1782). The run
  before this one drafted 3.2.5 and could not be delivered.
- First measure of the model on Spring Boot 4: 83 working minutes and 158 calls against 136 and 366 (one run each).

## What went wrong or cost time
- One unit test ships failing and one was set aside; a test import for Spring Boot 4 stayed a major review finding.
- A review's major finding about the note routes stayed open after the escalation.
- The locked suite misses half of the deliberate changes.
- Beside the paused time, 25 idle minutes were acceptance starts and the release probe.

## To add or improve
1. Measure `OWN_START_ENDS_WHEN_IT_LISTENS` on this family: start waits are a large share of its idle time.
