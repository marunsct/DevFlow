# web-todo (ARM 307), 2026-12-30

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 30c00827 throughout (not mixed). LF.2338 on. Ran 04:06
to 06:51 JST. This was the last run of the frozen week.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| web-todo, run-37f9be71 | A | 10/10 | 6/6 | 6/6 | 0.667 (0.833), 12 of 12 conclusive | 1.0 | delivered with cuts | 165 min |

## What happened

- Every hidden, quality and capability test passes, and the verdict is honest.
- The sprint was re-planned twice and ran out of remediation attempts. It was released at the escalation with the
  locked tests passing and one unit test set aside: a test that the shipped code stays within the brief's 500-line
  limit, which failed in two measurements.
- Arm A ran a strengthening round late in the run (`strengthen_locked_suite_1`) but offered nothing (score 0.6 over 10
  conclusive both before and after). The scorer's pass reads 0.667.
- LF.2338 rewrote failing unit test files beside the green suite 6 times, kept 3 and put back 3.
- The review notes at the lock include three where the harness's own finding was answered as "does not hold". The
  suite already did what the finding asked: Done found within each item, filters found by exact name, actions taken
  while a view is on.
- The scorer flags four regressions: tool failures, redundant reads (0.062 against 0.014), 5 reverted fixes and 22
  defects left open, against means of 1.8 and 4.8. That is heavy fixing churn for a product that passes everything
  hidden.
