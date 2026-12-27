# splitbill-cli (ARM 187), 2026-12-27

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Started 14:38 JST,
completed 17:16 JST, with six runs sharing the model.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| splitbill-cli, run-0a803729 | D, E | 10/10 | 3/4 | 6/7 | 0.667 over 12 (0.917) | 1.0 | delivered_with_known_defects (silent loss) | 157.2 min |

## What worked

- All 10 hidden acceptance tests, handoff 1.0, no false acceptance or false alarm.
- Arm D (LF.2349) fired hard: 4 test files checked at writing, 5 send-backs, 4 fixed at writing.

## What did not

- Silent loss on rounding: `test_a_share_that_does_not_divide_evenly_is_rounded_to_cents` (quality) and
  `test_balances_over_many_payments_are_exact_shares_rounded_once` (capability) failed. These are the same two tests
  the 12-26 run lost; this time no locked test was set aside under dispute.
- A milestone-review major finding (AC-2: every name on the people line appears in the output) was still open at
  release; 11 interface-contract lines were not checked.
- Locked-suite mutation 0.667 (5-run mean 0.833): it did not notice `false` made `true` in `src/cli.js`. Arm A was off.

## Filed

Plan 3.00 item 45 extended: the capability test on rounding once is lost in 3 splitbill runs this week.
