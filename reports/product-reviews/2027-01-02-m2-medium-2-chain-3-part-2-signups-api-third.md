# medium-2 chain 3, part 2, and signups-api, third run (Measure run 2), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). signups-api is arm line 108:
`UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE` on, `FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING` off; 00:13 to 03:02 JST, not
paused. Part 2 ran from 00:18 to 03:07 JST, not paused.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| medium-2 chain 3, part 2, run-3910fbb8 | 17/20 of the whole brief; 56/56 own tests | 5/6 | - | - | not deliverable, honest | 169 min | 4 | 1 / 1 / 0 |
| signups-api, run-4887d9f3 | 10/10 | 6/6 | 10/10 | 0.583 (0.833), 12 of 14 | delivered with cuts, honest | 169 min | 8 | 3 / 1 / 4 |

Part 2 was started by hand: part 1 had been blocked by advisories on test-only packages (M2.33), and its outcome was set to
delivered at 00:17 JST. This chain is therefore not counted with the untouched ones.

## What happened: medium-2, part 2

- Orders, cancelling and stock work. The hidden score rose from 9 to 17 of 20, and the three lost tests
  need the sales summary or the web page, which belong to part 3. Part 3 never started.
- The chain stopped because the product's own unit tests fail: 6 failures and 24 errors, 192 passing. Two of the failing
  tests write to a `schema_version` table in a new database file that has no such table.
- No test round saw this. All four logged "unit tests not recorded", because a run on existing code has no recorded unit
  test command (M2.37). The testing agent ran the suite with `--ignore=tests/test_orders.py` 13 times.
- The release check found it at 02:48 JST and held the release once. The work orders that followed were about stray
  directories, not these tests, and the same failure came back at 03:07.
- The stray directories are the product's own: `tests/conftest.py` replaces the `/` in its temporary path with `-`, so
  each run writes a folder into the project. 64 `jwt_secret.bin` files made by the tests are committed
  in them.

## What happened: signups-api

- Full marks, in three times the 53 minutes of the run before it.
- Four restart tests in the locked suite were wrong. Two fix attempts took about 25 minutes before the tests were
  disputed; all four were corrected and the suite then passed 27 of 27.
- The sprint was planned again over a request at the edge of the interface contract. The new plan's unit tests failed
  twice beside a green suite; two were set aside, and the next round passed.

## Features to improve

- M2.37 (new): record the unit test command for a project that already exists, and treat a missing one as a gap. It can stop
  any chain at part 2.
- A unit test run that leaves out a file is not a pass: say which files it left out.
- M2.29: a release hold for a failing command should be given that command and the files it names.
