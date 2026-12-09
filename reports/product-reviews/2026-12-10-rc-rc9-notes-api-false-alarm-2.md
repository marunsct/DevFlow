# RC notes-api retry (run-700870e8, harness 9711c68), 2026-12-10

**Result:** 9/9 hidden, 8/8 edges, mutation 0.417 over 12 (0.583 with the unit tests), but marked NOT DELIVERABLE: a second false alarm on this family. Does not count.

**Cause:** the same fault as the first notes-api run in another form. The README, inside the project folder, gives the start line `bash notes-api/start.sh`, written for a reader at the repository root; the stranger replay ran it from the project folder and got exit 127. LF.2146 (the `cd` form) did not cover a path-prefixed line; LF.2149 does. Both are merged and held.

**What a user would get:** a working notes service. The low mutation score (locked suite 0.417) is a real, separate thinness in the locked tests.
