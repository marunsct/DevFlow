# pantry-api, second run (ARM 40), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 1c95d483, then b8430861 from 00:35 JST (LF.2369;
`mixed_versions`). LF.2338 on. Ran at ten runs at once (22:27-00:48 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| pantry-api, run-4b4eb45f (ARM 40) | C, D | 10/10 | 6/6 | 9/9 | 0.667 (0.833) | 141 min |
| pantry-api, run-a7225009 (ARM 32) | A, E | 6/10 `rig_miss` | 5/6 | 5/9 | 0.636 (0.727) | 228 min |

## What worked

- Every hidden, quality and capability test passes, handoff 1.0, no defect left open.
- This product changes a quantity with `PUT /items/{item_id}`, a shape the hidden rig finds; the first run's
  `PUT /items/quantity` was not (plan §3.00 item 17). Same brief, the rig's result turned on a route name the brief
  never fixed.
- Arm D checked 2 test files at writing and sent back 3 times; 3 were fixed there.

## What did not

- Seven review notes open at the lock (no non-date `best_before` refused, no place whose rows are all run out, the
  second add accepted as 200 or 201). Item 1 again.
- Tool failures 4.1% and redundant reads 10.8%, both past their five-run means (2.3%, 6.4%).

## Added value

A correct service, and the pair confirms the first run's 6/10 as the rig's miss, not a weaker harness.
