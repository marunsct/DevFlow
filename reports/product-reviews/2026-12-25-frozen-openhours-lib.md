# openhours-lib (ARM 104), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e. Arms A, C and E on, D off, LF.2338 on. Ran
beside four to six other runs (09:53-12:34 JST).

| Run | Hidden | Quality | Mutation (with unit tests) | Visible | Active |
|---|---|---|---|---|---|
| run-775b3d67 | 3/10 | 3/5 | 0.75 (0.833) | 0.972 (suite 70 passed / 2 failed) | 160 min |

The week's two earlier openhours-lib runs scored 10/10 and 5/5 each.

## What happened

- **A real silent loss: the shop is open only in one week of June 2024.** `parse_week` stores each session as a full
  date and time in the week of 2024-06-03, and `Shop.is_open` compares the moment asked with those fixed datetimes. So
  Wednesday 10:00 reads open on 2024-06-05 and closed on 2027-03-10 (checked on the delivered product). Every hidden
  test that asks about another week fails, and the rig cannot find how holidays are given either: it learns that by a
  holiday closing a Wednesday the shop is otherwise open, and no Wednesday outside June 2024 is open.
- **The harness's own contract led there and its suite could not see it.** The interface contract's AC-2 line gave the
  parsed week as `Session(datetime(2024,6,3,9,0), ...)`, a recurring schedule written as one calendar week, and the
  locked suite asked only about dates in that week (70 of 72 passed). Arm A was not reached; the release did not check
  23 of the contract's lines.
- **This is a harness gap, not a rig miss** (unlike the guestbook run this morning): the product is wrong for any real
  date.

## Filed

Plan 3.00 item 38: a recurring schedule's contract example pinned to one calendar week, and a suite that asks only
about that week.
