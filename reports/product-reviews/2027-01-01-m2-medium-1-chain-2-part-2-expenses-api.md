# medium-1 second chain, part 2, and expenses-api second run (Measure run 2), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). expenses-api: arm line 90, both arms on.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Locked suite |
|---|---|---|---|---|---|---|---|
| medium-1 chain 2, part 2, run-874f1e9f | 15/17 of the whole brief | 6/6 | not read | 0.167 (0.167), 12 of 14 | run failed, nothing delivered | 356 min | 43 passed / 4 failed |
| expenses-api, run-fc61c52e | 10/10 | 6/6 | 6/7 | 0.636 (0.818), 11 of 12 | delivered, honest | 70 min | 12 passed / 0 failed |

## medium-1, part 2: a nearly finished product thrown away

- The run failed at 18:29 JST, so part 3 never started. Against the whole brief the product holds 15 of 17 hidden tests
  and all 6 quality edges. One loss, the statistics, is part 3's work. The other is part 2's own: `GET /openapi.json`
  asks for a token, which the specification added and the brief does not ask for.
- **Why it stopped (M2.26).** The part had three criteria for 47 tests: AC-1 with 35 tests (32 passing), AC-2 with 7 (all
  passing), AC-3 with 6 (4 passing); one test counts for two criteria. One failing test fails its whole criterion, so
  four failures meant "2 of 3 criteria undelivered - more than half the product", and the run was stopped.
- **The four failures:** one is a wrong test. It expects the page to send the token the test got from its own sign-in,
  but the page signs in by itself and rightly sends its own. Another looks like a product fault: a filter value outside
  its list answers "Internal error" instead of saying what is wrong. I did not settle the other two (a "Task list"
  region and a "Sign out" button the tests could not find).
- **Fixing time went on faults that are not there (M2.27).** The last three fixes were for missing files and a stylesheet
  that "does not parse". The shipped page names two files and both exist. The stylesheet has `@media (width>=768px)`,
  which is valid CSS.
- The locked suite caught only 2 of 12 deliberate changes, and the unit tests added none. This is a low score even for a
  page product; the suite had four failing tests, which cannot show a change.
- All three chains of Measure run 2 that have ended stopped at part 2, each for a different reason (M2.13, M2.16, M2.26),
  with most of the product working.

## expenses-api

- Full hidden marks in 70 active minutes, against 126 for the first run, with 3 defects raised against 9.
- One capability check was lost: an amount sent as JSON `true` is accepted (201). The brief refuses an amount that is not
  a number.

## Features to improve

- M2.26: weigh what is undelivered by tests as well as criteria, and keep a part that is nearly done.
- M2.27: accept range syntax in media queries; drop a missing-file defect when the page no longer names the file.
- Edge checks for number fields should include JSON `true`.
