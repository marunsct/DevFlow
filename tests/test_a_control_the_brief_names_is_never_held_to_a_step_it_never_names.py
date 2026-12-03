"""A control the brief says does something is never held by its tests to a step the brief never names (LF.2024).

Measured on one run: the brief said each item has a control named for removing it "that removes it"; the specification
added a prompt to confirm, the design review called it a deliberate choice, and every locked test pressed the named
control, checked only that the prompt's two controls showed, and pressed one of them. The suite was green and the run
delivered; pressing the named control alone removed nothing, and the hidden test of exactly that failed - a silent
loss. A product that does what the brief says never shows the prompt, so such a test cannot pass on it.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from app.acceptance import suite
from app.acceptance.criteria import number
from app.stacks import pack_named
from app.stacks.scaffold import scaffold

BANNED = re.compile(r"\b(task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

BRIEF = """# Notes
## Interface
- A text field labelled "Name" and a control named "Keep".
- Each note is an item of a list. Each has a control named "Archive" that hides it from the list.
- Each has a control named "Rename". It shows a field labelled "New name" and a control named "Store" that keeps it.
- Two controls named "Everything" and "Archived" choose which are shown.
"""

ADD = """  await page.goto('/');
  await page.getByLabel('Name', { exact: true }).fill('Groceries');
  await page.getByRole('button', { name: 'Keep', exact: true }).click();
  const item = page.getByRole('listitem').filter({ hasText: 'Groceries' });
"""


def _suite(tmp_path: Path, body: str, title: str = "[AC-2] archiving hides a note") -> Path:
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
    (acceptance / "notes.spec.js").write_text(
        "import { test, expect } from '@playwright/test';\n\n"
        f"test('{title}', async ({{ page }}) => {{\n{ADD}{body}}});\n")
    return tmp_path


def test_a_test_pressing_an_unnamed_control_straight_after_a_named_one_is_sent_back(tmp_path):
    root = _suite(tmp_path, """  const archive = item.getByRole('button', { name: 'Archive', exact: true });
  await archive.click();
  // The prompt the specification added.
  const yes = page.getByRole('button', { name: 'Yes, hide it', exact: true });
  await expect(yes).toBeVisible();
  await yes.click();
  await expect(item).toHaveCount(0);
""")

    found = suite.controls_held_to_a_step_the_brief_never_names(root, BRIEF)

    assert len(found) == 1
    assert '"Yes, hide it"' in found[0] and '"Archive"' in found[0]
    assert "[AC-2] archiving hides a note" in found[0]
    assert "that hides it from the list" in found[0]


@pytest.mark.parametrize("body", [
    # The named control's effect is checked before anything else is pressed.
    """  await item.getByRole('button', { name: 'Archive', exact: true }).click();
  await expect(item).toHaveCount(0);
  await page.getByRole('button', { name: 'Undo', exact: true }).click();
""",
    # What is pressed next is a control the brief names.
    """  await item.getByRole('button', { name: 'Archive', exact: true }).click();
  await page.getByRole('button', { name: 'Archived', exact: true }).click();
  await expect(item).toBeVisible();
""",
    # The press comes after a field was emptied: a refusal is tried, and its way out is the product's own.
    """  await item.getByRole('button', { name: 'Rename', exact: true }).click();
  await page.getByLabel('New name', { exact: true }).fill('');
  await page.getByRole('button', { name: 'Store', exact: true }).click();
  await page.getByRole('button', { name: 'Back', exact: true }).click();
  await expect(item).toBeVisible();
""",
    # A control whose effect brings up other named controls is not held to doing it alone.
    """  await item.getByRole('button', { name: 'Rename', exact: true }).click();
  await page.getByRole('button', { name: 'Back', exact: true }).click();
  await expect(item).toBeVisible();
""",
], ids=["its-effect-checked-first", "a-named-control-next", "after-a-field-emptied", "an-effect-that-shows-controls"])
def test_a_test_that_does_not_hold_a_named_control_to_an_unnamed_step_is_left_alone(tmp_path, body):
    root = _suite(tmp_path, body)

    assert suite.controls_held_to_a_step_the_brief_never_names(root, BRIEF) == []


def test_a_brief_that_says_no_control_s_effect_asks_nothing(tmp_path):
    root = _suite(tmp_path, """  await item.getByRole('button', { name: 'Archive', exact: true }).click();
  await page.getByRole('button', { name: 'Yes', exact: true }).click();
""")
    plain = '# Notes\n## Interface\n- Each note is an item of a list. Each has a control named "Archive".\n'

    assert suite.controls_held_to_a_step_the_brief_never_names(root, plain) == []


def test_at_release_such_a_test_still_locked_means_the_product_may_not_work():
    from app.completion_verdict import split

    gap = suite.HELD_TO_A_STEP_AT_RELEASE + 'The brief says: "x" `[AC-2] t` press "Yes", which the brief never names.'

    may_not_work, to_know = split([gap])

    assert may_not_work == [gap] and to_know == []


def test_the_finding_the_writers_read_uses_none_of_the_banned_words(tmp_path):
    root = _suite(tmp_path, """  await item.getByRole('button', { name: 'Archive', exact: true }).click();
  await page.getByRole('button', { name: 'Yes', exact: true }).click();
""", title="[AC-2] archive")

    found = suite.controls_held_to_a_step_the_brief_never_names(root, BRIEF)

    assert found and not BANNED.search(found[0])


def test_the_design_review_is_told_a_step_put_before_a_named_control_s_effect_is_an_addition(monkeypatch):
    monkeypatch.setenv("BRIEF_OVER_SPEC_ADDITIONS", "on")
    from app.agents.architecture_reviewer import build_architecture_review_request

    said = " ".join(build_architecture_review_request("The specification.", "/nowhere", BRIEF)["messages"][0]
                    ["content"].split())

    assert "a step the specification puts between them" in said
    assert "the brief's control alone must do what the brief says" in said


def test_the_design_review_s_new_rule_uses_none_of_the_banned_words(monkeypatch):
    monkeypatch.setenv("BRIEF_OVER_SPEC_ADDITIONS", "on")
    from app.agents import brief_over_spec

    rule = brief_over_spec.review_section(BRIEF).split("Where the brief names a control")[1]

    assert not BANNED.search(rule)


@pytest.mark.parametrize("name", ["browser-javascript", "browser-react", "browser-vue", "browser-svelte",
                                  "browser-angular", "fullstack-node", "fullstack-next", "fullstack-django"])
def test_every_pack_that_finds_controls_by_name_reads_a_test_s_steps(name):
    pack = pack_named(name)

    assert pack.finds_by_name and pack.page_steps is not None
