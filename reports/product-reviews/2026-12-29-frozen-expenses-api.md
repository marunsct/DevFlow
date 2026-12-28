# expenses-api (ARM 204), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 12-28 23:45 to
12-29 04:20 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| expenses-api, run-e92df57d | D, E | 10/10 | 6/6 | 6/7 | 0.667 (0.917) | 1.0 | delivered | 275 min |

## What happened

- Every hidden and quality test passes. One capability test fails: fixing an expense's amount to 0 answers 200
  where a refusal is expected. Verdict honesty reads `ok`.
- The acceptance suite went through four review rounds before the build. After the build it read 35/35.
- Arm D (LF.2349) checked 2 test files as they were written; none was sent back. LF.2338 read "not reached".
- The suite was locked with three review findings still open (AC-1, AC-2, AC-3). An escalation left two
  design-review contradictions open.
- The run's own check of its locked suite found two changes it did not notice (`main.py` line 205,
  `repository.py` line 79). With the unit tests, the scorer's mutation score rises from 0.667 to 0.917.
- One locked test was reclassified under dispute (AC-2, amount missing).

## Filed

Nothing new.
