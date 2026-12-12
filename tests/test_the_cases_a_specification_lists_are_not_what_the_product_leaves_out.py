"""The cases a specification lists are not what the product leaves out (LF.2201).

Measured on a delivered command-line tool: the design review's contradiction check left eight points of "the
specification says opposite things" open, and all shipped as open review findings; none was a contradiction. Four
shapes were read as the product denying a part:

- an error's reasons, each a quoted message, a dash and the input that earns it: "(6) `missing client name` — date and
  span present but no client token", "(2) `invalid date ...` — token 1 is not a real calendar date";
- what one function returns, in its contract's `returns:` field: "A string ... separated by newlines. No trailing
  newline." (the caller adds it, as the output section says);
- a list of usage-error cases opening with "no file argument" and holding items like "`--client` with no value",
  read as "no file argument, no extra positional, no unknown option";
- an error catalogue entry named "NO FILE ARGUMENT" whose outcome is an exit status.

The statements below are the run's own, cut to the paragraphs that matter.
"""
from __future__ import annotations

import pytest
from pydantic import BaseModel

from app.graph import design_revision_cross_checked as cross
from app.graph import one_design_review

PARSE_ERROR = (
    "HoursParseError: thrown by `parseHoursText` and `parseLine`. Fields: `lineNumber` (number, 1-based physical line "
    "number), `message` (string of the form `line ${lineNumber}: ${reason}`), `name` = `'HoursParseError'`. main() "
    "prints `hours: ${error.message}` to stderr and returns 1. Six possible reasons, checked in order: (1) `line does "
    "not match \"YYYY-MM-DD HH:MM-HH:MM client description\"` — fewer than two whitespace-separated tokens; (2) "
    "`invalid date \"<token>\"` — token 1 is not a real calendar date; (3) `invalid time \"<span-token>\"` — token 2 is "
    "not `HH:MM-HH:MM` of two-digit fields; (5) `end time <endClock> is before start time <startClock>` — endMinutes < "
    "startMinutes; (6) `missing client name` — date and span present but no client token. Parsing stops at the first "
    "offending line.")
SCOPE = ("- Filters: `--client <name>` (exact, case-sensitive, whole client token), `--month <YYYY-MM>` (compared "
         "against the first 7 characters of the line's date), and both together.")
PARSE_LINE = (
    "file: freelance-hours/src/parse.js; name: parseLine; signature: function parseLine(line: string, lineNumber: "
    "number): HoursEntry | null; does: Step by step: (1) trim the line. If the trimmed form is empty or starts with "
    "`#`, return null. (4) Validate tokens[0] as a date `YYYY-MM-DD`: check that it matches `/^\\d{4}-\\d{2}-\\d{2}$/`, "
    "then verify it is a real calendar date (month 1-12, day valid for the month/year accounting for leap years). If "
    "invalid, throw `HoursParseError(lineNumber, 'invalid date \"<tokens[0]>\"')`.")
RENDER_TEXT = (
    "file: freelance-hours/src/report.js; name: renderTextReport; signature: function renderTextReport(summary: "
    "ReportSummary): string; does: Step by step: (1) if `summary.clients` is empty, return `'total ' + formatHours(0)`. "
    "(4) join all lines with `\\n`. Returns the joined string. Does NOT append a trailing newline — the caller (main in "
    "cli.js) appends `\\n`.; returns: A string with one line per client plus the total line, separated by newlines. No "
    "trailing newline. When there are no clients, the string is `'total 0.00'`.; errors: None. Pure function, no "
    "throws.")
TEXT_LAYOUT = ("DEFAULT TEXT REPORT layout: one line per client with at least one retained entry. The final line is "
               "`total ` followed by `toFixed(2)` of the total hours. The report string is written to stdout followed "
               "by one trailing newline.")
JSON_FLAG = ("FLAG `--json`: stdout carries one line of JSON `JSON.stringify({ clients, total })` plus a trailing "
             "newline, where `clients` is an object whose keys are client tokens in the same alphabetical order as the "
             "text report.")
USAGE_ERRORS = (
    "USAGE ERRORS (all: stderr, exit 1, empty stdout, message line followed by a blank line and then USAGE_TEXT): no "
    "positional file argument, or a positional that is empty or only whitespace after trimming (e.g. `hours \"   \"`) "
    "→ `hours: no input file given`; a second positional → `hours: unexpected argument \"<value>\"`; a flag outside "
    "`--client --month --json --help` → `hours: unknown option \"<as typed>\"`.")
ACCEPTANCE_STEP = (
    "step: 6; file: freelance-hours/acceptance/cli.test.js; add: Write acceptance tests using node:test that spawn the "
    "CLI as a child process. (k) `--help` exits 0, prints USAGE_TEXT to stdout and writes nothing to stderr, (l) each "
    "usage error — no argument, a whitespace-only argument, a second positional, an unknown option, `--client` with no "
    "value, `--month 2026-13`, `--json=true` — exits 1 with stdout empty and stderr holding `hours: <reason>`, one "
    "blank line, then USAGE_TEXT.")
UNKNOWN_OPTION = (
    "UNKNOWN OPTION: The user passes a flag that is not one of `--client`, `--month`, `--json`, `--help` (e.g. "
    "`--verbose`). Error message on stderr: `hours: unknown option \"<as typed>\"`, followed by a blank line and "
    "USAGE_TEXT. Exit status 1. stdout is empty.")
UNIT_TESTS = (
    "`freelance-hours/tests/cli.test.js` covers: `parseArguments` happy path (one positional, each flag individually "
    "and in combination), and each usage error's exact `message` — no file argument, a positional that is empty or "
    "only whitespace after trimming (both `hours: no input file given`), extra positional, unknown option, `--client` "
    "with no value, `--month` with no value, malformed `--month` value, and `--json=false`.")
UNIT_TEST_FILE = (
    "freelance-hours/tests/cli.test.js — node:test unit tests for the pure parts of cli.js: `parseArguments` for the "
    "happy path, each flag combination, `--help`, and each usage error's exact message — no file argument, "
    "whitespace-only positional, extra positional, unknown option, `--client` without a value, `--month` without a "
    "value, malformed `--month` value, and `--json=false`; no filesystem and no stdout involved.")
MISUSE = (
    "AC-8: usage handling. `hours --help` prints USAGE_TEXT to stdout and exits 0. Every misuse prints one message "
    "line, then a blank line, then USAGE_TEXT to stderr, exits 1 and prints nothing on stdout: no file argument at all; "
    "a file argument that is empty or only whitespace; an extra positional argument; an unknown flag; `--client` or "
    "`--month` given with no value or with a value that is only whitespace.")
NO_FILE = (
    "NO FILE ARGUMENT: The user invokes `hours` with no positional argument, or with a positional argument that is "
    "empty or only whitespace after trimming (e.g. `hours \"   \"`). Error message on stderr: `hours: no input file "
    "given`, followed by a blank line and USAGE_TEXT. Exit status 1. stdout is empty.")

FALSE_PAIRS = [
    ("client token", ("product_scope", SCOPE), ("domain_model", PARSE_ERROR)),
    ("real calendar", ("domain_model", PARSE_ERROR), ("function_contracts", PARSE_LINE)),
    ("trailing newline", ("api_and_event_contracts", JSON_FLAG), ("function_contracts", RENDER_TEXT)),
    ("trailing newline", ("interface_design", TEXT_LAYOUT), ("function_contracts", RENDER_TEXT)),
    ("second positional", ("api_and_event_contracts", USAGE_ERRORS), ("implementation_order", ACCEPTANCE_STEP)),
    ("unknown option", ("error_catalogue", UNKNOWN_OPTION), ("implementation_order", ACCEPTANCE_STEP)),
    ("file argument", ("testing", UNIT_TESTS), ("acceptance_criteria", MISUSE)),
    ("extra positional", ("acceptance_criteria", MISUSE), ("file_plan", UNIT_TEST_FILE)),
    ("file argument", ("acceptance_criteria", MISUSE), ("error_catalogue", NO_FILE)),
]


def _named(one: tuple[str, str], other: tuple[str, str]) -> set[str]:
    """The subjects the check names between two statements, each as its section holds it, both ways round."""
    mine, theirs = {one[0]: cross.claims(one[1])}, {other[0]: cross.claims(other[1])}
    return {pair[0] for pair in cross.opposite_statements(mine, theirs) + cross.opposite_statements(theirs, mine)}


@pytest.mark.parametrize("subject, one, other", FALSE_PAIRS,
                         ids=[f"{n}-{case[0].replace(' ', '-')}" for n, case in enumerate(FALSE_PAIRS)])
def test_a_case_the_specification_lists_is_not_named_against_the_product(subject, one, other):
    assert subject not in _named(one, other)


class _Spec(BaseModel):
    product_scope: str = ""
    domain_model: list[str] = []
    api_and_event_contracts: list[str] = []
    testing: list[str] = []
    acceptance_criteria: list[str] = []
    interface_design: list[str] = []
    file_plan: list[str] = []
    function_contracts: list[str] = []
    error_catalogue: list[str] = []
    implementation_order: list[str] = []


def test_the_design_review_leaves_nothing_open_on_the_measured_specification():
    found = one_design_review.contradictions(_Spec(
        product_scope=SCOPE, domain_model=[PARSE_ERROR], api_and_event_contracts=[JSON_FLAG, USAGE_ERRORS],
        testing=[UNIT_TESTS], acceptance_criteria=[MISUSE], interface_design=[TEXT_LAYOUT], file_plan=[UNIT_TEST_FILE],
        function_contracts=[PARSE_LINE, RENDER_TEXT], error_catalogue=[UNKNOWN_OPTION, NO_FILE],
        implementation_order=[ACCEPTANCE_STEP]))

    assert found == []


def test_an_error_case_ending_in_an_exit_status_is_an_outcome():
    """A command's exit status is its status code: the case is one input's, as "... Returns 404" is a route's."""
    named = _named(("error_catalogue", "NO CONFIG FILE: the user starts the tool with no config file present. Exit "
                                       "status 2."),
                   ("configuration", "Config file: settings are read from `settings.toml` at start."))

    assert "config file" not in named


# Still named: the same shapes said of the product itself.
STILL_NAMED = [
    # A name quoted as code before a dash is not a message: what follows is still said of the product.
    ("relational database",
     ("data_flows", "Persistence: `notes.json` — no relational database."),
     ("deployment", "Relational database: PostgreSQL holds every note.")),
    # A denial in what a function does, not in what one call returns.
    ("graceful shutdown",
     ("function_contracts", "file: src/server.js; name: start; does: Listens on PORT. No graceful shutdown."),
     ("deployment", "Graceful shutdown on SIGTERM: close the server, then exit 0")),
    # A list of parts, each with its own denying word.
    ("rate limiting",
     ("security_and_privacy", "No TLS, no rate limiting, no authentication."),
     ("api_and_event_contracts", "Rate limiting: 5 requests per minute per IP on /auth/login.")),
    ("rate limiting",
     ("product_scope", "The service does not implement rate limiting, search or request logging."),
     ("api_and_event_contracts", "Rate limiting: 5 requests per minute per IP on /auth/login.")),
]


@pytest.mark.parametrize("subject, one, other", STILL_NAMED,
                         ids=[f"{n}-{case[0].replace(' ', '-')}" for n, case in enumerate(STILL_NAMED)])
def test_a_denial_of_the_product_is_still_named(subject, one, other):
    assert subject in _named(one, other)
