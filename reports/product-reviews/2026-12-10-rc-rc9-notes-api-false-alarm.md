# RC notes-api (run-7caf9925, harness 9711c68), 2026-12-10

**Result:** 9/9 hidden, no edges asked, locked suite passed, mutation 0.583 (0.833 with the unit tests), but marked NOT DELIVERABLE: a false alarm. Does not count.

**Cause:** the release's stranger replay failed on the README start line `cd notes-api && PORT=8000 DATA_DIR=./data ./start.sh` ("can't cd to notes-api"). The README sits in the project folder `notes-api/` but is written for a reader at the repository root, which is how a stranger who clones the repository would read it. The replay ran the line from the project folder (or its fresh copy), so the `cd` could not resolve. A product a stranger could start was refused. Filed and built as LF.2146 (held, not deployed).

**What a user would get:** a working notes service; only the verdict is wrong.
