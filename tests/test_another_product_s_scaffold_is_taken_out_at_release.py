"""Another product's scaffold is taken out of a library or a command-line tool at release.

Measured on one library run that passed every hidden test and was counted clean: a service's proven setup had been
replayed into it, and it shipped the service's package, a `start.sh` that ran it, an empty package named after the
project and a `requirements.txt` pinning a dependency the library never imports. Every later stage stepped round
them, as the setup's files are the harness's.
"""
from __future__ import annotations

import json
from pathlib import Path

from app.completion_verdict import is_blocking
from app.stacks import stray_scaffold

_START = '#!/bin/bash\ncd "$(dirname "$0")"\nexec .venv/bin/python -m tasks_api.main\n'
_CONFTEST = 'import subprocess\nCOMMAND = ["uvicorn", "tasks_api.main:app"]\n'
_BRIEF = "A small Python library of text helpers for other programs to import, used as `import textkit`."


def _workspace(root: Path, setup_kind: str = "http_api", pack: str = "proven-setup") -> Path:
    """A project set up from a proven setup, as the measured run's record holds it."""
    project = root / "text-toolkit-library"
    files = {
        "textkit.py": "def slugify(text):\n    return text.lower()\n",
        "tests/test_textkit.py": "import textkit\n\ndef test_slug():\n    assert textkit.slugify('A') == 'a'\n",
        "acceptance/test_textkit.py": "import textkit\n",
        "acceptance/conftest.py": _CONFTEST,
        "pyproject.toml": '[project]\nname = "textkit"\n[tool.setuptools]\npy-modules = ["textkit"]\n',
        "requirements.txt": "bcrypt==4.3.0  # stated: <5.0.0\n",
        "requirements-dev.txt": "pytest==8.4.0\nanyio==4.16.0\n",
        "start.sh": _START,
        "tasks_api/__init__.py": "",
        "tasks_api/main.py": "import http.server\n",
        "text_toolkit_library/__init__.py": "",
        "README.md": "# textkit\n\n```python\nimport textkit\n```\n",
    }
    for name, text in files.items():
        (project / name).parent.mkdir(parents=True, exist_ok=True)
        (project / name).write_text(text)
    setup = {"kind": setup_kind, "language": "python", "install": [], "unit_test": ["pytest", "tests"],
             "acceptance_test": ["pytest", "acceptance"], "unit_report": "test-results/unit.xml",
             "acceptance_report": "test-results/acceptance.xml", "unit_dir": "tests", "acceptance_dir": "acceptance",
             "unit_pattern": "test_*.py", "acceptance_pattern": "test_*.py",
             "kept": {"start.sh": _START, "acceptance/conftest.py": _CONFTEST}}
    record = {"pack": pack, "project": project.name, "package": "textkit", "scaffolded": True, "setup": setup,
              "unit_test": setup["unit_test"], "acceptance_test": setup["acceptance_test"]}
    (root / ".harness").mkdir(parents=True, exist_ok=True)
    (root / ".harness" / "stack-pack.json").write_text(json.dumps(record))
    return project


def test_a_service_s_scaffold_is_taken_out_of_a_library(tmp_path):
    project = _workspace(tmp_path)

    notes = stray_scaffold.take_out(tmp_path, "library", _BRIEF)

    assert sorted(p.relative_to(project).as_posix() for p in project.rglob("*") if p.is_file()) == [
        "README.md", "acceptance/conftest.py", "acceptance/test_textkit.py", "pyproject.toml", "requirements-dev.txt",
        "requirements.txt", "tests/test_textkit.py", "textkit.py"]
    assert "bcrypt" not in (project / "requirements.txt").read_text()
    assert "anyio" in (project / "requirements-dev.txt").read_text(), "the development list is left as it is"
    assert len(notes) == 1 and "tasks_api/" in notes[0] and "start.sh" in notes[0]


def test_what_was_taken_out_is_a_note_that_a_later_attempt_still_names(tmp_path):
    _workspace(tmp_path)
    stray_scaffold.take_out(tmp_path, "library", _BRIEF)

    again = stray_scaffold.take_out(tmp_path, "library", _BRIEF)

    assert len(again) == 1 and "tasks_api/" in again[0]
    assert not is_blocking(again[0])


def test_a_service_keeps_its_start_script_and_its_package(tmp_path):
    project = _workspace(tmp_path, setup_kind="http_api")

    assert stray_scaffold.take_out(tmp_path, "http_api", _BRIEF) == []
    assert (project / "start.sh").is_file() and (project / "tasks_api" / "main.py").is_file()


def test_a_command_line_tool_keeps_its_start_script_and_the_package_its_tests_import(tmp_path):
    project = _workspace(tmp_path, setup_kind="cli")
    (project / "tests" / "test_service.py").write_text("from tasks_api import main\n")

    found = stray_scaffold.find(tmp_path, "cli", _BRIEF)

    assert found == ["text_toolkit_library/"]
    assert (project / "start.sh").is_file()


def test_a_library_whose_brief_names_its_start_script_keeps_it(tmp_path):
    _workspace(tmp_path, setup_kind="library")

    assert "start.sh" not in stray_scaffold.find(tmp_path, "library", _BRIEF + " The project has a `start.sh`.")


def test_the_runtime_dependencies_are_left_when_the_setup_was_proven_for_the_same_kind(tmp_path):
    _workspace(tmp_path, setup_kind="library")

    assert not any(item.startswith("requirements") for item in stray_scaffold.find(tmp_path, "library", _BRIEF))


def test_nothing_is_taken_out_when_the_product_s_kind_is_not_known(tmp_path):
    _workspace(tmp_path)

    assert stray_scaffold.find(tmp_path, "", _BRIEF) == []
