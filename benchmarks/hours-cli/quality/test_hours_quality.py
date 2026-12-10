"""Quality tests for the hours-cli benchmark (held out): the brief held to its edges, scored apart from the hidden
tests. The program is found and its report read as for the hidden tests (`conftest.py`)."""

from conftest import a_stack_trace, hours_of, names_the_line, report_json, run, total_of, write


def test_a_line_number_counts_the_notes_and_empty_lines_above_it(tmp_path):
    log = "# week 45\n\n2026-11-03 09:15-11:45 acme logo drafts\n# lunch\n\n2026-11-03 14:00-13:00 acme backwards\n"
    done = run(write(tmp_path, log), cwd=tmp_path)
    said = done.stderr + done.stdout
    assert done.returncode != 0 and names_the_line(said, 6), said[-300:]


def test_minutes_add_up_without_drifting(tmp_path):
    log = "".join(f"2026-11-10 {m // 60:02d}:{m % 60:02d}-{(m + 5) // 60:02d}:{(m + 5) % 60:02d} acme check-in\n"
                  for m in range(9 * 60, 10 * 60, 5))
    log += "2026-11-10 10:05-10:50 acme proofs\n"
    doc = report_json(tmp_path, log)
    assert abs(hours_of(doc, "acme") - 1.75) < 0.001, doc


def test_a_file_saved_with_windows_line_endings_reads_the_same(tmp_path):
    log = b"# notes\r\n2026-11-03 09:15-11:45 acme logo drafts\r\n\r\n2026-11-04 10:00-11:00 birchwood call\r\n"
    doc = report_json(tmp_path, log)
    assert abs(hours_of(doc, "acme") - 2.5) < 0.01 and abs(hours_of(doc, "birchwood") - 1.0) < 0.01, doc


def test_a_day_that_does_not_exist_is_a_wrong_line(tmp_path):
    log = "2026-11-03 09:15-11:45 acme logo drafts\n2026-02-30 09:00-10:00 acme no such day\n"
    done = run(write(tmp_path, log), cwd=tmp_path)
    said = done.stderr + done.stdout
    assert done.returncode != 0 and names_the_line(said, 2), said[-300:]
    assert not a_stack_trace(said), said[-800:]


def test_a_file_of_notes_only_is_no_hours_and_no_error(tmp_path):
    doc = report_json(tmp_path, "# nothing billed this week\n\n# holiday\n")
    assert total_of(doc) in (None, 0), doc
    assert hours_of(doc, "acme") == 0


def test_a_month_that_is_not_a_month_is_a_short_error(tmp_path):
    done = run(write(tmp_path, "2026-11-03 09:15-11:45 acme logo drafts\n"), "--month", "november", cwd=tmp_path)
    said = done.stderr + done.stdout
    assert done.returncode != 0, said[-300:]
    assert said.strip() and not a_stack_trace(said), said[-800:]
