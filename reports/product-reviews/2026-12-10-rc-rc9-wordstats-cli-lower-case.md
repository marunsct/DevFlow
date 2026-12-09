# RC wordstats-cli (run-4be13c9c, harness 9711c68), 2026-12-10

**Result:** 6/8 hidden (lost `test_lists_the_most_frequent_words`, `test_json_top_words`), 6/6 edges, mutation 0.667 over 12, delivered. Does not count as a clean run.

**Cause:** the brief says "Words are compared in lower case". The specification first printed the lower-cased word; the architecture review rated that a Major finding; a dispute then settled on printing the group's first-seen spelling. The product printed `The 3` where the hidden tests expect `the 3`. The ruling added a requirement the brief does not state. The quality edge for lower case passed because its inputs were already lower case. Filed and built as LF.2147 (held, not deployed).

**What a user would get:** a working counter whose `--top` output keeps the first capital letter seen.
