# openhours-lib (ARM 9), 2026-12-23

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 57de4b64 (one version), LF.2338 on. Started 11:53 JST
(after the cancelled first ARM 9 slot was retaken), finished 15:16 JST, wholly at ten runs at once.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Wall |
|---|---|---|---|---|---|---|---|
| openhours-lib, run-886a63fd | A, C, D, E | 10/10 | 5/5 | 8/8 | 0.833 (0.833) | 0.833 | 202 min |

## What worked

- The library passes every hidden, quality and capability test.
- Arm D checked 2 unit test files at writing, sent both back, and both were fixed there. Few wasted calls: tool
  failures 1.7%, no identical calls, no reply lost to length.

## What did not

- **A self-contradicting specification fed an impossible locked test.** Design review found the rule for spaces around
  a segment's hyphen stated oppositely in two places that both feed tests; it was escalated and left open (DR-20). Two
  AC-7 cases ("short opening/closing hour on one day") then could not be passed by any product meeting the brief. The
  fixer said so, fix rounds changed nothing, the sprint was re-planned once, the dispute ran out of rulings, and AC-7
  shipped deferred: the locked suite ended 31 passed, 1 failed. Six defects were left open (five-run mean 2.2). Arm A
  never reached its strengthening step. This is items 1 and 4 again, with the source upstream: a design-review
  contradiction that reaches the tests should be settled before the suite is written.
- The README says nowhere how to use the library (handoff 0.833, five-run mean 1.0).
- A code review's major finding (closing time past midnight) had one fix pass after the escalation and was not
  reviewed again; 6 interface-contract lines were not checked at release.

## Added value

A correct library despite its own suite. The run spent about an hour of fix rounds (52 model calls, 13:36-14:34 JST) on a test the specification made impossible:
the cost sits in the harness's handling of a known contradiction, not in the product.
