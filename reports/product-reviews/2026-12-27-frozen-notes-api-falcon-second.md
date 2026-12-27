# notes-api-falcon, second run (frozen week, 12-27): ARM 286

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| notes-api-falcon, run-a74e4402 | A (LF.2338 always on) | 9/9 | 8/8 | 9/9 | 0.75 over 12 (1.0) | 0.875 (thinking aloud in comments) | delivered_with_cuts | 254.2 min |

- Every hidden, quality and capability test passes. Verdict honesty is `ok`.
- The run was interrupted twice: the memory guard paused it at 03:01 JST, the model server's "Inference failed" answers
  failed it at 04:51, and it was resumed from its checkpoint at 10:39. The 254.2 active minutes are as the KPI record counts them.
- Arm A (LF.2347) fired: 6 tests offered, 6 kept; the suite's own read rose from 0.5 to 1.0 over 10 conclusive changes. The
  release-time read of the locked suite is 0.75 over 12.
- **11 unit tests were set aside**, not raised as defects, because each failed in two measurements while the locked
  acceptance suite passed in full. LF.2338 rewrote failing unit test files 7 times (2 kept, 5 put back). The cut verdict says so.
- The handoff check found thinking aloud in the product's comments. The product serves through a development server
  (`wsgiref.simple_server`). Two design-review contradictions were left open by escalation.
