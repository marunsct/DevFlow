# expenses-api (ARM 279), 2026-12-27

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Started 17:18 JST,
completed 21:04 JST, with six runs sharing the model.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| expenses-api, run-d4a74d56 | A, C, D | 10/10 | 6/6 | 6/7 | 0.583 over 12 (0.833) | 1.0 | delivered | 225.6 min |

## What worked

- Full hidden and quality marks, handoff 1.0, no silent loss, false acceptance or false alarm.
- Arm A fired: 7 tests offered, 3 kept (4 refused for noticing no change); the pre-lock read went from 0.5 to 0.6.
- Arm D reached 3 test files at writing; none needed sending back.

## What did not

- One capability test lost: `test_a_fix_to_the_category_moves_the_amount_between_the_totals`. The verdict
  `delivered` stands against the hidden and quality sets, which all pass.
- The suite was locked with six review points open (AC-2 refusals cover only a missing or empty category and never an
  absent amount; AC-7 totals checked only for the test's own categories; AC-9/AC-10 checks that prove little).
  Final mutation 0.583: it did not notice `or` made `and` in `storage.py`. 8 interface-contract lines unchecked.
- An escalation left a major design-review point open (the restart-durability test cannot be built as specified).

## Filed

Nothing new.
