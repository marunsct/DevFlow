"""Hidden acceptance tests for the hours-cli benchmark (held out), written from brief.md's prose alone.

The brief gives the command (`hours <file>`), the options `--client`, `--month` and `--json`, and the line format by
example; `conftest.py` finds the program and reads its report in any of the usual shapes. The hours in the data are
whole quarters, so no rounding the brief leaves open changes what is checked.
"""

import json

from conftest import (ALL, DECEMBER, LOG, NOVEMBER, a_stack_trace, clients_of, hours_of, names_the_line, report_json,
                      run, shows, total_of, write)


def _close(found, expected) -> bool:
    return found is not None and abs(found - expected) < 0.01


def test_the_report_names_each_client_with_its_hours_and_the_total(tmp_path):
    done = run(write(tmp_path, LOG), cwd=tmp_path)
    assert done.returncode == 0, (done.stderr + done.stdout)[-800:]
    try:
        parsed = json.loads(done.stdout)
    except ValueError:
        parsed = None
    assert not isinstance(parsed, (dict, list)), "the default report is JSON, not one to read"
    for client, hours in ALL.items():
        assert client in done.stdout and shows(done.stdout, hours), (client, done.stdout)
    assert shows(done.stdout, 10.5), done.stdout


def test_json_gives_the_hours_of_each_client(tmp_path):
    doc = report_json(tmp_path, LOG)
    found = clients_of(doc)
    assert set(found) == set(ALL), doc
    assert all(_close(found[client], hours) for client, hours in ALL.items()), found


def test_json_gives_the_total(tmp_path):
    doc = report_json(tmp_path, LOG)
    assert _close(total_of(doc), 10.5), doc


def test_notes_and_empty_lines_are_skipped(tmp_path):
    log = ("# 2026-11-06 09:00-17:00 acme a day I did not bill\n\n"
           "2026-11-07 09:00-10:30 acme logo drafts\n\n\n#\n# end of the week\n")
    doc = report_json(tmp_path, log)
    assert _close(hours_of(doc, "acme"), 1.5), doc
    assert _close(total_of(doc), 1.5), doc


def test_the_client_option_counts_only_that_client(tmp_path):
    doc = report_json(tmp_path, LOG, "--client", "acme")
    assert _close(hours_of(doc, "acme"), ALL["acme"]), doc
    assert hours_of(doc, "birchwood") == 0 and hours_of(doc, "cobalt") == 0, doc


def test_the_month_option_counts_only_that_month(tmp_path):
    doc = report_json(tmp_path, LOG, "--month", "2026-11")
    assert all(_close(hours_of(doc, client), hours) for client, hours in NOVEMBER.items()), doc
    assert hours_of(doc, "cobalt") == 0, doc
    doc = report_json(tmp_path, LOG, "--month", "2026-12")
    assert all(_close(hours_of(doc, client), hours) for client, hours in DECEMBER.items()), doc
    assert hours_of(doc, "birchwood") == 0, doc


def test_the_client_and_month_options_work_together(tmp_path):
    doc = report_json(tmp_path, LOG, "--client", "acme", "--month", "2026-12")
    assert _close(hours_of(doc, "acme"), 3.0), doc
    assert hours_of(doc, "birchwood") == 0 and hours_of(doc, "cobalt") == 0, doc


def test_a_wrong_line_is_named_by_its_number_and_stops_with_an_error(tmp_path):
    good = "2026-11-03 09:15-11:45 acme logo drafts\n2026-11-03 13:00-14:30 birchwood call about the menu\n"
    for wrong in ("2026-11-04 09:00-25:00 acme late night", "2026-11-04 11:00-10:00 acme backwards",
                  "2026-11-04 09:00-10:00"):
        done = run(write(tmp_path, good + wrong + "\n2026-11-05 08:30-09:00 birchwood menu proofs\n"), cwd=tmp_path)
        said = done.stderr + done.stdout
        assert done.returncode != 0, f"{wrong!r} was accepted: {said[-300:]}"
        assert names_the_line(said, 3), f"{wrong!r}: {said[-300:]}"
        assert not a_stack_trace(said), said[-800:]


def test_a_missing_file_is_a_short_error_and_a_failing_exit(tmp_path):
    done = run(str(tmp_path / "nope.txt"), cwd=tmp_path)
    said = done.stderr + done.stdout
    assert done.returncode != 0
    assert said.strip(), "no message"
    assert not a_stack_trace(said), said[-800:]
