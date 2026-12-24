# notes-api-falcon (ARM 85), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at ten runs at once
(18:48-22:51 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Active |
|---|---|---|---|---|---|---|
| notes-api-falcon, run-eb402d77 | D | 9/9 | 8/8 | 9/9 | 0.5 (0.75) | 242 min |

## What worked

- Full marks on every hidden set, and the locked suite passed 20/20 at the end.

## What did not

- **Failed on the budget with a correct product:** 242 active minutes against 240 for a green brief, so the run
  stopped in `technical_lead` and never reached its documentation and release. Handoff 0.375: no README, no CI file.
  The paced-clock replay gives 75 minutes waited and 167 paced. The seventh budget casualty with a correct product
  this week (plan item 20).
- Three rounds of test and defect fixing before the technical lead (`test_round_0` to `test_round_2`).
- Mutation 0.5 on the locked suite alone (ARM 54: 0.75); the unit tests lift it to 0.75.
- 11 failed calls (5.2%), three of them writes of a scratch file the language service rejected.

## Added value

A product as good as the arms-A run's (ARM 54), lost to a two-minute budget overrun.
