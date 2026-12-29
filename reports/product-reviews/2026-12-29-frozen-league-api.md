# league-api (ARM 302), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 11:26 to 13:22 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| league-api, run-ba72efef | A | 7/9 | 6/6 | 8/8 | 0.333 (0.417), 12 of 13 conclusive | 1.0 | delivered with cuts (silent loss) | 116 min |

## What happened

- Lost: "a name already taken is refused" and "teams and results survive a restart". Both fail the same way: a
  second `POST /teams` with exactly the stored name answers 201, where the brief says "a name already taken" gets 409.
- The product does this on purpose: `src/app.js` answers 201 to an exact repeat ("the team we have") and refuses only
  a case or whitespace variant. The locked AC-3 test sent three variants (two cases, one padded) and never the exact name, so it
  passed.
- The sprint was accepted at an escalation (DR-13, every acceptance test passing and only unit tests failing, after
  3 of 3 repair rounds), so no code, milestone or security review read the code.
- Arm A (LF.2347) offered 7 tests and kept 3 (4 refused as noticing no change); the locked suite's mutation score
  rose from 0.5 to 0.8. The scorer's acceptance mutation score is 0.333, below the 5-run mean (0.516).
- LF.2338 rewrote three unit test files beside the green suite, all put back. At release 4 unit tests were set aside.
- Two locked tests (AC-5/AC-6, the port) were reclassified under dispute; they did not cost a hidden test.

## Filed

Item 58: a sprint accepted at an escalation gets one code review against the brief's stated rules, and a locked
test of a "refuse X" rule sends X itself.
