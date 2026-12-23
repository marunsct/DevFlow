# notes-api-ruby (ARM 26), 2026-12-23

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 57de4b64, then 1c95d483 from 19:23 JST (LF.2368;
`mixed_versions`). LF.2338 on. Ran wholly at ten runs at once (16:44-20:50 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| notes-api-ruby, run-093024e1 | A, C, D, E | 9/9 | 8/8 | 9/9 | 0.75 (0.75) | 245 min |

## What worked

- The service passes every hidden, quality and capability test with full handoff marks; the locked suite passed 13 of
  13 at release.
- Arm D checked 2 unit test files at writing and sent back 3 times; 2 were fixed there. Arm A offered 5 tests and kept
  1 (4 refused as noticing no change, 1 for changing the product), measuring the locked suite from 0.7 to 0.9; the
  scorer's 0.75 is close to that this time.

## What did not

- Eleven review notes were open at the lock, even with arm A on. Item 1 again.
- The unit-test interface line (AC-18, `bundle exec rspec ... --out test-results/unit.xml`) did not hold at release,
  and the start line (AC-6) was not checked: the testing role may not run `./start.sh`.
- A flipped `||` in `app.rb` line 20 went unnoticed by any test, and the sprint had no fix round left to add one;
  three defects were left open.

## Added value

A correct Ruby service. With every arm on, the lock still took eleven open notes; arm A's one kept test moved the
suite, but not far.
