"""A unit test that shows writes made at the same moment failing is never set aside beside a green locked suite.

Measured on one run: two unit tests sent 16 creates at once and failed on a database connection used on another
thread. The locked suite sends its writes one at a time and passed, so both were set aside as "failing beside a green
suite"; the product shipped losing writes made at once. Such a test is fixed or it holds the run.
"""
from __future__ import annotations

from app import ci
from app.acceptance import concurrent_write_probe
from app.graph import unit_test_quarantine as quarantine
from app.stacks import contract, pack_named

W = ci.WHERE
SAME_THREAD = ("sqlite3.ProgrammingError: SQLite objects created in a thread can only be used in that same thread. "
               "The object was created in thread id 1 and this is thread id 2.")


def _the_unit_report(tmp_path, cases):
    """The project's unit report on disk, as the pack's runner writes it: (name, failure message or None)."""
    contract.write(tmp_path, pack_named("python-http-api"), "notes-api", "Notes")
    pack, record = contract.the_pack(tmp_path)
    report = tmp_path / str(record.get("project") or "") / pack.unit_report
    report.parent.mkdir(parents=True, exist_ok=True)
    body = "".join(
        f'<testcase classname="tests.test_main" name="{name}" file="tests/test_main.py">'
        + (f'<failure message="failed">{message}</failure>' if message is not None else "") + "</testcase>"
        for name, message in cases)
    report.write_text(f'<?xml version="1.0"?><testsuites><testsuite name="pytest">{body}</testsuite></testsuites>')


def _twice_beside_a_green_suite(tmp_path, monkeypatch):
    from app.acceptance import unstable

    monkeypatch.setenv("UNIT_TEST_QUARANTINE", "on")
    states = iter(["state-1", "state-2"])
    monkeypatch.setattr(unstable, "fingerprint", lambda root: next(states))
    return [quarantine.raised_beside_a_green_suite(tmp_path) for _ in range(2)]


def test_a_test_named_for_writes_at_once_is_raised_every_time_and_never_set_aside(tmp_path, monkeypatch):
    _the_unit_report(tmp_path, [("test_concurrent_creates_list_all", "assert 3 == 16"), ("test_health", None)])

    assert _twice_beside_a_green_suite(tmp_path, monkeypatch) == [True, True]
    assert quarantine.set_aside(tmp_path) == {}


def test_a_test_whose_failure_names_a_connection_used_on_another_thread_is_never_set_aside(tmp_path, monkeypatch):
    _the_unit_report(tmp_path, [("test_create_returns_201", SAME_THREAD), ("test_health", None)])

    assert _twice_beside_a_green_suite(tmp_path, monkeypatch) == [True, True]
    assert quarantine.set_aside(tmp_path) == {}


def test_any_other_failing_test_is_still_set_aside_on_its_second_product_state(tmp_path, monkeypatch):
    _the_unit_report(tmp_path, [("test_title_is_trimmed", "assert 'a ' == 'a'"), ("test_health", None)])

    assert _twice_beside_a_green_suite(tmp_path, monkeypatch) == [True, False]
    assert list(quarantine.set_aside(tmp_path)) == [f"tests/test_main.py{W}test_title_is_trimmed"]


def test_a_file_holding_a_test_of_writes_at_once_is_not_moved_aside_with_the_others(tmp_path, monkeypatch):
    monkeypatch.setenv("UNIT_TEST_QUARANTINE", "on")
    (tmp_path / "app" / "tests").mkdir(parents=True)
    (tmp_path / "app" / "tests" / "test_a.py").write_text("def test_one(): assert 0\ndef test_parallel_posts(): assert 0\n")
    outcomes = {f"tests/test_a.py{W}test_one": "failed", f"tests/test_a.py{W}test_parallel_posts": "failed"}

    quarantine.after_a_green_measurement(tmp_path, outcomes, "state-1", "app")
    still = quarantine.after_a_green_measurement(tmp_path, outcomes, "state-2", "app")

    assert still == [f"tests/test_a.py{W}test_parallel_posts"]
    assert (tmp_path / "app" / "tests" / "test_a.py").exists()


def test_what_shows_writes_at_once_failing_is_read_from_the_name_or_the_failure():
    shows = concurrent_write_probe.shows_writes_at_once_failing

    assert shows("NotesTest › createsManyNotesInParallel")
    assert shows("spec/notes_spec.rb › keeps writes made at once")
    assert shows("tests › test_create", "sqlite3.OperationalError: database is locked")
    assert not shows("tests › test_create", "File /usr/lib/python3.12/concurrent/futures/_base.py, line 456")
    assert not shows("tests › test_title_is_trimmed", "assert 'a ' == 'a'")
