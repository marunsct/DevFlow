# Product review: notes-api-java 14 (11-28)

run-43706435-37af-4cf4-8b53-5e09e72b532c. Qwen 3.6 35B on two llama.cpp servers, local model only, parallel
execution, a second run live beside it. 06:25 to 08:18 JST. Mixed versions: deploys into it at about 07:10.

## Score
| Measure | Result |
|---|---|
| Hidden tests | 9/9 |
| Brief's edges | 8/8 |
| Verdict | delivered (the run before: not deliverable); handoff 1.0 |
| Locked suite | 18 passed, 0 failed |
| Mutation check | 8 of 12 caught (0.5 on the scorer's measure; 5-run mean 0.73) |
| Release | completed with 17 gaps; one unit test set aside |
| Time | 113 min wall; model busy 66%, neither 30% |
| Model | 220 calls, 474k output tokens (61% reasoning), 5.08M input (50% from cache) |

## What went wrong or cost time
- Nine pieces of adopted specialist advice shipped unbuilt after their one send-back (ordering by id, database
  pragmas on pooled connections, a catch-all error handler, transactions).
- The first sprint ran out of fix rounds while the product did not start, and was planned again.
- 34 minutes with neither the model nor a recorded tool busy.

## To add or improve
1. Measure the idle time: which harness steps hold it, and what can run beside the model.
2. Adopted advice left unbuilt after one send-back needs a second route or fewer items adopted.
