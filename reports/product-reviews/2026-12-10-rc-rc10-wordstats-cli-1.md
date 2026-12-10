# RC wordstats-cli (run-53290293, harness 15fb1e8), 2026-12-10

**Result:** 8/8 hidden, 6/6 edges, delivered, no false alarm. Mutation 1.0 over 2 conclusive changes of 3 tried (thin, not compared). Third counting run on 15fb1e8; about 1 h wall.

**What changed:** on 9711c68 this family lost `test_lists_the_most_frequent_words` and `test_json_top_words` because the specification ruled that `--top` prints the first-seen spelling (`The`), where the brief says words are compared in lower case. This run kept both tests. Whether LF.2147 itself decided that ruling is not established (the specification may simply have gone the other way this time); the brief's rule held either way.

**What a user would get:** a working word counter with `--top` in lower case.
