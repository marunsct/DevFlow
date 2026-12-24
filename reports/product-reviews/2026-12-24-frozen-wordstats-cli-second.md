# wordstats-cli (third frozen run, ARM 255), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891. LF.2338 on. Ran at ten runs at once
(18:01-20:55 JST). The file is named "-second" because it is the second wordstats-cli review dated 12-24.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Active |
|---|---|---|---|---|---|---|
| wordstats-cli, run-49ac4b6d | A | 8/8 | 6/6 | 6/6 | 1.0 (1.0), 6 conclusive | 174 min |

## What worked

- Full hidden, quality and capability marks, and handoff scored 1.0. The locked suite was 41 passed / 0 failed.
- Arm A offered two tests at the last lock and kept both. It refused a third because it changed the product. By its
  own measure that raised the suite from 0.8 to 1.0, and the scored mutation agrees: 1.0 over all 6 changes.
- LF.2338 rewrote one failing unit test file beside a green suite, and the rewrite was kept.

## What did not

- Four defects were left open (a 5-run mean of 1.6), and the verdict was "delivered with known defects". None of
  them cost a hidden test.

## Against the other frozen wordstats-cli runs

run-72838af3 (12-23, no arms) scored 0.5 (1.0 with unit tests), and run-a6deab59 (arms A, C, D and E) scored 1.0
(1.0). All three are 8/8, 6/6 and 6/6. The two runs with arm A on both reach 1.0 on the locked suite alone, and the
run without it reaches 0.5. On this family that matches what arm A is for. With only 6 changes per run, it is a small
sample.
