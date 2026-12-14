# hours-cli: what it is for

Held out since 2026-12-11: Measure runs only (`MEASURE=1 loop.sh bench hours-cli`), never a source of fixes. Written
for the release go/no-go as one of two fresh prose briefs the harness was never tuned on, and the only held-out family
that is a command-line program in another language than Python (Node.js, the `node_programs` pack).

**What it probes.** Whether the harness builds a Node.js command from a customer's prose that names the command, three
options and the line format by example only: parsing a custom line format (date, a time range, a client, free words),
durations summed per client and in total, two filters that combine, notes and empty lines skipped, a readable report
and a JSON one, and a wrong line (a time past 23:59, an end before its start, no client, a day that does not exist)
named by its number with a failing exit and no stack trace, as a missing file is.

**Left open on purpose:** the layout of the readable report, the shape and keys of the JSON, hours as decimals or as
hours and minutes (or minutes in the JSON), rounding, the wording of an error, whether a filter's report still names
the clients it left out (with 0) or drops them. The test data keeps every one of these out of what is checked: each
stretch is a whole number of minutes and the hours checked are quarters.

**How the tests run the product** (`hidden/conftest.py`, the same file in `quality/`): the program is what `npm link`
would install as `hours`: the `hours` entry of `package.json`'s `bin` (or its only entry), else a usual entry file
(`bin/hours.js`, `cli.js`, `index.js`, `src/cli.ts`, ...), run with `node` as its own process in a directory of its
own (a TypeScript entry runs through Node's own type stripping). Packages it declares but does not ship are installed
first, and a missing build output is built, as a person checking it out would. The JSON's clients are found as an
object keyed by their names or an array of objects each naming its client, anywhere in the document (a list naming a
client twice is the entries, not the totals); a client's hours as a number (under the usual keys, else any key naming
hours, never a rate), a number under a key naming minutes, or text such as `2:30`, `2h 30m` or `2.5h`; the total under
the usual spellings, or a key saying total, grand, overall or all together with hours, minutes, time or duration, at the
shallowest level outside each client's part. The
readable report is held only to naming the clients and showing their hours and the total, as decimals rounded to one
place or more, or as hours and minutes.

**Proven (2026-12-11), not committed:** a throwaway Node reference (built-ins only, `bin/hours.js`, `{"clients":
{name: hours}, "total": n}` in JSON) scored 9/9 and 6/6 with `scripts/bench/score.py`; a second one with the open
choices taken the other way (a TypeScript entry at `src/cli.ts` named by a `bin` string, JSON rows with minutes and a
`h:mm` grand total, a report in `Xh Ym`) also scored 9/9 and 6/6; an empty product and a scaffold that only prints its
version score 0/9 and 0/6. Wrong ones each lost the tests aimed at them: `--client` ignored or `--month` ignored (2
hidden each), an end before its start read as past midnight (1 hidden, 1 edge), an uncaught error with a stack trace
(2 hidden, 2 edges), a missing file read as empty (1 hidden), notes not skipped (7 hidden, 3 edges), line numbers
counting data lines only (1 edge), each stretch rounded before summing (1 edge). `reference/` and `mutants.json` are
still to be committed (`reference_pending` in `bench.json`).

**Widened 2026-12-15** (audit after two other rigs scored right products 0): JSON keys naming the hours in a way the
lists did not hold (`hoursWorked`, `worked_minutes`, `totalHoursWorked`, `grand_total_time`, `overall_minutes`) and
decimal hours written as text (`"6.75h"`, `"10.5 hrs"`) were not read, so a correct product answering so would have
lost the JSON tests. Reader cases in `tests/test_the_fresh_held_out_briefs_read_any_usual_shape.py` hold each shape
(all fail on the rig before), with a count of clients beside the total never read as the total. Rescored with
`score.py`, the seven stored products score the same before and after: six 9/9 (one 5/6 quality: it answers
`--month november` with "total 0 h" and exit 0), and a failed run's product that prints nothing 0/9.
