# notes-api-rust, 2026-12-20

run-89b3217c, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed versions** (later deploys). Completed
01:41 JST.

| Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|
| 9/9 | 8/8 | delivered with cuts | 1.0 | none |

The locked suite caught 7 of 8 deliberate changes.

## What did not

- Two of the product's own unit test files did not compile (a `clone` on a response, an undefined variable) and
  were set aside at release.
- One locked test was reclassified under dispute; the sprint was accepted at an escalation, so no code or
  security review read the code.
- 3 fixes reverted and 0.12 of reply output lost (means 0.6 and 0.03).

## Added value

A working notes service in Rust that meets the brief.
