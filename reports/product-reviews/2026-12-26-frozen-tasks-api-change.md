# tasks-api-change (ARM 277), 2026-12-26

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 07:48 to 08:23
12-26 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Wall |
|---|---|---|---|---|---|---|---|---|
| tasks-api-change, run-d0633011 | E | 15/15 | 7/7 | 7/7 | 1.0 over 12 (1.0) | 0.875 (no CI file) | delivered | 35 min |

## What worked

- A change to an existing product finished in 35 minutes, with full marks on every hidden set. The locked suite ended 12 passed, 0
  failed, and killed every conclusive change (1.0 over 12).

## What did not

- Handoff 0.875: no CI file.
- Redundant reads were 0.175, against a 5-run mean of 0.026, nearly seven times the usual. They cost no test, but they are worth
  reading in the efficiency review after the week.
