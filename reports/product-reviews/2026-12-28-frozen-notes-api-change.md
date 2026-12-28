# notes-api-change (ARM 304), 2026-12-28

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 09:31 to 13:18
12-28 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| notes-api-change, run-01513642 | C, D, E | 14/14 | 8/8 | - | 0.917 (0.917) | 0.875 (no CI file) | delivered with known defects | 227 min |

## What happened

- The product passes every hidden and quality test. The scorer's mutation pass catches 11 of 12 changes.
- Arms D and E did not fire in a way the effects report records: LF.2349, LF.2347 and LF.2338 all read "not reached".
- After the milestone review the run went through two escalations, each followed by a code review, and then release.
  The final check against the brief opened them. It said `create`, `filter` and `update` were never built, because
  their words appear nowhere in the product. The product serves them through its handler's methods, and the hidden
  tests of them pass. Filed as plan item 53.
- Three locked tests were reclassified under dispute: AC-6 create, AC-15 filter and search, and AC-16 restart.
- After the escalation, a code review's major finding stayed open: the project's own restart test overwrites the
  store before it restarts, so it never checks that a change survives. The hidden restart tests pass.
- The product serves through Python's development server (`http.server`). It ships no CI file.
- The scorer flags two regressions: the redundant read rate (0.14 against a 5-run mean of 0.09) and the prefill to
  decode ratio (7.5 against 4.36).

## Filed

- Plan §3.00 item 53: the final check against the brief must count an action as built when a route, handler or test
  serves it.
