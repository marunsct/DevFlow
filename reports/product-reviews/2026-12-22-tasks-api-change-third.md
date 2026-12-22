# tasks-api-change, 2026-12-22 (third run)

run-44aad2d8, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 14:17 JST, 72 active minutes (wall 72), not
mixed.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 15/15 | 7/7 | 0.875 (no CI file) | none |

## What worked

Verdict "delivered". Every hidden and quality test passes on this change to an existing codebase. The locked suite caught
10 of 12 deliberate changes (0.83), and the run took 72 minutes.

## What did not

- There is no CI file in the handoff (0.875), as in earlier runs of this family.
- At release the harness had to give `start.sh` a `DATA_DIR` default and the project's own Python environment. The
  product's own start file had neither.
- The product serves through `http.server`, a development server, which it inherits from the starting codebase.
- One locked test on the stats counts was reclassified under dispute, and one defect was left open.

## Added value

A fast, correct change to an existing codebase. The gaps are in the handoff, not the product.
