"""The release's unit run that collected no test, while the product's unit tests exist, is a failing unit run.

Measured on one full-stack release: the unit command exited as a pass with a report holding no test, while the page's
test file sat where its runner does not look. The test round refused such a run (LF.1263), but the release read "no
test failing", wrote only the note "ships no unit tests", and the product shipped as delivered.
"""
from __future__ import annotations

from pathlib import Path

from app import ci
from app.stacks import contract, pack_named
from app.tools.repository import PROJECT_MARKER

_A_UNIT_TEST = "from notes_app.main import app\n\n\ndef test_it_starts():\n    assert app\n"


def _workspace(tmp_path: Path) -> Path:
    pack = pack_named("fullstack-react-fastapi")
    for relative, content in pack.render("notes-app", "Notes", "notes_app").items():
        target = tmp_path / "notes-app" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    contract.write(tmp_path, pack, "notes-app", "Notes", "notes_app")
    (tmp_path / PROJECT_MARKER).write_text("notes-app\n", encoding="utf-8")
    return tmp_path


def _collects_nothing(root: Path):
    def run(argv, category, project):
        report = root / "notes-app" / "test-results" / "unit.xml"
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text('<?xml version="1.0" encoding="UTF-8"?>\n<testsuites>\n\n</testsuites>\n')
        return {"returncode": 0, "stdout": "No test files found, exiting with code 0\n\nno tests ran in 0.01s\n"}

    return run


def test_unit_test_files_the_runner_never_collected_fail_the_release_s_unit_run(tmp_path):
    root = _workspace(tmp_path)
    (root / "notes-app/notes_app/tests").mkdir(parents=True)
    (root / "notes-app/notes_app/tests/test_auth.py").write_text(_A_UNIT_TEST, encoding="utf-8")

    failing = ci.unit_failures(root, _collects_nothing(root))

    assert len(failing) == 1 and "collected none" in failing[0]


def test_a_product_with_no_unit_test_ordered_has_no_failing_unit_run(tmp_path):
    root = _workspace(tmp_path)

    assert ci.unit_failures(root, _collects_nothing(root)) == []
