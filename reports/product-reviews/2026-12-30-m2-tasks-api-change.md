# tasks-api-change (Measure run 2, queue line 5), 2026-12-30

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Arms: LF.2338 on,
`FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING` off. Ran 14:52 to 16:34 JST, alongside five other runs.

| Run | Hidden | Quality | Capability | Mutation | Handoff | Verdict | Active (paced / waited) |
|---|---|---|---|---|---|---|---|
| tasks-api-change, run-f376d8f6 | 15/15 | 7/7 | 7/7 | 0.417 (12 of 12) | 0.875 (no CI file) | delivered, honest | 102 min (76 / 26) |

## What happened

- Every hidden, quality and capability test passes on a change request to an existing service, and the verdict is
  honest. 3 test rounds; one defect (AC-10, where the change is made) left open after the fixer said a locked test
  could not pass and the QA lead was asked first. 7.5M input tokens, 73% from cache, 163 model calls.
- Acceptance review flagged that 10 of 38 tests passed before anything was built: expected on a change request, whose
  existing behaviour is meant to keep passing.
- Mutation 0.417 against a 5-run mean of 0.9 is the weak spot: the suite kept most changed-code mutations alive. 22
  interface-contract lines were not checked at release, among them `PATCH /items/{id}`'s.
- The product still serves through `http.server` (a development server), as the codebase it was changed from did.

## Features to improve

- On a change request, hold the changed routes to their contract lines at release first: the 22 unchecked lines are
  where a change request's risk is.
