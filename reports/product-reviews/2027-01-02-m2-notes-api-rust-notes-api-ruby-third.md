# notes-api-rust and notes-api-ruby, third runs (Measure run 2, arm lines 110 and 112), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), neither paused. Rust:
`UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE` on, `FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING` off; 01:10 to 03:23 JST. Ruby: both
on; 01:43 to 03:21 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| notes-api-rust, run-b74ae5b7 | 9/9 | 8/8 | 9/9 | 0.667 (0.833), 12 of 12 | delivered, honest | 133 min | 8 | 4 / 2 / 2 |
| notes-api-ruby, run-f29005bc | 9/9 | 8/8 | 9/9 | 0.5 (0.833), 12 of 12 | delivered, honest | 98 min | 5 | 2 / 1 / 1 |

Earlier runs on this version: rust 9/9 in 74 and 75 minutes, ruby 9/9 in 124 and 48. The scorer marks rust's 0.667 as a
regression against a four-run mean of 0.896; one of those scores rests on two changes only.

## What happened: rust

- The first build did not compile, and three test rounds in eight minutes each measured 0 tests. Two fixes rewrote the
  files the compiler named first, and the next round stopped at errors in other files.
- The sprint was planned again. The lead's first plan had no work orders and was sent back; the second came 12 minutes after the
  failure. The new build compiled and passed 21 of 22 locked tests at 02:46 JST.
- The last failing test was a wrong locked test. It was disputed, corrected and locked again in about seven minutes.
- A unit test file failing beside the green suite was rewritten and kept: its failures fell from 1 to 0 of 14. That is the
  arm doing what it is for.

## What happened: ruby

- 15 of 16 locked tests passed on the first build. The one defect, in how Sinatra handles a request body, was found by
  reading the framework's own code, and was fixed in 13 minutes.
- The arm rewrote the failing unit test file, and the round after it passed.
- One adopted advice item, a startup line naming host and port, was sent back once and built.
- The design review again raised "the specification adds a rate limit" from the list of what is deferred (M2.35).

## Features to improve

- M2.35 (second case): a behaviour named as deferred is not an addition.
- A build that does not compile: fix every file the compiler names before the next test round, not the first ones only.
