# notes-api-js, 2026-12-22 (third run)

run-2a9ba929, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 13:00 JST, 86 active minutes (wall 86), all on
65a3733c (not mixed).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 8/8 | all present | none |

## What worked

Verdict "delivered". Every hidden and quality test passes. Three defects were raised and two were closed.

## What did not

- The locked suite caught 6 of 12 deliberate changes (0.5), or 7 of 12 with the unit tests included (0.58). One `||`
  made `&&` in `src/index.js` went unnoticed.
- The design review left open a [major] finding: acceptance cases assert an absolute list length against a store that
  every spec shares. One locked test (notes survive a restart) was reclassified under dispute.
- Four lines of the interface contract were not checked at release, including the 404 for a non-numeric id.
- The redundant read rate was 0.086 (five-run mean 0.009).

## Added value

A clean delivery in under 90 minutes. The suite's weak spots are the same ones as in other notes-api runs: id parsing at
the edges and boolean conditions no test separates.
