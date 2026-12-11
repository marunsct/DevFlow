# expenses-api 4 (held-out, qwen4, run-43eefef7; d1c8ec59) - 2026-12-12

- Score: 10/10 hidden, 6/6 edges, delivered, verdict honesty ok; locked suite 17 passed / 0 failed. 06:57-08:10 JST (about 1 h 15 min), 95 tool calls, 3 failed (3.2%). Handoff 0.875 (README does not name its configuration).
- First scored 9/10 and 5/6 ("silent loss"): the rig, not the product. The product names the day `date_spent` and took the rig's `date` for nothing (stored today's), so the add test and the calendar-invalid-date edge failed. Fixed as LF.2195 (the rig reads the stored record's own day key); the same product re-scored 10/10 and 6/6.
- Release replay: the run finished before LF.2194 (a failed replay holds the release once for a repair) was deployed; no replay gap here.
- Design escalation noise again (a false "adds a rate limit", several "opposite things" points): LF.2190/2191 were live from 06:54 JST but this run's design had run before the deploy.
- Counts as delivered (held-out).
