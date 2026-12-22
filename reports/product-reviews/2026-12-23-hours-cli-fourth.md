# hours-cli, 2026-12-23 (fourth run)

run-31b7da13, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, **LF.2338 on**. Started 2026-12-22 23:19 JST, finished
2026-12-23 00:03 JST, wall 44 minutes, on the deployed 3f2d3336 throughout.

| Hidden tests | Quality tests | Capability tests (new) | Handoff | Silent loss |
|---|---|---|---|---|
| 9/9 | 6/6 | 8/8 | all present | none |

## What worked

The run passed every hidden, quality and capability test in 44 minutes, with every stage in the normal order. Mutation
score 0.75, and 1.0 with the unit tests.

## What did not

- **The suite was locked with nine review findings still open.** Among them: case-insensitive client matching, only one
  month value, the comment-skip rule shown only with spaces, fatal-line order, and the missing-file message. It was the
  fifth run in a day locked against its own review.
- **Three unit tests were set aside** as failing in two measurements beside a green locked suite, so the verdict was
  "delivered with cuts". LF.2338 did not repair them.

## Added value

A correct CLI, built fast. The open findings again point to arm A and to the filed fix that a flagged fault should
block the lock.
