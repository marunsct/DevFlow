# tipsplit-page, 2026-12-21

run-c76c4366, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed** (deploys into it). Finished 01:24 JST, about 62 active minutes.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 5/5 | all present | none |

## What worked

Every hidden and quality test passes, and the locked suite noticed all 12 deliberate changes tried.

## What did not

- The delivery notes say the product breaks its contract on AC-11. That is wrong: the line asked for a region named
  "document", meaning the whole page; fixed (LF.2321).
- The locked suite finds a control on a few lines by something no person sees.

## Added value

A working bill-splitting page with a README and a CI file.
