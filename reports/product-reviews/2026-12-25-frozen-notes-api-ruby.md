# notes-api-ruby (ARM 254), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at ten runs at once
(21:32 12-24 to 01:43 12-25 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Active |
|---|---|---|---|---|---|---|---|
| notes-api-ruby, run-57abaeea | C, D, E | 9/9 | 8/8 | 9/9 | 0.833 (0.917) | 0.875 | 248 min, **failed** |

## What failed

- **The worker process running it was killed for memory** while it was in `defect_fix`, the week's third such kill
  and the second in seven minutes. The worker was at 4.0 GB of its 8, so this was the Docker VM running out (2.7 GB
  available, swap all but gone), not the worker's limit (plan item 26). Left failed, not resumed, as the handover says
  for a memory kill; its three stale in-flight markers were removed.

## What worked

- The product as it stood passes every hidden, quality and capability test, and its locked suite 11/11.
- Mutation 0.833 on the locked suite, 0.917 with the unit tests.

## What did not

- Handoff 0.875: no CI file, which comes at the release the run never reached.

## Added value

A correct Ruby service lost to the machine's memory, not to its build.
