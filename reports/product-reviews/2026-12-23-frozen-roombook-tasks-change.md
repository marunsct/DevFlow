# roombook-api (ARM 35) and tasks-api-change (ARM 36), 2026-12-23

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 1c95d483 throughout (not mixed). LF.2338 on. Both ran
at ten runs at once.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| roombook-api, run-4b7d8091 (20:28-22:27 JST) | none | 10/10 | 5/5 | 6/6 | 0.5 (0.75) | 119 min |
| tasks-api-change, run-6361f524 (20:35-22:29 JST) | A, E | 15/15 | 7/7 | 7/7 | 1.0 (1.0) | 114 min |

## roombook-api: correct, but released with no acceptance suite

- **No acceptance test was ever written or locked.** The brief is prose, so fewer than two lines could be numbered from
  it, and the intake this time answered no success measures ("_Not specified._"); `criteria.number` returned nothing.
  The acceptance author logged "No acceptance criteria could be read" and handed on to sprint planning, which made up
  AC-1..AC-9 of its own; with no criteria the suite was never written a sprint at a time, and the builders wrote
  `acceptance/` tests nobody locked. The sprint gate and the release each recorded "every acceptance criterion passes"
  over nothing; only the completion notes said otherwise, after the release. The same brief gave ten criteria (all the
  intake's success measures) in an earlier run: whether there is a gate turns on one intake reply.
- The hidden tests pass, so the product happened to be right; the gate that should have proved it was missing.
  Filed as plan §3.00 item 16 (first time in any run; no live run is affected).
- Eleven design-review findings reached the build (four settled by design records, seven left open by the escalation). LF.2338 rewrote one
  unit test file and put it back.

## tasks-api-change: a clean change request

- Every hidden, quality and capability test passes; no defect left open.
- Arm A offered nothing: the locked suite already caught 10 of 10 conclusive changes.
- Handoff 0.875: the product serves through Python's development server, a major milestone finding about its
  supplementary suite was still open at release, and 19 contract lines were not checked at release.

## Added value

Two correct services. roombook-api shows a gate that can vanish silently: the most important finding of the evening
after signups-api, because a wrong product would have shipped the same way.
