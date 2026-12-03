"""A review's diff is spent on the product's code and tests, not on a lock file or the locked suite (LF.2026).

Measured on one run: the review after an escalation reads one diff cut at 40,000 characters. A 107,000-character
`package-lock.json` and the locked acceptance suite's two files sorted before the product's code and its unit tests,
the cut fell inside the lock file, and the review's major finding said the work order's automated tests were missing
while thirteen of them were in the product and passed.
"""
from __future__ import annotations

import json
from pathlib import Path

from app import ci
from app.acceptance import suite
from app.acceptance.criteria import number
from app.graph import review_after_escalation
from app.stacks import pack_named
from app.stacks.scaffold import scaffold
from app.tools.version_control import initialise_repository

#: What only the product's own unit test file says.
IN_THE_UNIT_TESTS = "the stored note keeps its title"


def _scaffolded(root: Path) -> Path:
    pack = pack_named("browser-javascript")

    def smoke(argv, category, wd):
        unit = list(argv) == pack.commands(wd)["unit_test"]
        report = root / wd / (pack.unit_report if unit else pack.acceptance_report)
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text("<testsuites><testcase name='smoke'/></testsuites>")
        return {"returncode": "0"}

    assert scaffold(root, pack, "notes", "Notes", run=smoke).ok
    suite.save_criteria(root, number("- Notes are kept.\n"))
    return root / "notes"


def _a_sprint(root: Path) -> str:
    """A sprint that wrote a large lock file, a large locked suite, the product's code and its unit tests."""
    project = _scaffolded(root)
    initialise_repository(root)
    ci.commit(root, "scaffold")
    since = ci.head(root)
    (project / "package-lock.json").write_text(json.dumps(
        {"packages": {f"node_modules/dep-{n}": {"version": "1.0.0", "integrity": "sha512-" + "a" * 80}
                      for n in range(900)}}, indent=2))
    (project / "acceptance").mkdir(exist_ok=True)
    (project / "acceptance" / "notes.spec.js").write_text(
        "import { test, expect } from '@playwright/test';\n"
        + "".join(f"test('[AC-1] case {n}', async ({{ page }}) => {{ await page.goto('/'); }});\n" for n in range(500)))
    (project / "src").mkdir(exist_ok=True)
    (project / "src" / "notes.js").write_text("".join(f"export const value{n} = {n};\n" for n in range(200)))
    (project / "tests").mkdir(exist_ok=True)
    (project / "tests" / "notes.test.js").write_text(
        f"import test from 'node:test';\ntest('{IN_THE_UNIT_TESTS}', () => {{}});\n")
    ci.commit(root, "the sprint")
    return since


def test_the_review_after_an_escalation_is_shown_the_product_s_unit_tests(tmp_path):
    since = _a_sprint(tmp_path)

    diff = review_after_escalation.the_diff(tmp_path, since)

    assert IN_THE_UNIT_TESTS in diff
    assert "export const value199" in diff


def test_the_lock_file_and_the_locked_suite_are_named_not_shown(tmp_path):
    since = _a_sprint(tmp_path)

    diff = review_after_escalation.the_diff(tmp_path, since)

    assert "notes/package-lock.json" in diff and "dep-899" not in diff
    assert "notes/acceptance/notes.spec.js" in diff and "case 499" not in diff


def test_a_diff_still_cut_names_each_changed_file_it_does_not_show(tmp_path):
    initialise_repository(tmp_path)
    ci.commit(tmp_path, "start")
    since = ci.head(tmp_path)
    (tmp_path / "a_first.py").write_text("x = 1\n" * 2_000)
    (tmp_path / "b_second.py").write_text("y = 2\n")
    ci.commit(tmp_path, "two files")

    diff = ci.diff_since(tmp_path, since, max_chars=2_000)

    assert "b_second.py" in diff.split("diff cut at", 1)[1]
