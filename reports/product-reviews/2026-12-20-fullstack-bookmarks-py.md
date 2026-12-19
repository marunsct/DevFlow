# fullstack-bookmarks-py, 12-20 (failed 07:08 JST)

Model: local Qwen4 35B, pinned. Harness d4a48a13, then 72d084db and 4bd3b538. Not scored: nothing was delivered.

## Outcome
Failed with 14 of 16 locked tests passing: "a near-green suite is not planned again a second time".

## Cause
Both failing tests were faulty.
- A "refused request stores nothing" check took its first count from a read made before the test's own second save,
  so any right product ends one over. The suite's review named that line before the lock; the writers ran out of
  rounds, and the judge of the later dispute was never shown the remark and ruled the test sound (LF.2312).
- A test deletes through the page and reads the service at once, without waiting: the same product measured 15 and
  then 14 of 16 two minutes apart. Filed.

## Also
The product had four failing unit tests on its delete path.
