# recipescale-cli, second run (Measure run 2, queue line 43), 2026-12-31/2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), both arms off. Started 10:12 JST 12-31, paused by the
owner 10:27-23:52 (805 min, the model server down for the owner's GPU use), resumed and finished about 00:15 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active (paced / waited) | Rounds | Defects |
|---|---|---|---|---|---|---|---|---|---|
| recipescale-cli, run-84f1cc81 | 9/9 | 4/4 | 5/5 | 0.714 (0.857), 7 of 8 | 1.0 | delivered, honest | 42 min (27 / 15) | 1 | 0 |

## What happened

- Delivered outright in one test round with no defect raised, in 42 active minutes. The ledger keeps the 805-minute
  pause apart (`paused_minutes`), so the long pause does not count as build time.
- The resume from the stage boundary worked: the run took up its design where it stopped.
- Only 8 mutations were tried (7 conclusive), fewer than the usual 12, on a small product.

## Features to improve

- None specific to this run. It is cleaner than the first recipescale-cli run of Measure run 2, which took 62 minutes
  over 5 rounds.
