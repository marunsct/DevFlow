# openhours-lib: what it is for

Held out since 2026-12-13: Measure runs only (`MEASURE=1 loop.sh bench openhours-lib`), never a source of fixes. One
of four second fresh prose briefs for a future frozen batch: the first held-out library, and one about time, not text.

**What it probes.** Whether the harness builds an importable library from a customer's prose that names only the
package and the questions: a hand-written week parsed with day ranges, unnamed days closed, `closed` days, lunch
breaks, small differences in spacing, capitals and single-digit hours; open from the opening minute until just before
the closing one; the next opening across closed days, holidays and a lunch break; the next closing at the end of the
stretch it is in; a week closed every day answered with None at once; and hours that make no sense refused with a
`ValueError`.

**Left open on purpose:** every export name, functions or an object (made by its class, a class method or a function),
functions on the text or on the package's own parsed week (`is_open(parse_schedule(text), ...)`), the order of the
text (or parsed week) and the moment, the moment as one `datetime` or as a `date` and a `time` (the brief says "a date
and time"; either order), how holidays are given (a keyword of any usual name, a positional argument, a method, on the
call or on the object; dates or ISO texts), moments returned as `datetime` or ISO text, the submodule that holds the
code.

**How the tests reach the product** (`hidden/conftest.py`, the same file in `quality/`): `openhours` is imported from
the product's folder or its `src/` (else the only package there). The three questions are found by the usual spellings
of their names on the package and its submodules (`is_open`, `open_at`, `isOpen`, ...; `next_opening`, `opens_next`,
`opens_at`, ...; `next_closing`, `closes_next`, ...), as functions taking the text and the moment in either order, or as
methods of an object made from the text, or as functions taking the object the package's own parser (a function named
parse/load/make/build/compile/create/schedule/hours, then a class method, then a class) makes from the text, the
moment given as one `datetime`, else as a `date` and a `time`, else as a `time` and a `date`; a candidate counts when
it answers a probe with a bool, never by whether its answer is right. The holidays are given the first way under which
a holiday closes a day the shop is open and leaves the next open day open, so a flag that closes every day (a
`renovated`-style bool under a name such as `closed`) is never read as the holidays. A part the rig cannot find fails
with "rig could not find ...", naming what it tried.

**Proven (2026-12-13):** `tests/test_the_second_held_out_briefs_read_any_usual_shape.py` runs both sets the way
`scripts/bench/score.py` runs them on three right products written there - three functions on the text with holidays as
dates under `holidays`; a class in a submodule of `src/openhours` with `open_at`/`opens_next`/`closes_next` answering
ISO texts and holidays as ISO texts under `closed_on`; and (2026-12-14) `is_open_at(week, day, time, holidays=None,
renovated=False)` with `next_opening_at`/`next_closing_at` answering a `datetime` or None - which score 10/10 and 5/5
(the second also with `score.py` itself); one open at its closing minute, which loses exactly the three hidden tests
aimed at it; and an empty product, whose every test fails with "rig could not find the package". Before 2026-12-14 the
rig tried only one `datetime`, and a delivered product of the third shape scored 0/10 and 0/5 ("rig could not find how
to ask whether a shop is open"); scored again by `score.py` it gets 9/10 and 5/5, its one loss its own: it refuses
hours with spaces around the hyphen (`10:00 - 14:00`). Before 2026-12-15 the rig gave module functions only the text,
and a delivered product shaped `parse_schedule(text) -> DaySchedule` with `is_open(schedule, date, time, *,
holidays=(), renovated=False)`, `next_opening`, `next_closing` scored 0/10 and 0/5; it now scores 10/10 and 5/5, and a
right product of that shape (`parse_week` -> `Week`) is the fourth proven one. The two other stored products score as
before (9/10 and 5/5 each, both losing only the spaced-hyphen test). Before 2026-12-30 the rig never handed a parser's output to a class, and a delivered product shaped `parse_week(text) -> dict` with `Shop(by_day=..., holidays=...)` and `is_open(shop, moment)`, `next_open`, `next_close` scored 0/10, 0/5 and 0/8 ("rig could not find how to ask whether a shop is open"); it now scores 10/10, 5/5 and 8/8 (a side record), and a right product of that shape is the fifth proven one. That maker is tried last, after every other shape, so no product the rig found before is read another way; `capability/` has the same rig. `reference/` and `mutants.json` are still to be committed
(`reference_pending`).
