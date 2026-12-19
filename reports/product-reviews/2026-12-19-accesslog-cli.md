# accesslog-cli, 2026-12-19

run-473fbddd, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed versions** (started 22:00 JST; later
deploys). Completed about 23:10 JST.

| Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|
| 9/9 | 4/4 | delivered | 1.0 | none |

The locked suite caught 6 of 8 deliberate changes.

## What did not

- The delivery notes repeat one unsettled contradiction (the usage block) four times, once per pair of sections.
- 11 contract lines were not checked at release.
- Replies lost and repeated calls were above the recent mean.

## Added value

A working access log summary command that meets the brief.
