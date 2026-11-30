# Product review: M wordstats-cli 1 (12-01, Measure batch)

run-1f2ae82c-23af-491a-9acc-6212725c4502. Qwen 3.6 35B on two llama.cpp servers, local model only, parallel
execution, harness frozen at 18602eb. 06:42 to about 08:05 JST.

## Score
| Measure | Result |
|---|---|
| Hidden tests | 8/8 |
| Brief's edges | 6/6 |
| Verdict | delivered with known defects; locked suite 46 passed, 1 failed |
| Mutation check | 0.25 over 4 conclusive changes (thin; 0.5 with the unit tests) |

## What went wrong
- A locked test that cannot pass for a correct product (word ordering) stayed in the suite; the criterion shipped
  deferred and four other locked tests were reclassified under dispute.
- A review's major finding about JSON output stayed open although the hidden tests pass.
- Defects left open 10 against a mean of 0.6; repeat reads 20% against 9%.
