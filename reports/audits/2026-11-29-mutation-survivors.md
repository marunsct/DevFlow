# What the surviving mutations are (2026-11-29)

The last 60 benchmark mutation results (11-22 to 11-29; 52 on the old scorer, 8 on the new), each of the 178 surviving
changes read in its delivered product and checked against its brief. Pooled score on each result's own base: 0.66 for
the locked suite, 0.76 with the unit tests, over 523 conclusive changes.

| Class | Survivors | Unit tests caught it |
|---|---|---|
| Equivalent or redundant | 36 | 10 |
| Only on an environment fault | 28 | 1 |
| Framework flag | 17 | 1 |
| Data folder setup | 16 | 8 |
| Edge the brief does not ask | 15 | 10 |
| Dead code | 14 | 2 |
| Check of the product's own stored file | 13 | 5 |
| Error wording only | 2 | 0 |
| Real: design input rules | 14 | 10 |
| Real: page state | 17 | 1 |
| Real: what the brief requires | 6 | 3 |

- A user would notice 37 of 178 (21%); 23 are held by no test (13%), 19 of them in browser products; 3 of those are
  behaviour a brief requires.
- The in-run probe (17 of 60 runs, 34 findings, 422 testing calls) found at most 2 behaviours a user would notice;
  12 findings were true/false swaps, none real.
- Done: the probe tries operator changes before true/false swaps (LF.1725); the score with unit tests rests on the
  suite score's base and is kept in the ledger (LF.1723-1724).
- Not built: mutants for browser products from unit tests only (not a clear win; a switch if ever built).
