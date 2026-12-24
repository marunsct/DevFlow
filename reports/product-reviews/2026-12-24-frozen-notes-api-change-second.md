# notes-api-change (third frozen run, ARM 240), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891. LF.2338 on. Ran at ten runs at once
(13:55-16:03 JST). The file is named "-second" because it is the second notes-api-change review dated 12-24.

| Run | Arms on | Hidden | Quality | Mutation (with unit tests) | Active |
|---|---|---|---|---|---|
| notes-api-change, run-1d24d90a | A only | 14/14 | 8/8 | 0.917 (0.917) | 128 min |

## What worked

- Full hidden and quality marks, and the verdict was "delivered", which the score agrees with. The locked suite was
  18 passed / 0 failed.
- Arm A offered two tests at the last lock and both were kept. That raised the suite's mutation score from 0.889 to
  1.0 over 9 conclusive changes of 15 tried. The scored mutation (0.917 over 12 conclusive) is the product's
  own suite measured afterwards.
- It finished in 128 active minutes, well inside the green band.

## What did not

- Handoff was 0.875: there was no CI file.
- The release listed 18 gaps it knew it had not proven. The first is a refusal test that accepts 400 or 422 where the
  specification fixed 422. The brief allows either, so that is a fair reading, not a fault. None of the gaps cost a
  hidden test.

## Against the other frozen notes-api-change runs

All three scored 14/14 and 8/8: run-281e0afb (12-23, arms A, C, D and E; mutation 0.833; 188 min), run-5cde9615
(12-24, arms A, C and E; 1.0; 111 min) and this one (arm A only; 0.917; 128 min). Arm A was on in all three, so this
family cannot tell arm A's effect apart.
