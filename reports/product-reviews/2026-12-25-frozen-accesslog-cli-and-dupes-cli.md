# accesslog-cli (ARM 183) and dupes-cli (ARM 260), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Wall |
|---|---|---|---|---|---|---|---|---|
| accesslog-cli, run-362a8da8 | A, D | 9/9 | 4/4 | 7/7 | 1.0 over 4, thin (1.0) | 1.0 | delivered with cuts | 94 min (22:18-23:52 JST) |
| dupes-cli, run-c85562de | C, D, E | 10/10 | 5/5 | 10/10 | 0 over 12 (1.0) | 1.0 | not deliverable | 62 min (22:58-00:00 JST) |

## accesslog-cli

- Full marks on every hidden set. The locked suite ended 11 passed, 1 failed; the failing criterion was the
  empty-file case (AC-6), and the verdict "delivered with cuts" says so.
- Arm D fired: 2 test files checked when written, 1 sent back. Arm A (strengthener) was not reached.
- Cost: escalation four times between code review and defect fixing; the scorer flags 4 fixes reverted and 8 defects
  left open against 5-run means of 0 and 1.4. None cost a hidden test.

## dupes-cli

- Full marks on every hidden set in 62 minutes, but no acceptance suite was ever locked. The brief is prose with no
  bullets under a heading and the intake listed no success measures, so `acceptance_author` read no criteria and
  went straight to sprint planning, though the specification held AC-1..AC-13. Milestone reviews were the only gate.
- The verdict "not deliverable" and the 0 mutation score (0 over 12, against a 4-run mean of 0.667) are both honest
  readings of the missing suite; the unit tests alone killed every change (1.0).
- The same gap hit roombook-api on 12-23. It changes no hidden score, so under the frozen week it is filed as
  plan §3.00 item 39 (number the criteria from the specification when brief and intake give none), not deployed.
