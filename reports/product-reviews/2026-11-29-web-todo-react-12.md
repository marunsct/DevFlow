# Product review: web-todo-react 12 (11-29)

run-d3156f5c-57a4-4fb4-965e-bad8c7f53ee0. Qwen 3.6 35B on two llama.cpp servers, local model only, parallel
execution, a second run live beside it. 20:11 to 21:53 JST. Mixed versions: a deploy into it at about 21:50.

## Score
| Measure | Result |
|---|---|
| Hidden tests | 10/10 |
| Brief's edges | 6/6 |
| Verdict | delivered; locked suite 18 passed, 0 failed; handoff 1.0 |
| Mutation check | 0.33 over 12 conclusive changes (0.58 with the unit tests) |
| Release | completed with 5 gaps |
| Time | 101 min wall; model busy 78% |
| Model | 196 calls, 465k output tokens (72% reasoning), 5.8M input |

## What went wrong or cost time
- The interface contract of this web page was written partly as library calls (`call storage.loadTasks(): Task[]`):
  12 lines went unchecked and the design escalated. The library call form (LF.1750), added today, is offered to
  products that are not libraries.
- The locked suite misses two thirds of the deliberate changes.
- 5.8% of tool calls failed against a mean of 3.3%.

## To add or improve
1. Offer the library call form only to a library; a page product's lines stay page lines.
