"""The library of proven setups keeps a setup, never the product that proved it.

Measured on stored library runs: an entry was kept exactly as its run wrote it, and found by its stack alone. One
library's setup carried its package with that product's functions stubbed, smoke tests calling them and a guide naming
them; every later library on the same stack was replayed with it, proved, and shipped the other product's package
inside its own. Another kept a manifest naming its product and mapping the project folder as the package, and smoke
tests importing that product's classes; the next run replayed it, failed at import and had to set the stack up again.
A package that is the project folder itself is never a setup either: only the project's own install imports it.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.stacks import custom_setup
from app.stacks.custom_setup import DECLARATION_FILE, prove
from setup_runners import reporting_failures

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

STACK = SimpleNamespace(language="Python", framework="none", frontend_framework="", database="",
                        testing_framework="pytest", product_kind="library")
BRIEF = ("I'd like one small Python library called `tidetable` that our harbour programs can import. "
         "`high_tide(day)` returns the hour of the day's high tide.")
NEXT_BRIEF = "I'd like one small Python library called `shelfmark` that our catalogue scripts can import."

DECLARED = {
    "kind": "library",
    "install": [["python3", "-m", "venv", ".venv"]],
    "unit_test": [".venv/bin/python", "-m", "pytest", "tests", "--junitxml=test-results/unit.xml"],
    "unit_report": "test-results/unit.xml", "unit_dir": "tests", "unit_pattern": "test_*.py",
    "acceptance_test": [".venv/bin/python", "-m", "pytest", "acceptance", "--junitxml=test-results/acceptance.xml"],
    "acceptance_report": "test-results/acceptance.xml", "acceptance_dir": "acceptance", "acceptance_pattern": "test_*.py",
    "kept_files": ["pyproject.toml"],
    "smoke_files": ["tests/test_scaffold_smoke.py", "acceptance/test_scaffold_smoke.py"],
    "guide": "Unit tests import the package as `import tidetable`, and run from tidetable/ with pytest.",
    "acceptance_guide": "Acceptance tests import tidetable as a caller does.",
}
PYPROJECT = '[project]\nname = "tidetable"\nversion = "0.1.0"\n\n[tool.setuptools]\npackages = ["tidetable"]\n'
#: A smoke test of the runner alone, as a setup writes before any of the product exists.
SMOKE = "def test_the_runner_reaches_this_file():\n    assert 1 + 1 == 2\n"
IMPORTING_SMOKE = "import tidetable\n\n\ndef test_the_package_imports():\n    assert tidetable.__name__ == 'tidetable'\n"
EMPTY_PACKAGE = '"""Tide tables."""\n'
#: The product's own functions, stubbed by the setup so its smoke tests could call them.
STUBBED_PACKAGE = ('"""Tide tables."""\n\n\ndef high_tide(day):\n    raise NotImplementedError("later")\n\n\n'
                   'def low_tide(day):\n    raise NotImplementedError("later")\n')
CALLING_SMOKE = "import tidetable\n\n\ndef test_the_interface_is_there():\n    assert callable(tidetable.high_tide)\n"


@pytest.fixture(autouse=True)
def _library(tmp_path, monkeypatch):
    monkeypatch.setenv("PROVEN_SETUP_LIBRARY", str(tmp_path / "library"))
    return tmp_path / "library"


def _runner(root: Path):
    def run(argv, category, working_directory):
        if category != "test":
            return {"returncode": "0"}
        unit = list(argv) == DECLARED["unit_test"]
        report = root / working_directory / DECLARED["unit_report" if unit else "acceptance_report"]
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text("<testsuites><testcase name='smoke'/></testsuites>")
        return {"returncode": "0"}

    return reporting_failures(run, root)


def _set_up(root: Path, *, package: str = EMPTY_PACKAGE, smoke: str = SMOKE, declared: dict | None = None,
            package_at: str = "tidetable/__init__.py") -> Path:
    project = root / "tidetable"
    files = {"pyproject.toml": PYPROJECT, "tests/test_scaffold_smoke.py": smoke,
             "acceptance/test_scaffold_smoke.py": smoke, package_at: package,
             DECLARATION_FILE: json.dumps(declared or DECLARED)}
    for name, text in files.items():
        (project / name).parent.mkdir(parents=True, exist_ok=True)
        (project / name).write_text(text)
    return project


def _proven(root: Path, **kwargs) -> custom_setup.ScaffoldResult:
    _set_up(root, **kwargs)
    return prove(root, "tidetable", STACK, brief=BRIEF, run=_runner(root))


def test_a_kept_setup_holds_none_of_its_product_s_names_and_replays_with_the_next_one_s(tmp_path, _library):
    assert _proven(tmp_path / "first").ok
    [entry] = _library.glob("*.json")
    assert "tidetable" not in entry.read_text()

    later = tmp_path / "later" / "shelfmark"
    custom_setup.replay(later, STACK, kind="library", brief=NEXT_BRIEF)

    assert 'name = "shelfmark"' in (later / "pyproject.toml").read_text()
    assert "run from shelfmark/" in json.loads((later / DECLARATION_FILE).read_text())["guide"]
    assert "tidetable" not in "".join(path.read_text() for path in later.rglob("*") if path.is_file())


def test_an_empty_package_the_smoke_tests_import_goes_with_the_entry_under_the_next_project_s_name(tmp_path, _library):
    """The package marker alone is the setup's: without it a replayed smoke test importing the package cannot pass."""
    assert _proven(tmp_path / "first", smoke=IMPORTING_SMOKE).ok

    later = tmp_path / "later" / "shelfmark"
    written = custom_setup.replay(later, STACK, kind="library")

    assert "shelfmark/__init__.py" in written
    assert "import shelfmark" in (later / "tests" / "test_scaffold_smoke.py").read_text()


def test_a_setup_whose_smoke_tests_need_the_product_s_own_code_is_not_kept(tmp_path, _library):
    assert _proven(tmp_path / "first", package=STUBBED_PACKAGE, smoke=CALLING_SMOKE).ok

    assert list(_library.glob("*.json")) == []


def test_a_guide_naming_the_brief_s_own_functions_is_left_out_of_the_entry(tmp_path, _library):
    declared = {**DECLARED, "guide": "Unit tests call `tidetable.high_tide(day)` with a day and check the hour."}
    assert _proven(tmp_path / "first", declared=declared).ok
    [entry] = _library.glob("*.json")

    kept = json.loads(json.loads(entry.read_text())["declaration"])

    assert kept["guide"] == "" and "high_tide" not in entry.read_text()
    assert kept["acceptance_guide"] == "Acceptance tests import {{package}} as a caller does."


def test_an_entry_kept_with_another_product_s_names_is_never_replayed(tmp_path, _library):
    """An entry from before the names were placeholders: the library held these, and nothing says whose names they are."""
    _library.mkdir()
    (_library / "language-python-framework-none-testing-pytest.json").write_text(json.dumps({
        "declaration": json.dumps(DECLARED), "files": {"pyproject.toml": PYPROJECT, "tidetable/__init__.py": STUBBED_PACKAGE},
    }))

    later = tmp_path / "later" / "shelfmark"

    assert custom_setup.replay(later, STACK, kind="library") == []
    assert not later.exists() or not any(later.rglob("*"))


def test_a_package_that_is_the_project_folder_itself_is_not_a_setup(tmp_path):
    result = _proven(tmp_path, package_at="__init__.py")

    assert not result.ok
    assert "tidetable/__init__.py" in result.problem and "a folder of its own inside the project" in result.problem
    assert not BANNED.search(result.problem)


def test_a_package_in_a_folder_of_its_own_under_src_is_a_setup(tmp_path):
    assert _proven(tmp_path, package_at="src/tidetable/__init__.py").ok


def test_a_language_whose_package_is_named_in_its_manifest_is_not_held_to_it(tmp_path):
    """A Node library's `package.json` sits at the project's top by design: only a language in the table is checked."""
    _set_up(tmp_path, package_at="__init__.py")
    node = SimpleNamespace(**{**STACK.__dict__, "language": "JavaScript (Node.js)", "testing_framework": "node:test"})

    assert prove(tmp_path, "tidetable", node, brief=BRIEF, run=_runner(tmp_path)).ok
