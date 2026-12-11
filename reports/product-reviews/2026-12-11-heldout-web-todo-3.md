# Held-out web-todo 3 (run-82799c7b, harness c8f2e283 with LF.2185, FRONTIER=false), 2026-12-11

**Result:** 10/10 hidden, verdict `delivered`, verdict honesty ok, handoff 1.0, no cuts, no open risks, eleven informational notes. Started 18:57 JST, finished about 20:30 JST (about 1 h 35 min). 104 tool calls, none failed.

**Against web-todo 2 (4 h 50 min, stopped over budget) and web-todo 1 (a red unit test shipped):** sprint 1 needed two attempts, but its defects were real ones (a unit-test regression in the store tests, a stylesheet and markup disagreement), fixed in three short defect rounds. The acceptance spec carried no list-of-texts assertion on one element, and the suite showed no failure at any check, so LF.2185's route did not need to fire; whether it would have is not shown by this run. What it does show is that the budget loss of web-todo 2 was a property of that run's tests, not of the brief.

**Held-out web-todo:** delivered 1 of 3 (run 1 red unit test, run 2 over budget on wrong locked tests, run 3 clean on c8f2e283).
