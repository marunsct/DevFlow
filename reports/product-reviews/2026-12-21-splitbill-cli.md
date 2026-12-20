# splitbill-cli, 2026-12-21

run-92dfb9e5, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed** (deploys into it; paused 12 h while the
GPUs were in other use). Finished about 00:30 JST.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 10/10 | 4/4 | all present | none |

## What worked

Every hidden and quality test passes, and the locked suite noticed all 12 deliberate changes tried.

## What did not

Two major review findings were still open at release, and the delivery notes name both:

- the README still shows the superseded balance format;
- an amount too large to convert to cents puts `NaN` on both output streams and exits 0.

Five defects were left open and one fix was reverted.

## Added value

A working bill splitter with a README and a CI file.
