"""The data the run's own tests wrote does not ship with the product (harness review HR2.PR.11).

20 products carried `data/` (7 with a database), one with twelve notes its suite wrote, because `DATA_DIR` defaults
to a folder the run's own tests filled.
"""
from __future__ import annotations

import os
import time

import pytest

from app.graph import delivery
from app.stacks import release_audits


def _project(tmp_path, ignored=True):
    (tmp_path / "notes" / "data").mkdir(parents=True)
    if ignored:
        (tmp_path / "notes" / ".gitignore").write_text("node_modules/\ndata/\n")
    (tmp_path / "notes" / "data" / "notes.json").write_text('[{"title": "written by a test"}]')
    return tmp_path


def test_a_data_file_written_by_a_stage_ships_without_it(tmp_path) -> None:
    root = _project(tmp_path)
    started = time.time() - 60

    assert release_audits.remove_the_run_s_own_data(root, "notes", started) == ["notes/data"]
    assert (root / "notes" / "data").is_dir() and not any((root / "notes" / "data").iterdir())


def test_seed_data_older_than_the_run_is_kept_whole(tmp_path) -> None:
    root = _project(tmp_path)
    seed = root / "notes" / "data" / "seed.json"
    seed.write_text("[]")
    old = time.time() - 3600
    os.utime(seed, (old, old))

    assert release_audits.remove_the_run_s_own_data(root, "notes", time.time() - 60) == []
    assert (root / "notes" / "data" / "notes.json").exists() and seed.exists()


def test_a_folder_git_does_not_ignore_is_the_product_s_and_kept(tmp_path) -> None:
    root = _project(tmp_path, ignored=False)
    assert release_audits.remove_the_run_s_own_data(root, "notes", time.time() - 60) == []
    assert (root / "notes" / "data" / "notes.json").exists()


def test_the_declared_data_folder_is_read_from_the_specification(tmp_path) -> None:
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "technical_specification.md").write_text(
        "## Configuration\n- variable: STORE_DIR; type: Environment Variable; default: store/; description: x\n")
    assert release_audits.data_folders(tmp_path, "notes") == ["store", "data"]


def _released(tmp_path, monkeypatch, *, measured_again_writes_data: bool) -> tuple[dict, list]:
    """A release of `notes`, whose run began an hour ago and whose suite last measured another product.

    The suite run (the product's own runner, stood in for) writes the product's data, as a real run of it does; each
    run records what the data folder held when it began."""
    import json
    from types import SimpleNamespace

    from app.acceptance import junit, suite
    from app.acceptance.criteria import number

    root = _project(tmp_path)
    marker = root / ".project-directory"
    marker.write_text("notes\n")
    began = time.time() - 3600
    os.utime(marker, (began, began))
    suite.save_criteria(root, number("# Brief\n## Features\n- Add a note\n"))
    (root / "notes" / "acceptance").mkdir()
    (root / "notes" / "acceptance" / "notes.spec.js").write_text("test('[AC-1] adds', async () => {});\n")
    suite.lock(root)
    result = root / suite.RESULT_FILE
    result.parent.mkdir(parents=True, exist_ok=True)
    result.write_text(json.dumps({"ran": True, "fingerprint": "another product", "criteria": {
        "AC-1": {"status": "passed", "tests": [{"name": "[AC-1] adds", "outcome": "passed"}]}}}))
    runs = []

    def run(repo, *args, **kwargs):
        runs.append(sorted(p.name for p in (root / "notes" / "data").iterdir()))
        if measured_again_writes_data:
            (root / "notes" / "data" / "notes.json").write_text('[{"title": "written by the suite"}]')
        return suite.AcceptanceResult(ran=True, command="npm test", report=junit.Report(found=True, tests=[
            junit.TestResult(name="[AC-1] adds")]))

    monkeypatch.setattr(suite, "run", run)
    monkeypatch.setattr("app.graph.workflow._stop_if_cancelled", lambda run_id: None)
    update = delivery.release({"repository": SimpleNamespace(root_path=str(root)),
                               "product_intake": SimpleNamespace(product_name="Notes")},
                              {"configurable": {"thread_id": "t"}}, None)
    return update, runs


def test_the_release_does_it_on_the_way_out(tmp_path, monkeypatch) -> None:
    """Before the product is measured again as it ships."""
    _, runs = _released(tmp_path, monkeypatch, measured_again_writes_data=False)

    assert len(runs) == 2 and runs[-1] == [], "measured again with the data folder already empty"
    assert not any((tmp_path / "notes" / "data").iterdir())


def test_a_database_the_run_wrote_beside_the_code_does_not_ship(tmp_path) -> None:
    """Measured (hidden 10/10): the product wrote `tasks.db` beside its code, not under its data folder, and it shipped."""
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "technical_specification.md").write_text("## File Plan\n- api/app/main.py: the service\n")
    (tmp_path / "api" / "app").mkdir(parents=True)
    (tmp_path / "api" / "app" / "main.py").write_text("x = 1\n")
    (tmp_path / "api" / "tasks.db").write_text("")
    assert release_audits.remove_the_run_s_own_data(tmp_path, "api", time.time() - 60) == ["api/tasks.db"]
    assert (tmp_path / "api" / "app" / "main.py").exists()


def test_a_database_the_file_plan_lists_stays(tmp_path) -> None:
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "technical_specification.md").write_text("## File Plan\n- api/seed.db: the records it ships with\n")
    (tmp_path / "api").mkdir()
    (tmp_path / "api" / "seed.db").write_text("")
    assert release_audits.remove_the_run_s_own_data(tmp_path, "api", time.time() - 60) == []


def test_the_release_clears_the_data_again_after_measuring_again(tmp_path, monkeypatch) -> None:
    _, runs = _released(tmp_path, monkeypatch, measured_again_writes_data=True)

    assert runs, "measured again"
    assert not any((tmp_path / "notes" / "data").iterdir())


def test_a_database_the_tests_wrote_does_not_ship_though_the_plan_names_one_like_it(tmp_path) -> None:
    """Measured (hidden 10/10, handoff 0.875): the plan named the product's runtime `tasks.db`, and the suite's own
    `acceptance/.test-data/tasks.db` shipped because a file of that name was planned."""
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "technical_specification.md").write_text(
        "## File Plan\n- api/config.py: db_path is os.path.join(data_dir, 'tasks.db')\n")
    (tmp_path / "api" / "acceptance" / ".test-data").mkdir(parents=True)
    (tmp_path / "api" / "acceptance" / ".test-data" / "tasks.db").write_text("")
    (tmp_path / "api" / "tasks.db").write_text("")
    removed = release_audits.remove_the_run_s_own_data(tmp_path, "api", time.time() - 60)
    assert removed == ["api/acceptance/.test-data/tasks.db"]
    assert (tmp_path / "api" / "tasks.db").exists()


def _planned(tmp_path, plan: str):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "technical_specification.md").write_text("## File Plan\n" + plan)
    return tmp_path


def test_a_database_a_debugging_command_wrote_beside_the_planned_one_does_not_ship(tmp_path):
    """Measured (hidden 8/8, handoff 0.875): a builder's debugging command opened the database module on
    `./test-debug-data`, and `test-debug-data/bookmarks.db` shipped because the plan names `DATA_DIR/bookmarks.db`."""
    root = _planned(tmp_path, "- bookmarks/src/db.js: opens a connection to DATA_DIR/bookmarks.db\n")
    (root / "bookmarks" / "test-debug-data").mkdir(parents=True)
    (root / "bookmarks" / "test-debug-data" / "bookmarks.db").write_text("")

    assert release_audits.remove_the_run_s_own_data(root, "bookmarks", time.time() - 60) == [
        "bookmarks/test-debug-data/bookmarks.db"]
    assert not (root / "bookmarks" / "test-debug-data").exists(), "the folder made for it goes too"


@pytest.mark.parametrize(("plan", "where"), [
    ("- bookmarks/seed/bookmarks.db: the records it ships with\n", "seed"),
    ("- bookmarks/src/db.js: opens <DATA_DIR>/bookmarks.db\n", "data"),
])
def test_a_database_lying_where_the_plan_places_it_stays(tmp_path, plan, where):
    root = _planned(tmp_path, plan)
    (root / "bookmarks" / where).mkdir(parents=True)
    (root / "bookmarks" / where / "bookmarks.db").write_text("")

    assert release_audits.remove_the_run_s_own_data(root, "bookmarks", time.time() - 60) == []
    assert (root / "bookmarks" / where / "bookmarks.db").exists()


def test_a_constant_naming_the_data_folder_s_database_does_not_keep_one_left_at_the_top(tmp_path):
    """Measured (hidden 10/10, handoff 0.875): the plan's entry for the storage module named its constant
    `"workshops.db"`, the specification put the database under `<DATA_DIR>`, and a test's leftover shipped."""
    root = _planned(tmp_path, '- api/db.py: `DATABASE_FILENAME = "workshops.db"`\n\n'
                              "## Data Model\nTables live in `<DATA_DIR>/workshops.db`.\n")
    (root / "api").mkdir()
    (root / "api" / "workshops.db").write_text("")

    assert release_audits.remove_the_run_s_own_data(root, "api", time.time() - 60) == ["api/workshops.db"]


def test_a_seed_the_plan_lists_as_a_file_stays_though_a_copy_lives_under_the_data_folder(tmp_path):
    root = _planned(tmp_path, "- `seed.db`: the records it ships with, copied to `DATA_DIR/seed.db` at first start\n")
    (root / "api").mkdir()
    (root / "api" / "seed.db").write_text("")

    assert release_audits.remove_the_run_s_own_data(root, "api", time.time() - 60) == []
