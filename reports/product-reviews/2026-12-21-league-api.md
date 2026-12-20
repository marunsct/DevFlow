# league-api, 2026-12-21

run-188876a0, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed** (deploys into it). Finished 01:23 JST, about 107 active minutes.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 6/6 | all present | none |

## What worked

Every hidden and quality test passes.

## What did not

- The locked suite noticed only 7 of 12 deliberate changes (11 of 12 with the product's unit tests).
- The design review left the specification contradicting itself on error responses.
- Twelve interface contract lines were not checked at release.

## Added value

A working league table service with a start script, a README and a CI file.
