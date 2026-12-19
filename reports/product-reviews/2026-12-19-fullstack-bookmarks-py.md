# fullstack-bookmarks-py, 2026-12-19

run-dcd002fe, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed versions** (paused 11:43, resumed on 60c0ce2b
about 15:10 JST, then cae608c3 at 15:57). Completed about 16:00 JST.

| Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|
| 8/8 | 7/7 | delivered | 1.0 | none |

## What went wrong

1. **The locked suite guards little.** It caught 2 of 12 deliberate changes to the product (0.167, against a 5-run mean
   of 0.617); with the unit tests, 0.583. The product is right today and the next change to it is largely unguarded.
2. The schema check raised a false major defect, "Bookmark lacks field(s) string", and compared none of the real
   fields (fixed as LF.2294, not yet deployed).
3. Three model replies were cut at the length limit (11% of output lost, against a 4% mean).

## What to improve

Trace which changes the suite missed and whether the brief's criteria or the suite's assertions are thin. A
development-only dependency has a known advisory (does not ship); the run reported it.

## Added value

A working bookmarks service and page that meets the brief.
