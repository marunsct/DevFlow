# signups-api, 2026-12-19

run-eae226a3, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed versions** (started 20:28 JST; later
deploys). Completed 21:59 JST.

| Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|
| 0/10 | 0/6 | delivered with known defects | 1.0 | **yes** |

The locked suite caught 7 of 12 deliberate changes (9 with the unit tests).

## What failed

- **The delivered product does not start.** `start.sh` was written by the harness at release around the README's
  `python app.py`. That is the system's Python, and Flask is installed only in the project's `.venv`. The release's
  own start check passed because it runs with `.venv` on the path. Fixed as LF.2303; a copy of this product with the
  fixed start file starts and serves.
- One acceptance criterion shipped deferred after re-planning, three locked tests were reclassified, and request
  logging asked for by review was missing from one batch.

## Added value

None as delivered: a customer cannot start it with `sh start.sh`.
