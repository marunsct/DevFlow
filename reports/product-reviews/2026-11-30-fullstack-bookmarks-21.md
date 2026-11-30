# Product review: fullstack-bookmarks 21 (11-30)

run-12faaacc-8476-4991-b950-5500559d606a. Qwen 3.6 35B on two llama.cpp servers, local model only, parallel
execution, the owner's thorough run live beside it. 11:23 to about 14:50 JST. One version throughout (686cf7a).

## Score
| Measure | Result |
|---|---|
| Hidden tests | 8/8 |
| Brief's edges | 5/7: markup in a title runs; bookmarks saved at once are not all kept |
| Verdict | delivered - a silent loss: nothing blocked either |
| Locked suite | 18 passed, 0 failed; handoff 1.0; 3 locked tests reclassified under dispute |
| Mutation check | 0.42 over 12 conclusive changes (4-run mean 0.77) |
| Release | completed with 11 gaps; one unit test set aside |
| Time | about 3 h 25 min; model busy 89% at 196 minutes |
| Model | about 600 calls; 7.8% of tool calls failed |

## What went wrong or cost time
- A bookmark title containing markup is not shown as text, and concurrent saves lose records. Both are serious and
  the release did not block on either. The check that sends writes at once skipped the create line because the
  interface line was written as prose.
- One builder stage tried 17 times to start a server in a one-off command, refused each time.
- Four sprint attempts; fixes went back and forth on whether a bad request answers 400 or 422.
- The suite was locked with a finding open about a test that reads `start.sh` for literal strings, later disputed.

## To add or improve
1. The release must send concurrent writes and markup to a page product even when interface lines are written
   loosely, and block on a real loss.
2. A stage refused a never-ending command several times needs a stop, not the same refusal.
