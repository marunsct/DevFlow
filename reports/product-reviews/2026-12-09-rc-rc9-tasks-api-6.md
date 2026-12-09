# RC tasks-api 6 (run-c7d58350, harness a179fc1), 2026-12-09

**Result:** 10/10 hidden, 7/7 edges, locked suite 35/0, mutation 0.6 (0.9 with unit tests); marked not deliverable by the stranger replay. A false alarm: it does not count.

**What a user would get:** a working sign-up/sign-in/items service. Every behaviour and every edge held, including the blank-title edge the previous run lost: this run's specification never ruled whitespace acceptable.

**What failed:** the README's start example sets `DATA_DIR=/var/lib/<name>`. That is a normal deployment example, but the replay (a non-root user on a fresh checkout) cannot create it, and the service exited at start. A stranger without that folder would choose their own, as with a `<dir>` placeholder.

**Fix:** LF.2137 gives such a setting a writable temporary directory in the replay (the same reasoning as LF.2129). Merged, held for the next boundary.

**Side notes:** the README says "DATA_DIR must be set" although the start script defaults it, and its configuration table is garbled in one line; both filed as README-quality notes, not blockers.
