# fullstack-reading-list (third frozen run, ARM 238), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891. LF.2338 on. Ran at ten runs at once
(16:04-19:19 JST). The file is named "-second" because it is the second fullstack-reading-list review dated 12-24.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Active |
|---|---|---|---|---|---|---|
| fullstack-reading-list, run-dd4740c4 | C, D, E | 10/10 | 5/5 | 8/8 | 0.5 (0.667) | 194 min |

## What worked

- Full hidden, quality and capability marks, and a "delivered" verdict that the score agrees with. Handoff scored
  1.0. The locked suite was 17 passed / 0 failed.
- **194 active minutes, against 313 and 311 for the two earlier frozen runs.** It is the first frozen reading-list run
  inside the 240-minute green band.
- Arm D (LF.2349) checked three unit test files as they were written, sent two back, and both were fixed at writing.

## What did not

- Mutation 0.5 (0.667 with unit tests). Arm A was off. The two earlier runs scored 0.5 (0.583) with no arms and 0.333
  (0.5) with every arm on, so on this family the locked suite misses about half the changes whichever arms are on.

## Against the other frozen fullstack-reading-list runs

run-d3c7b8fe (no arms, 313 min) and run-7a0752b2 (arms A, C, D and E, 311 min) both scored 10/10, 5/5 and 8/8. All
three pass. This run is the fastest by about two hours. With three runs I cannot say which arm, if any, made the
difference.
