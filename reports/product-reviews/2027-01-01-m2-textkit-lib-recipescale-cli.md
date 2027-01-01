# textkit-lib and recipescale-cli (Measure run 2, arm lines 83 and 84), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Not paused.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| textkit-lib, run-8aaa32d7 | 8/8 | 7/7 | 7/7 | 1.0 (1.0), 3 of 3 - thin | delivered with known defects, honest | 72 min | 2 | 1 / 0 / 1 |
| recipescale-cli, run-53290bc7 | 9/9 | 4/4 | 5/5 | 0.5 (1.0), 8 of 8 | delivered, honest | 71 min | 1 | 0 / 0 / 0 |

Arms: textkit-lib had LF.2338 on and the two-rounds stop off; recipescale-cli had both off.
Times: textkit-lib 15:34-16:46 JST, recipescale-cli 15:39-16:50 JST.

## What happened

- **textkit-lib** met three locked title-case tests that contradicted the brief, for example `HELLO world` expected as
  `Hello world` where the brief lower-cases the rest of every word and capitalises each. The fixer said no product could
  pass them, the dispute agreed, and the corrected suite passed 77 of 77.
- Its release then listed two interface-contract faults that are not faults (M2.25):
  - `title_case("HELLO world")` "returned 'Hello World'": the same wrong example the dispute had already overruled.
  - `truncate("abcdefg", 5)` "returned 'ab...'": that is the value the specification asks for. The line also states a
    length (`-> "ab..." and len(...) == 5`), and the check appears to have taken the whole text as the expected value.
- **recipescale-cli** passed at the first test round with nothing raised. The locked suite caught 4 of 8 deliberate
  changes (the scorer flags this against a 4-run mean of 0.7); with the unit tests, all 8 were caught.

## Features to improve

- M2.25: the release's contract check should respect dispute rulings and read a compound expectation correctly.
- Count textkit-lib with the runs where a dispute corrected a locked test.
