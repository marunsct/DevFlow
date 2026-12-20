# wordstats-cli, 2026-12-21

run-503a4b12, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed** (deploys into it). Finished 01:27 JST, about 37 active minutes.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 8/8 | 6/6 | all present | none |

## What worked

Every hidden and quality test passes, in the shortest run of the night.

## What did not

The suite was locked with gaps: no test checks that an unreadable-file error names the file, and two of the four
input failures one criterion names are not exercised.

## Added value

A working word-count command with a README and a CI file.
