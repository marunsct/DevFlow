# numerals-lib (third frozen run, ARM 244), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891. LF.2338 on. Ran at ten runs at once
(21:05-22:19 JST). The file is named "-second" because it is the second numerals-lib review dated 12-24.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Active |
|---|---|---|---|---|---|---|
| numerals-lib, run-85c8a5ce | E | 8/8 | 6/6 | 6/6 | 0.875 (1.0), 8 conclusive | 73 min |

## What worked

- Full hidden, quality and capability marks, and a "delivered" verdict that the score agrees with. Handoff scored
  1.0. The locked suite was 19 passed / 0 failed.
- It took 73 active minutes, the fastest of the three frozen numerals-lib runs (the others took 154 and 90).

## What did not

- Nothing cost score. None of the measured fixes fired (arm E only; LF.2338 not reached), so this run says nothing
  about the arms.

## Against the other frozen numerals-lib runs

run-783372b0 (arms C and D) scored 0.833 (0.833), and run-6d031d10 (arms A and E) scored 1.0 (1.0). All three are 8/8,
6/6 and 6/6.
