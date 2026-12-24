# expenses-api (third frozen run, ARM 96), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891. LF.2338 on. Ran at ten runs at once
(19:25-22:27 JST). The file is named "-second" because it is the second expenses-api review dated 12-24.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Active |
|---|---|---|---|---|---|---|
| expenses-api, run-c03f3741 | A, D, E | 10/10 | 6/6 | 7/7 | 0.833 (0.917) | 182 min |

## What worked

- Full hidden, quality and capability marks, and a "delivered" verdict that the score agrees with. Handoff scored
  1.0. The locked suite was 30 passed / 0 failed.
- Arm A offered two tests at the last lock and kept both. By its own measure that raised the suite from 0.9 to 1.0
  over 10 conclusive changes of 10.
- Arm D (LF.2349) sent unit test files back three times as they were written, and all three were fixed at writing.

## What did not

- The technical lead's requests ran large: one went out at about 201k tokens against a 185k target, and one call
  took 9 minutes. One reply was lost to length (4% of output). The run also re-read files it had already read at
  twice its usual rate. That cost time, not score.

## Against the other frozen expenses-api runs

run-5514a6e3 (arms C and D) scored 0.167 (0.667), and run-b954ed77 (arms A and E) scored 0.917 (0.917). All three are
10/10, 6/6 and 7/7. The two runs with arm A on scored 0.917 and 0.833 on the locked suite alone, and the run without
it scored 0.167. On this family that is the clearest arm-A difference so far.
