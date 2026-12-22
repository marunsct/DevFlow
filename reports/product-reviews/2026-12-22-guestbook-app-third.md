# guestbook-app, 2026-12-22 (third run)

run-5d809427, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, **LF.2338 on**. Finished 23:01 JST, wall 191 minutes.
Mixed versions (the evening deploys).

| Hidden tests | Quality tests | Capability tests (new) | Handoff | Silent loss |
|---|---|---|---|---|
| 9/9 | 4/4 | 7/7 | all present | none |

## What worked

Every hidden, quality and new capability test passes. Verdict "delivered with cuts".

## What did not

- **The suite was locked with nine review findings still open**, and it caught only 4 of 12 deliberate changes (0.33).
  Among them: helpers defined and never used, refusals checked only for their status, and the empty guestbook never
  checked to answer `[]`. This is the third run today locked against its own review (after dupes-cli and tipsplit-page).
- **14 unit tests were set aside** at release: they failed in two measurements while the locked suite passed in full.
  LF.2338 was on but did not repair them beside the green suite. Its firing record is to be read when the switch is
  judged.
- 14 defects were raised, 11 left open and 1 fix reverted, in 191 minutes.
- One locked test, on the page's labels, was reclassified under dispute.

## Added value

A correct guestbook, built slowly and guarded by a weak suite. It is a case for blocking the lock on open review
findings (filed for after the freeze) and for plan item 2.
