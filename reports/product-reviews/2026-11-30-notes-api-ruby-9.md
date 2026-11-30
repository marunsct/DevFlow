# Product review: notes-api-ruby 9 (11-30)

run-daf66dab-d918-49bd-a8d8-01d8bf36f29e. Qwen 3.6 35B on two llama.cpp servers, local model only, parallel
execution, the owner's thorough run live beside it. 17:40 to about 19:55 JST. One version throughout (686cf7a).

## Score
| Measure | Result |
|---|---|
| Hidden tests | 9/9 |
| Brief's edges | 8/8 |
| Verdict | delivered; locked suite 17 passed, 0 failed; handoff 1.0 |
| Mutation check | 0.75 over 12 conclusive changes (0.92 with the unit tests) |
| Release | completed with 4 gaps (the fewest today) |
| Time | 135 min wall; model busy 79% |
| Model | 326 calls, 607k output tokens (64% reasoning), 11.3M input |

## What went well
- Deliverable, where the last Ruby run was blocked by the template's web server advisories (LF.1731).

## What went wrong or cost time
- Slow and wasteful against the 5-run means: failed tool calls 5.4% (2.1%), repeat reads 16% (11%), identical
  calls 6% (3%); the first sprint took several attempts and one fix broke 37 passing tests and was undone.
- An interface line `command test -f start.sh` went unchecked: the testing role may not run `test`.

## To add or improve
1. Check a file-exists interface line without a shell command the role may not run.
2. Measure the reading-limit changes (LF.1860-1863) on a family with this run's repeat-read share.
