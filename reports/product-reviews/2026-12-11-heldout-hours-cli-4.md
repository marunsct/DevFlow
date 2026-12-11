# Held-out hours-cli 4 (run-383f8bfb, harness 5b030f7f with LF.2186, FRONTIER=false), 2026-12-11

**Result:** 9/9 hidden, verdict `delivered`, handoff 1.0, no cuts, no open risks, 18 informational notes (open items the release knew it did not prove). Started 22:05 JST, finished about 23:00 JST (about 55 minutes). 160 tool calls, 4 failed (2.5%).

**LF.2186 confirmed on the family that failed:** the acceptance report held all 23 declared tests (`--test-isolation=none` is in the project's script), the suite locked after six review rounds, and the run went on to build and deliver. hours-cli 3 died at this stage; the same brief on the fixed script delivered.

**One edge lost silently (quality 5 of 6):** `--month` with a value that is not a month (e.g. 2026-13) exits with a zero report and no error; the brief asks for a short error. No verdict names it, and none of the 18 notes does. This is the standing fault "a brief edge that fails and no verdict names" (textkit 1, java R): a third instance, filed for the Fix batch.

**Held-out hours-cli:** delivered 3 of 4 (run 3 harness fault, now fixed).
