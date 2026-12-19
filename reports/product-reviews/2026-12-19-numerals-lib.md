# numerals-lib, 2026-12-19

run-c7d418cd, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, harness e9d74bee. **Clean** (no deploy into it).
About 25 active minutes.

| Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|
| 8/8 | 6/6 | delivered | 1.0 | none |

## What worked

The locked suite caught all 6 conclusive deliberate changes. The specification's test table and the locked suite
both expected 2404 to be written "MMCMIV", which is wrong (it is "MMCDIV"). The product followed the brief, the
unit test writer named the typo, and the locked test was disputed and reclassified, with a line saying so.

## What did not

- The wrong expected value got through specification and suite review.
- The testing stage re-ran the locked suite many times with nothing changed, although it may not edit that suite.
  Each repeat was answered from the earlier result, so the cost was model calls (under a minute).
- A contradiction about the range check was found at design review and left open.

## Added value

A working numeral library that meets the brief.
