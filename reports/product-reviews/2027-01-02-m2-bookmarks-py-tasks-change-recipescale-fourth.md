# fullstack-bookmarks-py, tasks-api-change and recipescale-cli (Measure run 2, arm lines 146, 152, 154), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), not paused.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|---|
| fullstack-bookmarks-py, run-46818590 | LF.2338 | 8/8 | 7/7 | 7/7 | 0.417 (0.833), 12 of 12 | delivered with cuts, honest | 250 min | 9 | 7 / 3 / 3 |
| tasks-api-change, run-d35ceff9 | LF.2338 | 15/15 | 7/7 | 7/7 | 0.25 (0.25), 12 of 12 | delivered with known defects, honest | 136 min | 4 | 3 / 0 / 0 |
| recipescale-cli, run-83aae963 | both | 9/9 | 4/4 | 5/5 | 0.714 (0.714), 7 of 8 | delivered, honest | 80 min | 3 | 0 / 0 / 0 |

Every earlier run of the three on this version also had full hidden marks. Times before: bookmarks 110 to 192 minutes,
tasks 102 and 240, recipescale 42 to 71.

## What happened

- **fullstack-bookmarks-py** is the slowest of its four runs.
  - The suite took seven rounds of writing before its first lock (17:16 JST) and was reopened once.
  - After the locked suite had passed in full, the finding `list "bookmark list"` stayed open and sent the sprint to a second
    plan: the page's list had no name a screen reader can read (M2.56).
  - Both plans were sent back twice for naming the suite's own file, 17:16 to 17:33 and 18:55 to 19:05 JST (M2.34).
  - It shipped one unit test set aside, and an unused 5-line file.
- **tasks-api-change** scored 15/15 for the third time.
  - In the first round all 38 locked tests failed at one step they share; the next round passed 33, the one after 38.
  - Its unit tests were never run by the test rounds (M2.37). The milestone review ran them, and the release held for two wrong ones.
    Another wrong unit test shipped failing, and the one already corrected is still listed as open (M2.18).
  - The locked suite caught only 3 of 12 deliberate changes, the lowest of this family (M2.20).
- **recipescale-cli** passed every locked test at the first measurement and needed no fixer.
  - Two open points it shipped with, "the specification says opposite things", are statements that agree (M2.50).
  - The plan was sent back twice for naming the suite's own file, 15 minutes (M2.34).

## Features to improve

- Nothing new: M2.18, M2.34, M2.37, M2.50 and M2.56 are built and wait for the deploy. Mutation scores (M2.20) are totalled at the end.
