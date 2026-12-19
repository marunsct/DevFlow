# roombook-api, 12-20 (run finished 06:45 JST)

Model: local Qwen4 35B, pinned. Harness d4a48a13, then 72d084db and 4bd3b538 (mixed versions).

## Score
- Hidden tests 10/10; brief's edges 5/5; delivered; the verdict was honest.
- Locked suite 16/16 at completion; mutation 6 of 12 caught (0.5), 9 of 12 with the unit tests.

## Weak points
- The locked suite is the weakest of the batch: half the mutants survive, and it was locked with seven doubts open
  (restart proven without a data check, ids assumed absent, refusals checked by status alone).
- Its service once failed every request with a `RuntimeError` that the fixer was never shown; the sprint was planned
  again and recovered from 0 of 16 to 16 of 16 (LF.2309 keeps that line now).
- 6 defects left open (mean 3); the release lists 19 gaps, some of them false contradictions (LF.2310).
