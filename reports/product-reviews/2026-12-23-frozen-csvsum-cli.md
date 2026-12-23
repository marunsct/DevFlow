# csvsum-cli (ARM 33), 2026-12-23

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 1c95d483 throughout (not mixed). LF.2338 on. Ran at
ten runs at once (19:50-22:51 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| csvsum-cli, run-d2a49dcd | A, E | 9/9 | 6/6 | 6/6 | 0.333 (0.5) | 180 min |

## What worked

- Every hidden, quality and capability test passes, handoff 1.0.

## What did not

- A weak locked suite even with arm A on. The suite was locked with five review notes open, each naming a test that
  a wrong product would pass: no tie in the most-frequent-value data (AC-5), an average that rounding would not change
  (AC-4), readable output compared only with the JSON output, never with the file's figures (AC-6). Arm A kept 2
  tests and refused 2 for changing the product; its own measure went 0.6 to 0.7 and the scorer's 0.333 is
  below the three-run mean of 0.778. The notes said what to test; the strengthening did not take them up.
- At least five test rounds; three defects left open; ten contract lines not checked at release.
- LF.2338 rewrote one unit test file beside the green suite and kept it (not checked against the product here; the
  hidden tests pass).

## Added value

A correct CLI with a suite that would not have caught most wrong ones. The open-notes-at-lock problem (plan item 1)
again: arm A strengthens against mutations, not against the reviewer's named gaps.
