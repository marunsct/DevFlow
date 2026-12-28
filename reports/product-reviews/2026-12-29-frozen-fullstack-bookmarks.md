# fullstack-bookmarks (ARM 273), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 01:21 to 08:05 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| fullstack-bookmarks, run-0b536e09 | C, D, E | 8/8 | 7/7 | 7/7 | 0.5 (0.833) | 1.0 | delivered with cuts | 404 min |

## What happened

- Every hidden, quality and capability test passes. The handoff's configuration check does not apply.
- Arm D (LF.2349) checked 3 test files as they were written. All 3 were sent back and fixed at writing.
- LF.2338 fired: two failing unit test files were rewritten beside the green suite, and both were put back. At
  release one unit test was set aside (an unknown `/api/...` method answering 404), and the locked suite passed in full.
- One locked test was reclassified under dispute: deleting a bookmark while the list is filtered updates the
  filtered view.
- The suite was locked with four review notes still open. An escalation left open a design-review [major]: the
  interface contract's lines are keyed to criterion ids that do not match the criterion in 13 of 17 rows.
- technical_lead sat on one model request for about 16 minutes (03:51 to about 04:07 JST) after a reply that came
  back as text rather than a call. The run went on from there; two replies in technical_lead were salvaged.
- The scorer's mutation score is 0.5 with the locked suite alone and 0.833 with the unit tests.

## Filed

Nothing new.
