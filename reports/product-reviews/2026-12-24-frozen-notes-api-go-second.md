# notes-api-go (third frozen run, ARM 162), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891. LF.2338 on. Ran at ten runs at once
(15:57-18:38 JST). The file is named "-second" because it is the second notes-api-go review dated 12-24.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Active |
|---|---|---|---|---|---|---|
| notes-api-go, run-3edfbe55 | D, E | 9/9 | 8/8 | 9/9 | 0.583 (0.75) | 160 min |

## What worked

- Full hidden, quality and capability marks, and handoff scored 1.0. The locked suite was 11 passed / 0 failed.
- Arm D (LF.2349) checked three unit test files as they were written. All three loaded and none was sent back.

## What did not

- **Mutation 0.583 (0.75 with unit tests).** The suite misses changes. Arm A, which strengthens the suite at lock,
  was off. The run left two defects open (a 5-run mean of 0.4).

## Against the other frozen notes-api-go runs

run-9e573a0f (12-23, arms A and E) scored 0.833, run-47c5ac9c (12-24, arms C and D) scored 0.417, and this run
(arms D and E) scored 0.583. All three are 9/9, 8/8 and 9/9. The one run with arm A on has the highest mutation here,
which fits arm A's purpose. One run is not a measure, though.
