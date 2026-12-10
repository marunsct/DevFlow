"""How a service starts is proven by the harness's own start; a library or a command is never started.

Fable deep review 2026-12-10, B4. Every benchmark brief has the interface line "The project directory has a `start.sh`
that starts the service on 127.0.0.1 at the port in the `PORT` environment variable, keeping its data under the
directory in the `DATA_DIR` environment variable", and it becomes a criterion. Measured on three runs: a locked test of
it could not pass, or no test was allowed to run the file, and the criterion shipped "deferred, unproven by the suite"
- a cut - on products that passed every hidden test. The harness itself starts the product that way at every green
suite run. And a library run whose setup was replayed from a service run started that service's `start.sh` to the
time limit at every green suite run (9 starts, 3 minutes), where its sibling on the library pack started nothing.
"""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from app import completion_verdict
from app.acceptance import junit, start_output, suite
from app.acceptance.criteria import is_about_how_it_starts, number
from app.graph import delivery
from app.stacks import contract, pack_named

#: The interface line every benchmark brief carries, as a criterion.
START_LINE = ("The project directory has a `start.sh` that starts the service on 127.0.0.1 at the port in the `PORT` "
              "environment variable, keeping its data under the directory in the `DATA_DIR` environment variable")


@pytest.mark.parametrize(("text", "about_the_start"), [
    (START_LINE, True),
    ("The service listens on the port given in PORT", True),
    ("Running `start.sh` twice on one DATA_DIR keeps the notes: data survives a restart", False),
    ("Notes persist across restarts of the service", False),
    ("Creating a note answers 201 with its id", False),
    ("The report lists the port and the host it was given", False),  # the word, not the variable
])
def test_a_criterion_about_how_the_product_starts_is_told_apart(text: str, about_the_start: bool) -> None:
    assert is_about_how_it_starts(text) is about_the_start


def _a_service(root: Path, pack: str = "python-http-api", **record: str) -> Path:
    (root / ".project-directory").write_text("notes\n")
    project = root / "notes"
    project.mkdir()
    (project / "start.sh").write_text("exec python -m notes\n")
    contract.write(root, pack_named(pack), "notes", "Notes", extra=record or None)
    return project


def _measured(root: Path, *, passed: int = 4, failed: int = 0, problem: str = "") -> None:
    path = root / suite.RESULT_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"ran": True, "passed": passed, "failed": failed, "problem": problem, "criteria": {}}))


@pytest.fixture
def locked(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(suite, "is_locked", lambda root: True)


def test_a_green_suite_on_a_started_service_proves_its_start(tmp_path: Path, locked: None) -> None:
    _a_service(tmp_path)
    _measured(tmp_path)

    proof = start_output.what_proves_the_start(tmp_path)

    assert "sh start.sh" in proof and "PORT" in proof and "DATA_DIR" in proof


@pytest.mark.parametrize("measured", [
    {"failed": 1},
    {"passed": 0},
    {"problem": "The product did not start through its own start command"},
], ids=["a test failed", "nothing passed", "its own start stopped"])
def test_a_suite_that_did_not_reach_the_started_product_proves_nothing(
    tmp_path: Path, locked: None, measured: dict,
) -> None:
    _a_service(tmp_path)
    _measured(tmp_path, **measured)

    assert start_output.what_proves_the_start(tmp_path) == ""


def test_a_library_whose_setup_declared_a_service_is_never_started(tmp_path: Path) -> None:
    """The run's own kind is recorded beside a proven setup; the measured library had a service's `start.sh`."""
    _a_service(tmp_path, product_kind="library")

    assert start_output.command_for(tmp_path) is None


def test_a_service_is_still_started(tmp_path: Path) -> None:
    _a_service(tmp_path, product_kind="http_api")

    assert start_output.command_for(tmp_path) == (["sh", "start.sh"], "notes")


def test_a_proven_setup_records_the_run_s_own_kind(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A setup replayed from a service run declares a service; the run's stack says it is a library."""
    from app.stacks import custom_setup

    monkeypatch.setenv("PROVEN_SETUP_LIBRARY", str(tmp_path / "library"))
    project = tmp_path / "textkit"
    for name in ("pytest.ini", "tests/test_smoke.py", "acceptance/test_smoke.py"):
        (project / name).parent.mkdir(parents=True, exist_ok=True)
        (project / name).write_text("# smoke\n")
    (project / "start.sh").write_text("exec python -m service\n")
    (project / custom_setup.DECLARATION_FILE).write_text(json.dumps({
        "kind": "http_api", "install": [["pip", "install", "-e", "."]],
        "unit_test": ["pytest", "tests"], "unit_report": "unit.xml", "unit_dir": "tests", "unit_pattern": "test_*.py",
        "acceptance_test": ["pytest", "acceptance"], "acceptance_report": "acceptance.xml",
        "acceptance_dir": "acceptance", "acceptance_pattern": "test_*.py", "kept_files": ["pytest.ini"],
        "smoke_files": ["tests/test_smoke.py", "acceptance/test_smoke.py"], "guide": "g", "acceptance_guide": "a",
    }))
    passed = "<testsuites><testcase name='smoke'/></testsuites>"

    def run(argv, category, working_directory):
        if category == "test":
            report = "unit.xml" if "tests" in argv else "acceptance.xml"
            (tmp_path / working_directory / report).write_text(passed)
        return {"returncode": "0"}

    from setup_runners import reporting_failures

    stack = SimpleNamespace(language="Python", framework="", frontend_framework="", database="",
                            testing_framework="pytest", product_kind="library")
    result = custom_setup.prove(tmp_path, "textkit", stack, brief="A text library", run=reporting_failures(run, tmp_path))

    assert result.ok, result.problem
    assert start_output.command_for(tmp_path) is None


def _deferred_at_release(root: Path, failed: bool = False) -> tuple[str, str]:
    """A locked suite of two criteria, the start line deferred, measured by a release run; (its id, the other's)."""
    project = root / "notes"
    suite.save_criteria(root, number(f"# Brief\n## Features\n- Add a note\n- {START_LINE}\n- Delete a note\n"))
    spec = project / "acceptance" / "test_notes.py"
    spec.parent.mkdir(parents=True)
    spec.write_text("def test_ac1_adds():\n    pass\n")
    suite.lock(root)
    start = next(c.id for c in suite.criteria(root) if "start.sh" in c.text)
    other = next(c.id for c in suite.criteria(root) if "Delete" in c.text)
    suite.defer(root, {start: "no test may read or run start.sh", other: "its test could not pass"})
    tests = [junit.TestResult(name="[AC-1] adds", outcome="failed" if failed else "passed", message="no")]
    suite._judged(root, suite.AcceptanceResult(
        ran=True, command="pytest acceptance", report=junit.Report(found=True, tests=tests)), True)
    return start, other


def test_a_deferred_start_criterion_ships_proven_by_the_harness_s_start_not_cut(tmp_path: Path) -> None:
    _a_service(tmp_path)
    start, other = _deferred_at_release(tmp_path)

    lines = delivery.what_the_deferred_criteria_ship_as(tmp_path)

    proven = [line for line in lines if line.startswith(f"{start} is proven by the harness's own start")]
    assert proven, lines
    assert completion_verdict.verdict(proven) == completion_verdict.DELIVERED
    assert not any(line.startswith(f"{start} ships deferred") for line in lines)
    # Another deferred criterion is still a cut.
    assert any(line.startswith(f"{other} ships deferred, unproven by the suite") for line in lines)


def test_a_deferred_start_criterion_on_a_red_suite_is_still_a_cut(tmp_path: Path) -> None:
    _a_service(tmp_path)
    start, _ = _deferred_at_release(tmp_path, failed=True)

    assert any(line.startswith(f"{start} ships deferred, unproven by the suite")
               for line in delivery.what_the_deferred_criteria_ship_as(tmp_path))
