# fullstack-bookmarks (ARM 152), 2026-12-26

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 02:20 to 03:58
12-26 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Wall |
|---|---|---|---|---|---|---|---|---|
| fullstack-bookmarks, run-49757c3a | D | 8/8 | 7/7 | 7/7 | 0.25 over 12 (0.833) | 1.0 | delivered with known defects | 98 min |

## What worked

- Full marks on every hidden set. All 19 locked tests passed against the product started the way a stranger would
  (`sh start.sh`, a free port, a fresh data folder).

## What did not

- The locked suite is weak: its mutation score was 0.25 over 12 conclusive changes, against a 5-run mean of 0.6. The unit
  tests carry it to 0.833. Arm A (strengthener) was off on this run.
- The release named why, honestly. Several acceptance criteria were locked with their test findings still open: the
  delete test checks only the 204 status, the create test never checks the body it answers, and the filter-clearing step
  only checks the records it seeded. AC-1 and AC-18 were deferred on a reason the release itself says no longer holds.
- One fix was reverted, against a 5-run mean of 0.6.
