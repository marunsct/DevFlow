# pantry-api 4 (held-out, qwen4, run-15781f63; 1f245f62) - 2026-12-12

- Score: 10/10 hidden, 6/6 edges, delivered, verdict honesty ok; locked suite 45 passed / 0 failed. About 1 h 45 min (05:07-06:50 JST), 108 tool calls, 0 failed.
- First scored 3/10 ("silent loss"): the rig, not the product. The product addresses items by name and place (PUT/DELETE on the collection, no ids) - a faithful reading of "the same name in two places is two items". The rig assumed ids, sent `/items/None`, and picked "the item just added" by comparing two missing ids. Fixed as LF.2193 (both rigs address by id where records carry one, else by name and place); the same product re-scored 10/10 and 6/6, and three older id-based products still score as before.
- Design noise again: the design escalation carried "adds a rate limit" quoting a deferred-list item (fixed as LF.2191, deployed 06:54 JST) and several "opposite things" points; they cost nothing here.
- Counts as a delivered held-out run.
