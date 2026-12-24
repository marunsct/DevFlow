# polls-api (ARM 182), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at ten runs at once
(20:39 12-24 to 00:40 12-25 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Wall |
|---|---|---|---|---|---|---|---|
| polls-api, run-77672e72 | C, E | 9/9 | 6/6 | 6/6 | 0.5 (0.583) | 1.0 | 241 min, **not deliverable** |

The week's other two: ARM 14 (all four arms) 9/9, 6/6, 6/6, 0.5 (0.583), 228 min; ARM 43 (no arms) 9/9, 6/6, 6/6 on a
rerun, 0.667 (0.833), 324 min.

## What did not

- **A false "not deliverable".** The one blocking gap was a harness probe at release: `POST /polls/{id}/close` with a
  body that cannot be parsed was answered 200. The brief gives close no body ("closes a poll and answers 200 with the
  poll"); the rule that an unparseable body is refused came from the run's own specification. A defect round asked for
  it, the code review after the escalation found the tests still asserting the old answer, and the release held the
  product to it. Every hidden test passes. Filed as plan item 33.
- The sprint was planned three times and not accepted (DR-17); five gaps were left open by that escalation, one a
  specification that adds an audit log the brief never names.
- Two changes in `neighbourhood_polls/app.py` (lines 248 and 272) went unnoticed; mutation 0.5, as in ARM 14.
- LF.2338 rewrote 4 failing unit test files beside the green suite and kept all 4.

## Added value

A correct service called not deliverable over a rule its own specification added to a route the brief gives no body.
