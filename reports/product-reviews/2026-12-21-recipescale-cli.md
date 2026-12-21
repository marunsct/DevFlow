# recipescale-cli, 2026-12-21

run-589e4307, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 15:41 JST, about 127 active minutes (started after the
host's stop).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 4/4 | all present | none |

## What worked

Every hidden and quality test passes, all 32 locked tests pass and the locked suite noticed 6 of 7 conclusive deliberate
changes (0.86); verdict delivered.

## What did not

- Five defects were left open, against a five-run mean of 2.2.
- Sixteen interface-contract lines were not checked at release, among them reading a file that begins with a byte order
  mark; the one change the suite missed was `True` made `False` at `recipescale/recipe.py` line 24.
- One locked test (no printed quantity carries a trailing zero or dot) was reclassified under dispute.

## Added value

A working recipe-scaling command with README; the strongest locked suite of the day for a command-line product.
