# accesslog-cli (frozen week, 12-27): ARM 202

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| accesslog-cli, run-90f545b0 | C E (LF.2338 always on) | 9/9 | 4/4 | 7/7 | 0.833 over 6 (1.0) | 1.0 | delivered | 41.2 min |

- Every hidden, quality and capability test passes. Verdict honesty is `ok`.
- LF.2338 fired 3 times, all 3 rewritten unit test files kept. Arms A (LF.2347) and D (LF.2349) were off.
- Two items were closed by escalation (DR-10): the sprint's "every locked test passes" check, and a code review's major
  finding in `accesslog/cli.py` that had one fix pass after the escalation and was not reviewed again. Neither cost a hidden test.
- Four review notes were open at lock (a loose missing-file stderr check, a substring check for an absent path, `skipped`
  never shown in human-readable mode, the bytes total checked only through `--json`). The locked suite missed one change at
  release (`accesslog/cli.py` line 112, `False` made `True`); the mutation read rests on 6 conclusive changes.
