# fullstack-bookmarks-py, 2026-12-21

run-b4e66344, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 16:42 JST, about 217 active minutes (started after the
host's stop; the longest run of the day).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 8/8 | 7/7 | all present | none |

## What worked

Every hidden and quality test passes, all 20 locked tests pass; verdict delivered.

## What did not

- Twelve defects were left open, against a five-run mean of 4.2; tool failures, identical calls and redundant reads all ran
  above their means.
- The locked suite noticed 7 of 12 conclusive deliberate changes (0.58).
- Locked page tests are loose: both refusal tests accept 400 or 422 for every case, the Delete control is found without
  an exact name, nothing shows a saved bookmark appears first without a reload, and two tests were reclassified under dispute.

## Added value

A working bookmarks page and API with README, at the price of the heaviest tool traffic of the day.
