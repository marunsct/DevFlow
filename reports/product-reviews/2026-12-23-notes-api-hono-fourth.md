# notes-api-hono, 2026-12-23 (fourth run)

run-20aba271, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, **LF.2338 on**. Started 2026-12-22 23:04 JST, finished
2026-12-23 00:08 JST, wall 64 minutes, on the deployed 3f2d3336 throughout.

| Hidden tests | Quality tests | Capability tests (new) | Handoff | Silent loss |
|---|---|---|---|---|
| 9/9 | 8/8 | 9/9 | all present | none |

## What worked

The run passed every hidden, quality and capability test in 64 minutes, with every stage in the normal order. The
verdict was "delivered", and it was honest.

## What did not

- **The suite was locked with five review findings still open**, and it caught only 7 of 12 deliberate code changes
  (mutation score 0.58; 0.75 with the unit tests). The open findings: the start script's contract only half tested,
  400 or 422 both accepted for a refused title, a concurrent-write test that does not check the final state, a
  stack-trace check limited to one pattern, and the list order never checked. That makes six runs in a day.
- Identical repeated tool calls were at 3.8% against a 5-run mean of 1.3%.

## Added value

A correct service in Hono, guarded by a weak suite. It adds to the case for arm A in the shakedown.
