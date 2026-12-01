# Product review: M notes-api-java 2 (12-01, Measure batch)

run-c110394b-bb57-4ab0-be6d-bd6351b64a52. Qwen 3.6 35B on two llama.cpp servers, local model only, parallel
execution, harness frozen at 18602eb. 16:37 to about 18:33 JST.

## Score
| Measure | Result |
|---|---|
| Hidden tests | 0/9 |
| Brief's edges | 0/8 |
| Verdict | run failed; locked suite 0 passed (no test ever ran) |
| Handoff | 0.14 (no README or CI file; the start does not read its port) |
| Time | 115 min wall; stopped after three sprint attempts (round 1: 157 min, delivered with known defects) |

## What stopped it
- First, a cycle of Spring beans: a configuration class took through its constructor a bean it declared itself. The
  fixers were not told the rule (now LF.1892).
- Then the service listened on 8080 because its settings file had lost `server.port`. Each measurement waited 300 s,
  and the harness told the fixers that startup was not the fault (a harness fault, now LF.1893).
- The unit tests imported Jackson 2 on Spring Boot 4, as in round 1.
- Neither fix was deployed: the harness is frozen for the batch. Java is re-run after the deploy.
