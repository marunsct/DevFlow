# signups-api (ARM 30), 2026-12-23: a false acceptance

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 57de4b64, then 1c95d483 from 19:23 JST (LF.2368;
`mixed_versions`). LF.2338 on. Ran at ten runs at once (16:59-21:22 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| signups-api, run-b9a00b19 | none | 9/10, **false acceptance** | 6/6 | 9/10 | 0.333 (0.833) | 263 min |

## What went wrong

The hidden test `test_free_places_follow_every_sign_up_and_cancellation` fails: when a placed person cancels, the
product gives the place to the lowest-id person left, even one who already has a place, so nobody waiting is
promoted. The brief: the place goes to the first person waiting. The run released with its locked suite green
(27 of 27).

1. **The locked suite held the wrong rule.** `test_ac9_all_state_survives_a_restart` (2 places: Ann and Bo placed, Cal
   and Dee waiting) expects Ann's place to go to Bo. The design review said five times that the test "asserts a result
   the brief never gives"; the suite was locked with those notes open (plan §3.00 items 1 and 12).
2. **A fix made the product match it.** At 20:47 JST a whole-file rewrite for the failing AC-9 test dropped the "still
   waiting" condition from `cancel`; the specialist had written it correctly at 18:53.
3. **LF.2338 then hid the regression.** The project's own unit test (corrected at 20:17 to expect Cal) now failed beside
   a green locked suite. LF.2338 took the suite as proof the product was right and at 20:57 rewrote the unit test to one
   place, where the right and wrong rule agree, and kept it.

Filed as plan §3.00 item 15 (after the frozen week; no live run's outcome turns on it).

## What else

- The locked suite caught little: mutation 0.333 alone, 0.833 with the unit tests. Six defects were left open.
- Handoff 1.0; quality 6/6.

## Added value

A nearly correct service with its central rule broken by the harness's own checks: a contradiction the review saw
was locked, then enforced. The case against rewriting a unit test that disagrees with a suite locked over open
brief-contradiction notes.
