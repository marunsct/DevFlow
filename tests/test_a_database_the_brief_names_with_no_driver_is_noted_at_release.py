"""A database the brief names and the stack chose, with no driver in any dependency file, is noted at release (LF.2134).

Measured on a medium run: the brief named PostgreSQL, the stack chose it, and the service's `requirements.txt` held no
driver for it. Nothing checked that the dependency files hold what talks to the database the brief asked for. The
release now says so as a note, read from the dependency files with the shared reader and a small table of drivers.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app import completion_verdict
from app.acceptance import junit, suite
from app.acceptance.criteria import number
from app.graph import delivery
from app.stacks import database_driver

BRIEF = "# Board\nA service over PostgreSQL.\n## Features\n- Add a record\n- Delete a record\n"
WITHOUT_A_DRIVER = "fastapi>=0.115\nsqlalchemy>=2.0\nuvicorn>=0.30\n"


def _project(root, files: dict[str, str]):
    for name, text in files.items():
        (root / "board" / name).parent.mkdir(parents=True, exist_ok=True)
        (root / "board" / name).write_text(text)
    return root


def _released(tmp_path, monkeypatch, attempts: int) -> dict:
    (tmp_path / ".project-directory").write_text("board\n")
    _project(tmp_path, {"requirements.txt": WITHOUT_A_DRIVER})
    suite.save_criteria(tmp_path, number(BRIEF))
    spec = tmp_path / "board" / "acceptance" / "board.spec.js"
    spec.parent.mkdir(parents=True)
    spec.write_text("test('[AC-1] adds', ()=>{});\ntest('[AC-2] deletes', ()=>{});\n")
    suite.lock(tmp_path)
    report = junit.Report(found=True, tests=[junit.TestResult(name="[AC-1] adds"), junit.TestResult(name="[AC-2] deletes")])
    monkeypatch.setattr(suite, "run", lambda root: suite._judged(
        root, suite.AcceptanceResult(ran=True, command="npm run test:acceptance", report=report), True))
    monkeypatch.setattr("app.graph.workflow._stop_if_cancelled", lambda run_id: None)

    return delivery.release({
        "repository": SimpleNamespace(root_path=str(tmp_path)), "document": SimpleNamespace(text=BRIEF),
        "product_intake": SimpleNamespace(product_name="Board"),
        "stack_selection": SimpleNamespace(technology_stack=SimpleNamespace(database="PostgreSQL 16")),
        "release_attempts": attempts,
    }, {"configurable": {"thread_id": "t"}}, None)


def test_the_first_release_attempt_is_held_for_it(tmp_path, monkeypatch):
    update = _released(tmp_path, monkeypatch, attempts=0)

    assert update["stage"] == "technical_lead"
    assert database_driver.NO_DRIVER in update["revision_comments"][-1]


def test_the_release_after_it_notes_a_database_the_brief_names_with_no_driver(tmp_path, monkeypatch):
    update = _released(tmp_path, monkeypatch, attempts=1)

    noted = [str(gap) for gap in update.get("completion_gaps") or [] if str(gap).startswith(database_driver.NO_DRIVER)]
    assert len(noted) == 1 and "PostgreSQL (`board/requirements.txt`)" in noted[0]
    assert not completion_verdict.is_blocking(noted[0])


def _missing(tmp_path, files, *, brief=BRIEF, database="PostgreSQL"):
    return database_driver.without_a_driver(_project(tmp_path, files), brief, database)


@pytest.mark.parametrize("files", [
    pytest.param({"requirements.txt": WITHOUT_A_DRIVER + "psycopg[binary]>=3.2\n"}, id="psycopg with extras"),
    pytest.param({"requirements.txt": WITHOUT_A_DRIVER, "acceptance/package.json": '{"dependencies": {}}',
                  "pyproject.toml": '[project]\ndependencies = ["asyncpg>=0.29"]\n'}, id="asyncpg in pyproject"),
    pytest.param({"package.json": '{"dependencies": {"hono": "^4.0.0", "pg": "^8.11.0"}}'}, id="pg for node"),
    pytest.param({"package.json": '{"dependencies": {"@prisma/client": "^5.0.0"}}'}, id="an ORM with its own engine"),
    pytest.param({"go.mod": "module board\n\nrequire github.com/jackc/pgx/v5 v5.6.0\n"}, id="pgx for go"),
])
def test_a_project_with_a_driver_is_not_named(tmp_path, files):
    assert _missing(tmp_path, files) == []


def test_a_node_project_without_one_is_named(tmp_path):
    assert _missing(tmp_path, {"package.json": '{"dependencies": {"hono": "^4.0.0"}}'}) == [
        "PostgreSQL (`board/package.json`)"]


@pytest.mark.parametrize("brief, database, files", [
    pytest.param("# Board\nRecords are kept.\n", "PostgreSQL", {"requirements.txt": WITHOUT_A_DRIVER},
                 id="the brief names no database"),
    pytest.param(BRIEF, "SQLite", {"requirements.txt": WITHOUT_A_DRIVER}, id="the stack chose another"),
    pytest.param(BRIEF, "PostgreSQL", {"requirements.txt": WITHOUT_A_DRIVER, "setup.py": "setup()\n"},
                 id="a dependency file the reader cannot read"),
])
def test_what_cannot_be_judged_is_not_named(tmp_path, brief, database, files):
    assert _missing(tmp_path, files, brief=brief, database=database) == []
