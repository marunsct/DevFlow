# RC tasks-api 8 (run-d6ebef49, harness 9711c68), 2026-12-10

**Result:** 10/10 hidden, 7/7 edges, locked suite 86/0, delivered, no false alarm. Counts on 9711c68 (the first tasks-api run wholly on it).

**What a user would get:** the sign-up/sign-in/items service with every edge held. The suite is three times the size of the previous run's (86 tests against 28), so the locked contract is much fuller.

**Notes:** three deliberate changes (`config.py`, `db.py`, `deps.py`, each a boolean flip) slipped past the locked suite; sprint 1 and sprint 2 each spent a defect-fix round on mutation findings. Ten gaps were declared at release (five intake assumptions, four unsent write lines, ten unchecked contract lines), none of which cost a hidden test. A mutation-work note, not a delivery risk.
