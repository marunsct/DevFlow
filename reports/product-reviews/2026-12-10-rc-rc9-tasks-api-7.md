# RC tasks-api 7 (run-b4ceae37, harness 5328123), 2026-12-10

**Result:** 10/10 hidden, 7/7 edges, locked suite 28/0, mutation 0.667 (0.917 with the unit tests), delivered. Counts on 5328123.

**What a user would get:** the whole sign-up/sign-in/items service, with the blank-title edge held (the previous two tasks-api runs lost it or failed its README replay) and a README start line the stranger replay could run.

**Notes:** three deliberate changes in `tasks_api/app.py` slipped past the locked suite (an off-by-one, an `or`/`and`, a flag); the unit tests caught most of them. A mutation-work note, not a delivery risk.
