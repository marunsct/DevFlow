# web-todo-react (ARM 11), polls-api (ARM 14), 2026-12-23

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 57de4b64 (one version), LF.2338 on in both. Both ran
wholly at ten runs at once.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| web-todo-react, run-cfa70202 | C, D | 10/10 | 6/6 | 6/6 | 0.833 (0.917) | 259 min |
| polls-api, run-21a3c33a | A, C, D, E | 9/9 | 6/6 | 6/6 | 0.5 (0.583) | 228 min |

## What worked

- Both products pass every hidden, quality and capability test, with full handoff marks; both locked suites passed in
  full at release (17 of 17, 19 of 19).
- Arm D sent back 4 of 4 unit test files at writing in web-todo-react and 1 of 2 in polls-api; all were fixed there.
  LF.2338 kept its one rewrite in each.

## What did not

- **web-todo-react carried ten design-review contradictions to release.** The specification said opposite things on
  `localStorage`, on toggle/rename/delete, on which class names a test asserts (six times), on a unit test and on the
  refusal message; each was escalated and left open. Eleven review notes were open at the lock. Two milestone-review
  findings marked blocking were recorded as minor and left open: `settledList` destroying a task's stored completion
  state, and the product over the brief's size cap. The hidden tests passed anyway. Items 1 and 12 again.
- web-todo-react's identical calls were 6.6% (five-run mean 4.1%) and redundant reads 4.4% (mean 2.2%); five defects
  were left open.
- **polls-api: arm A's measure overstated the suite again.** Arm A offered 4 tests and kept 3, and measured the locked
  suite from 0.5 to 0.8 over 10 changes; the scorer's mutation score is 0.5 over 12 (five-run mean 0.73), and a flipped
  `True` on `main.py` line 74 went unnoticed. This is item 8. The specification also added a rate limit the brief never
  names, escalated and left open.

## Added value

Two correct products. Both runs show the same weak point: contradictions the design review finds are escalated and
left, and the suite is written and locked around them.
