# Product review: fullstack-bookmarks 19 (11-29)

run-c6e203d0-1ef6-4786-9d47-a06c5f24820e. Qwen 3.6 35B on two llama.cpp servers, local model only, parallel
execution, a second run live beside it. 09:10 to 10:18 JST. Mixed versions: deploys into it at 09:27 and 09:49.

## Score
| Measure | Result |
|---|---|
| Hidden tests | 8/8 |
| Brief's edges | 6/7 |
| Verdict | not deliverable: 28 unit tests ship failing; locked suite 17 passed, 0 failed |
| Mutation check | 0.75 over 12 conclusive changes of 13 tried (0.83 with the unit tests) |
| Release | completed with 18 gaps; accepted at an escalation; review: 3 major findings, 2 given a fix pass |
| Time | 69 min wall (runs 17 and 18: 195 and 147); no failed tool calls |

## What went wrong
- Unit tests reach the service through the new helper, so the earlier plumbing faults are gone; they now fail on
  server errors and on counts that show tests sharing stored data ("7 !== 2", "500 !== 201"). Being investigated.
- A dead module was written and imported by nothing.
- The suite was locked with an ordering finding open.

## To add or improve
1. Unit test isolation for services with stored data (being built).
