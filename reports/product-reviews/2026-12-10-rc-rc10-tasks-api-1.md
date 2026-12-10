# RC tasks-api (run-8af827d4, harness 15fb1e8), 2026-12-10

**Result:** 10/10 hidden, 7/7 edges, mutation 0.417 over 12 (0.833 with the unit tests), verdict `delivered_with_cuts`, no false alarm. Counts on 15fb1e8 under the stated definition (all hidden passing, no false alarm, not "not deliverable"); about 3 h wall.

**The cuts:** every one is a criterion shipped "deferred, unproven by the suite" (the sprint-2 criteria whose tests are written when those sprints start), plus AC-17 and AC-20, whose one locked test (`start.sh` starts the service and data survives a restart) a dispute ruled wrong in its own code, so the CI file leaves it out. The product itself passes every hidden test.

**Notes worth following up (not delivery risks):**
- Eleven design-review findings, "the specification says opposite things on X", were settled by disputes or left open after escalation: a heavy specification loop for a small API.
- Two release gaps remain on the contract: two lines in a form nothing can check (a refused sign-up/creation that stores nothing), nine not checked at release.
- A locked test that fails because of its own code (`start.sh` health wait) cost two criteria their proof; worth a check that the suite's `start.sh` test does not depend on a fixed wait.
