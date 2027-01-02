# notes-api-falcon, fourth run (Measure run 2, arm line 127), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), not paused.
`FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING` on, `UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE` off; 07:59 to 10:33 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| notes-api-falcon, run-0e3ee085 | 9/9 | 8/8 | 9/9 | 0.333 (0.75), 12 of 13 | delivered, honest | 154 min | 10 | 6 / 2 / 4 |

Earlier runs on this version: 9/9 in 98, 104 and 87 minutes.

## What happened

- The run started from a saved setup with a bookings service in it (`BookingsHandler` in `notes_api/main.py`). The product
  that runs is a Falcon app under gunicorn (`start.sh`); the bookings file ships beside it, unused.
- The report has this the wrong way round. It says the product serves through `http.server` in `main.py`, and that the real
  files (`app.py`, `store.py`, `wsgi.py`, 567 lines) are never run and could be removed. An owner who follows that advice
  deletes the product.
- The harness also added a `HOST` default to `start.sh` for the bookings file. The start line does not use it.
- 0 of 21 locked tests passed in the first three rounds: `start.sh` stopped under the plain shell, then a wrong middleware
  signature broke every request. 13 passed at 09:22 JST, all 21 at 09:38. Release came 55 minutes later.
- A debug log of the test runner (`pytestdebug.log`) is in the product; the harness stopped a tester from deleting it.

## Features to improve

- M2.24: never save a setup with product code in it. Until then, the report and the release edits must take the served file
  from the start command.
