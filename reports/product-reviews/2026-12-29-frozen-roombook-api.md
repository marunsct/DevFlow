# roombook-api (ARM 147), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 12:49 to 14:45 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| roombook-api, run-201e26e3 | A, C, E | 10/10 | 5/5 | 6/6 | 0.583 (0.833), 12 of 13 conclusive | 1.0 | delivered with cuts | 115 min |

## What happened

- Every hidden, quality and capability test passes, with every handoff check. No silent loss, no false alarm.
- Arm A (LF.2347) kept all 5 tests it offered; the locked suite's mutation score rose from 0.7 to 0.9.
- One locked test (AC-8, rooms and bookings survive a restart and stay enforced) was reclassified under dispute; no
  hidden test was lost.
- 2 unit tests were set aside at release while the locked suite passed in full.
- An escalation left a design-review major open: the specification adds a rate limit the brief never names.
- The release found the product's `.venv` built for another interpreter and rebuilt it from its requirements.

## Filed

Nothing new.
