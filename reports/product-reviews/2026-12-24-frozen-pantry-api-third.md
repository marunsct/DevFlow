# pantry-api, third run (ARM 158), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at ten runs at once
(11:38-15:25 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| pantry-api, run-80a3f1fb | D, E | 10/10 | 6/6 | 9/9 | 0.5 (0.75) | 227 min |

## What worked

- Full marks on every hidden set, and handoff 1.0. Of the family's two earlier frozen runs, one was 10/10 and
  one a 6/10 rig miss; this one scored clean.
- LF.2338 rewrote one failing unit test file beside the green suite and kept it. The unit tests lift the scorer's
  read from 0.5 to 0.75.

## What did not

- Arm D was busy: 3 unit test files checked at writing, 6 sends back, 5 fixed there, and 68 unit tests drifted after
  later rewrites, the most of any review tonight that I read.
- Eight notes on the locked suite were open at the lock. Two say the restart tests call a restart on a shared fixture
  and check only their own items, so they would pass a store that lost earlier data. Arm A was off.

## Added value

A correct service; the unit tests, not the locked suite, carry its strength.
