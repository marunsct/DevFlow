# Product review: notes-api-csharp 18 (11-29)

run-e17ff8ff-5396-4735-a286-4baa335d03de. Qwen 3.6 35B on two llama.cpp servers, local model only, parallel
execution, a second run live beside it. 06:23 to 08:24 JST. Mixed versions: deploys into it at 06:48, 07:03,
07:43 and 08:17.

## Score
| Measure | Result |
|---|---|
| Hidden tests | 9/9 |
| Brief's edges | 8/8 |
| Verdict | delivered; locked suite 38 passed, 0 failed |
| Mutation check | 0.60 over 10 conclusive changes (5-run mean 0.83) |
| Release | completed with 7 gaps; 2 locked tests reclassified under dispute |
| Time | 121 min wall (114 working); model busy 77% |
| Model | 242 calls, 491k output tokens (68% reasoning), 8.2M input (63% from cache) |

## What went wrong or cost time
- The re-planning lead read the same files up to 8 times between 07:26 and 07:48 (identical-call rate 0.17 against
  a mean of 0.03), after the fixes meant to stop it (being investigated).
- Two changes to the data store passed every test (mutation 0.60).
- Idle 24 minutes: 28% a deploy restart; acceptance start and release probes next (now timed per step).

## To add or improve
1. The lead's repeated reads (being investigated).
