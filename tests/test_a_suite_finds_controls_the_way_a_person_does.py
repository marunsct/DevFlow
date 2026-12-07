"""An acceptance suite finds each control by the name a person sees, never by what nobody sees.

Measured on one run: the brief said a field was "labelled" with a name, QA's
locked suite found it by its placeholder, the product gave it a placeholder and
no label, and the suite passed. Three of the benchmark's hidden tests - which
find the field by its label - failed. The pack's own guide had recommended
`getByPlaceholder`.
"""

from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.acceptance import junit, suite
from app.acceptance.criteria import number
from app.graph import acceptance_nodes as nodes
from app.stacks import pack_named
from app.stacks.scaffold import scaffold

PAGES = ["browser-javascript", "browser-react", "fullstack-node"]
BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

BRIEF = """# Notes
## Features
- Add a note
"""


def _scaffolded(tmp_path: Path, spec: str, matchers: str = "") -> Path:
    """A scaffolded page project whose acceptance suite is `spec`; `matchers` is the runner's own type definitions."""
    pack = pack_named("browser-javascript")

    def smoke(argv, category, wd):
        unit = list(argv) == pack.commands(wd)["unit_test"]
        report = tmp_path / wd / (pack.unit_report if unit else pack.acceptance_report)
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text("<testsuites><testcase name='smoke'/></testsuites>")
        return {"returncode": "0"}

    assert scaffold(tmp_path, pack, "notes", "Notes", run=smoke).ok
    suite.save_criteria(tmp_path, number(BRIEF))
    acceptance = tmp_path / "notes" / "acceptance"
    acceptance.mkdir(parents=True, exist_ok=True)
    (acceptance / "notes.spec.js").write_text(spec)
    if matchers:
        types = tmp_path / "notes" / "node_modules" / "playwright" / "types"
        types.mkdir(parents=True, exist_ok=True)
        (types / "test.d.ts").write_text(f"interface Matchers {{\n{matchers}}}\n")
    return tmp_path


@pytest.mark.parametrize("name", PAGES)
def test_every_page_pack_tells_the_suite_writer_to_find_a_control_the_way_a_person_does(name) -> None:
    """LF.1590: the locked suite found a control the brief labelled by its role, which sees only that role, and passed
    a page that gave the label to a second element in each item; three hidden tests finding it by its label failed.
    Another locked suite `check()`ed the last record in a view of unfinished ones; the product rightly removed it,
    `check()` timed out, and two criteria were deferred on a product the hidden tests passed 10 of 10."""
    pack = pack_named(name)
    guide = " ".join(pack.acceptance_guide.split())

    assert "getByLabel(" in guide and "exact: true" in guide
    assert not re.search(r"`page\.getByPlaceholder`|`page\.getByTestId`", guide)
    assert pack.locators_nobody_sees
    assert "A control the brief says is labelled is found by that label" in guide
    assert "A role locator sees only elements of that role" in guide
    assert "matches only an element" in guide
    assert "is a `click()`, not `check()` or `uncheck()`" in guide


def test_the_rules_examples_are_not_any_one_product_s_and_carry_no_banned_word() -> None:
    from app.stacks.packs._javascript import FIND_CONTROLS, LABELLED_IS_FOUND_BY_ITS_LABEL

    for word in ("task", "tasks", "todo", "to-do", "title", "note", "notes", "description"):
        assert not re.search(rf"\b{re.escape(word)}\b", FIND_CONTROLS, re.I), word
    assert not BANNED.search(LABELLED_IS_FOUND_BY_ITS_LABEL)


@pytest.mark.parametrize(("body", "lines", "says"), [
    ("  await page.getByLabel('Name', { exact: true }).fill('x');\n"
     "  await page.getByPlaceholder('Details').fill('y');\n"
     "  await page.getByTestId('save').click();\n", "line(s) 3, 4", "getByPlaceholder('Details')"),
    # Naming only the first let QA fix that line and hear of the next a round later (line 16, then line 21).
    ("  const one = page.locator('.entry').filter({ hasText: 'a' });\n"
     "  await page.getByLabel('Name', { exact: true }).fill('x');\n"
     "  await expect(page.locator('.entry').filter({ hasText: 'b' })).toHaveCount(1);\n", "line(s) 2, 4", ""),
    # `locator('[role="listitem"]')` matches only an explicit attribute - never a plain `<li>`.
    ("  await page.getByLabel('Name', { exact: true }).fill('x');\n"
     "  await expect(page.locator('[role=\"listitem\"]')).toHaveCount(1);\n"
     "  await expect(page.getByRole('listitem')).toHaveCount(1);\n", "line(s) 3 ", ""),
], ids=["placeholder-and-test-id", "every-line-in-one-round", "css-selector-on-role"])
def test_a_control_found_by_what_nobody_sees_is_named_with_every_line(tmp_path, body, lines, says) -> None:
    root = _scaffolded(tmp_path, f"test('[AC-1] adds', async ({{ page }}) => {{\n{body}}});\n")

    [problem] = suite.locators_nobody_sees(root)

    assert lines in problem and says in problem


def test_a_suite_that_finds_them_by_name_is_not(tmp_path) -> None:
    root = _scaffolded(tmp_path, (
        "test('[AC-1] adds', async ({ page }) => {\n"
        "  await page.getByLabel('Details', { exact: true }).fill('y');\n"
        "  await page.getByRole('button', { name: 'Save', exact: true }).click();\n"
        "});\n"
    ))
    assert suite.locators_nobody_sees(root) == []


def test_the_acceptance_review_sends_it_back_to_qa(tmp_path, monkeypatch) -> None:
    root = _scaffolded(
        tmp_path, "test('[AC-1] adds', async ({ page }) => { await page.getByPlaceholder('Details').fill('y'); });\n")
    report = junit.Report(found=True, tests=[junit.TestResult(name="[AC-1] adds", outcome="failed", message="not found")])
    monkeypatch.setattr(suite, "run", lambda root: suite.AcceptanceResult(ran=True, command="npm run test:acceptance", report=report))
    state = {"repository": SimpleNamespace(root_path=str(root)), "acceptance_round": 1}

    update = nodes.acceptance_review(state, {"configurable": {"thread_id": "t"}}, None)

    assert update["stage"] == "acceptance_author"
    assert any("no person sees" in problem for problem in update["acceptance_feedback"])
    assert not suite.is_locked(root)


@pytest.mark.parametrize(("matchers", "body", "says"), [
    ("  toBeChecked(options?: {}): Promise<void>;\n  toHaveText<T>(x: T): void;\n",
     "  await expect(page.getByLabel('Done', { exact: true })).toBeChecked();\n"
     "  await expect(page.getByLabel('Done', { exact: true })).toBeUnchecked();\n"
     "  await expect(page.getByRole('listitem')).not.toHaveText('x');\n", ["line 3", "toBeUnchecked"]),
    # One run's suite built unique titles with `Math.random().toString(36)` and was sent back three times for
    # calling `toString`, which no runner defines.
    ("  toBeChecked(options?: {}): Promise<void>;\n",
     "  const name = () => `n-${Math.random().toString(36).slice(2)}`;\n"
     "  const when = new Date().toISOString();\n"
     "  await expect(page.getByLabel('Done', { exact: true })).toBeChecked();\n"
     "  await expect(\n    page.getByLabel('Done', { exact: true })\n  ).toBeUnchecked();\n",
     ["line 7", "toBeUnchecked"]),
    ("  toHaveAttribute(name: string, value: string): Promise<void>;\n",
     "  await expect(page.locator('#item')).notToHaveAttribute('hidden', '');\n", ["notToHaveAttribute"]),
    ("  toHaveAttribute(name: string, value: string): Promise<void>;\n",
     "  await expect(page.locator('#item')).not().toHaveAttribute('hidden', '');\n", ["calls `not`"]),
], ids=["undefined-matcher", "method-of-an-ordinary-value", "negative-matcher", "callable-not"])
def test_an_assertion_the_runner_does_not_define_is_named_once(tmp_path, matchers, body, says) -> None:
    root = _scaffolded(tmp_path, f"test('[AC-1] adds', async ({{ page }}) => {{\n{body}}});\n", matchers)

    [problem] = suite.assertions_that_do_not_exist(root)

    for words in says:
        assert words in problem


def test_without_the_runner_s_definitions_nothing_is_guessed(tmp_path) -> None:
    root = _scaffolded(tmp_path, "test('[AC-1] adds', async () => { expect(1).toBeAnything(); });\n")
    assert suite.assertions_that_do_not_exist(root) == []
