# RC wordstats-cli 2 (run-18ec691d, harness 15fb1e8), 2026-12-10

**Result:** 8/8 hidden, 6/6 edges, mutation 1.0 over 5 (thin, not compared), verdict `delivered_with_cuts`, no false alarm. Counts on 15fb1e8 under the stated definition; second counting run for this family. The lower-case `--top` tests that failed on 9711c68 passed again.

**The cuts:** AC-9 and AC-13 ship deferred: their one locked test (`test_ac9_ac13_json_top_matches_the_plain_top`) cannot pass for any product that does what the criteria say, and a dispute ruled it wrong only after the run's room for repair was spent, so it was never repaired and the CI file leaves it out. The product passes every hidden test. A locked-suite fault reaching a dispute too late is the pattern LF.2142 (suite faults reach the dispute) was built for; it is merged but, on this harness, only partly in force (its widening switch is off).
