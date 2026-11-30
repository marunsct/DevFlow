# Product review: notes-api-csharp 19 (11-29)

run-ddf72a24-17bb-4cc5-a1f0-eab64f27ea64. Qwen 3.6 35B on two llama.cpp servers, local model only, parallel
execution, a second run live beside it. 19:45 to 22:06 JST. Mixed versions: deploys into it at about 20:10 and 21:50.

## Score
| Measure | Result |
|---|---|
| Hidden tests | 9/9 |
| Brief's edges | 7/8: a long body is not kept |
| Verdict | not deliverable: a length limit the brief never sets |
| Locked suite | 28 passed, 0 failed; handoff 0.86 (the start script does not read its port) |
| Mutation check | 1.0 over 12 conclusive changes |
| Release | completed with 7 gaps; 18 defects left open (5-run mean 7.6) |
| Time | 140 min wall; model busy 55%, neither 40% |
| Model | 238 calls, 476k output tokens (65% reasoning), 6.0M input |

## What went wrong or cost time
- The product refuses a long title ("maximum length of 1000 characters") and a long body. The release probe found
  it and blocked the verdict, but no fix round removed it.
- The model rewrote the unit test project with a setting that stopped it compiling; the repair (LF.1815-1817) was
  deployed during the run.
- The first build did not start: the test project referenced a project file that does not exist.
- Re-planned three times; a code review finding on test package versions stayed open.

## To add or improve
1. A limit the brief never sets, found by a probe, must be removed before release, not only reported.
