# tipsplit-page, 2026-12-22 (third run)

run-9243c6fa, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, **LF.2338 on**. Finished 22:07 JST, wall 93 minutes.
Mixed versions.

| Hidden tests | Quality tests | Capability tests (new) | Handoff | Silent loss |
|---|---|---|---|---|
| 9/9 | 5/5 | 6/6 | all present | none |

## What worked

Verdict "delivered", with no defect raised at all, the cleanest build today. It holds all 6 new capability tests. The
locked suite caught 9 of 12 deliberate changes (0.75).

## What did not

- **The suite was locked with eight review findings still open.** Examples:
  - the error message is only checked as present, never as saying what is wrong;
  - dead arguments are passed to a helper;
  - a viewport test asserts the width the test itself set;
  - the default 15% tip is never exercised.
  
  None cost this product a test, but a weaker product would have passed them.
- A development-only dependency has a known advisory (not shipped).

## Added value

A clean, quick page, locked with a suite its own review found weak. This is the same lock-despite-findings pattern as
dupes-cli today.
