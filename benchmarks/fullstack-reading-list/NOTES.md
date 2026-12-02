# fullstack-reading-list: what it is for

Held out since 2026-12-02 (launch plan L2): Measure runs only (`MEASURE=1 loop.sh bench fullstack-reading-list`),
never a source of fixes until the release candidate is counted.

**What it probes.** Whether the harness builds a page with its own service, on JavaScript, from a customer's prose
that names no label, control or route: a three-state status any state to any state, a filter by status and back to
all, a derived number (how many are finished) that must be right after a reload and in another browser, data kept on
the server rather than in the browser, a title required, and a narrow screen.

**Left open on purpose:** the labels and controls (a select, radios or buttons for the status; a select, tabs or
buttons for the filter), where the count sits and how it is worded, the order of the list, duplicates, the service's
own routes. The tests never call the service directly.

**How the tests use the page** (`hidden/reading.mjs`, the same file in `quality/`): the service starts the way the
harness starts a page with its own service (`start.sh` with `PORT` and `DATA_DIR`, page at `/`). Fields are found by a
name or placeholder saying "title" or "author"; the add control is the button named add or save, else Enter; a book is
the nearest element around its title holding a control; a status is set through the book's select, radio or button
whose words say it, and read from its select, checked radio, pressed control or its own text; the filter is such a
control inside no book; the count is the number on the line that says "finished" (or beside it), and a test checks it
moved by one, not its absolute value. Titles end in vowel-free letters, so they never spell a status.

**Proven (2026-12-02):** `reference/` (Node built-ins; a status select and a Remove control on each book, a filter
select above the list, "Books finished: n" near the top) scores 10/10 and 5/5 with `scripts/bench/score.py` and
Playwright 1.64.0, no test or helper changed. The four wrong references in `mutants.json` (a book without a title added,
the finished count worked out only at load, a status change the service does not keep, a remove that only hides the
book) each lost the tests named in their `caught_by` when scored the same way; the suite has no Playwright, so
`tests/test_the_customer_briefs_tests_pass_a_right_product_and_fail_wrong_ones.py` proves only that they build. A
mutant that keeps no status still passes "moves a finished book back to want to read" (it ends on the starting status);
persistence of a status is held by the reading-then-finished test.
