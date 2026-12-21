# tasks-api, 2026-12-22 (second run)

run-ccd4c933, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 05:56 JST, 142 active minutes. Started after the
01:49 deploy and ran on it throughout (not marked mixed).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 10/10 | 7/7 | all present | none |

## What worked

Verdict "delivered". Every hidden and quality test passes, all 49 locked tests pass, and none of the nine defects raised was
left open. The locked suite caught 6 of 12 conclusive deliberate changes (0.5; 14 tried).

## What did not

- Seven weaknesses of the locked suite stayed open at lock: isolation between two accounts is tried in one direction only
  and never with a second account that owns an item, a taken username is tried only with the exact same spelling, the
  health test pins a body the brief does not fix, and the only check of where the service listens reads the harness's own
  fixture, not the product.
- The auth sweep misses malformed credentials beyond three forms and never reads an item back after signing in again.

## Added value

A full sign-in/sign-up service with a large locked suite and a clean defect ledger. Half of its deliberate changes would
still pass: the account-isolation case that matters most here is the one the suite checks one-sidedly.
