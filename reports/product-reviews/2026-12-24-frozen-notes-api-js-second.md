# notes-api-js (third frozen run, ARM 81), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891. LF.2338 on. Ran at ten runs at once
(18:38-20:21 JST). The file is named "-second" because it is the second notes-api-js review dated 12-24.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Active |
|---|---|---|---|---|---|---|
| notes-api-js, run-17d31638 | A, C, E | 9/9 | 8/8 | 9/9 | 0.667 (0.917) | 103 min |

## What worked

- Full hidden, quality and capability marks, and handoff scored 1.0. The locked suite was 11 passed / 0 failed.
- It took 103 active minutes, the fastest of the three frozen notes-api-js runs (the others took 132 and 179).
- LF.2338 rewrote two failing unit test files beside a green suite; one rewrite was kept and one was put back.

## What did not

- **Arm A was on and offered nothing.** At lock it measured the suite at 0.2: 8 of 10 conclusive changes went
  unnoticed. The model offered no test, and the arm ended after that one round. This is the sixth case of plan
  §3.00 item 24, and the starkest. The product still scored 9/9, and the scored mutation (0.667, 0.917 with unit
  tests) is higher than arm A's lock measure. The two measures use different change sets, and I did not check why they
  differ this much.
- The tool failure rate was 7.1% (a 5-run mean of 2.5%).

## Against the other frozen notes-api-js runs

run-bc10c8f7 (no arms) scored 0.583 (1.0) and run-1f8a1fd1 (arms A, C, D and E) scored 0.917 (1.0). All three are
9/9, 8/8 and 9/9.
