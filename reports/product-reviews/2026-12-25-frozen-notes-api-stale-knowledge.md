# notes-api-stale-knowledge (ARM 174), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at one to ten runs
at once (23:40 12-24 to 04:06 12-25 JST), through the night's memory kills.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Active |
|---|---|---|---|---|---|---|
| notes-api-stale-knowledge, run-70e91024 | A, D | 9/9 | **8/9** | 9/9 | 1.0 (1.0) | 266 min |

## What did not

- **A silent loss.** The verdict said "delivered", yet one of the brief's edges fails: a `POST /notes` with a body
  that is not JSON is refused, but the store held 1 note before the request and 0 after it. A refused request lost
  stored data, and no check of the run's own noticed. The locked suite caught every change the scorer made (1.0), yet
  missed this: filed as plan item 34.
- One locked test was reclassified under dispute, and an escalation left a design finding open.

## What worked

- Every hidden and capability test passes.
- Arm D checked 5 unit test files as they were written: 3 sent back, 2 fixed there. Arm A read 0.9 and offered
  nothing.

## Added value

A correct-looking service that loses its notes on one malformed request: the kind of loss only an edge test sees.
