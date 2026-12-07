"""A rewriting fix takes the files its own defect names: not a merged finding's, not the run's last failing command's
when the defect names its own, and never a file the project's ignore rules exclude.

Measured:
- a failing unit run named its test file only in the description, a merged cross-file finding brought the manifest as
  the one affected file, and six fixes rewrote the manifest and nothing else;
- a page check's "the interface is not styled" was rewritten as its stylesheet and `tests/test_tasks.py`, named by
  another fixer's unit-test run; the rewritten test broke 17 tests and the revert took the stylesheet with it;
- two fixes in a row took `test-results/acceptance.xml`, named in the failure text, as the file to rewrite.
"""
from __future__ import annotations

import subprocess
from types import SimpleNamespace

from app.graph.engineering import SAME_PROBLEM_ELSEWHERE
from app.graph.rewritten_fixes import THE_LAST_FAILING_COMMAND, files_to_fix

LAST = (f"{THE_LAST_FAILING_COMMAND}\n.venv/bin/python -m pytest\n"
        "ERROR collecting shop/tests/test_items.py\nshop/shop_pkg/auth.py:12: in <module>")


def _workspace(root, *names):
    for name in names:
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text("x\n")
    return root


def _fix(root, description, failure, affected=()):
    defect = SimpleNamespace(description=description, affected_files=list(affected), actual_behavior="")
    return files_to_fix(defect, failure, root, lambda path: True)


def test_the_test_file_the_description_names_is_rewritten_and_a_merged_finding_s_file_is_not(tmp_path):
    root = _workspace(tmp_path, "shop/package.json", "shop/src/data.ts", "shop/test/data.test.ts",
                      "shop/test/other.test.ts")
    description = f"The unit tests fail. It says: Title is required ({root}/shop/test/data.test.ts)"
    merged = SAME_PROBLEM_ELSEWHERE + "- [cross-file check] shop/test/other.test.ts is wrong"

    found = _fix(root, description + merged, "no file named here", affected=["shop/package.json"])

    assert "shop/test/data.test.ts" in found and "shop/test/other.test.ts" not in found


def test_a_styling_defect_rewrites_its_stylesheet_and_nothing_the_last_command_named(tmp_path):
    root = _workspace(tmp_path, "shop/src/styles.css", "shop/src/App.tsx", "shop/tests/test_items.py",
                      "shop/shop_pkg/auth.py")
    said = "The interface is not styled: the only stylesheet is shop/src/styles.css."

    assert _fix(root, said, f"{said}\n\n{LAST}") == ["shop/src/styles.css"]


def test_the_last_command_is_used_when_the_defect_names_no_file_but_not_for_a_test_file(tmp_path):
    root = _workspace(tmp_path, "shop/src/styles.css", "shop/tests/test_items.py", "shop/shop_pkg/auth.py")

    assert _fix(root, "Signing in fails.", "Signing in fails.\n\n" + LAST) == ["shop/shop_pkg/auth.py"]


def test_a_unit_test_failure_may_rewrite_the_test_its_output_names(tmp_path):
    root = _workspace(tmp_path, "shop/tests/test_items.py", "shop/shop_pkg/auth.py")
    said = "The unit tests fail. The runner's output ends: ERROR collecting shop/tests/test_items.py"

    assert _fix(root, said, said) == ["shop/tests/test_items.py"]


def test_a_report_the_project_ignores_is_left_and_the_source_is_taken(tmp_path):
    root = _workspace(tmp_path, "tasks-api/tasks_api/app.py", "tasks-api/test-results/acceptance.xml")
    (root / "tasks-api" / ".gitignore").write_text("test-results/\n")
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    failure = ("AC-5 `test_ac5_mark_done`: see tasks-api/test-results/acceptance.xml\n"
               "tasks-api/tasks_api/app.py:12: AttributeError")

    assert _fix(root, "[AC-5] Mark one of your items done", failure) == ["tasks-api/tasks_api/app.py"]


def test_without_a_repository_nothing_is_taken_for_ignored(tmp_path):
    root = _workspace(tmp_path, "tasks-api/tasks_api/app.py")

    assert _fix(root, "[AC-5] Mark done", "tasks-api/tasks_api/app.py:3: Error") == ["tasks-api/tasks_api/app.py"]
