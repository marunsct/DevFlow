# fullstack-bookmarks-py, 2026-12-22 (second run)

run-1523e7a4, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 07:00 JST, 131 active minutes. Started after the
01:49 deploy and ran on it throughout (not marked mixed).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 8/8 | 7/7 | all present | none |

## What worked

Verdict "delivered". Every hidden and quality test passes and all 20 locked tests pass. The locked suite caught 7 of 12
conclusive deliberate changes (0.58; 13 tried). The first run of this family left 12 defects open; this one left 3 of 8.

## What did not

- Seven weaknesses of the locked suite stayed open at lock: the "nothing is stored" check reads its baseline after earlier
  tests in the same file, the page tests never check that the page says why a bad link was refused or the tag text after a
  reload, nothing shows the service listens only on loopback, and a second delete of the same id is never tried.
- Three defects were still open at the end.

## Added value

A working full-stack bookmark page with a much shorter defect list than its first run, in about half the time of the other
bookmarks run today (131 against 234 minutes).
