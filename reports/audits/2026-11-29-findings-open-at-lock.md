# Acceptance findings left open at the lock (2026-11-29)

Question: should every "this test cannot pass" finding be settled before the suite is locked? Source: the "locked
with this still open" gaps in `data/bench` (192 runs, 695 findings), checked against 34 transcripts and the lock
versions in their workspaces. Read only.

## How often the claim was true
All time, 73 findings open at lock said a test cannot pass or fails a correct product:

| Outcome | Findings |
|---|---|
| The criterion failed to the end while hidden tests were full | 9 (12%) |
| The test was disputed later | 4 (5%) |
| The test passed in the end | the rest |

Since 11-15 the QA lead made 14 such claims: 4 true and costly (a shared-store count, record ids counted by the test
twice, a header no specification line requires), 5 satisfiable (the test narrower than its criterion and the product
met it), about 5 false.

## What the lock rules do
One repair per suite, before the lock, for any finding graded blocking (LF.1442). In 34 transcripts, 16 of 18 blocking
findings said a test cannot pass and 11 of those were true; 6 of 7 repairs since LF.1442 were right. The seventh was a
"checks too little" finding graded blocking: it spent the repair under an instruction to change nothing a test checks,
and the writer made the test assert what a file holds (fixed by LF.1712).

## Decision
Not built: a second or claim-verified repair for findings left open. Most are false or satisfiable, so acting on each
would weaken right tests, and since LF.1442 the one true such claim is now caught statically (LF.1710). One gap left:
at the repair limit, a strengthening send-back drops a blocking cannot-pass finding from the same review (2 of 21
runs; about no measured cost now).
