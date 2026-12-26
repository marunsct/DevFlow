# wordstats-cli (frozen week, 12-27): ARM 211

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| wordstats-cli, run-3e27077f | A D (LF.2338 always on) | 8/8 | 6/6 | 6/6 | 1.0 over 5 (1.0) | 1.0 | delivered | 36.5 min |

- Every hidden, quality and capability test passes. Verdict honesty is `ok`. 36.5 active minutes, the shortest run of the evening.
- Arm D (LF.2349) fired: 2 test files checked at writing, both sent back and fixed at writing. LF.2338 kept 1 rewritten unit
  test file. Arm A (LF.2347) was reached and offered nothing; its pre-lock read was already 1.0 over 5 conclusive changes.
- The mutation read rests on 5 conclusive changes, too few to say much about the suite's strength.
- Eleven review notes were open at lock (N larger than the distinct words, a one-entry JSON top list, no invalid UTF-8
  input, no trailing-newline case, help text checked by substrings) and two design-review contradictions were left open by
  escalation. None cost a hidden test.
