# openhours-lib, 2026-12-19

run-b9ef84bb, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed versions** (started 18:56 JST; later
deploys). Completed about 21:30 JST.

| Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|
| 10/10 | 5/5 | delivered with known defects | 1.0 | none |

The locked suite caught 9 of 12 deliberate changes (11 with the unit tests).

## What did not

- **A library was set up as a browser app.** The tools stage recorded `library`; the stack choice returned no kind,
  and the kind was then guessed from the brief's words ("our website"). Fixed as LF.2301.
- No library pack matched either way: "no third-party dependency" was read as a framework's name. Fixed as LF.2302.
- Because of the above, the release tried to start the README's `ruff check .` as a service and reported it.
- `ruff check .` does fail (3 findings in a test file). The specification added it as a criterion; the brief does
  not ask for it.
- Four defects left open, against a recent mean of one. The error message for the brief's own example names the
  wrong token.

## Added value

A working opening-hours library that meets the brief.
