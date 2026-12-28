# csvsum-cli second (ARM 139), 2026-12-28

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 20:26 to 23:48
12-28 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| csvsum-cli, run-622ea9b6 | C | 9/9 | 6/6 | 6/6 | 0.417 (0.833) | 1.0 | delivered with cuts | 201 min |
| csvsum-cli, run-8b59ed22 (earlier 12-28) | see its review | 9/9 | 6/6 | 6/6 | 0.917 (1.0) | | delivered | |

## What happened

- The product passes every hidden, quality and capability test.
- The locked suite is weak: it caught 5 of 12 conclusive deliberate changes (0.417 against a 5-run mean of 0.877).
  The project's own unit tests bring it to 10 of 12. Arm A was off on this run.
  - The release check named three unnoticed changes in `csvsum/cli.py` (lines 11, 64 and 255).
  - Eight review notes were open when the suite was locked. One test computes its expected total with the same sum
    the product uses, and none covers a mixed number-and-text column.
- LF.2338 rewrote failing unit test files on their own beside the green suite, kept 3 and put 2 back. 2 unit tests
  that failed in two measurements were set aside, not raised as defects.
- The escalation left two specification contradictions open, both on how empty cells count.

## Filed

Nothing new.
