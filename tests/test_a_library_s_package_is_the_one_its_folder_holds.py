"""A library's checks import the package its folder holds, not the one its directory's name suggests.

Measured on one library run (hidden tests 8/8, locked suite green): the setup recorded the package as the project
directory's name made importable, while the library the brief asked for (`import textkit`) lives in a folder of its
own name. At release every contract call "raised ModuleNotFoundError" and the README was said to show no use of the
library, so a working library was not deliverable on two false gaps.
"""
from __future__ import annotations

import os
import subprocess
import sys

import pytest

from app.acceptance import interface_contract as ic
from app.acceptance import suite
from app.stacks import contract, pack_named, release_docs
from app.tools import sandbox

LINES = ['AC-1 textkit.word_count("a b\\nc") -> 3']
README = "# Text Toolkit\n\n```python\nimport textkit\nprint(textkit.word_count('a b'))\n```\n\n.venv/bin/python run_tests.py\n"


def _a_library_whose_folder_differs_from_its_directory(tmp_path, with_a_second_package=False):
    project = tmp_path / "text-toolkit-library"
    (project / "textkit").mkdir(parents=True)
    (project / "textkit" / "__init__.py").write_text("def word_count(text):\n    return len(text.split())\n")
    (project / "tests").mkdir()
    (project / "tests" / "__init__.py").write_text("")
    if with_a_second_package:
        (project / "other").mkdir()
        (project / "other" / "__init__.py").write_text("")
    (project / "README.md").write_text(README)
    # As the setup recorded it: the package named from the directory, not the folder the library holds.
    contract.write(tmp_path, pack_named("python-library"), "text-toolkit-library", "Text Toolkit", "text_toolkit_library")
    return project


def test_the_package_a_project_holds_is_found_when_the_recorded_name_is_not_there(tmp_path):
    from app.stacks import package_on_disk

    _a_library_whose_folder_differs_from_its_directory(tmp_path)

    assert package_on_disk(tmp_path, "text-toolkit-library", "text_toolkit_library") == "textkit"
    assert package_on_disk(tmp_path, "text-toolkit-library", "textkit") == "textkit"


def test_a_recorded_name_that_is_there_is_kept_and_an_unclear_choice_is_not_made(tmp_path):
    from app.stacks import package_on_disk

    _a_library_whose_folder_differs_from_its_directory(tmp_path, with_a_second_package=True)

    assert package_on_disk(tmp_path, "text-toolkit-library", "other") == "other"
    assert package_on_disk(tmp_path, "text-toolkit-library", "text_toolkit_library") == "text_toolkit_library"


def test_a_library_that_keeps_its_calls_leaves_no_contract_gap_under_a_recorded_name_that_is_not_its_folder(
        tmp_path, monkeypatch):
    _a_library_whose_folder_differs_from_its_directory(tmp_path)
    state: dict = {}
    monkeypatch.setattr(suite, "_state", lambda root: state)
    monkeypatch.setattr(suite, "_save_state", lambda root, data: state.update(data))
    ic.record_at_lock(tmp_path, LINES)

    def runner(argv, category, working_directory):
        try:
            allowed = sandbox.validate_command(argv, "testing_specialist", tmp_path)
        except sandbox.CommandNotAllowed as refused:
            return {"error": str(refused)}
        local = [sys.executable, *allowed[1:]] if os.path.basename(allowed[0]) in ("python", "python3") else allowed
        done = subprocess.run(local, cwd=tmp_path / working_directory, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=60)
        return {"returncode": done.returncode, "stdout": done.stdout, "stderr": done.stderr}

    gaps = [g for g in ic.what_the_contract_checks_find(tmp_path, runner=runner) if "interface contract" in g]

    assert gaps == [], gaps


def test_a_readme_that_imports_the_package_the_folder_holds_is_an_example_of_using_it(tmp_path, monkeypatch):
    _a_library_whose_folder_differs_from_its_directory(tmp_path)
    monkeypatch.setenv("RELEASE_DOCS_REQUIRED", "on")

    lacks = release_docs.what_the_handoff_lacks(tmp_path)

    assert not any("how to use the library" in line for line in lacks), lacks
