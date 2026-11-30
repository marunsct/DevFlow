# Product review: fullstack-bookmarks 21 (11-30)

run-12faaacc-8476-4991-b950-5500559d606a. Qwen 3.6 35B on two llama.cpp servers, local model only, parallel
execution, the owner's thorough run live beside it. 11:23 to about 14:50 JST. One version throughout (686cf7a).

## Score
| Measure | Result |
|---|---|
| Hidden tests | 8/8 |
| Brief's edges | 5/7: a title with markup is shown escaped twice (it does not run); bookmarks saved at once are not all kept |
| Verdict | delivered - a silent loss: nothing blocked either |
| Locked suite | 18 passed, 0 failed; handoff 1.0; 3 locked tests reclassified under dispute |
| Mutation check | 0.42 over 12 conclusive changes (4-run mean 0.77) |
| Release | completed with 11 gaps; one unit test set aside |
| Time | about 3 h 25 min; model busy 89% at 196 minutes |
| Model | about 600 calls; 7.8% of tool calls failed |

## What went wrong or cost time
- Corrected after investigation: markup in a title does not run; the page escapes it twice, so the reader sees the
  escape codes (fixed by LF.1839-1840). The specification itself asked for the escaping.
- Concurrent saves lose records and nothing blocked: the specification wrote its example bodies in script
  notation, none was read, and the checks that send bodies skipped (fixed by LF.1837-1838).
- Four stages were refused a script 17 times although each script closed its own server (fixed by LF.1841).
- Four sprint attempts; fixes went back and forth on whether a bad request answers 400 or 422.
- The suite was locked with a finding open about a test that reads `start.sh` for literal strings, later disputed.

## To add or improve
1. The release must send concurrent writes and markup to a page product even when interface lines are written
   loosely, and block on a real loss.
2. A stage refused a never-ending command several times needs a stop, not the same refusal.
