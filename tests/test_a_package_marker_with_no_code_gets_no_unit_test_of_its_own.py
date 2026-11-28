"""A package marker with no code of its own is given no unit test of its own; a marker that holds code keeps its test.

Measured on stored runs: the testing work order the harness writes for a plan with none gave every code file a test
named after it, so `tasks_api/__init__.py` (a docstring) was given `tests/test___init__.py`. On one tasks API run it
was drafted as a third copy of the route tests, failed all run ("no such table: accounts"), and a fix guard read a
renamed test's outcome off its same-named copy there. Six of 208 stored Python workspaces held such a test for an
`__init__.py` that defined nothing, one a `test___main__.py`.
"""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from app.agents.technical_lead import MilestonePlanOutput, SpecialistTask
from app.analysis.work_orders import with_a_testing_work_order

PROJECT = "tasks-api"
PACKAGE = f"{PROJECT}/tasks_api"


def _a_python_workspace(tmp_path):
    """A workspace whose setup declares pytest tests in `tests/` named `test_*.py`."""
    (tmp_path / ".project-directory").write_text(f"{PROJECT}\n")
    (tmp_path / PROJECT).mkdir()
    (tmp_path / PROJECT / "stack-setup.json").write_text(json.dumps({
        "kind": "http_api", "unit_test": ["python", "-m", "pytest", "tests"], "unit_dir": "tests",
        "unit_pattern": "test_*.py", "acceptance_test": ["python", "-m", "pytest", "acceptance"],
        "acceptance_dir": "acceptance", "acceptance_pattern": "test_*.py",
    }))
    return tmp_path


def _plan(files):
    order = SpecialistTask(specialist_role="backend", title="Accounts", task_description="Serve sign-up and sign-in.",
                           files=files, interfaces=["POST /signup -> 201"],
                           test_cases=["given a new name, POST /signup answers 201"])
    return MilestonePlanOutput.model_construct(selected_sprint_goal="Accounts", delegated_tasks=[order])


def _tests_written_for(root, files, specification=None):
    asked = (specification,) if specification is not None else ()
    plan, added = with_a_testing_work_order(_plan(files), str(root), *asked)
    assert added
    return plan.delegated_tasks[-1].files


ROUTES_ONLY = SimpleNamespace(function_contracts=[
    "File: tasks_api/main.py | Name: signup_route | Signature: async def signup_route(request) -> SignupResponse",
    "File: tasks_api/auth.py | Name: hash_password | Signature: def hash_password(password: str) -> str",
])


def test_a_package_marker_not_yet_written_and_given_no_function_gets_no_test(tmp_path):
    root = _a_python_workspace(tmp_path)

    files = _tests_written_for(root, [f"{PACKAGE}/__init__.py", f"{PACKAGE}/auth.py", f"{PACKAGE}/main.py"],
                               ROUTES_ONLY)

    assert files == [f"{PROJECT}/tests/test_auth.py", f"{PROJECT}/tests/test_main.py"]


@pytest.mark.parametrize("marker, text", [
    ("__init__.py", '"""Tasks API."""\n'),
    ("__init__.py", '"""Text tools."""\nfrom .core import slugify, word_count\n\n__all__ = ["slugify", "word_count"]\n'),
    ("__main__.py", "from tasks_api.main import run\n\nrun()\n"),
])
def test_a_written_marker_that_defines_nothing_gets_no_test(tmp_path, marker, text):
    root = _a_python_workspace(tmp_path)
    (root / PACKAGE).mkdir(parents=True)
    (root / PACKAGE / marker).write_text(text)

    files = _tests_written_for(root, [f"{PACKAGE}/{marker}", f"{PACKAGE}/main.py"])

    assert files == [f"{PROJECT}/tests/test_main.py"]


def test_a_written_marker_that_defines_the_code_keeps_its_test(tmp_path):
    root = _a_python_workspace(tmp_path)
    (root / PACKAGE).mkdir(parents=True)
    (root / PACKAGE / "__init__.py").write_text("def slugify(text: str) -> str:\n    return text.lower()\n")

    files = _tests_written_for(root, [f"{PACKAGE}/__init__.py", f"{PACKAGE}/main.py"])

    assert files == [f"{PROJECT}/tests/test___init__.py", f"{PROJECT}/tests/test_main.py"]


def test_a_marker_the_specification_gives_a_function_keeps_its_test(tmp_path):
    root = _a_python_workspace(tmp_path)
    specification = SimpleNamespace(function_contracts=[
        "File: textkit/__init__.py | Name: slugify | Signature: slugify(text: str) -> str",
    ])

    files = _tests_written_for(root, [f"{PROJECT}/textkit/__init__.py", f"{PROJECT}/textkit/cli.py"], specification)

    assert files == [f"{PROJECT}/tests/test___init__.py", f"{PROJECT}/tests/test_cli.py"]


def test_a_product_whose_only_code_file_is_a_marker_keeps_its_test(tmp_path):
    root = _a_python_workspace(tmp_path)

    files = _tests_written_for(root, [f"{PACKAGE}/__init__.py"], ROUTES_ONLY)

    assert files == [f"{PROJECT}/tests/test___init__.py"]
