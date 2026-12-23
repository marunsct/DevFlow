# notes-api-php, 2026-12-23 (shakedown, sealed)

run-67c52784, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Sealed (U2), with arms A, C, D, E and LF.2338 on.
Started 06:50 JST, finished 10:06 JST, wall 196 minutes. Mixed versions (the 07:28 deploy).

| Hidden tests | Quality tests | Capability tests | Mutation | Handoff | Silent loss |
|---|---|---|---|---|---|
| 9/9 | 8/8 | 9/9 | 0.667 (0.917 with unit tests) | all present | none |

## What worked

- A PHP service built entirely sealed (composer installs through the egress proxy) passes every hidden, quality and
  capability test.
- LF.2338 was reached for the first time in the shakedown: one failing unit test file was rewritten beside a green
  suite and put back when the rewrite did not help, as designed.

## What did not

- **Arm A worked and added nothing.** Its own score was already 0.9. It offered 6 tests, and all 6 were refused because
  they "notice no change" (they pass on the changed product too). The scorer, trying other changes, measured 0.667:
  the locked suite alone is weaker than arm A's measure shows here.
- The suite was locked with a review note open that names the gap: the two refusal tests accept either 400 or 422, while
  the specification pinned 422, and the unit test named for it was never written (`tests/` empty). This is filed item 1
  (an open review finding should block the lock); a test pinning 422 would likely have caught a scorer change.
- 196 minutes is long for this family: an early compile error in another stage's file (an undefined static method) held
  two database stages as a blocker, and arm A spent two rounds on offers that were all refused.

## Added value

A correct PHP product built sealed. It is the clearest case so far that arm A can't make up for a lock that went ahead
with a known-weak test: the review saw the gap, arm A's own changes did not hit it.
