# Product review: M fullstack-bookmarks 1 (12-01, Measure batch)

run-931c0a87-ec7e-4950-8a5a-3f65706a9e03. Qwen 3.6 35B on two llama.cpp servers, local model only, parallel
execution, harness frozen at 18602eb. 08:11 to 09:56 JST.

## Score
| Measure | Result |
|---|---|
| Hidden tests | 8/8 |
| Brief's edges | 7/7 |
| Verdict | delivered; locked suite 20 passed, 0 failed; handoff 0.857 (reasoning left in code comments) |
| Release | completed with 7 gaps |
| Failed tool calls | 2 of 193 (1.0%) |
| Time | 105 min wall |

## What went wrong or cost time
- One locked test (newest bookmarks first) was reclassified under dispute; the hidden tests pass.
- The suite was locked with a known hole: no test takes an action while the tag filter is on.
- Twelve test and triage rounds; the acceptance runs and starting the product took most of the harness time.
