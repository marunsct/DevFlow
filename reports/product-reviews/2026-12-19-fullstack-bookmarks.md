# fullstack-bookmarks, 2026-12-19

run-703c86c2, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed versions** (paused 11:43, resumed on 60c0ce2b
about 15:10 JST). Started 09:41, completed about 15:20 JST, over three hours of it paused.

| Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|
| 8/8 | 7/7 | delivered | 1.0 | none |

## What worked

A fix round took the suite from 15/15 to 7/15; the harness saw it, put the better files back and carried on.

## What to improve

1. **The suite was locked with five holes still open**, among them: no test proves `start.sh` starts the service, a
   title that is empty or only spaces is never sent, and the persistence test looks anywhere in the project rather than
   in `DATA_DIR`. tasks-api-change locked with the same kind of holes this morning. The product held; the next change
   to it has no guard there.

## Added value

A working bookmarks service and page with a README and CI file.
