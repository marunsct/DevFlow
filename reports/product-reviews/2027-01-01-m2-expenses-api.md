# expenses-api, second run (Measure run 2, queue line 62), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Both arms on. 06:23-08:4x JST, not
paused.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| expenses-api, run-54304826 | 10/10 | 6/6 | 7/7 | 0.4 (0.7), 10 of 12 | delivered with known defects, honest | 126 min | 15 | 9 / 3 / 7 |

## What happened

- Full marks, but the longest small run of the night: 15 test rounds and 126 active minutes, against 60 minutes and 4
  rounds for the first expenses-api run of Measure run 2.
- The rounds went to points the brief leaves open, not to the product:
  - The design review left three major points open, settled by escalation (DR-17): the refusal message for a missing
    `amount` worded two ways, the unknown-route error worded two ways, and AC-7 tests asserting absolute
    per-category totals on a database other tests write to.
  - 3 locked tests were reclassified under dispute, including that AC-7 totals test. This is the M2.9 pattern (tests that
    assert absolute counts on a shared service). Here it ended in disputes, not "not deliverable".
  - A PATCH edge (`total` given as a list) stayed open from round 0 to round 2.
- Mutation: 10 conclusive of 12 tried. Sandboxes were killed at their own memory caps during scoring at 08:52 JST, so
  the 2 inconclusive changes were probably those kills (the M2.5 note). The locked suite caught 4 of 10, and 7 with
  the unit tests added.
- Both arms were on: the two-rounds stop did not end fixing earlier, even over 15 rounds. This is the M2.4 note (it never
  fires across attempts).

## Features to improve

- M2.9 (widened): a test that asserts absolute totals on a service other tests write to cost this run rounds, and cost
  guestbook-app and league-api their verdicts. Teach the test author to assert what changes (before and after), not
  absolute totals.
- M2.4: 15 rounds with the two-rounds stop on is the clearest case so far.
