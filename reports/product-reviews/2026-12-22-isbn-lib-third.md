# isbn-lib, 2026-12-22 (third run)

run-ad8498b6, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 15:46 JST, 129 active minutes (wall 131). Paused
for the 15:09 deploy (marked mixed versions).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 6/6 | all present | none |

## What worked

Every hidden and quality test passes. The locked suite caught every deliberate change (1.0), and all three defects
raised were closed.

## What did not

- Verdict "delivered with known defects": a milestone review's [major] finding stayed open. The README and the
  specification give `python -m unittest discover -v` as the way to run the tests, but in this workspace that command
  exits 5 ("NO TESTS RAN"), while the harness's own runner passes 30 of 30. A person following the README would see no
  tests run.
- Two of the brief's tolerance rules are not told apart by any locked test: hyphens and spaces anywhere, and a
  lower-case `x` as ten.

## Added value

A correct library with a strong suite. The documented test command doesn't run the tests, so a person following the
README sees no tests run.
