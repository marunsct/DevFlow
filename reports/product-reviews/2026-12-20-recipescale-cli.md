# recipescale-cli, 2026-12-20

run-5ab38803, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, started on 4bd3b538. **Mixed** (three deploys into
it). Finished about 09:18 JST.

| Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|
| 9/9 | 4/4 | delivered with known defects | all present that apply | none |

## What worked

The product meets every hidden and quality test, and the locked suite caught all 6 conclusive deliberate changes.

## What did not

- One sprint was re-planned after its repair rounds ran out, with all 17 acceptance tests passing and unit tests
  failing. Three unit tests were set aside at the end and one locked test reclassified under dispute.
- Two contradictions about the exit code, found at design review, were left open.
- A code review's major finding about reading a quantity is still listed as open.

## Added value

A working recipe scaling command with JSON output, a README and a CI file.
