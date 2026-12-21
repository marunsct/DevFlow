# shortlinks-api, 2026-12-21

run-19152d17, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 13:01 JST, about 67 active minutes (the host was off
for 383 minutes in the middle; the first read of 450 was that gap, see LF.2324).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 8/8 | 4/4 | all present | none |

## What worked

Every hidden and quality test passes and the locked suite (20 tests) passes. The run survived a host power-off and carried on
from where it stopped.

## What did not

- The locked suite noticed 2 of 3 conclusive deliberate changes: `and` made `or` at `short_links/main.py` line 34 went
  unnoticed.
- Nine design-review contradictions were left open by an escalation, several about names the specification uses twice.

## Added value

A working link shortener with a README and a persistent store, delivered without a defect left open.
