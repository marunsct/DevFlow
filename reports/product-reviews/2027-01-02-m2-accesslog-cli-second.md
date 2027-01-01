# accesslog-cli, second run (Measure run 2, arm line 104), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Both arms on:
`UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE` and `FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING`. 22:49-23:55 JST on 01-01,
not paused.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| accesslog-cli, run-a0d3f443 | 9/9 | 4/4 | 6/7 | 1.0 (1.0), 6 of 6 | delivered, honest | 65 min | 1 | 0 / 0 / 0 |

## What happened

- The build passed all 13 locked tests in its first round, so there was nothing to fix and neither arm had anything to
  act on. The first run (both arms off) took 153 minutes and 3 rounds, so the gain here is not evidence for the arms.
- The lost capability test is the one the first run lost, for the same reason. A line whose size is `12kb` matches the
  product's pattern (its last field is any text), so it counts as a request with 0 bytes. The brief says a line not in
  the format is only skipped. The product also adds the last field of skipped lines to `bytes`, which the brief's words
  ("the last field of every line") allow.
- The specification writes that loose pattern down as the format, so the tests and the reviews agree with it.

## Features to improve

- M2.31 (a rule the specification invents becomes a bug no stage can see): both runs of this brief lose the same test
  this way. When the specification turns a stated format into a pattern, test one wrong value for each field.
