# web-todo-react (third frozen run, ARM 241), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891. LF.2338 on. Ran at ten runs at once
(16:11-19:24 JST). The file is named "-second" because it is the second web-todo-react review dated 12-24.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Active |
|---|---|---|---|---|---|---|
| web-todo-react, run-9418ec2f | A, C, D | 10/10 | 6/6 | 6/6 | 0.833 (0.833) | 190 min |

## What worked

- Full hidden, quality and capability marks, and a "delivered" verdict that the score agrees with. Handoff scored
  1.0. The locked suite was 20 passed / 0 failed.
- **Arm A lifted the suite most here.** It offered five tests at the last lock and kept four. It
  refused one because it noticed no change. By its own measure that raised the suite from 0.6 to 1.0 over 10
  conclusive changes of 10.
- Arm D (LF.2349) checked three unit test files as they were written, sent two back, and both were fixed at writing.
  LF.2338 rewrote two failing unit test files beside a green suite; one rewrite was kept and one was put back.
- It took 190 active minutes, the fastest of the three frozen web-todo-react runs (the others took 259 and 239).

## What did not

- Nothing cost score. The scored mutation is 0.833 and does not rise with the unit tests: two of the 12 changes go
  unnoticed by either suite.

## Against the other frozen web-todo-react runs

run-cfa70202 (arms C and D) scored 0.833 (0.917) and run-42d59f66 (arms A and E) scored 0.667 (0.917). All three are
10/10, 6/6 and 6/6. This is the only one of the three inside the 240-minute green band by a margin. run-42d59f66
was at 239.
