# shortlinks-api and notes-api-hono (Measure run 2, queue lines 55 and 54), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), neither paused. shortlinks-api: the
two-rounds stop on, LF.2338 off, 03:54-05:1x JST. notes-api-hono: both arms off, 03:44-05:1x JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| shortlinks-api, run-baa1159d | 8/8 | 4/4 | 7/7 | 0.5 (1.0), 2 of 4 - thin | delivered, honest | 64 min | 4 | 1 / 1 / 0 |
| notes-api-hono, run-b884c418 | 9/9 | 8/8 | 9/9 | 0.583 (0.75), 12 of 12 | delivered, honest | 68 min | 5 | 2 / 0 / 3 |

## What happened

- Both have full marks.
- shortlinks-api: one mutation defect was raised in round 0 (no test noticed `False` changed in `storage.py`) and fixed.
  The scorer could try only 4 mutations here (2 conclusive), so its mutation score is too thin to compare.
- notes-api-hono: AC-16/AC-18 ("every operation works as the interface says") failed in rounds 0 and 1, and the design
  went to escalation once. It ended delivered with no lost test. The ledger counts 3 left open (5-run mean 1.4), and the
  mutation score is 0.583 (mean 0.767). The first notes-api-hono run of Measure run 2 hit M2.1 (the testing role refused
  the product's own program); this one did not.

## Features to improve

- None new. The scorer tried only 4 mutations on shortlinks-api; that is worth a look when the recurring mutation notes
  are totalled.
