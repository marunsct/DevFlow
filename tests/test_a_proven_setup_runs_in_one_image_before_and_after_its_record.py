"""A stack no pack covers runs every command in one image, before its proven setup is recorded and after (LF.2370).

Measured on a frozen-week Python service built on a setup the harness proved itself: the record is written only once
the setup is proven, so the setup's first commands were chosen by executable alone and ran in `python:3.12-slim`, where
`python3 -m venv .venv` links `.venv/bin/python` to `/usr/local/bin/python3`. Once the record was written every command
ran in the image the language table names for Python, which has no such path: `.venv/bin/python: not found` (exit code
127) at every check for the rest of the run, and the product failed every hidden test.
"""
from __future__ import annotations

import pytest

from app.stacks import contract
from app.stacks.custom_setup import PROVEN_SETUP, pack_from
from app.tools.sandbox import _image_for

#: A setup the harness proved for a Python service: what its record holds once written.
SETUP = {
    "kind": "http_api", "language": "python",
    "stack_line": "language Python 3, framework Falcon, testing pytest",
    "install": [["python3", "-m", "venv", ".venv"],
                [".venv/bin/python", "-m", "pip", "install", "--quiet", "-r", "requirements.txt"]],
    "build": [], "unit_test": [".venv/bin/pytest", "--junitxml=test-results/unit.xml"],
    "acceptance_test": [".venv/bin/pytest", "acceptance", "--junitxml=test-results/acceptance.xml"],
    "unit_report": "test-results/unit.xml", "acceptance_report": "test-results/acceptance.xml",
    "unit_dir": "tests", "acceptance_dir": "acceptance", "unit_pattern": "test_*.py", "acceptance_pattern": "test_*.py",
    "kept": {},
}


@pytest.fixture
def no_declared_images(monkeypatch):
    for variable in ("SANDBOX_PYTHON_IMAGE", "SANDBOX_NODE_IMAGE", "SANDBOX_RUST_IMAGE", "SANDBOX_GO_IMAGE"):
        monkeypatch.delenv(variable, raising=False)


def _recorded(root):
    pack = pack_from({"pack": PROVEN_SETUP, "setup": SETUP})
    contract.write(root, pack, "notes-api", "Notes", "notes_api", extra={"setup": SETUP})


@pytest.mark.parametrize("executable", ["python3", "pip", "python"])
def test_the_setup_s_first_commands_run_in_the_image_its_record_later_names(tmp_path, no_declared_images, executable):
    before = _image_for(executable, tmp_path)
    _recorded(tmp_path)

    assert _image_for(executable, tmp_path) == before


def test_an_image_the_operator_declared_still_wins_before_the_record(tmp_path, monkeypatch):
    monkeypatch.setenv("SANDBOX_PYTHON_IMAGE", "registry.example/python:custom")

    assert _image_for("python3", tmp_path) == "registry.example/python:custom"


@pytest.mark.parametrize("executable, variable", [
    ("mvn", "SANDBOX_JAVA_IMAGE"), ("dotnet", "SANDBOX_DOTNET_IMAGE"), ("bundle", "SANDBOX_RUBY_IMAGE"),
    ("composer", "SANDBOX_PHP_IMAGE"), ("cargo", "SANDBOX_RUST_IMAGE"),
])
def test_an_image_the_operator_declared_for_any_language_s_toolchain_wins_before_the_record(
        tmp_path, monkeypatch, executable, variable):
    """The operator's image is named per toolchain of the language table, not for four toolchains only: Java, C#,
    Ruby and PHP setups had no variable an operator could declare their image by."""
    monkeypatch.setenv(variable, "registry.example/toolchain:custom")

    assert _image_for(executable, tmp_path) == "registry.example/toolchain:custom"
