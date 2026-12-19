# fullstack-reading-list, 2026-12-19

run-66f43288, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed versions**; includes the model-server outage.
06:50 to 09:38 JST.

| Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|
| 10/10 | 5/5 | delivered | 1.0 | none |

## What to improve

1. **Two locked tests for AC-7 were reclassified under dispute** (the list seen from a second computer, and a removal
   carried to it). The hidden tests still passed.
2. **Two design findings were left open after an escalation:** the specification adds soft delete, which the brief never
   names, and states the request-body limit two ways.
3. **12 contract lines were not checked at release**, and one write line was never tried with an unparsable body.

## Added value

A working full-stack reading list with a README and CI file. The verdict names what was not checked.
