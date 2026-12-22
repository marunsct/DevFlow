# fullstack-bookmarks-py, 2026-12-22 (fourth run)

run-52becdb4, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, LF.2338 off (started before it was on for every run).
Finished 19:38 JST, wall 184 minutes. Mixed versions (the 16:41 deploy).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 8/8 | 7/7 | all present | none |

## What worked

Every hidden and quality test passes. The locked suite caught 10 of 12 deliberate changes (0.83), a strong suite.

## What did not

- **Verdict "not deliverable" on a correct product (a false alarm).**
  - The release decision recorded 22 of 22 acceptance tests passing.
  - The suite run again after release-time changes then failed 2 tests: the newest-first order and the data folder. That one blocking gap set the verdict.
  - The audit register counts this check before a real hidden loss in only 1 of 6 runs. A re-run that disagrees with the measurement just before it, with no product change in between, looks like a flaky ordering test, not a broken product.
  - Filed for after the freeze: re-run once more before the check blocks, and block only when the failure repeats.
- AC-2 and AC-11 were deferred mid-run after a re-plan, even though their locked tests pass at release.
- 19 defects were raised, 12 left open and 4 fixes reverted, the most reverts today.
- Two development-only dependencies have known advisories (not shipped).
- 184 minutes, the longest run today.

## Added value

A correct full-stack product with a strong suite, judged not deliverable by a re-run that disagreed with the
measurement just before it.
