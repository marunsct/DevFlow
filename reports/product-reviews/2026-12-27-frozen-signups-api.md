# signups-api (ARM 190), 2026-12-27

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Started 15:06 JST,
completed 21:00 JST, with six runs sharing the model.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| signups-api, run-1cae8665 | A, D | 10/10 | 6/6 | 10/10 | 0.833 over 12 (1.0) | 1.0 | delivered | 353.7 min |

## What worked

- Full marks on every hidden set, verdict `delivered`, handoff 1.0, no silent loss, false acceptance or false alarm.
- Arm A fired and helped: 11 tests offered, 5 kept (6 refused for noticing no change); the suite's mutation read before
  its last lock went from 0.6 to 0.8 over 10 conclusive changes.
- Arm D (LF.2349) fired: 4 test files checked at writing, 3 sent back, 2 fixed at writing. LF.2338 fired once, kept.

## What did not

- 3 locked tests were reclassified under dispute (promotion order, AC-8/AC-9 change summaries); none cost a hidden test.
- 6 defects left open (5-run mean 1.8), 1 fix reverted. 2 interface-contract lines were not checked at release, one
  (AC-7 `./start.sh`) because the testing role may not run it.

## Filed

Nothing new.
