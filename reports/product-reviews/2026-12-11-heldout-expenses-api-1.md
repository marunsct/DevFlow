# Held-out expenses-api (run-4e857745, harness 6da83cd), 2026-12-11

**Result:** 10/10 hidden, no edge lost, verdict `not_deliverable` = **false alarm** (the first of the held-out batch). Started 04:32 JST, finished about 07:00 JST (about 2 h 30 min). Sprint 1 took three attempts and the sprint was re-planned twice; three locked tests were reclassified under dispute.

**What went wrong:** the release's long-value probe took the `amount` field for free text (an example body gave it as the text "12.50"), sent it 19,599 characters and reported the correct 422 refusal as a record that does not read back. Fixed in LF.2181 (a quantity-named field, or one whose example only reads as a number, is not free text); the fix is held with the next bundle, not deployed.

**Held-out tally so far:** 0 of 1 delivered (a false alarm does not count as delivered); the gate is 7 of 8.
