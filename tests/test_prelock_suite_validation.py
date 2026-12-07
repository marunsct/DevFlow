"""Before a suite is locked: a CommonJS `require` in an ES-module project and an un-awaited async helper are caught,
and a suite whose runner fails before any test runs is never locked."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from app.acceptance import suite
from app.stacks import contract, pack_named
from app.stacks.packs import _javascript as js

REQUIRED = "const { test, expect } = require('@playwright/test');\ntest('proves [AC-1]', async ({ page }) => {});\n"
UNAWAITED = (
    "import { test, expect } from '@playwright/test';\n"
    "const findElement = async (page, name) => page.getByRole('listitem');\n"
    "test('proves [AC-1]', async ({ page }) => {\n"
    "  const el = findElement(page, 'first');\n"
    "  await el.click();\n"
    "});\n"
)


def _acceptance_record(root: Path, criteria: list) -> None:
    (root / ".harness").mkdir(exist_ok=True)
    (root / ".harness" / "acceptance.json").write_text(json.dumps({
        "project": "my-app", "acceptance_dir": "acceptance", "criteria": criteria,
    }))


def _an_esm_project_whose_suite_holds(root: Path, spec: str, *, pack: bool = True) -> None:
    (root / "my-app" / "acceptance").mkdir(parents=True)
    (root / "my-app" / "package.json").write_text(json.dumps({"name": "my-app", "type": "module"}))
    (root / "my-app" / "acceptance" / "feature.spec.js").write_text(spec)
    _acceptance_record(root, [{"id": "AC-1", "text": "Something works"}])
    if pack:
        contract.write(root, pack_named("browser-javascript"), "my-app", "My App")


def test_a_require_in_an_es_module_project_is_caught(tmp_path: Path) -> None:
    _an_esm_project_whose_suite_holds(tmp_path, REQUIRED)

    [problem] = suite.tests_with_module_system_mismatch(tmp_path)

    assert "require" in problem and "type" in problem


def test_an_unawaited_async_helper_is_caught(tmp_path: Path) -> None:
    _an_esm_project_whose_suite_holds(tmp_path, UNAWAITED)

    [problem] = suite.tests_with_unawaited_async_helpers(tmp_path)

    assert "findElement" in problem and "await" in problem.lower()


def test_what_the_two_checks_say_names_no_product_word(tmp_path: Path) -> None:
    """Outside the test code they quote."""
    _an_esm_project_whose_suite_holds(tmp_path, REQUIRED.split("\n")[0] + "\n" + UNAWAITED.split("\n", 1)[1])

    told = [*suite.tests_with_module_system_mismatch(tmp_path), *suite.tests_with_unawaited_async_helpers(tmp_path)]

    assert len(told) == 2
    said = " ".join(re.sub(r"`[^`]*`", "", item) for item in told)
    assert not re.search(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)s?\b", said, re.I), said


def test_a_project_no_pack_set_up_is_not_checked_by_a_pack_s_rules(tmp_path: Path) -> None:
    _an_esm_project_whose_suite_holds(tmp_path, "const x = require('y');\n", pack=False)

    assert suite.tests_with_module_system_mismatch(tmp_path) == []


def test_acceptance_review_refuses_to_lock_unrunnable_suite(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from types import SimpleNamespace

    from app.acceptance.suite import AcceptanceResult
    from app.graph import acceptance_nodes

    _acceptance_record(tmp_path, [{"id": "AC-1", "text": "Something works"}])
    state = {"repository": SimpleNamespace(root_path=str(tmp_path)),
             "acceptance_round": acceptance_nodes.MAX_ACCEPTANCE_ROUNDS}
    context = SimpleNamespace(judgement_model=None, checkpointer=None, repo_root=str(tmp_path),
                              allow_subdirectories=True)
    unrunnable = AcceptanceResult(
        ran=False, exit_code=1, command="npm run test:acceptance",
        problem="the runner wrote no report; its output is below",
        output="ReferenceError: require is not defined in ES module scope",
    )
    monkeypatch.setattr(suite, "run", lambda root: unrunnable)

    update = acceptance_nodes.acceptance_review(state, {"configurable": {"thread_id": "t", "run_id": "r"}}, context)

    assert not suite.is_locked(tmp_path), "a suite whose runner failed to execute is never locked"
    assert update.get("stage") == "acceptance_author"


# Each below was a correct suite the checks sent back to QA, reproduced before it was fixed.

@pytest.mark.parametrize("code", [
    "test('[AC-1] a saved record is shown', async ({ page }) => {\n"
    "  await page.addInitScript(() => localStorage.setItem('records', '[]'));\n  await page.goto('/');\n});\n",
    "test('[AC-2] starts empty', async ({ page }) => {\n"
    "  // nothing is in localStorage at first\n  await page.goto('/');\n});\n",
], ids=["seeded-through-add-init-script", "a-comment-that-names-storage"])
def test_storage_set_up_correctly_is_not_refused(code) -> None:
    assert js.storage_before_page_open("import { test, expect } from '@playwright/test';\n" + code) == []


def test_helpers_awaited_together_are_not_refused_and_one_still_unawaited_is_found() -> None:
    awaited = (
        "async function add(page, title) { await page.getByLabel('Title').fill(title); }\n"
        "test('[AC-3] two', async ({ page }) => {\n"
        "  const done = await Promise.all([add(page, 'One'), add(page, 'Two')]);\n"
        "  add(page, 'Three').then(() => {});\n"
        "  return add(page, 'Four');\n"
        "});\n"
    )
    unawaited = (
        "const find = async (page) => page.getByRole('listitem');\n"
        "test('[AC-3] one', async ({ page }) => {\n"
        "  const item = find(page);\n"
        "  find(page).click();\n"
        "});\n"
    )
    assert js.unawaited_helpers(awaited) == []
    assert js.unawaited_helpers(unawaited) == [(3, "find"), (4, "find")]


@pytest.mark.parametrize("code", [
    "import { createRequire } from 'node:module';\nconst require = createRequire(import.meta.url);\n"
    "const fixtures = require('./fixtures.json');\n",
    "// require('x') would fail here\nimport { test } from '@playwright/test';\n",
], ids=["made-with-create-require", "in-a-comment"])
def test_a_require_that_works_in_an_es_module_is_not_refused(tmp_path, code) -> None:
    (tmp_path / "package.json").write_text(json.dumps({"type": "module"}))
    assert js.module_system_mismatch(tmp_path, tmp_path / "a.spec.js", code) == []
