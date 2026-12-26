# recipescale-cli, second run (frozen week, 12-27): ARM 130

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| recipescale-cli, run-a1318483 | A D E (LF.2338 always on) | 9/9 | 4/4 | 5/5 | 1.0 over 4 (1.0) | 1.0 | delivered | 43.7 min |

- Every hidden, quality and capability test passes. Verdict honesty is `ok`.
- Arm A (LF.2347) fired: 1 test offered, 1 kept; the suite's own read rose from 0.75 to 1.0 over 4 conclusive changes. The
  direction matches the week's other arm-A runs, but 4 changes is too few to weigh.
- Arm D (LF.2349) checked 1 test file at writing; nothing was sent back. LF.2338 was not reached.
- Five review notes were open at lock (an exact exit code where the criterion says non-zero, failure messages pinned word
  for word, no unreadable-file case, the quantity tolerance rule). None cost a hidden test.
