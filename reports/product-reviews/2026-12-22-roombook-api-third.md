# roombook-api, 2026-12-22 (third run)

run-1a102520, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 16:16 JST, 114 active minutes (wall 117). Paused
for the 15:09 deploy (marked mixed versions).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 10/10 | 5/5 | all present | none |

## What worked

Every hidden and quality test passes. With the unit tests included, 11 of 12 deliberate changes were caught (0.92).
The run went through seven acceptance review rounds, within the review's bounded extra rounds, and then built cleanly.

## What did not

- Verdict "delivered with known defects". The release was held once for open review findings, and they stayed open
  after the extra pass. They say the loopback-only bind is not structural in the served code, no test exercises the
  served module, and the served entry point's settings handling differs from the specification.
- The product's own `pytest` command exits 1 at release, against its contract line (AC-8), and two unit tests were set
  aside.
- At release the harness gave `start.sh` its `DATA_DIR` and `HOST` defaults. The product serves through `http.server`, a
  development server.

## Added value

A correct booking service. The open findings are about how it is served and tested, not about what it answers.
