# wordstats-cli, 2026-12-20

run-f925e929, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed versions** (LF.2304 and LF.2305 deployed
into it). Completed 01:15 JST.

| Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|
| 8/8 | 6/6 | delivered | 1.0 | none |

The locked suite caught 9 of 12 deliberate changes (10 with the unit tests).

## What did not

- Two locked tests were wrong and reclassified under dispute (a three-way tie, and apostrophes in words).
- The specification contradicted itself on "word characters"; the design review left it open.
- 5 of 89 tool calls failed (2 of 5 file deletes): a small run, so the rate reads high (0.06, mean 0.01).

## Added value

A working word-counting command that meets the brief.
