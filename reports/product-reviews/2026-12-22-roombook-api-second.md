# roombook-api, 2026-12-22 (second run)

run-9ca7e3f0, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 03:17 JST, 87 active minutes. Started after the
01:49 deploy and ran on it from start to finish (not marked mixed): the first finished run with the reordered drafting
requests.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 10/10 | 5/5 | all present | none |

## What worked

Verdict "delivered". Every hidden and quality test passes, all 17 locked tests pass, three defects raised and none left
open. The locked suite caught 7 of 12 conclusive deliberate changes (0.58; 13 tried).

## What did not

- Seven weaknesses of the locked suite stayed open at lock: the time-form rule is tried with four values on one field only,
  an overlap at the front of an existing booking is never tried, a booking that ends exactly when it starts is not tried,
  the listing tests compare only (start, title) pairs, and no restart test checks the earliest-first order.

## Added value

A correct booking service with no open defects; the suite behind it checks the boundaries a booking service most often
gets wrong least. One run does not show whether the reordered drafting prompt changed anything: hidden score and time are
in line with the first run of the family.
