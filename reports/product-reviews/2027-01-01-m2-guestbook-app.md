# guestbook-app, second run (Measure run 2, queue line 48), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Both arms on: LF.2338 and the two-rounds
stop. Started 00:56 JST, finished about 02:15 JST, not paused.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| guestbook-app, run-10bb8f7a | 9/9 | 4/4 | 7/7 | 0.167 (0.583), 12 of 15 | delivered, honest | 55 min | 5 | 3 / 1 / 1 |

## What happened

- Delivered with full marks. The first guestbook-app run of Measure run 2 passed every hidden test but called itself
  "not deliverable" (M2.9: a locked restart test that never passed). This one was delivered.
- The locked suite holds only 7 tests, and 2 of them were reclassified under dispute: AC-1 (entries kept under
  `DATA_DIR` still listed after a reload) and AC-3 (`<b>hello</b>` shown as text). The mutation score of 0.167
  (5-run mean 0.434) follows from this: the locked suite caught 2 of 12 conclusive changes, the unit tests 7.
- A unit test regression (AC-7, a malformed or oversized body) appeared in round 2, while the locked suite passed.
  LF.2338 tried two repairs (`unit-tests-repaired.json`), and nothing was set aside at release.

## Features to improve

- The thin locked suite on a page product is the same pattern as the recurring low mutation scores. Two disputed
  tests out of seven leave restart persistence and escaping unchecked by the locked suite; the hidden suite checks
  both and the product passed. Total it with the other recurring notes at the end of Measure run 2.
