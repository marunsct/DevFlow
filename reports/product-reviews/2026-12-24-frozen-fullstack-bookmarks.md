# fullstack-bookmarks (ARM 53), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2); b8430861, then c25e5891 from 02:18 JST
(`mixed_versions`). LF.2338 on. Ran at ten runs at once (01:49-05:42 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| fullstack-bookmarks, run-94b53e07 | A, C, D, E | 8/8 | 7/7 | 7/7 | 0.75 (0.917) | 233 min |

## What worked

- Full hidden, quality and capability marks, and handoff 1.0.
- Arm A offered 3 tests before the last lock and kept all 3. On the 10 conclusive of 12 changes tried, the suite went
  from catching 0.7 to all of them. The final mutation score, 0.75, is among the stronger suites of the night.
- Arm D checked 3 test files at writing and sent all 3 back; 1 was fixed there.

## What did not

- At least six review notes were still open at the lock. AC-14 had no test because of a deferral reason the reviewer
  rejected. Only `http://` was tested of the two URL prefixes. The oversized-body half of AC-16 was untested. The
  newest-first order was checked only within each test's own records.

## Added value

A correct full-stack app, and a clear case of arm A lifting suite strength (0.7 to 1.0 at the lock).
