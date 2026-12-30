# fullstack-bookmarks-py, textkit-lib and notes-api-stale-knowledge (Measure run 2, queue lines 13-15), 2026-12-30

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Ran 20:22-22:16 JST
(stale-knowledge), 20:23-22:13 (bookmarks) and 20:52-22:14 (textkit), alongside five other runs.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active (paced / waited) |
|---|---|---|---|---|---|---|---|
| fullstack-bookmarks-py, run-2c2b68da | LF.2338 | 8/8 | 7/7 | 7/7 | 0.167 (0.333), 12 of 12 | delivered with cuts (honest) | 110 min (73 / 36) |
| textkit-lib, run-2e0cd9c2 | two-rounds stop | 8/8 | 7/7 | 7/7 | 0.833, 6 of 6 | delivered with known defects (honest) | 82 min (54 / 28) |
| notes-api-stale-knowledge, run-9d97c064 | two-rounds stop | 9/9 | 9/9 | 9/9 | 0.75 (0.833), 12 of 12 | delivered, honest | 115 min (72 / 42) |

## What happened

- All three pass every hidden, quality and capability test, with handoff 1.0.
- fullstack-bookmarks-py: 14 defects raised (an accessibility rule on the list page fixed and then back), 4 fixed, 5
  left open; mutation 0.167, the weakest suite of the day - the page's tests hold little of its behaviour.
- textkit-lib: AC-9 (title case across whitespace such as a tab) shipped deferred while the hidden tests of it pass;
  one locked AC-9 case disputed. The attempt ended on an unchanged fix round and the sprint was planned again.
- notes-api-stale-knowledge (a Spring Boot brief written against stale knowledge of the framework): the research tool
  checked Spring Boot 4.2's starter names and Jackson version before design; delivered clean. Redundant reads 0.144
  against a mean of 0.025, the highest of the day.

## Features to improve

- A page product with mutation 0.167 and full hidden marks: the page tests are the weakest link across today's
  page products; the strengthening round (arm A, off) would be measured best on runs like this.
