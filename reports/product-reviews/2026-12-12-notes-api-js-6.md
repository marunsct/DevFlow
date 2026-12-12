# notes-api-js 6 (qwen4, run-8fea9969; 5948f1d2 then 7222ab0e, mixed) - 2026-12-12

- Score: 9/9 hidden, 8/8 edges, delivered; mutation score 0.667 over 12 conclusive changes (0.917 with the unit tests).
- Started 12:41 JST, finished about 14:56 JST (about 2 h 15 min; the model server was shared with tasks-api, calls waited up to 500 s). 127 tool calls, 5 failed (3.9%, above the 5-run mean 1.1%, no stage worse than 2 calls). Three principal_architect replies salvaged, one cut at the cap.
- Honest notes left open at the lock: the refusal tests can pass on a product that deletes data on a refused write; no test sends a missing or non-string `body`. Two survivors of the mutation check (a flipped comparison and a flipped literal).
- Contract lines: 21 http lines not checked at release (no runner on this stack probes a http line); this is the known gap, not a new one.
- Not a held-out run. Nothing new to file; the slow design came from the shared server, not a defect.
