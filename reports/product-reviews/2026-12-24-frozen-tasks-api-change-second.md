# tasks-api-change (third frozen run, ARM 161), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891. LF.2338 on. Ran at ten runs at once
(15:37-18:01 JST). The file is named "-second" because it is the second tasks-api-change review dated 12-24.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Active |
|---|---|---|---|---|---|---|
| tasks-api-change, run-2a1d89f5 | A, C | 15/15 | 7/7 | 7/7 | 0.917 (0.917) | 143 min |

## What worked

- Full hidden, quality and capability marks. The locked suite was 32 passed / 0 failed.
- Arm A offered two tests at the last lock and both were kept. By its own measure that raised the suite from 0.8 to
  1.0 over 10 conclusive changes of 12 tried.

## What did not

- Handoff was 0.875: there was no CI file.
- The run read files again that it had already read at a higher rate than usual (redundant reads 0.081, against a
  5-run mean of 0.032). That cost time, not score.

## Against the other frozen tasks-api-change runs

run-6361f524 (arms A and E) scored 1.0 in 114 minutes, and run-9d2d2835 (arms C and D) scored 0.917 in 199 minutes.
All three are 15/15, 7/7 and 7/7. The two runs with arm A on scored 1.0 and 0.917 on mutation, and the run without
it scored 0.917. Arm A makes no difference here that three runs can show.
