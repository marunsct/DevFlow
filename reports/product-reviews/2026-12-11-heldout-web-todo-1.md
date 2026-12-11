# Held-out web-todo (run-147cc16f, harness 6da83cd then 1eaaa83b: mixed versions), 2026-12-11

**Result:** 10/10 hidden, no edge lost, verdict `not_deliverable`. The scorer calls it a false alarm (all hidden tests pass), but the verdict is fair: the product's own `npm test` fails at release on one of its own unit tests ("refuses an empty title during edit"), which ships failing, and a criterion (AC-14) shipped deferred after its locked test was judged wrong too late. Counted as **not delivered** in the held-out tally. The run was paused and resumed by the 10:15 JST deploy (mixed versions).

**Lesson:** a product that passes every hidden test can still ship a red unit test; the unit gate (LF.2152/2153) is built to keep it from reading as delivered, and it did not here. The cause of the late dispute (a locked test wrong in its own code) is the same filed pattern as wordstats-cli 2 and tasks-api 1.
