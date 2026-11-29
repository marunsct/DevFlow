# Product review: notes-api-java 15 (11-29)

run-4d9eae68-4f7c-4231-ba1d-82a43e14063d. Qwen 3.6 35B on two llama.cpp servers, local model only, parallel
execution, a second run live beside it. 16:25 to about 18:50 JST. Mixed versions: deploys into it at 17:02 and 17:55.

## Score
| Measure | Result |
|---|---|
| Hidden tests | 9/9 |
| Brief's edges | 8/8 |
| Verdict | not deliverable: high and critical advisories in what ships |
| Locked suite | 23 passed, 0 failed; handoff 1.0 |
| Mutation check | 0.42 over 12 conclusive changes (5-run mean 0.63) |
| Release | completed with 26 gaps |
| Time | 137 min wall (136 working); model busy 60%, neither 37% |
| Model | 366 calls, 388k output tokens (63% reasoning), 11.6M input (64% from cache) |

## What went wrong
- A drafted `pom.xml` replaced the template's Spring Boot 4.1.3 with 3.2.5, written from the model's memory. That
  release is past support and carries the advisories (fixed by LF.1780-1782, deployed during this run).
- Every advisory is listed twice: the harness's own copy of the delivered product is checked as well.
- Four fixes broke passing tests and were undone.
- A 500-character title limit the brief never asks for ships; the release probe reports it.
- 51 minutes with neither the model nor a tool busy, nearly all in acceptance starts, acceptance tests and the
  release probe.

## To add or improve
1. Check advisories only for the product, not the harness's copy of it.
2. Measure Spring Boot 4.1.3 on the next Java run (live as this was written).
