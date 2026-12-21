# notes-api-php, 2026-12-21

run-b21a0738, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 16:00 JST, about 130 active minutes (started after the
host's stop).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 8/8 | all present | none |

## What worked

Every hidden and quality test passes, all 18 locked tests pass and the locked suite noticed 10 of 12 conclusive deliberate
changes (0.83).

## What did not

- Verdict "delivered with known defects": four gating review findings were open at release (two milestone, two security).
  The README documents a Slim exception class that does not exist in the installed version, and the work order that
  should have corrected it was not applied.
- Two new status tests assert the behaviour the milestone was meant to remove, so they pass only while the defect stays.
- Two of the findings were recorded below their severity ([major] as low or minor), the same filtering seen in isbn-lib,
  csvsum-cli and notes-api-stale-knowledge earlier today. Four runs in one day; worth a fix in the next bundle: a finding's
  recorded severity may not drop below the reviewer's own when the finding concerns a test pinning a defect or a false
  statement in a shipped document.

## Added value

A working PHP notes service with start script, persistence and README; the README's error-handling section is wrong.
