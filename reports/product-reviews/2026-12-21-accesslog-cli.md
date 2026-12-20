# accesslog-cli, 2026-12-21

run-f92c7e5b, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed** (deploys into it; paused 12 h while the
GPUs were in other use). Finished 00:35 JST, about 83 active minutes.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 4/4 | all present | none |

## What worked

Every hidden and quality test passes; the locked suite noticed all 5 conclusive deliberate changes (too few to
compare with other runs).

## What did not

- Four defects were left open and one fix was reverted.
- Eight interface contract lines of the command were not checked at release.
- One locked test (the JSON shape) was reclassified under dispute.

## Added value

A working access-log summariser with a text and a JSON report, a README and a CI file.
