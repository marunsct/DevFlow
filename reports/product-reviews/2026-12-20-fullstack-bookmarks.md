# fullstack-bookmarks, 2026-12-20

run-c8d2691f, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed versions** (LF.2306 deployed into it).
Completed 03:26 JST.

| Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|
| 8/8 | 7/7 | delivered | 1.0 | none |

The locked suite caught only 5 of 12 deliberate changes (11 with the unit tests), against a mean of 0.63.

## What did not

- No locked test holds the brief's "bookmarks survive a reload of the page" rule; the release said so.

## Added value

A working bookmarks page and service that meets the brief.
