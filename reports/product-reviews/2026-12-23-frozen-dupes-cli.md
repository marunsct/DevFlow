# dupes-cli (ARM 18), 2026-12-23

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 57de4b64 (one version), LF.2338 on. Ran wholly at ten
runs at once (14:13-17:51 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Wall |
|---|---|---|---|---|---|---|---|
| dupes-cli, run-1e6d6366 | none | 10/10 | 5/5 | 10/10 | 0.75 (1.0) | 0.833 | 218 min |

## What worked

- The tool passes every hidden, quality and capability test; the locked suite passed 24 of 24 at release. No review
  note was open at the lock. Redundant reads 1.3%.

## What did not

- **The design stage alone took about an hour** (14:23-15:36 JST). After the architecture review the architect rewrote
  the design one decision record at a time (25 replies), with each model call taking 1-2 minutes at ten runs, and one
  reply was lost to the length limit there (4.3% of the run's output). Identical calls 3.8% (five-run mean 1.7%),
  tool failures 2.7% (mean 1.7%).
- Four design-review contradictions were escalated and left open (the exit code, the first unreadable file, and the
  output literal twice), and two locked tests were reclassified under dispute (biggest waste first; every spelling of
  the byte count). Three defects were left open. Items 12 and 4 again.
- The README says nowhere how to start the tool (handoff 0.833, five-run mean 1.0); a flipped `<` in `report.py`
  went unnoticed by the locked suite.

## Added value

A correct tool. The run shows two costs of ten at once at the design stage: slow calls stretch a stage that answers
review findings one record at a time, and a long reply is likelier to hit the length limit there (item 10).
