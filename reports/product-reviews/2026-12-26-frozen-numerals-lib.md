# numerals-lib (ARM 120), 2026-12-26

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 04:03 to 04:29
12-26 JST.

| Run | Arms on | Hidden | Quality | Capability | Harness result | Wall |
|---|---|---|---|---|---|---|
| numerals-lib, run-6138f28c | A, D, E | 0/8 | 0/6 | 0/6 | failed at acceptance review, no product built | 26 min |

## What happened

- The run failed before any sprint: the acceptance suite was sent back five times and then judged to prove nothing.
  The hidden tests met only the scaffold's stubs (`NotImplementedError: from_roman is implemented by the
  implementation sprint`).
- The cause is in the harness, not the suite. One acceptance test proves that the suite reports a failure headlessly by
  writing a deliberately failing test file to a temporary folder. That file's source is a string inside the test,
  holding `def test_ac_7_deliberately_false():`. The check for tests the runner never ran reads test names from the
  raw text, so it took the string for an uncollected test. Each round it told the writers to make it "a test of its
  own".
- Filed as plan §3.00 item 42 with the general fix: a name that starts inside a string literal is not a declared test.
  The fix would change this run's outcome, but it was held rather than deployed, because deploying needs both suites
  to run with host swap full. Deploy at once if it fails a second run.
