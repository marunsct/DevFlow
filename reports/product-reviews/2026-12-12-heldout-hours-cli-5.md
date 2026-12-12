# hours-cli 5 (held-out, qwen4, run-712aedea; 895eef62, mixed) - 2026-12-12

- Score: 9/9 hidden, 6/6 edges, delivered_with_cuts, verdict honesty ok; locked suite 13 passed / 0 failed; handoff 1.0. 07:57-09:05 JST (about 1 h 10 min), 64 tool calls, 7 failed (10.9%; documentation lookups for Node's built-in modules found nothing).
- Cuts: 17 gaps, none costing a test. Eight design-review "opposite things" points (client filter, month filter, equal times, read file), the ones read being false: "null means no client filter active" is the definition of a value and "no file is read" the outcome of an error case, not denials of a feature. Filed and being built as LF.2196. Two unit tests set aside while the locked acceptance suite passed in full.
- Mutation score 0.5 over 12 changes (3-run mean 0.695): the suite is weaker than usual; no hidden test lost.
- Unnamed brief edge of hours-cli 4 (`--month` with a non-month): the quality edges held here (6/6), so it did not recur.
- Counts as delivered (held-out, with cuts).
