# dupes-cli (ARM 135), 2026-12-28

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 17:34 to 20:46
12-28 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| dupes-cli, run-cc36746c | A, C, E | 10/10 | 5/5 | 10/10 | 0.667 (0.917) | 1.0 | delivered | 191 min |

## What happened

- The product passes every hidden, quality and capability test, and the run delivered with no open defects or
  escalation recorded.
- Arm A (LF.2347) offered 2 tests and kept both. In the run, the locked suite's score rose from 0.8 to 1.0 over 10
  conclusive changes. The scorer's own pass reads 0.667 for the locked suite and 0.917 with the project's unit tests.
  The release check named one unnoticed change: `dupes/scanner.py` line 20, `True` to `False`.
- One locked test was reclassified under dispute: the ordering of groups by wasted space (AC-4).
- The scorer flags one regression: the identical call rate (0.060 against a 5-run mean of 0.023).

## Filed

Nothing new.
