# notes-api-go, 12-20 (run finished 06:03 JST)

Model: local Qwen4 35B, pinned. Harness d4a48a13, then 72d084db and 4bd3b538 (mixed versions).

## Score
- Hidden tests 9/9; brief's edges 8/8; delivered with cuts; the verdict was honest.
- Locked suite 11/11 at completion; mutation 8 of 12 caught (0.667).

## Weak points
- The locked suite is weak: 4 of 12 mutants survive, and it was locked with five doubts open (a refusal of
  whitespace titles the brief does not state; a data-folder check that proves nothing about the folder).
- 1 unit test (a malformed body refused) was set aside after failing twice with the acceptance suite green.
- Redundant reads 5.0% against a 5-run mean of 1.8%.
