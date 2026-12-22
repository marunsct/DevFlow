# textkit-lib, 2026-12-22 (third run)

run-7285f644, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 11:29 JST, 44 active minutes (wall 55). Paused once
for the 11:03 deploy (marked mixed versions).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 8/8 | 7/7 | all present | none |

## What worked

Every hidden and quality test passes, and the locked suite caught both conclusive deliberate changes. The library is
laid out as `src/textkit`, the layout the packaging guides recommend.

## What did not

- The first scoring read 0/1 hidden and 0/1 quality as a collection failure. This was a scorer bug, not a product
  defect: the scorer put only the project root on the import path, so a `src/` package could not be imported. LF.2335
  fixed the scorer (project root plus `src/`), with a test that fails on the old scorer. The run was rescored after a
  backup of its records. Two earlier textkit-lib records show the same collection failure and were left as they are.
- Verdict "delivered with known defects": the milestone review's AC-7 finding stayed open. The unit suite checks only
  empty and all-whitespace input for `word_count`, so a whitespace run at the start or end of the text, next to a word,
  is pinned only by the locked suite. One locked test on that rule was reclassified under dispute. Four defects were
  left open.

## Added value

A small library delivered in under an hour. The hidden-score fix applies to every Python library laid out under `src/`,
not just this one.
