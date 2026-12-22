# guestbook-app, 2026-12-22 (second run)

run-adfeedf9, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 09:14 JST, 130 active minutes. Started after the
01:49 deploy and ran on it throughout (not marked mixed).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 4/4 | all present | none |

## What worked

Every hidden and quality test passes and all 12 locked tests pass.

## What did not

- Verdict "delivered with cuts". The locked suite caught only 3 of 12 conclusive deliberate changes (0.25); the first run of
  this family caught 2 of 12.
- Five weaknesses of the locked suite stayed open: the restart test checks only the two entries it signed, the over-280
  refusal proves nothing was saved by comparing list lengths, "newest at the top" compares only two of its own entries, and
  the "no account step" and "never changes the page" tests look for a few named elements only.
- Sixteen defects raised, six left open. Four of the product's own unit tests were set aside because they failed in two
  measurements while the locked suite passed in full.

## Added value

A working guestbook whose locked suite is small and loose: with this much room, three quarters of the changes a later edit
could make would go unnoticed.
