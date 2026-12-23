# notes-api-ruby, 2026-12-23 (shakedown, sealed)

run-645f9a93, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Sealed (U2), with arms A, C, D, E and LF.2338 on.
Started 07:04 JST, finished 10:20 JST, wall 196 minutes. Mixed versions (the 07:28 deploy).

| Hidden tests | Quality tests | Capability tests | Mutation | Handoff | Silent loss |
|---|---|---|---|---|---|
| 9/9 | 8/8 | 9/9 | 0.667 (unit tests add nothing) | all present | none |

## What worked

- A Ruby service built sealed (gems through the egress proxy) passes every hidden, quality and capability test.
- LF.2338 fired twice: two failing unit test files were rewritten beside a green suite, both kept.
- Arm A was busy: 11 tests offered, 9 kept, 2 refused for changing the product, 2 for noticing no change; its own score
  rose from 0.6 to 1.0.
- The 500-odd temporary data folders the acceptance suite left in `test-results/` did not ship: the folder is in the
  product's `.gitignore` and nothing under it is in the release.

## What did not

- **Arm A's 1.0 did not carry to the scorer: 0.667.** This is the second run where its own changes and the scorer's
  disagree (fullstack-bookmarks 0.7 against 0.33); roombook-api and recipescale-cli agreed. The frozen week's pairs will
  say which is typical.
- The suite was locked with a review note open: no test shows the service binds 127.0.0.1 rather than any address.
  This is filed item 1 again.
- About an hour went on unit-test regressions whose tests the fixer had renamed or removed: 8 fixes left "unverified"
  while acceptance was green (filed item 6).

## Added value

A correct Ruby product built sealed, with LF.2338 keeping both its repairs. It adds a second case of arm A's
own measure overstating the suite's strength.
