# expenses-api, 2026-12-22 (third run)

run-c9a7929d, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, **LF.2338 on**. Started 20:50 JST, finished 23:16 JST,
wall 146 minutes. Mixed versions (the evening deploys).

| Hidden tests | Quality tests | Capability tests (new) | Handoff | Silent loss |
|---|---|---|---|---|
| 10/10 | 6/6 | 7/7 | all present | none |

## What worked

Every hidden, quality and capability test passes. The verdict is "delivered", and it was honest.

## What did not

- **The suite was locked with two review findings still open.** AC-1 had no case for a create with no note. AC-7 had no
  case for two spellings of one category. Two locked tests on category totals were then reclassified under dispute.
  This is the fourth run today locked against its own review.
- Mutation score 0.67: a flipped flag in `database.py` went unnoticed. Four lines of the interface contract (PATCH
  semantics) were not checked at release.
- The design review was left open on two contradictions in the specification about imports. They were harmless here.
- Regressions against the 5-run mean: tool failures 4.1% (mean 1.6%), redundant reads 4.0% (mean 2.5%), and 4 defects
  left open (mean 2).

## Added value

A correct expenses service with a middling guard. It adds to the case for blocking the lock on open review findings,
filed for after the freeze.
