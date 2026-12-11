# Held-out hours-cli (run-4e262813, harness 6da83cd), 2026-12-11

**Result:** 9/9 hidden, no edge lost, no false alarm, verdict `delivered_with_cuts`. A Node.js command-line tool for a brief the harness had never seen. Started 08:07 JST, finished about 09:40 JST (about 1 h 30 min). Twenty delivery notes; mutation 0.667 over 12 (1.0 with the unit tests).

**Held-out tally so far** (gate: 7 of 8 delivered):
- delivered: fullstack-reading-list 1 (with cuts), hours-cli 1 (with cuts)
- false alarm: expenses-api 1 (probe bug, LF.2181; rerun owed)
- pantry-api 1: scored 2 of 10 because the rig held the service's output in an unread pipe (LF.2184), plus two probe false alarms (LF.2182, LF.2183); rescoring with the fixed rig
- running: web-todo 1; not started: expenses-api 2, reading-list 2, notes-api-hono
