# polls-api (ARM 303), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 13:31 to 15:23 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| polls-api, run-65a65622 | A | 9/9 | 6/6 | 6/6 | 1.0 (1.0), 9 of 11 conclusive | 1.0 | delivered with cuts | 111 min |

## What happened

- Every hidden, quality and capability test passes, with every handoff check. No silent loss, no false alarm.
- Arm A (LF.2347) offered 3 tests and kept 2 (1 refused as quoting nothing); the locked suite's mutation score rose
  from 0.429 to 1.0.
- LF.2338 rewrote three unit test files beside the green suite, all kept. At release 2 unit tests were set aside.
- The suite was locked with seven review notes open (for example the rounding rule exercised only where rounding
  and truncation agree, identity checked only with spaces). None cost a hidden test.
- An escalation left six design-review contradictions in the specification open; two were settled (DR-9, DR-10).
- The release found the product's `.venv` built for another interpreter and rebuilt it from its requirements.

## Filed

Nothing new.
