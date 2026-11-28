# Product review: fullstack-bookmarks 18 (11-29)

run-1ead9d6a-763d-48de-81d5-3e0d4da3a55e. Qwen 3.6 35B on two llama.cpp servers, local model only, parallel
execution, a second run live beside it. 01:25 to 03:52 JST. Mixed versions: the deep-review work deployed into it
at 03:12.

## Score
| Measure | Result |
|---|---|
| Hidden tests | 8/8 |
| Brief's edges | 7/7 |
| Verdict | not deliverable; 53 unit tests set aside while the locked suite passed |
| Locked suite | 20 passed, 0 failed |
| Mutation check | 0.75 over 12 conclusive changes of 13 tried |
| Release | completed with 12 gaps; accepted at an escalation; two major review findings given one fix pass |
| Time | 147 min wall (137 working); model busy 83% |

## What went wrong or cost time
- The unit tests never worked: they drive the web framework without a real request and response ("Cannot read
  properties of undefined (reading 'setHeader')"). Fix rounds went on them and 53 were set aside (a fix is being
  built).
- The suite was locked with findings open, one saying a test reads `start.sh` for two names it does not contain.
- A long title is refused where the record should read back as written (release probe).

## To add or improve
1. Express testing guidance and known causes (being built).
