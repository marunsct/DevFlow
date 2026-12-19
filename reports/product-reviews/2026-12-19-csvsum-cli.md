# csvsum-cli, 2026-12-19

run-d0315d4e, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed versions** (paused 11:43, resumed on 60c0ce2b
about 15:10 JST; two later deploys). Completed about 16:45 JST.

| Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|
| 9/9 | 6/6 | delivered | 1.0 | none |

## What worked

A wrong locked test was disputed and reclassified (two tests); the specification's two opposite readings of an empty
cell were settled by one decision.

## What to improve

1. **The locked suite guards little:** it caught 4 of 12 deliberate changes (0.333, against a 5-run mean of 0.8); 9 of
   12 with the unit tests.
2. Five defects were left open (mean 1.2).

## Added value

A working CSV summary command that meets the brief.
