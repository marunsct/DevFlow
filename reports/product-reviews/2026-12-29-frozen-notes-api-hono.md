# notes-api-hono (ARM 200), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 12-28 21:47 to
12-29 01:23 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| notes-api-hono, run-f829b450 | C, E | 9/9 | 8/8 | 9/9 | 0.917 (0.917) | 1.0 | delivered | 216 min |

## What happened

- The product passes every hidden, quality and capability test, and every handoff check, a CI file included.
- LF.2338 read "not reached".
- The suite was locked with two findings still open. Both hold it to the brief's own rules: no locked test restarts
  the service on the same data, and the other names the `start.sh` rule (`PORT`, `DATA_DIR`).
- An escalation left a design-review contradiction open on how `notes.json` is read.
- The run's own check of its locked suite found one change of three that it did not notice (`src/validate.ts` line 4,
  `true` made `false`).

## Filed

Nothing new.
