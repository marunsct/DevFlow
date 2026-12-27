# notes-api-rust, second run (frozen week, 12-27): ARM 258

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| notes-api-rust, run-8cf72ab0 | A C D (LF.2338 always on) | 9/9 | 8/8 | 9/9 | 1.0 over 7 (1.0) | 1.0 | delivered | 228.4 min |

- Every hidden, quality and capability test passes. Verdict honesty is `ok`.
- The run was interrupted: it failed at 05:13 JST on the model server's "Inference failed" (500) answers after the host ran
  out of memory, and was resumed from its checkpoint at 10:39. The 228.4 active minutes are as the KPI record counts them.
- Arm D (LF.2349) fired: 2 test files checked at writing, 1 did not load, 1 sent back and fixed at writing. Arm A (LF.2347)
  was reached and offered nothing; its pre-lock read was already 1.0 over 7 conclusive changes. LF.2338 was not reached.
- Five design-review contradictions were left open by escalation (the note count, where unit tests live, the error-body
  rule) and three review notes were open at lock (exact error messages pinned, list order unchecked). None cost a hidden test.
