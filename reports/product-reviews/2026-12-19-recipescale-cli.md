# recipescale-cli, 2026-12-19

run-dde749b5, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed versions** (started 18:56 JST on 27ddf04e;
later deploys).

| Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|
| 9/9 | 4/4 | delivered | 1.0 | none |

## What worked

The locked suite caught all 4 conclusive deliberate changes (5 tried). One wrong locked test was disputed and
reclassified. Five points the brief does not settle are listed for the reader as assumptions.

## What did not

- Three defects left open and one fix reverted, both above the recent mean.
- Six contract lines were not checked at release, because they name an input file only the locked tests make. The
  locked suite covers those behaviours, and the delivery says the lines were not checked.

## Added value

A working recipe scaling command that meets the brief.
