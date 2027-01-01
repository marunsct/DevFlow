# guestbook-app, arm line 92 (Measure run 2), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Both arms off. Not paused.
17:47-19:17 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| guestbook-app, run-218d1a46 | 9/9 | 4/4 | 7/7 | 0.417 (0.5), 12 of 13 | delivered, honest | 90 min | 3 | 1 / 1 / 0 |

## What happened

- Full marks and a clean delivery, with nothing left open. The locked suite (11 tests) passed in full at the first
  test round; the one defect raised was about page styling.
- It took longer than the run reviewed earlier today (55 min): after the styling fix, a second set of work orders
  applied the adopted colours and spacing.
- The locked suite caught 5 of 12 deliberate changes, and the unit tests added only one more. This is better than the
  earlier run's 0.167 for the locked suite alone, and still low: the recurring pattern on page products.

## Features to improve

- Nothing new. Add the mutation score to the recurring note.
- For the end totals: so far 11 runs of Measure run 2 had their release held because a stranger following the README or
  CI file could not install, start or test the product. Compare what those holds cost in minutes with what they fixed.
