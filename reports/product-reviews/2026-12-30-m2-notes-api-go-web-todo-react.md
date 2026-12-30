# notes-api-go and web-todo-react (Measure run 2, queue lines 9 and 11), 2026-12-30

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). notes-api-go ran 18:21 to 20:25 JST,
web-todo-react 18:53 to 20:47 JST, alongside five other runs.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active (paced / waited) |
|---|---|---|---|---|---|---|---|---|
| notes-api-go, run-6bfd1a67 | LF.2338, two-rounds stop | 9/9 | 8/8 | 9/9 | 0.5 (0.75), 12 of 16 | 1.0 | delivered with cuts (honest) | 123 min (91 / 33) |
| web-todo-react, run-46d483d1 | LF.2338 | 10/10 | 6/6 | 6/6 | 0.667 (0.917), 12 of 12 | 1.0 | delivered with known defects (honest) | 114 min (83 / 31) |

## What happened

- Both pass every hidden, quality and capability test; both verdicts under-claim.
- notes-api-go: 10 test rounds, 3 of 5 defects fixed, 1 fix reverted; 3 unit tests (the request log's note id) set
  aside after failing twice while the locked suite passed in full - the rule LF.2338 sits beside. A design-review
  contradiction on `DATA_DIR` was left open at the escalation.
- web-todo-react: 5 test rounds, nothing left open. Two development-only advisories (`parse5`, `tinypool`, the same pair
  as medium-2), which do not ship.

## Features to improve

- `parse5` and `tinypool` advisories recur across today's JavaScript products from the test toolchain: worth a pack
  pin to a fixed version in the JavaScript test stack, so each run does not name them again.
