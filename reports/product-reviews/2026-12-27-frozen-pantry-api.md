# pantry-api (ARM 212), 2026-12-27

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Started 15:43 JST,
completed 20:18 JST, with six runs sharing the model.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| pantry-api, run-cc0e771a | A, C | 10/10 | 6/6 | 8/9 | 0.667 over 12 (0.833) | 1.0 | delivered_with_known_defects | 274.7 min |

## What worked

- Full hidden and quality marks, handoff 1.0, no silent loss, false acceptance or false alarm.
- Arm A fired and helped most of any run today: 26 tests offered, 15 kept (5 refused for failing on the product,
  4 for noticing no change, 2 for quoting nothing, 1 for changing the product); the suite's mutation read before its
  last lock went from 0.1 to 0.7 over 10 conclusive changes.

## What did not

- One capability test lost: `test_a_quantity_that_is_not_a_whole_number_is_refused`. Of the six frozen pantry-api runs
  scored, two lost a non-whole-quantity capability test (this one, and ARM 32 on a change).
- A milestone-review finding on a malformed best-before date (recorded major, filtered to minor) was still open at
  release; 1 unit test was set aside; 4 interface-contract lines were not checked.
- Final mutation 0.667: the suite did not notice `==` made `!=` in `main.py`.

## Filed

Nothing new.
