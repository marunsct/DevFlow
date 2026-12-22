# polls-api, 2026-12-22 (third run)

run-230c7ded, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 13:33 JST, 148 active minutes (wall 148), not
mixed.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 6/6 | all present | none |

## What worked

Verdict "delivered". Every hidden and quality test passes, all six defects raised were closed, and with the unit tests
included every deliberate change was caught (1.0; the locked suite alone caught 0.83).

## What did not

- Nine weaknesses of the locked suite stayed open at lock. No test sends a blank question, mixes the case of a voter's
  name, pins rounding, checks that a refused vote stored nothing, or checks that the list is complete.
- Two `or` made `and` changes in `main.py` got no unit test because the sprint had no fix round to spare for them.
- Four fixes were reverted (five-run mean 0.2).

## Added value

A clean delivery. The locked suite misses the brief's exact rules (case-insensitive names, rounding), and the unit tests
make up for it.
