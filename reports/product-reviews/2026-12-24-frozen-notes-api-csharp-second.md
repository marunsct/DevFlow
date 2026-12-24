# notes-api-csharp (third frozen run, ARM 242), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891. LF.2338 on. Ran at ten runs at once
(17:11-20:35 JST). The file is named "-second" because it is the second notes-api-csharp review dated 12-24.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Active |
|---|---|---|---|---|---|---|
| notes-api-csharp, run-1b36ffa2 | E | 9/9 | 8/8 | 9/9 | 0.75 (0.75) | 204 min |

## What worked

- Full hidden, quality and capability marks, and a "delivered" verdict that the score agrees with. Handoff scored
  1.0. The locked suite was 11 passed / 0 failed.
- The scored mutation (0.75) is the highest of the three frozen csharp runs on the locked suite alone.

## What did not

- The rate of identical repeated tool calls was 6.9% (a 5-run mean of 1.8%). Its first architecture stage looked up
  documentation topics the docs tool has no entry for. That cost time, not score.
- None of the measured fixes fired: arm E was the only arm on, and LF.2338 was not reached.

## Against the other frozen notes-api-csharp runs

run-257996fc (arms C and D) scored 0.583 (0.917) in 183 minutes, and run-f8c2d723 (arms A and E) scored 0.6 (1.0) in
159 minutes. All three are 9/9, 8/8 and 9/9.
