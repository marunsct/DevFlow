# notes-api-php, 2026-12-19

run-7df1fd51, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed versions** (started 17:22 JST; several later
deploys). Completed about 19:50 JST.

| Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|
| 9/9 | 8/8 | delivered with known defects | 1.0 | none |

## What went wrong

1. Nine replies were cut at the length cap, 29% of output lost: six specification replies (32,000 tokens each), and two
   attempts to write `composer.lock` by hand (fixed as LF.2299).
2. Three locked tests were wrong and reclassified under dispute; the suite caught 7 of 12 deliberate changes.

## Added value

A working notes service in PHP that meets the brief.
