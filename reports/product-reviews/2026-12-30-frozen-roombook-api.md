# roombook-api (ARM 310), 2026-12-30

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 30c00827 throughout (not mixed). LF.2338 on. Ran 05:24
to 06:38 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| roombook-api, run-3fa78e16 | C, D, E | 10/10 | 5/5 | 6/6 | 0.25 (0.583), 12 of 14 conclusive | 1.0 | delivered | 73 min |

## What happened

- Every hidden, quality and capability test passes, and the verdict "delivered" is honest. 73 active minutes, 4
  defects fixed.
- One locked test (rooms and bookings survive a restart) was reclassified under dispute. The hidden restart tests
  pass.
- The locked suite was weak on mutation: 0.25, against a 5-run mean of 0.483, the only KPI regression. With arm A
  off, nothing strengthened it before the lock. Among the changes it did not notice: `and` made `or` in
  `app.py` line 48, and `or` made `and` in `routes.py` line 132.
- Arm D checked 2 test files at writing: both were sent back and both fixed at writing. LF.2338 was not reached.
