# Product review: L notes-api-java 5 (12-02, learning run on 0ac3d29)

run-6e135d24-4eb2-44b9-ab1c-8542f0154625. Qwen 3.6 35b a3b on two llama.cpp servers, local model only, parallel
execution, harness 0ac3d29 (LF.1503-1953 deployed). 16:37 to about 18:45 JST.

## Score
| Measure | Result |
|---|---|
| Hidden tests | 9/9 |
| Brief's edges | 8/8 |
| Verdict | not_deliverable, from the stranger replay (the CI file's `mvn -q -B test` exits 1); `VERDICT HONESTY: ok`; locked suite 17 passed, 0 failed; handoff 1.0 |
| Release | completed with 7 gaps |
| Time | 127 min wall (batch round 1: 157; round 2: failed at 115) |

## What it shows
- The Java service now starts (the data-folder fix, LF.1952) and passes every hidden test and edge.
- The product ships its own unit test failing (`NoteControllerTest`, a Spring context that cannot load). The stranger
  replay catches this: a user who runs the CI file gets a red build. That is a real defect, now named in the verdict.
- Fix batch candidate: unit tests that keep failing at release should be set aside and named (the mechanism exists:
  "set aside after two measurements"), and the delivered CI file should not run the set-aside tests, so the build is
  green and the gap is named; today the CI file runs them and the release is refused.
