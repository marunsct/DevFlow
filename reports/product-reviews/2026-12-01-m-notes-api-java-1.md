# Product review: M notes-api-java 1 (12-01, Measure batch)

run-67b2dc05-0f9d-4f61-beea-75f548a77f5a. Qwen 3.6 35B on two llama.cpp servers, local model only, parallel
execution, harness frozen at 18602eb. 02:56 to about 05:35 JST (the nightly backup ran early in it).

## Score
| Measure | Result |
|---|---|
| Hidden tests | 9/9 |
| Brief's edges | 8/8 |
| Verdict | delivered with known defects; locked suite 17 passed, 0 failed; handoff 1.0 |
| Mutation check | 0.75 over 12 conclusive changes (0.83 with the unit tests) |
| Release | completed with 16 gaps |
| Time | 157 min wall |

## What went wrong or cost time
- Twenty of the product's own unit tests ship failing; the review notes they mock the service in a way that does
  not register it.
- Spring Boot 4.1.3 was held, but compile faults from Jackson 3 imports took fix rounds.
- Failed tool calls 9.5% against a mean of 5.4%, mostly refused re-reads.
