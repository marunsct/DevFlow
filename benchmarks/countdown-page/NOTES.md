# countdown-page: what it is for

Held out since 2026-12-13: Measure runs only (`MEASURE=1 loop.sh bench countdown-page`), never a source of fixes. One
of four second fresh prose briefs for a future frozen batch: a page with no server (the kind of `web-todo`) whose core
is date arithmetic against the day it is opened, not a list of items.

**What it probes.** Whether the harness builds a static page from a customer's prose that names no label or layout:
days left counted from the day the page is opened (not the day an entry was added), "today" and "tomorrow", the
soonest entry first, a day gone by saying how many days ago and moving below the ones to come, an entry marked every
year counting to its next time, removing, keeping everything in the browser across a reopened page, refusing an entry
without a name or a date, a narrow screen; at the edges, the end of a year, the time of day, a night the clocks change
and a name shown as typed, never read as markup.

**Left open on purpose:** every label, the kind of each control (a date field or a text field, a checkbox, switch or
option for every year, an add button or Enter), the layout (a list, a table, cards), the wording around the number
("in 12 days", "12 days left"; "5 days ago", "Passed 5 days ago"), how a date is shown, where the page keeps its data.

**How the tests use the page** (`hidden/countdown.mjs`, the same file in `quality/`): the page is served as static
files, as `scripts/bench/score.py` serves a `browser_app`, and opened at a fixed moment (`page.clock`) in a fixed time
zone. The name is the text field whose label, placeholder, name or id says name, what, event, title, occasion, ...,
else the only other text field; the date is the date field, else the text field saying date, when, day or YYYY (typed
`YYYY-MM-DD`, or in the order the field asks for, `DD/MM/YYYY` or `MM/DD/YYYY`); every year is the checkbox, switch,
radio or option saying year, annual, repeat or recurring; adding is the add, save, create or submit button (or a lone
`+`, OK or Go), else Enter. An entry is the nearest element around its name holding a control; text in a live region
holding no control (`role=status`, `alert`, `log`, `aria-live`: "Added X", "Removed X" for a screen reader) is never an
entry. Its days are read from its text with its dates taken out ("today" 0, "tomorrow" 1, "in N days"/"N days left" N,
"N days ago" -N); the order is where each name sits in the page. A part the rig cannot find throws "rig could not find
...".

**Proven (2026-12-13):** `tests/test_the_second_held_out_briefs_read_any_usual_shape.py` runs both sets with Playwright
1.64.0, configured as `score.py` configures it, on two right pages written there - labelled fields, a date field, an
"Every year" checkbox, an Add button, a list with a cross to remove; and no labels at all (a placeholder with no word
of the name's, a text date field saying YYYY-MM-DD), a select for every year, a lone `+`, a table whose rows say "12
days left" and "Passed 5 days ago" - which score 10/10 and 5/5; one that counts the days when an entry is added, which
loses exactly the hidden test aimed at it; and an empty product, whose every test fails with "rig could not find a
field for the name". The test is skipped where no Playwright runner is installed. `reference/` and `mutants.json` are
still to be committed (`reference_pending`).

**Rig gap found 2026-12-15:** both delivered pages of batch 2 announced "Removed X" in a polite live region for a screen
reader, and the rig read that text as the removed entry still on the page: each scored 9/10, the loss filed as a
removal not kept after a reload. Both keep it (localStorage, written on every removal). The rig now skips text in a
live region holding no control, types a text date field in the order it asks for and takes a "Submit" button; two
more right pages in the same test (the announcements alone; a `DD/MM/YYYY` text field and "Submit" alone) score 10/10
and 5/5 and fail on the rig before. Rescored with `score.py`, both stored pages score 10/10 and 5/5.
