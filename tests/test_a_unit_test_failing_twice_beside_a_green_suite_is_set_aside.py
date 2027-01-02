"""A unit test of the product's own that fails in two product states beside a green locked suite is set aside, not raised.

Deep review 2026-11-18, item B6: the model writes the unit tests after the code, so they mirror it; fixers chased the
ones that disagreed with the locked suite, were reverted for breaking them, and "own unit tests still fail and ship
failing" was a gap in 28 of the last 150 runs. A set-aside test is recorded and named at release; its file moves
aside only when every test in it failed, so no passing test leaves the run, and nothing is deleted.

A unit test that shows writes made at the same moment failing is never set aside. Measured on one run: two unit tests
sent 16 creates at once and failed on a database connection used on another thread; the locked suite sends its writes
one at a time and passed, so both were set aside, and the product shipped losing writes made at once.
"""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from app import ci, completion_verdict
from app.acceptance import concurrent_write_probe, junit, suite
from app.acceptance.criteria import number
from app.graph import delivery
from app.graph import unit_test_quarantine as quarantine
from app.stacks import contract, pack_named

W = ci.WHERE


def _project(tmp_path):
    (tmp_path / "app" / "tests").mkdir(parents=True)
    (tmp_path / "app" / "tests" / "test_a.py").write_text("def test_one(): assert 1 == 2\ndef test_two(): assert 0\n")
    (tmp_path / "app" / "tests" / "test_b.py").write_text("def test_ok(): pass\ndef test_bad(): assert 0\n")
    return {f"tests/test_a.py{W}test_one": "failed", f"tests/test_a.py{W}test_two": "failed",
            f"tests/test_b.py{W}test_ok": "passed", f"tests/test_b.py{W}test_bad": "failed"}


def test_a_test_failing_in_one_product_state_is_still_raised_however_often_it_is_measured(tmp_path, monkeypatch):
    monkeypatch.setenv("UNIT_TEST_QUARANTINE", "on")
    outcomes = _project(tmp_path)

    first = quarantine.after_a_green_measurement(tmp_path, outcomes, "state-1", "app")
    again = quarantine.after_a_green_measurement(tmp_path, outcomes, "state-1", "app")

    assert first == again == sorted(k for k, o in outcomes.items() if o == "failed")
    assert quarantine.set_aside(tmp_path) == {}


def test_a_second_product_state_sets_it_aside_and_moves_only_a_file_with_no_passing_test(tmp_path, monkeypatch):
    monkeypatch.setenv("UNIT_TEST_QUARANTINE", "on")
    outcomes = _project(tmp_path)
    quarantine.after_a_green_measurement(tmp_path, outcomes, "state-1", "app")

    still = quarantine.after_a_green_measurement(tmp_path, outcomes, "state-2", "app")

    assert still == []
    aside = quarantine.set_aside(tmp_path)
    assert set(aside) == {f"tests/test_a.py{W}test_one", f"tests/test_a.py{W}test_two", f"tests/test_b.py{W}test_bad"}
    assert not (tmp_path / "app" / "tests" / "test_a.py").exists()
    assert (tmp_path / quarantine.FOLDER / "app" / "tests" / "test_a.py").read_text().startswith("def test_one")
    assert (tmp_path / "app" / "tests" / "test_b.py").exists(), "a file holding a passing test stays in the run"
    assert f"tests/test_b.py{W}test_ok" not in aside


def test_off_nothing_is_counted_or_moved(tmp_path, monkeypatch):
    monkeypatch.setenv("UNIT_TEST_QUARANTINE", "off")
    outcomes = _project(tmp_path)

    assert quarantine.after_a_green_measurement(tmp_path, outcomes, "state-1", "app") is None
    assert quarantine.after_a_green_measurement(tmp_path, outcomes, "state-2", "app") is None
    assert (tmp_path / "app" / "tests" / "test_a.py").exists()


def _released(tmp_path, monkeypatch, failing_units):
    monkeypatch.setattr("app.graph.workflow._stop_if_cancelled", lambda run_id: None)
    (tmp_path / ".project-directory").write_text("notes\n")
    suite.save_criteria(tmp_path, number("# Brief\n## Features\n- Add a note\n"))
    spec = tmp_path / "notes" / "acceptance" / "notes.spec.js"
    spec.parent.mkdir(parents=True)
    spec.write_text("test('[AC-1] adds', ()=>{});\n")
    suite.lock(tmp_path)
    report = junit.Report(found=True, tests=[junit.TestResult(name="[AC-1] adds")])
    monkeypatch.setattr(suite, "run", lambda root: suite._judged(
        root, suite.AcceptanceResult(ran=True, command="npm test", report=report), True))
    # The unit run in the sandbox: what it found failing is given here.
    monkeypatch.setattr(ci, "unit_failures", lambda root, runner=None: list(failing_units))
    return delivery.release({"repository": SimpleNamespace(root_path=str(tmp_path)),
                             "product_intake": SimpleNamespace(product_name="Notes")},
                            {"configurable": {"thread_id": "t"}}, None)


def test_the_release_is_not_held_by_a_test_set_aside_and_names_it_as_a_note(tmp_path, monkeypatch):
    monkeypatch.setenv("UNIT_TEST_QUARANTINE", "on")
    bad = f"tests/test_b.py{W}test_bad"
    (tmp_path / ".harness").mkdir()
    (tmp_path / quarantine.STORE).write_text(json.dumps({"seen": {}, "set_aside": {
        bad: {"why": quarantine.WHY, "file": "app/tests/test_b.py", "moved_to": ""}}}))

    update = _released(tmp_path, monkeypatch, [bad])

    assert update.get("stage") != "technical_lead", "held back for a test set aside"
    gaps = [str(g) for g in update.get("completion_gaps") or []]
    named = [g for g in gaps if quarantine.SET_ASIDE in g]
    assert named and bad in named[0] and "locked acceptance suite passed in full" in named[0]
    assert not any(completion_verdict.is_blocking(g) for g in named)


def test_the_release_does_not_name_a_set_aside_test_that_passes_in_its_own_unit_run(tmp_path, monkeypatch):
    """Measured on three delivered products: tests set aside early and fixed later were still listed at release."""
    monkeypatch.setenv("UNIT_TEST_QUARANTINE", "on")
    monkeypatch.setenv("MEASURE_ONCE", "on")
    fixed = f"tests/test_b.py{W}test_fixed"
    (tmp_path / ".harness").mkdir()
    (tmp_path / quarantine.STORE).write_text(json.dumps({"seen": {}, "set_aside": {
        fixed: {"why": quarantine.WHY, "file": "app/tests/test_b.py", "moved_to": ""}}}))
    monkeypatch.setattr(ci, "the_unit_run_kept", lambda root, command: {"unit": {fixed: "passed"}, "found": True})

    update = _released(tmp_path, monkeypatch, [])

    assert not [g for g in update.get("completion_gaps") or [] if quarantine.SET_ASIDE in str(g)]


def test_a_green_round_raises_the_unit_run_until_every_failing_test_is_set_aside(tmp_path, monkeypatch):
    from app.acceptance import unstable

    monkeypatch.setenv("UNIT_TEST_QUARANTINE", "on")
    outcomes = _project(tmp_path)
    # The runner's report as the sandbox wrote it, and the product state the repository holds.
    monkeypatch.setattr(ci, "unit_outcomes_in_the_pack_s_report", lambda root: (outcomes, True))
    states = iter(["state-1", "state-2"])
    monkeypatch.setattr(unstable, "fingerprint", lambda root: next(states))

    assert quarantine.raised_beside_a_green_suite(tmp_path) is True
    assert quarantine.raised_beside_a_green_suite(tmp_path) is False


# --- a test of writes made at once is never set aside ----------------------------------------------------------------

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


@pytest.mark.parametrize("name, failure", [
    ("test_concurrent_creates_list_all", "assert 3 == 16"),  # named for writes at once
    ("test_create_returns_201", SAME_THREAD),  # its failure names a connection used on another thread
], ids=["named-for-writes-at-once", "connection-on-another-thread"])
def test_a_test_of_writes_at_once_is_raised_every_time_and_never_set_aside(tmp_path, monkeypatch, name, failure):
    _the_unit_report(tmp_path, [(name, failure), ("test_health", None)])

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
