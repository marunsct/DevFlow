# Product review: M textkit-lib 1 (12-01, Measure batch)

run-807c1f0a-e319-4737-8020-23811df0c398. Qwen 3.6 35B on two llama.cpp servers, local model only, parallel
execution, harness frozen at 18602eb. 08:11 to about 08:40 JST.

## Score
| Measure | Result |
|---|---|
| Hidden tests | 8/8 |
| Brief's edges | 6/7: slugify keeps an underscore (`a_b`, expected `a-b`) |
| Verdict | delivered - a silent loss of one edge |
| Locked suite | 29 passed, 0 failed; handoff 1.0 |
| Release | completed with 5 gaps; one locked test reclassified under dispute |
| Time | about 30 min wall |

## What went wrong
- The slug function treats the underscore as part of a word; no test or check caught it.
- One fix broke 35 unit tests and was undone; one locked test was wrong about the truncation length.
