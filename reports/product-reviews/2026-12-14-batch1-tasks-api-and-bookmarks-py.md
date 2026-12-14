# Batch 1: tasks-api 2 and fullstack-bookmarks-py 2 (12-14)

- tasks-api 2 (run-7191d6dc): 10/10 hidden, quality 7/7, delivered, honest. About 2 h 30 min. Soft flags only (tool-failure rate, one reply lost to length).
- fullstack-bookmarks-py 2 (run-76da39a6): 8/8 hidden, quality 7/7, `delivered_with_known_defects`. The product works by the hidden tests, but the run could not make two of its own locked tests (newest-first ordering, AC-2/AC-11) pass, re-planned, reverted two fixes, and shipped them deferred with 13 open defects. The milestone review's diagnosis was itself called wrong. Cost: about 3 h and a verdict weaker than the product deserved.
- Pattern to carry to the post-batch bundle: a locked test the suite and the review disagree about burns rounds; check whether the test or the diagnosis was wrong before re-planning. Sum with earlier "reclassified under dispute" notes.
