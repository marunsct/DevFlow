"""A suite no command runs is a false green, not an unused file.

One run shipped a three-file suite in which
`task-manager/ui.pw.test.mjs` is a Playwright spec while `scripts.test` is
`node --test`, which throws on another runner's spec rather than running it.
No gate in that pipeline executed the file once, and the finding whose own
words are "has no script that runs" it was handed to the milestone reviewer
under the heading "untidy rather than broken - dead rules, unused files".
"""

from __future__ import annotations

import json
from pathlib import Path

from app.analysis.integration_checks import summarise_integration


def _a_project_with_a_stranded_browser_spec(root: Path) -> Path:
    app = root / "app"
    app.mkdir()
    (app / "package.json").write_text(
        json.dumps({"name": "app", "type": "module", "scripts": {"test": "node --test app.test.mjs"}}))
    (app / "app.js").write_text("export function addTask(t) { return t; }\n")
    (app / "app.test.mjs").write_text("import { test } from 'node:test';\ntest('adds', () => {});\n")
    (app / "ui.pw.test.mjs").write_text(
        "import { test, expect } from '@playwright/test';\n"
        "test.describe('ui', () => { test('adds', async ({ page }) => {}); });\n")
    (app / "index.html").write_text(
        '<!doctype html><html><body><script type="module" src="app.js"></script></body></html>')
    return root


def test_the_reviewer_reads_a_stranded_suite_under_breaking_and_an_untested_export_under_untidy(tmp_path) -> None:
    """The heading a finding arrives under is what a reviewer reads before deciding a severity."""
    summary = summarise_integration(str(_a_project_with_a_stranded_browser_spec(tmp_path)))

    breaking = summary.index("mean a feature DOES NOT WORK")
    untidy = summary.index("untidy rather than broken")
    assert breaking < summary.index("app/package.json has no script that runs app/ui.pw.test.mjs") < untidy
    assert untidy < summary.index("no test mentions addTask")
