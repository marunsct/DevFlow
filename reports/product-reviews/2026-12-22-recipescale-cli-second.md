# recipescale-cli, 2026-12-22 (second run)

run-ae1c19d6, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 03:17 JST, 43 active minutes, the fastest run of
the stretch.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 4/4 | all present | none |

## What worked

Verdict "delivered". Every hidden and quality test passes, all 17 locked tests pass, one defect raised and none left open.
The locked suite caught 5 of 7 conclusive deliberate changes (0.71), with all seven tried conclusive.

## What did not

- One change went unnoticed: an `and` made `or` at `recipescale/cli.py` line 62; no test holds the product to it.
- Four lines of the interface contract were not checked at release (the sample command names a file only the locked tests
  create), and a text file starting with a byte order mark was not tried.
- Several open points of the brief (half-cent rounding, a mixed quantity such as "1 1/2 cups", whether the serves option is
  required, the exit code on failure) were settled by assumption.

## Added value

A small tool built in 43 minutes with no open defects. The release probes could not exercise it where they needed a file,
so its handoff rests on the locked suite alone.
