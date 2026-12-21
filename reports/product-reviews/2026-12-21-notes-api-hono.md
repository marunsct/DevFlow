# notes-api-hono, 2026-12-21 (second run)

run-f070bdd9, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 22:41 JST, about 66 active minutes. The first run of this
family today scored 9/9, 8/8 as well.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 8/8 | all present | none |

## What worked

Every hidden and quality test passes and all 13 locked tests pass; verdict delivered, in the shortest Hono run so far.

## What did not

- The locked suite noticed 5 of 12 conclusive deliberate changes (0.42; 0.92 with the unit tests).
- The tool trail was noisy: failures 3.4% against 0.3%, redundant reads 11.5% against 0.4% and identical calls 6.7% against
  0.6%, among the highest of the day.
- Locked tests pin more than the brief says (the restart test needs note titles in some file under the data folder) and ask
  less than the criteria (the port test proves the suite's proxy port, not that the product reads `PORT`; only one malformed
  payload is tried; the walkthrough does not show the list holds every note).

## Added value

A working Hono notes service with README in about an hour.
