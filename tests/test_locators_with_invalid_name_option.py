"""Tests that acceptance tests calling locator(selector, { name: ... }) are caught.

In Playwright, locator(selector, options) only accepts has, hasNot, hasText, hasNotText.
Passing { name: ... } is silently ignored, causing the locator to match every element
matching the selector rather than filtering by accessible name.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.acceptance import suite
from app.stacks import contract, pack_named


def _problems(tmp_path: Path, line: str) -> list[str]:
    contract.write(tmp_path, pack_named("browser-javascript"), "notes", "Notes")
    suite_dir = tmp_path / "notes" / "acceptance"
    suite_dir.mkdir(parents=True)
    (suite_dir / "edit.spec.js").write_text(
        "import { test, expect } from '@playwright/test';\n\n"
        "test('[AC-1] control check', async ({ page }) => {\n"
        "  const item = page.getByRole('listitem');\n"
        f"  {line}\n"
        "});\n",
        encoding="utf-8",
    )
    return suite.locators_with_invalid_name_option(tmp_path)


def test_locator_with_name_option_is_caught(tmp_path: Path) -> None:
    (problem,) = _problems(tmp_path, "await expect(item.locator('span', { name: 'Target', exact: true })).toHaveCount(1);")

    assert "edit.spec.js" in problem
    assert "does not accept a name option" in problem


@pytest.mark.parametrize("line", [
    "await expect(item.getByRole('link', { name: 'Target', exact: true })).toHaveCount(1);",
    "await expect(item.locator('span', { hasText: 'Target' })).toHaveCount(1);",
])
def test_valid_locators_are_not_flagged(tmp_path: Path, line: str) -> None:
    assert _problems(tmp_path, line) == []
