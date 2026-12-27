# tasks-api (ARM 118), 2026-12-27

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Started 12:59 JST,
completed 16:52 JST, with six runs sharing the model.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| tasks-api, run-d2c5500d | D | 10/10 | 7/7 | 8/8 | 0.25 over 12 (0.833) | 1.0 | delivered | 232.6 min |

## What worked

- Full marks on every hidden set, verdict `delivered`, handoff 1.0, no silent loss, false acceptance or false alarm.
- Arm D (LF.2349) fired: 3 test files checked at writing, 1 sent back and fixed at writing.
- The unit tests carry the product's mutation read from 0.25 to 0.833.

## What did not

- The locked suite's own mutation read is 0.25 over 12 (5-run mean 0.65): it did not notice `False` made `True` at
  three places in `auth.py` and `db.py`. Arm A was off.
- 2 locked tests (AC-11 token refusals) were reclassified under dispute; neither cost a hidden test.
- 3 interface-contract lines were not checked at release; one (AC-16 `bash tasks-api/start.sh`) because the testing
  role may not run `bash`.

## Filed

Nothing new.
