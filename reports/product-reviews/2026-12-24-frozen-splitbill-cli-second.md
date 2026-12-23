# splitbill-cli (ARM 67), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at ten runs at once
(06:29-08:56 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| splitbill-cli, run-c44df2ba | C, D | **9/10** | 4/4 | 5/7 | 0.833 (1.0) | 147 min, **false acceptance** |

## The loss

The brief says a payment ending `| a, b` is shared equally by just those people, "whether or not the payer is one of
them". Criterion AC-3 says the same. The locked test for it was wrong: cara pays 90 shared by anna and ben, and the
test expected anna -30 and ben -30, which splits 90 three ways. The right answer is -45 each. The product was built to
pass that test, so it charges the payer a share. The suite passed, and the run released with the wrong rule.

- Hidden: a payment shared by a list without the payer gives -16.67 each, not -25.
- Capability: two tests fail, one over many payments and one on a list written with and without spaces after the
  commas. Both come out with wrong shares.

This is the second false acceptance of the week with this shape, after signups-api: a locked test holds a wrong rule,
and the product matches it. None of the review notes I read named the wrong number. Filed as item 15's second case.

## What worked

- Quality 4/4 and handoff 1.0. Arm D checked 3 test files at writing, and LF.2338 kept the one rewrite it made.

## Added value

A real loss that measures a real gap: nothing checks a test's expected numbers against the rule it cites.
