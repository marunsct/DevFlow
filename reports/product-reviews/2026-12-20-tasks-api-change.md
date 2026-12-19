# tasks-api-change, 2026-12-20

run-0bf9662c, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Brownfield (a change to a seeded product).
**Mixed versions** (later deploys). Completed 02:09 JST.

| Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|
| 15/15 | 7/7 | delivered | 0.875 | none |

The locked suite caught all 12 deliberate changes.

## What did not

- No CI file (none on the four scored runs of this benchmark): the harness writes none, and a change plan names none.
- Partway through, the changed product stopped opening its database without a data folder; a fix round
  recovered it, and the release also gave `start.sh` that default.
- Three locked tests were reclassified under dispute.

## Added value

Due dates, a done filter and a summary added to the existing tasks service, with the old behaviour kept.
