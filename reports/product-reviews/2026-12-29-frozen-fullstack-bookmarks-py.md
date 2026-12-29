# fullstack-bookmarks-py (ARM 230), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 09:50 to 12:47 JST
(paused with every other run from 10:11 to 10:28 JST on the owner's word).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| fullstack-bookmarks-py, run-b7703b34 | A, C | 8/8 | 7/7 | 7/7 | 0.417 (0.75), 12 of 14 conclusive | 1.0 | delivered | 159 min |

## What happened

- Every hidden, quality and capability test passes, with every handoff check. No silent loss, no false alarm.
- Arm A (LF.2347) kept all 3 tests it offered; the locked suite's mutation score rose from 0.2 to 0.4, still low.
- The suite was locked with nine review notes open (for example "stores nothing" checked only by title, the URL
  rule never given a value whose case differs, no test of the `DATA_DIR` clause). None cost a hidden test.
- The release found the product's `.venv` built for another interpreter and rebuilt it from its requirements.
- An escalation left a design-review major open (ADR-05 states a case-insensitive URL rule the brief does not).

## Filed

Nothing new.
