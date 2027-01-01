# roombook-api and notes-api-hono (Measure run 2, arm lines 89 and 94), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Not paused.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| roombook-api, run-1adabfb4 | 10/10 | 5/5 | 6/6 | 0.583 (1.0), 12 of 12 | delivered with cuts, honest | 225 min | 14 | 9 / 4 / 5 |
| notes-api-hono, run-c0db45b7 | 9/9 | 8/8 | 9/9 | 0.5 (0.917), 12 of 12 | delivered, honest | 101 min | 6 | 3 / 2 / 1 |

Arms: roombook-api had both off; notes-api-hono had both on.
Times: roombook-api 16:52-20:37 JST, notes-api-hono 18:49-20:30 JST.

## What happened

- **roombook-api spent its last two hours after it was first accepted (M2.29).** The milestone review accepted it at
  18:37 JST with 13 of 13 locked tests. Two release holds followed:
  - 18:40: the README's start line, `sh start.sh`, stopped without `DATA_DIR`.
  - 19:33: an answer to a `HEAD` request carried a body, which HTTP does not allow.
  - Both faults were real and small. Each sent the run back for new work orders; the first set broke the suite and was
    rolled back. The run was released at 20:37.
- Two of roombook-api's release notes are out of date (M2.18). "9 unit tests were set aside": all nine pass in the last
  unit run (49 of 49). "`start.sh` was given a `HOST` default": no shipped file mentions `HOST`.
- **notes-api-hono** failed one locked test at first, notes surviving a restart. The dispute reclassified that test, and
  the suite then passed 12 of 12. The locked suite alone caught 6 of 12 deliberate changes (5-run mean 0.733; the scorer
  flags it).

## Features to improve

- M2.29: a small fault found at release should get a small fix, not a new round of work orders.
- M2.18, fifth case: check every release note against what ships.
