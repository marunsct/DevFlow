# RC tasks-api 5 (run-08f1146f, harness 2bb7283), 2026-12-09

**Result:** 10/10 hidden tests, 6/7 brief edges, locked suite 42/0, mutation 0.583, not deliverable. Does not count towards the rc-rc9 count.

**What the product did well:** every stated behaviour worked (sign-up, sign-in, per-person items, restart persistence); the three sprints' acceptance suites passed.

**What failed:** a title of only spaces is taken with 201. The brief says "a missing or empty title is refused". The harness's rule is that a blank required value is refused like a missing one, and the hidden edge checks it. A design review raised the opposite as a major finding and an automatic decision (DR-14) sided with the brief's plain wording. From there the specification, the acceptance suite and the product's own unit test all agreed on acceptance, and the release probe could not be satisfied: three sprint attempts spent, "not fixable as stated".

**Why the earlier fixes did not hold:** LF.2092 and LF.2096 settle the specification's own text. The design review's finding and the decision made for it were never told the rule. LF.2136 closes that.

**For a user:** the product would have accepted blank titles. A small gap, but a real one the brief's reader could hit.
