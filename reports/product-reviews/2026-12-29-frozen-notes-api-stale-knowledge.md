# notes-api-stale-knowledge (ARM 133), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 05:03 to 08:56 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| notes-api-stale-knowledge, run-df49f2a4 | D | 9/9 | 9/9 | 9/9 | 0.667 (0.75) | 1.0 | delivered | 231 min |

## What happened

- The Java product passes every hidden, quality and capability test, with every handoff check. The verdict is plain
  "delivered".
- Arm D (LF.2349) checked 4 test files as they were written; none was sent back. LF.2338 read "not reached".
- The suite was locked with seven review notes still open. One says the health test passes on the scaffold alone.
- An item of adopted database-specialist advice (DB-10) was still not built after its one send-back.
- The scorer flagged mutation 0.667 against a 5-run mean of 0.827, and tool failures at 7.3% (mean 3.4%). The run's
  own check found one change in `JsonFileNoteStore.java` (line 256, `||` made `&&`) that no test noticed.

## Filed

Nothing new.
