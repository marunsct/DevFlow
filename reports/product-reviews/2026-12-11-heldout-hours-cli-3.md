# Held-out hours-cli 3 (run-1029bd7c, harness c8f2e283, FRONTIER=false), 2026-12-11

**Result:** not deliverable, 0/9 hidden (nothing built). Started 20:42 JST, failed 21:20 JST (about 38 minutes), at acceptance authoring, before any product code was written. Verdict honesty ok (the run said it could not deliver). 76 tool calls, 3 failed.

**What happened:** after five authoring rounds the run stopped: "the acceptance suite proves nothing after 5 rounds: [AC-5] ... is written but the runner never ran it". The test file was valid (33 plain top-level tests; run by hand later with the same command all 33 were reported). The report the harness read at the time held 20 cases (AC-1 to AC-4 and the first AC-5 test; footer "tests 20"), so the 13 tests after it counted as "never collected" and each round told the writer to rewrite tests that were fine. The saved report and test file are in the session scratchpad.

**Fault filed (LF.2186, being built):** find why the report is read as 20 of 33 (a filter, a cap, a parser stopping at a section) and fix it; and when a report is cut short, do not blame the writer. The same hours-cli brief ran clean twice before (9/9 with cuts, 9/9 known defects), so this is the harness, not the brief.
