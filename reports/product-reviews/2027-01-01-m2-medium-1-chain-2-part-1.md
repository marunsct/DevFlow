# medium-1 chained, second chain, part 1 of 3 (Measure run 2, CAP lane), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout. Part 1 is "Foundation: the service, its stored
records, authentication and tasks", run-03eea75b. It was paused 12:20-12:26 JST for the Docker memory change.

| Scored against | Hidden | Quality | Verdict | Locked suite |
|---|---|---|---|---|
| the whole medium-1 brief | 6/17 | 3/6 | delivered | 32 passed / 0 failed |

KPI ledger: 257.7 min active, 11 test rounds, defects 24 raised / 5 fixed / 0 open. Mutation 0.25 (0.5 with the unit tests), 12 of 12.

## The 11 losses are the later parts' scope

- Every failing hidden test, and all three lost quality edges, calls a route the cut gave to a later part:
  `GET /tasks` (the list), `/reminders`, `/openapi.json` and `/` are part 2's; `/stats` is part 3's.
- The product answers 405 to `GET /tasks`, as part 1's brief does not ask for it. Tests such as the refresh token
  and the delete check use the list only to confirm their result, so the whole-brief score says nothing about those
  behaviours in part 1. They are measured when the chain's last part is scored.
- The score therefore reads "SILENT LOSS" and "FALSE ACCEPTANCE" for a part that did what it was asked. This record
  must not be counted as a loss in the Measure run's totals (M2.19).
- Part 2, "The page a person uses over that service" (run-874f1e9f), started by itself at the end of part 1.

## Features to improve

- M2.19: score a chain's part as a part, and keep a plain list of the stored records in the part that creates them.
