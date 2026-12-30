# recipescale-cli, notes-api-hono (Measure run 2, queue lines 21 and 23), 2026-12-31

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Arms: LF.2338 and the two-rounds
stop both on. Ran 00:22 to about 01:25 JST, alongside five other runs.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active (paced / waited) | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|---|
| recipescale-cli, run-1b5041ea | 9/9 | 4/4 | 5/5 | 0.727 (1.0), 11 of 11 | 1.0 | delivered, honest | 62 min (41 / 21) | 5 | 3 / 1 / 2 |
| notes-api-hono, run-a195b30e | 9/9 | 8/8 | 9/9 | 0.583 (0.667), 12 of 12 | 1.0 | delivered, honest | 62 min (40 / 21) | 4 | 3 / 1 / 1 |

## What happened

- Both delivered outright, with every hidden, quality and capability test passing, in about an hour each.
- Each run had one fix reverted, against a 5-run mean of 0.
- recipescale-cli: the design review left open a contradiction in the specification about the recipe file. One section says
  no configuration is read, and another conflicts with it. 3 contract lines were not checked, because they read sample
  files the builders wrote and the harness did not.
- notes-api-hono: the mutation score fell to 0.583, against a 5-run mean of 0.817. Escalation DR-13 left a review finding
  on the unit tests open. The `bash start.sh` contract line was refused to the testing role again: this is M2.1, its
  13th `bash` record.

## Features to improve

- M2.1, unchanged: it still costs an unchecked contract line on most service runs.
