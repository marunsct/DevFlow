"""A browser test runner that is installed and that no test uses is no browser test.

One completed run listed `@playwright/test` in its devDependencies, wrote no spec
that imports it, and shipped on four unit tests of its state module. The check
for a UI with no browser test was satisfied by the manifest line alone.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.analysis.integration_checks import _missing_playwright_for_ui, _source_files, summarise_integration


def _product(tmp_path: Path, extra: dict[str, str] | None = None) -> Path:
    app = tmp_path / "app"
    (app / "tests").mkdir(parents=True)
    (app / "package.json").write_text(json.dumps({
        "type": "module", "scripts": {"test": "jest"},
        "devDependencies": {"jest": "^29.7.0", "@playwright/test": "^1.45.0"},
    }), encoding="utf-8")
    (app / "index.html").write_text('<html><body><script type="module" src="app.js"></script></body></html>', encoding="utf-8")
    (app / "app.js").write_text("export const add = (a) => a;\n", encoding="utf-8")
    (app / "tests" / "state.test.js").write_text("import { add } from '../app.js';\ntest('x', () => expect(add(1)).toBe(1));\n", encoding="utf-8")
    for name, text in (extra or {}).items():
        (app / "tests" / name).write_text(text, encoding="utf-8")
    return tmp_path


def test_installed_and_unused_is_reported_as_breaking(tmp_path: Path) -> None:
    root = _product(tmp_path)

    assert "no test imports it" in summarise_integration(root).split("DOES NOT WORK")[1].split("untidy")[0]


@pytest.mark.parametrize("extra", [
    {"ui.spec.js": "import { test, expect } from '@playwright/test';\n"
                   "test('adds', async ({ page }) => { await page.goto('/'); });\n"},
    # Measured on one run: every page test was Python Playwright, and this asked for a JavaScript one.
    {"test_ui.py": "from playwright.sync_api import Page, expect\n\n\ndef test_saves(page: Page):\n    page.goto('/')\n"},
], ids=["a-spec-that-imports-it", "a-python-page-test"])
def test_a_page_test_that_uses_it_answers_it(tmp_path: Path, extra) -> None:
    root = _product(tmp_path, extra)

    assert _missing_playwright_for_ui(_source_files(root), root, None) == []


def test_a_python_file_that_only_mentions_it_does_not(tmp_path: Path) -> None:
    root = _product(tmp_path, {"test_notes.py": "# playwright is installed for later\nx = 1\n"})

    assert len(_missing_playwright_for_ui(_source_files(root), root, None)) == 1
