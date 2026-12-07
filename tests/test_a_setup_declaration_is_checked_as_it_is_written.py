"""A setup declaration is checked as it is written, and read as the stage meant it.

Measured:
- One run's setup stage declared one directory for both kinds of test, learned so only after it had answered, and the
  setup was left to the agents.
- On a custom-stack baseline the setup declared `./notes-api/.venv/bin/pip install -e ./notes-api`; the proof runs
  declared commands inside `notes-api/`, the path became `notes-api/notes-api/...`, the install failed, and the setup
  was left to the agents. A folder of that name that really exists inside the project is left as written.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from app.stacks.custom_setup import read_declaration
from app.tools.repository import RepositoryToolError, write_approved_artifact

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

DECLARED = {
    "kind": "http_api",
    "install": [["npm", "install"]],
    "unit_test": ["npm", "test"],
    "unit_report": "test-results/unit.xml",
    "unit_dir": "tests/unit",
    "unit_pattern": "*.test.js",
    "acceptance_test": ["npm", "run", "test:acceptance"],
    "acceptance_report": "test-results/acceptance.xml",
    "acceptance_dir": "tests/acceptance",
    "acceptance_pattern": "*.test.js",
    "kept_files": ["tsconfig.json"],
    "smoke_files": ["tests/unit/smoke.test.js", "tests/acceptance/smoke.test.js"],
}

#: A Python service's setup naming its own project folder in its commands.
DOUBLED = {
    "kind": "http_api",
    "install": [["./notes-api/.venv/bin/pip", "install", "-e", "./notes-api"]],
    "unit_test": ["notes-api/.venv/bin/pytest", "tests", "--junitxml=reports/unit.xml"],
    "unit_report": "reports/unit.xml", "unit_dir": "tests", "unit_pattern": "test_*.py",
    "acceptance_test": [".venv/bin/pytest", "acceptance", "--junitxml=reports/acceptance.xml"],
    "acceptance_report": "reports/acceptance.xml", "acceptance_dir": "acceptance", "acceptance_pattern": "test_*.py",
    "kept_files": [], "smoke_files": ["tests/test_smoke.py", "acceptance/test_smoke.py"],
}


def _write(tmp_path, declared):
    (tmp_path / "notes-api").mkdir(exist_ok=True)
    return write_approved_artifact(tmp_path, "notes-api/stack-setup.json", json.dumps(declared))


def test_one_directory_for_both_kinds_of_test_is_refused_with_why(tmp_path):
    with pytest.raises(RepositoryToolError) as refused:
        _write(tmp_path, {**DECLARED, "acceptance_dir": "tests/unit"})

    assert "acceptance tests need a directory of their own" in str(refused.value)
    assert not (tmp_path / "notes-api" / "stack-setup.json").exists()
    assert not BANNED.search(str(refused.value))


def test_a_sound_declaration_is_written_before_the_files_it_names(tmp_path):
    _write(tmp_path, DECLARED)

    assert json.loads((tmp_path / "notes-api" / "stack-setup.json").read_text())["unit_dir"] == "tests/unit"


def test_a_test_s_id_names_the_file_it_is_in(tmp_path):
    project = tmp_path / "app"
    (project / "tests" / "unit").mkdir(parents=True)
    (project / "tests" / "unit" / "test_main.py").write_text("def test_a(): pass\n")
    (project / "acceptance").mkdir()
    (project / "acceptance" / "test_api.py").write_text("def test_b(): pass\n")
    declared = {**DECLARED, "acceptance_dir": "acceptance", "kept_files": [],
                "unit_pattern": "test_*.py", "acceptance_pattern": "test_*.py",
                "smoke_files": ["tests/unit/test_main.py::test_a", "acceptance/test_api.py::test_b"]}
    (project / "stack-setup.json").write_text(json.dumps(declared))

    found, problem = read_declaration(project)

    assert "do not exist" not in problem, problem
    assert found is not None, problem
    assert found.smoke_files == ("tests/unit/test_main.py", "acceptance/test_api.py")


def _python_project(tmp_path: Path, name: str = "notes-api") -> Path:
    root = tmp_path / name
    for path in (".venv/bin/pip", ".venv/bin/pytest", "tests/test_smoke.py", "acceptance/test_smoke.py"):
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text("")
    return root


def test_a_command_naming_its_own_project_folder_runs_inside_it(tmp_path):
    root = _python_project(tmp_path)
    (root / "stack-setup.json").write_text(json.dumps(DOUBLED))
    declared, problem = read_declaration(root)
    assert problem == ""
    assert declared.install == ((".venv/bin/pip", "install", "-e", "."),)
    assert declared.unit_test[0] == ".venv/bin/pytest"


def test_a_real_folder_of_that_name_is_kept(tmp_path):
    root = _python_project(tmp_path, "bookmarks")
    (root / "bookmarks").mkdir()
    (root / "bookmarks" / "main.py").write_text("")
    declared_text = {**DOUBLED, "install": [[".venv/bin/pip", "install", "-e", "."]],
                     "unit_test": [".venv/bin/pytest", "tests", "bookmarks/main.py"]}
    (root / "stack-setup.json").write_text(json.dumps(declared_text))
    declared, problem = read_declaration(root)
    assert problem == ""
    assert "bookmarks/main.py" in declared.unit_test
