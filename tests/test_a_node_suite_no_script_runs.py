"""Changing the test runner must not exempt a manifest from being asked.

`_tests_the_project_never_runs` asks only of a manifest whose `scripts.test` contains `node --test`, so the check got
weaker the worse the problem got. Measured live on one run: `scripts.test` went from
`node --test main.test.js storage.test.js` (refused, correctly, for leaving `main.crud.test.js` unrun) to
`npx playwright test`, every check fell silent, and the suite the gates measured went from 13 tests to 1; later
`node --test` counted 17 cases where `npm run test` counted 3.

Playwright's default `testMatch` does pick these filenames up, so "never executed" would be false - and a false
blocking finding is the worst shape a check can take. What is certain is the disagreement, which is what it claims.
A file importing `node:test` needs `node --test`; if no script invokes that, no gate measures what it holds.
"""

from __future__ import annotations

import json

import pytest

from app.analysis.integration_checks import (
    _node_suites_nothing_runs,
    _severity_of,
    _source_files,
    summarise_integration,
)

A_NODE_SUITE = """import { test } from 'node:test';
import assert from 'node:assert';

test('adds a task', () => { assert.ok(true); });
"""

A_PLAYWRIGHT_SPEC = """import { test, expect } from '@playwright/test';

test('adds a task', async ({ page }) => { await page.goto('/'); });
"""


def _project(root, scripts, files):
    project = root / "todo-app"
    project.mkdir(exist_ok=True)
    (project / "package.json").write_text(
        json.dumps({"name": "todo-app", "type": "module", "scripts": scripts})
    )
    for name, body in files.items():
        (project / name).write_text(body)
    return project


def _problems(root):
    return _node_suites_nothing_runs(_source_files(root.resolve()), root.resolve())


def test_the_measured_run_s_orphaned_suites_are_reported_as_breaking(tmp_path):
    _project(
        tmp_path,
        {"test": "npx playwright test", "e2e-test": "npx playwright test"},
        {
            "main.test.js": A_NODE_SUITE,
            "main.crud.test.js": A_NODE_SUITE,
            "storage.test.js": A_NODE_SUITE,
            "e2e.test.js": A_PLAYWRIGHT_SPEC,
        },
    )

    problems = _problems(tmp_path)

    assert len(problems) == 1
    for name in ("main.test.js", "main.crud.test.js", "storage.test.js"):
        assert name in problems[0]
    assert "e2e.test.js" not in problems[0], "the one file that command does run"
    # One run's version of this finding reached a live review classified "untidy".
    assert _severity_of(problems[0]) == "BREAKS"
    assert "node --test" in problems[0]
    # It claims the disagreement between the counts, not that the assertions never ran.
    assert "never executed" not in problems[0] and "never ran" not in problems[0]
    assert "not the number of" in problems[0]


@pytest.mark.parametrize("scripts, files", [
    ({"test": "npx playwright test", "unit": "node --test"}, {"main.test.js": A_NODE_SUITE}),
    ({"test": "node --test && npx playwright test"}, {"main.test.js": A_NODE_SUITE}),
    ({"test": "npx playwright test"}, {"e2e.test.js": A_PLAYWRIGHT_SPEC}),
    # Nothing claims to run the suite, so nothing is contradicted.
    ({"build": "vite build"}, {"main.test.js": A_NODE_SUITE}),
    # A helper importing `node:test` is not a suite.
    ({"test": "npx playwright test"}, {"helpers.js": A_NODE_SUITE}),
    # Four runners provide `describe`, and guessing would strand a working suite.
    ({"test": "npx vitest run"}, {"main.test.js": "describe('x', () => { it('y', () => {}); });\n"}),
], ids=["another-script-runs-it", "a-compound-script", "no-node-test-files", "no-test-script", "not-a-test-file",
        "a-bare-describe"])
def test_a_suite_some_script_reaches_or_none_claims_says_nothing(tmp_path, scripts, files):
    _project(tmp_path, scripts, files)

    assert _problems(tmp_path) == []


def test_a_broken_manifest_is_left_to_the_check_that_owns_it(tmp_path):
    project = tmp_path / "todo-app"
    project.mkdir()
    (project / "package.json").write_text("{not json")
    (project / "main.test.js").write_text(A_NODE_SUITE)

    assert _problems(tmp_path) == []


def test_the_require_form_counts_too(tmp_path):
    _project(
        tmp_path,
        {"test": "npx playwright test"},
        {"main.test.js": "const { test } = require('node:test');\ntest('x', () => {});\n"},
    )

    assert "main.test.js" in _problems(tmp_path)[0]


def test_each_manifest_is_judged_on_its_own_scripts(tmp_path):
    """A monorepo's other package must not answer for this one."""
    for name, scripts in (
        ("api", {"test": "node --test"}),
        ("web", {"test": "npx playwright test"}),
    ):
        package = tmp_path / name
        package.mkdir()
        (package / "package.json").write_text(
            json.dumps({"name": name, "type": "module", "scripts": scripts})
        )
        (package / "main.test.js").write_text(A_NODE_SUITE)

    problems = _problems(tmp_path)

    assert len(problems) == 1
    assert "web/" in problems[0]
    assert "api/" not in problems[0]


def test_the_summary_the_milestone_reviewer_is_given_reports_it(tmp_path):
    _project(
        tmp_path,
        {"test": "npx playwright test"},
        {"main.test.js": A_NODE_SUITE, "index.html": "<html><body></body></html>"},
    )

    assert "has no script that runs" in summarise_integration(tmp_path, "javascript")
