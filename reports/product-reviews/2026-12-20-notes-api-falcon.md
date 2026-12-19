# notes-api-falcon, 2026-12-20

run-8d22c381, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed versions** (later deploys). Completed
01:23 JST.

| Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|
| 9/9 | 8/8 | delivered with known defects | 1.0 | none |

The locked suite caught 8 of 12 deliberate changes (the unit tests added none).

## What did not

- Open review findings: the unit suite was not green (2 unit tests set aside), and an oversized path id is not
  pinned by a test.
- One contract line demanded the installer's exact output (`pip install` naming versions) and was reported
  unkept; seen in 2 of 252 recent runs.
- It serves through the standard library's development server, as the release said.

## Added value

A working notes service on Falcon that meets the brief.
