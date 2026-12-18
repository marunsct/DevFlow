"""A library's project folder never shares the name of the package it holds, and a green suite is not the last word.

Measured on one library run (a Python package named `textkit`, used as `import textkit`): intake named the product
"textkit — Text Toolkit Library", so the project folder became `textkit`; the specification decided the folder
"doubles as the package" and the builders put `__init__.py` at the folder's top. The locked suite put the workspace
root on `sys.path` and passed 25 of 25; from the project folder `import textkit` found nothing, the release probe said
so eleven times, and the hidden test failed. No check before the release imported the package as its user does: a
setup proven for a stack no pack covers had no way of using the product at all.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.acceptance import start_output
from app.tools.repository import (
    keep_the_project_apart_from_its_package,
    pin_the_directory_the_product_names,
    pinned_project_directory,
)

TITLE = "textkit — Text Toolkit Library"
BRIEF = ("# Product Brief: Text Toolkit Library\n\n## Interface\n- A Python package named `textkit`, used as "
         "`import textkit`.\n\n## Technical Constraints\n- Python 3, standard library only\n")
PYTHON = SimpleNamespace(
    language="Python",
    framework="None — Python 3 standard library only, per the brief's Technical Constraints; the product is a plain "
              "importable package directory (`textkit/` with `__init__.py`)",
    frontend_framework="", database="", testing_framework="pytest",
)
NODE = SimpleNamespace(language="JavaScript (Node.js)", framework="none", frontend_framework="", database="",
                       testing_framework="node:test")
NODE_BRIEF = "An npm package named `textkit`, used as `import { slugify } from 'textkit'`."


def _pinned_at_intake(tmp_path: Path, title: str = TITLE) -> Path:
    pin_the_directory_the_product_names(tmp_path, title)
    return tmp_path


def test_a_python_package_named_like_its_project_folder_gets_a_folder_of_its_own(tmp_path):
    root = _pinned_at_intake(tmp_path)
    assert pinned_project_directory(root) == "textkit"

    renamed = keep_the_project_apart_from_its_package(root, PYTHON, BRIEF)

    assert renamed == "textkit-project"
    assert pinned_project_directory(root) == "textkit-project"
    assert (root / "textkit-project").is_dir() and not (root / "textkit").exists()


def test_a_project_named_apart_from_its_package_keeps_its_name(tmp_path):
    root = _pinned_at_intake(tmp_path, "Text Toolkit Library")

    renamed = keep_the_project_apart_from_its_package(root, PYTHON, BRIEF)

    assert renamed is None and pinned_project_directory(root) == "text-toolkit-library"


def test_a_package_named_in_a_manifest_keeps_the_folder_of_its_name(tmp_path):
    """A Node library's `package.json` name is its project folder's: there the shared name is how it is meant to be."""
    root = _pinned_at_intake(tmp_path)

    renamed = keep_the_project_apart_from_its_package(root, NODE, NODE_BRIEF)

    assert renamed is None and pinned_project_directory(root) == "textkit"


def test_a_brief_that_names_no_package_keeps_the_folder(tmp_path):
    root = _pinned_at_intake(tmp_path)

    renamed = keep_the_project_apart_from_its_package(root, PYTHON, "A small library of text helpers, in Python 3.")

    assert renamed is None and pinned_project_directory(root) == "textkit"


def test_a_folder_with_something_in_it_keeps_its_name(tmp_path):
    root = _pinned_at_intake(tmp_path)
    (root / "textkit" / "README.md").write_text("# textkit\n")

    renamed = keep_the_project_apart_from_its_package(root, PYTHON, BRIEF)

    assert renamed is None and pinned_project_directory(root) == "textkit"
    assert (root / "textkit" / "README.md").is_file()


@pytest.mark.parametrize("brief, folder", [
    ("I'd like one small Python library called `tidetable` that our harbour programs can import.", "tidetable-project"),
    ("A Python library called for by the harbour office, to be imported by its programs.", "tidetable"),
])
def test_a_library_the_brief_names_in_code_quotes_gets_a_folder_of_its_own(tmp_path, brief, folder):
    """Measured: "one small Python library called `name`" was not read as naming the package, so the project folder kept
    the package's name and the package was written as the project folder itself; no hidden test could import it."""
    root = _pinned_at_intake(tmp_path, "tidetable")

    keep_the_project_apart_from_its_package(root, PYTHON, brief)

    assert pinned_project_directory(root) == folder


def _a_proven_python_library(tmp_path: Path, project: str, package_at_the_top: bool) -> None:
    """A proven setup's contract as the measured run recorded it, with the package where its builders put it."""
    folder = tmp_path / project
    code = "def word_count(text):\n    return len(text.split())\n"
    if package_at_the_top:
        (folder / "acceptance").mkdir(parents=True)
        (folder / "__init__.py").write_text(code)
    else:
        (folder / "textkit").mkdir(parents=True)
        (folder / "textkit" / "__init__.py").write_text(code)
    (folder / "tests").mkdir(exist_ok=True)
    runner = [".venv/bin/python", "-m", "pytest"]
    setup = {
        "kind": "library", "language": "python", "stack_line": "language Python", "stack": {"language": "Python"},
        "install": [], "build": [], "unit_test": [*runner, "tests"], "acceptance_test": [*runner, "acceptance"],
        "unit_report": "test-results/unit.xml", "acceptance_report": "test-results/acceptance.xml",
        "unit_dir": "tests", "acceptance_dir": "acceptance", "unit_pattern": "test_*.py",
        "acceptance_pattern": "test_*.py", "kept": {},
    }
    (tmp_path / ".harness").mkdir()
    (tmp_path / ".harness" / "stack-pack.json").write_text(json.dumps(
        {"pack": "proven-setup", "project": project, "title": TITLE, "package": "textkit", "setup": setup}))


def _run_here(repo_root, argv, project, env):
    """The sandbox, cut off: the command run on this machine's Python from the project folder."""
    argv = [sys.executable if part == "python" else part for part in argv]
    done = subprocess.run(argv, cwd=Path(repo_root) / project, capture_output=True, text=True, timeout=60)
    return {"returncode": done.returncode, "stdout": done.stdout, "stderr": done.stderr}


def test_a_proven_library_whose_package_is_its_project_folder_is_said_not_to_import(tmp_path, monkeypatch):
    _a_proven_python_library(tmp_path, "textkit", package_at_the_top=True)
    monkeypatch.setattr(start_output, "_execute", _run_here)

    said = start_output.how_it_is_used_fails(tmp_path)

    assert "import textkit" in said and "`textkit/` inside the project" in said


def test_a_proven_library_whose_package_is_a_folder_inside_the_project_imports(tmp_path, monkeypatch):
    _a_proven_python_library(tmp_path, "textkit-project", package_at_the_top=False)
    monkeypatch.setattr(start_output, "_execute", _run_here)

    assert start_output.how_it_is_used_fails(tmp_path) == ""
