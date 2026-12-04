"""A thing the brief lets move from any of its values to any other is never held to a fixed order (LF.2063).

Measured on one run, a silent loss: the brief said a record moves from any of its three quoted values to any other.
The specification made one control that steps through them in a fixed order ("cycles: 'a' -> 'b' -> 'c' -> 'a'"),
the design review let it stand, and every locked test pressed that control once, twice or three times and checked the
value it landed on. The suite was green over five criteria and the run delivered; a person could not set a value
directly, and 6 of 10 hidden tests failed. An earlier run of the same brief offered from the first value only the
second. So: the design review is told such a design narrows the brief, the workflow finds the fixed order in the
specification's words, and the suite is sent back - and, still locked, blocks the release - when it reaches two or
more of those values by pressing one control again with nothing chosen between.
"""
from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.acceptance import suite
from app.acceptance.criteria import number
from app.graph import workflow
from app.stacks import pack_named
from app.stacks.scaffold import scaffold
from workflow_nodes import a_specification, an_architecture_review

BANNED = re.compile(r"\b(task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

# Wrapped inside a quote on purpose: briefs are hard-wrapped prose.
BRIEF = """# Posts

I write short posts and want a page to keep them on, with a small service behind it.

I add a post by typing its heading. A new post starts as "draft". I can move a post to "in
review" and then to "published", and sometimes I take one back, so any state to any other is fine.

I'd like to see only the posts in one state, and then all of them again.
"""

ADD = """  await page.goto('/');
  await page.getByLabel('Heading', { exact: true }).fill('Spring notes');
  await page.getByRole('button', { name: 'Keep', exact: true }).click();
  const item = page.getByRole('listitem').filter({ hasText: 'Spring notes' });
"""

STEPPED = """  await item.getByRole('button', { name: 'Next state', exact: true }).click();
  await expect(item).toContainText('in review');
  await item.getByRole('button', { name: 'Next state', exact: true }).click();
  await expect(item).toContainText('published');
"""


def _suite(tmp_path: Path, body: str, title: str = "[AC-2] a post moves on", brief: str = BRIEF) -> Path:
    pack = pack_named("browser-javascript")

    def smoke(argv, category, wd):
        unit = list(argv) == pack.commands(wd)["unit_test"]
        report = tmp_path / wd / (pack.unit_report if unit else pack.acceptance_report)
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text("<testsuites><testcase name='smoke'/></testsuites>")
        return {"returncode": "0"}

    assert scaffold(tmp_path, pack, "posts", "Posts", run=smoke).ok
    suite.save_criteria(tmp_path, number(brief))
    acceptance = tmp_path / "posts" / "acceptance"
    acceptance.mkdir(parents=True, exist_ok=True)
    (acceptance / "posts.spec.js").write_text(
        "import { test, expect } from '@playwright/test';\n\n"
        f"test('{title}', async ({{ page }}) => {{\n{ADD}{body}}});\n")
    return tmp_path


def test_the_brief_s_values_are_read_across_a_wrapped_line():
    from app.analysis.interface_checks import values_the_brief_lets_move_freely

    values, sentence = values_the_brief_lets_move_freely(BRIEF)

    assert values == ["draft", "in review", "published"]
    assert "any state to any other is fine" in sentence


@pytest.mark.parametrize("brief", [
    # The brief keeps an order: stepping on is what it asks for.
    BRIEF.replace("and sometimes I take one back, so any state to any other is fine", "always in that order"),
    # Two values: a control that swaps them is a move from either to the other.
    'A post is "draft" or "published", and I flip it back and forth.\n',
    # Values not quoted are not read: a value read wrong would hold a right product to it.
    "A post is a draft, in review or published, and any state to any other is fine.\n",
], ids=["an-order-kept", "two-values", "values-not-quoted"])
def test_a_brief_that_lets_no_three_quoted_values_move_freely_names_none(brief):
    from app.analysis.interface_checks import values_the_brief_lets_move_freely

    assert values_the_brief_lets_move_freely(brief) == ([], "")


def test_a_suite_reaching_the_values_by_pressing_one_control_again_is_sent_back(tmp_path):
    root = _suite(tmp_path, STEPPED)

    found = suite.values_reached_by_stepping_one_control(root, BRIEF)

    assert len(found) == 1
    assert '"Next state"' in found[0] and '"in review", "published"' in found[0]
    assert "[AC-2] a post moves on" in found[0] and "any state to any other is fine" in found[0]


@pytest.mark.parametrize("body", [
    # A value chosen from a list of them, then kept: the press only keeps what was chosen.
    """  await item.getByLabel('State', { exact: true }).selectOption('in review');
  await item.getByRole('button', { name: 'Save', exact: true }).click();
  await expect(item).toContainText('in review');
  await item.getByLabel('State', { exact: true }).selectOption('published');
  await item.getByRole('button', { name: 'Save', exact: true }).click();
  await expect(item).toContainText('published');
""",
    # One control per value, each saying the value it sets.
    """  await item.getByRole('button', { name: 'In review', exact: true }).click();
  await expect(item).toContainText('in review');
  await item.getByRole('button', { name: 'Published', exact: true }).click();
  await expect(item).toContainText('published');
""",
    """  await item.getByRole('radio', { name: 'Published', exact: true }).check();
  await expect(item).toContainText('published');
  await item.getByRole('radio', { name: 'Draft', exact: true }).check();
  await expect(item).toContainText('draft');
""",
    # A control that lands on one value only.
    """  await item.getByRole('button', { name: 'Next state', exact: true }).click();
  await expect(item).toContainText('in review');
""",
], ids=["chosen-then-kept", "a-control-per-value", "a-choice-per-value", "one-value-landed-on"])
def test_a_suite_that_sets_each_value_by_a_choice_saying_it_is_left_alone(tmp_path, body):
    root = _suite(tmp_path, body)

    assert suite.values_reached_by_stepping_one_control(root, BRIEF) == []


def test_a_stepping_control_the_brief_itself_names_is_left_alone(tmp_path):
    named = BRIEF + '\nEach post has a control named "Next state".\n'
    root = _suite(tmp_path, STEPPED, brief=named)

    assert suite.values_reached_by_stepping_one_control(root, named) == []


def test_at_release_such_a_suite_still_locked_means_the_product_may_not_work():
    from app.completion_verdict import split

    gap = suite.STEPPED_AT_RELEASE + 'The brief says: "x" `[AC-2] t` reach "b", "c" by pressing "Next".'

    may_not_work, to_know = split([gap])

    assert may_not_work == [gap] and to_know == []


def test_the_finding_the_writers_read_uses_none_of_the_banned_words(tmp_path):
    root = _suite(tmp_path, STEPPED, title="[AC-2] moves")

    found = suite.values_reached_by_stepping_one_control(root, BRIEF)

    assert found and not BANNED.search(found[0])


CYCLES = "Status Control Behaviour: pressing the state control cycles: 'draft' -> 'in review' -> 'published' -> 'draft'."


def _state(**more):
    return {"technical_specification": a_specification(interface_design=[CYCLES]),
            "document": SimpleNamespace(text=BRIEF), **more}


def test_the_design_review_sends_back_a_specification_that_steps_through_them_in_order(tmp_path):
    update, _ = an_architecture_review(
        tmp_path, workflow.ArchitectureReviewOutput(status="approved", findings=[]), state=_state(),
        patches={"app.graph.workflow._free_moves_held_to_an_order": workflow._free_moves_held_to_an_order})

    finding = update["architecture_review"].findings[-1]
    assert update["specification_free_moves_checked"] is True and update["stage"] == "principal_architect"
    assert finding.severity == "major" and "cycles: 'draft' -> 'in review'" in finding.description
    assert '"draft", "in review", "published"' in finding.required_remediation
    assert not BANNED.search(finding.description + finding.required_remediation + finding.evidence)


@pytest.mark.parametrize("line", [
    "Each post shows a list of its states, 'draft', 'in review' and 'published'; choosing one sets it.",
    "The state control's lifecycle: created with the post; 'draft', 'in review' and 'published' are its options.",
    "Moves between 'draft', 'in review' and 'published' cycle freely in any direction.",
], ids=["a-choice-list", "a-noun-not-a-step", "says-any"])
def test_a_specification_that_lets_each_value_be_chosen_is_not_sent_back(line):
    state = {**_state(), "technical_specification": a_specification(interface_design=[line])}

    assert workflow._free_moves_held_to_an_order(state, "") is None


def test_it_is_not_raised_twice_nor_on_the_last_revision():
    assert workflow._free_moves_held_to_an_order(_state(specification_free_moves_checked=True), CYCLES) is None
    spent = workflow.MAX_ARCHITECTURE_REVISIONS - 1
    assert workflow._free_moves_held_to_an_order(_state(architecture_revision_count=spent), CYCLES) is None
    assert workflow._free_moves_held_to_an_order(_state(), CYCLES) is not None


def test_the_design_review_is_told_a_fixed_order_narrows_free_moves(monkeypatch):
    monkeypatch.setenv("BRIEF_OVER_SPEC_ADDITIONS", "on")
    from app.agents.architecture_reviewer import build_architecture_review_request

    said = " ".join(build_architecture_review_request("The specification.", "/nowhere", BRIEF)["messages"][0]
                    ["content"].split())

    assert "every other value is one choice away from each value" in said
    assert "offers from some value only some of the others, narrows what the brief allows" in said


def test_the_design_review_s_new_rule_uses_none_of_the_banned_words():
    from app.agents import brief_over_spec

    assert not BANNED.search(brief_over_spec.FREE_MOVES_REVIEW_RULE)
