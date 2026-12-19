# splitbill-cli, 2026-12-19

run-d78860c2, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed versions** (started 21:41 JST; later
deploys). Completed about 23:00 JST.

| Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|
| 10/10 | 4/4 | delivered | 1.0 | none |

The locked suite caught 8 of 12 deliberate changes (9 with the unit tests), below the recent mean.

## What did not

- **13 contract lines were never run at release**: `split trip.txt` was refused as a program the check may not run.
  Only the Python command-line pack tells the check how to run a product by its own name (in the improvement plan).
- The suite was locked with a test naming a criterion the product does not have.
- Two fixes were reverted, and one contradiction in the specification was left open.

## Added value

A working trip-splitting command that meets the brief.
