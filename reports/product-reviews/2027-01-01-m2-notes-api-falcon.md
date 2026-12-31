# notes-api-falcon (Measure run 2, queue line 56), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). The two-rounds stop on, LF.2338 off.
03:59-05:4x JST, not paused.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| notes-api-falcon, run-68455fa0 | 9/9 | 8/8 | 9/9 | 0.5 (0.917), 12 of 14 | delivered with known defects, honest | 87 min | 9 | 7 / 3 / 3 |

## What happened

- Full marks, but the run was rough: 9 test rounds and 7 defects. In round 0, AC-15 (start.sh) and AC-16 failed. In
  round 4 there was an interface clash: a backend specialist removed `main` from `notes_api/main.py`, which a unit test
  still imported. The ledger counts 2 fixes reverted (5-run mean 0.2), and `redundant_read_rate` is 0.172 (mean 0.044).
- One unit test was set aside at release: `test_get_presents_a_null_body_as_an_empty_string`. It writes a row with a
  NULL body straight into the database, which the product itself never writes. The brief does not cover such a row, so
  setting it aside lost nothing the brief asks for. This is not an M2.12 case.

## Features to improve

- Specialists that rewrite a file another file imports (the `main` removal) cost a round here. Interface clashes are
  already raised as defects. Count them with the recurring notes at the end of Measure run 2 to see if they recur.
