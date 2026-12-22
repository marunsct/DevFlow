"""Capability tests for hours-cli (combined plan 2026-12-22, item 6), written from brief.md alone.

Each test holds one rule the brief states in one sentence that the hidden and quality sets do not check; it quotes
that sentence. The program is found and its report read as for the hidden tests (`conftest.py`, unchanged); every
stretch is a whole number of minutes and every hours checked a quarter, so no open rounding changes what is checked.
Proven both ways by `scripts/bench/check_added_tests.py hours-cli` (`capability-breaks.json`).
"""

import json

from conftest import LOG, a_stack_trace, clients_of, hours_of, names_the_line, report_json, run, shows, total_of, write


def _close(found, expected) -> bool:
    return found is not None and abs(found - expected) < 0.01


def test_every_impossible_time_is_a_wrong_line(tmp_path):
    """The hidden set refuses an end hour of 25; a check of the end's hour alone takes the rest.

    Brief: "If a line is wrong, like a time of 25:00, an end before the start or no client, don't guess: tell me the
    line number and stop with an error"
    """
    good = "2026-11-03 09:15-11:45 acme logo drafts\n# a note\n"
    for wrong in ("2026-11-04 25:00-26:00 acme start past the day", "2026-11-04 09:60-10:30 acme sixty minutes",
                  "2026-11-04 10:00-10:75 acme seventy-five minutes", "2026-11-04 09:00-23:99 acme late"):
        done = run(write(tmp_path, good + wrong + "\n2026-11-05 08:30-09:00 acme proofs\n"), cwd=tmp_path)
        said = done.stderr + done.stdout
        assert done.returncode != 0, f"{wrong!r} was accepted: {said[-300:]}"
        assert names_the_line(said, 3), f"{wrong!r}: {said[-300:]}"
        assert not a_stack_trace(said), said[-800:]


def test_a_wrong_line_gives_no_report(tmp_path):
    """A program that reports the good lines and then complains has guessed the totals.

    Brief: "don't guess: tell me the line number and stop with an error"
    """
    log = LOG + "2026-12-03 11:00-10:00 cobalt backwards\n"
    done = run(write(tmp_path, log), "--json", cwd=tmp_path)
    assert done.returncode != 0, done.stdout[-300:]
    try:
        doc = json.loads(done.stdout)
    except ValueError:
        doc = None
    assert not clients_of(doc) and total_of(doc) is None, done.stdout[-500:]


def test_the_client_option_matches_the_client_not_other_words(tmp_path):
    """A filter on the line's text, or on names starting the same, counts the others.

    Brief: "With `--client acme` it should only count that client"
    """
    log = ("2026-11-03 09:00-10:30 acme logo drafts\n"
           "2026-11-03 11:00-13:00 acmeco brand book\n"
           "2026-11-04 09:00-10:00 birchwood call with acme about a joint menu\n"
           "2026-11-04 14:00-14:45 acme colour changes\n")
    doc = report_json(tmp_path, log, "--client", "acme")
    assert _close(hours_of(doc, "acme"), 2.25), doc
    assert _close(total_of(doc), 2.25), doc


def test_the_month_option_matches_the_year_too(tmp_path):
    """A filter on the month's number, or on the text anywhere in the line, counts other years and other months.

    Brief: "and with `--month 2026-11` only that month"
    """
    log = ("2025-11-03 09:00-12:00 acme last year's logo\n"
           "2026-11-03 09:00-10:30 acme logo drafts\n"
           "2026-12-01 09:00-10:00 acme invoice for 2026-11 work\n"
           "2026-11-20 13:00-13:45 acme proofs\n")
    doc = report_json(tmp_path, log, "--month", "2026-11")
    assert _close(hours_of(doc, "acme"), 2.25), doc
    assert _close(total_of(doc), 2.25), doc


def test_the_total_counts_only_what_the_options_let_through(tmp_path):
    """The hidden set checks each client's hours under the options, not the total beside them.

    Brief: "With `--client acme` it should only count that client, and with `--month 2026-11` only that month; both at
    once should work too."
    """
    assert _close(total_of(report_json(tmp_path, LOG, "--client", "birchwood")), 2.0)
    assert _close(total_of(report_json(tmp_path, LOG, "--month", "2026-12")), 4.75)
    assert _close(total_of(report_json(tmp_path, LOG, "--client", "acme", "--month", "2026-11")), 3.75)


def test_the_readable_report_gives_the_same_numbers_as_the_json(tmp_path):
    """The hidden set checks the options in the JSON only.

    Brief: "By default it prints a short report I can read; with `--json` it prints the same numbers as JSON"
    """
    done = run(write(tmp_path, LOG), "--month", "2026-12", cwd=tmp_path)
    assert done.returncode == 0, (done.stderr + done.stdout)[-800:]
    assert "acme" in done.stdout and shows(done.stdout, 3.0) and shows(done.stdout, 1.75), done.stdout
    assert shows(done.stdout, 4.75), done.stdout
    assert not shows(done.stdout, 6.75) and not shows(done.stdout, 10.5), done.stdout


def test_a_hash_inside_a_line_does_not_make_it_a_note(tmp_path):
    """Only a line starting with # is a note; one naming issue #12 in its words is a stretch of work.

    Brief: "Empty lines and lines starting with # are notes to myself and should be skipped."
    """
    log = "# week 45\n2026-11-03 09:00-10:30 acme fixed issue #12 on the site\n2026-11-04 10:00-11:00 acme call\n"
    doc = report_json(tmp_path, log)
    assert _close(hours_of(doc, "acme"), 2.5), doc


def test_a_line_of_spaces_is_an_empty_line(tmp_path):
    """A line holding only spaces or a tab looks empty in the file and is skipped as one.

    Brief: "Empty lines and lines starting with # are notes to myself and should be skipped."
    """
    log = "2026-11-03 09:00-10:30 acme logo drafts\n   \n\t\n2026-11-04 10:00-11:00 acme call\n  \t \n"
    doc = report_json(tmp_path, log)
    assert _close(hours_of(doc, "acme"), 2.5), doc
