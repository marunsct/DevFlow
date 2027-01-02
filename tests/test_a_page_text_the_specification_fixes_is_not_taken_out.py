"""A text the specification fixes for a named control is not taken out to pass a locked test, nor shipped without a word
of it missing (LF.2471).

Measured on a page product: the specification gave a region's text as a word and the number, and the first build showed
it. Locked tests wanted the number alone; a fixer took the word out, and the run was called plainly delivered.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

import the_fix_stage
from a_locked_suite import locked, measured, ran
from the_fix_stage import a_defect, a_state

from app.acceptance import fixed_page_text, suite
from app.completion_verdict import DELIVERED_WITH_KNOWN_DEFECTS, verdict
from app.graph import delivery

SAYS = ('- Open orders: a region with role="region" and accessible name "Open orders" (found by that name), whose text is '
        "`Open: N` in bold. Its value comes from the server.\n")
TEST = "test_ac1_the_count_falls"
FAILURE = ("Error: expect(locator).toHaveText(expected) failed\n\nLocator: getByRole('region', { name: 'Open orders' })\n"
           'Expected: "%s"\nReceived: "%s"\n')


@pytest.mark.parametrize("sentence, wanted, got, first", [
    (SAYS, "2", "Open: 2", True),
    (SAYS, "Open: 3", "Open: 2", False),
    (SAYS, "2", "3", False),
    (SAYS.replace("`Open: N`", "`No orders yet`"), "2", "No orders yet", False),
    (SAYS.replace("in bold", "once an order is placed"), "2", "Open: 2", False),
    (SAYS + 'The region named "Open orders" reads `{n} open orders`.\n', "2", "Open: 2", False),
], ids=["the fixed text refused", "the same text, another number", "the product does not show it",
        "nothing filled in", "for a moment only", "the specification gives two"])
def test_only_a_test_that_refuses_the_fixed_text_is_judged_first(sentence, wanted, got, first):
    assert bool(fixed_page_text.judged_first(sentence, FAILURE % (wanted, got))) is first


def test_such_a_test_goes_to_the_dispute_at_its_first_failure(tmp_path, monkeypatch):
    monkeypatch.setattr("app.stacks.scaffold.sandbox_runner",
                        lambda root: lambda argv, category, project: {"returncode": 1, "stdout": ""})
    locked(tmp_path, {"test_page.py": f"def {TEST}(page):\n    assert page.region('Open orders') == '2'\n"},
           {TEST: "failed"}, messages={TEST: FAILURE % ("2", "Open: 2")})
    (tmp_path / "docs").mkdir(exist_ok=True)
    (tmp_path / "docs" / "technical_specification.md").write_text(SAYS)

    update, seen = the_fix_stage.run(tmp_path, a_state(
        tmp_path, a_defect(f"[AC-1] {TEST} fails"), document=SimpleNamespace(text="The page shows the open orders.")))

    assert seen.events == [] and update["stage"] == "acceptance_dispute"
    assert "`Open: N`" in update["dispute_reason"] and "Unless the brief itself" in update["dispute_reason"]
    assert "locked contested" not in update["dispute_reason"]


@pytest.mark.parametrize("shown, gaps", [('"2"', 1), ('"Open: 2"', 0)])
def test_a_page_that_ships_without_the_words_is_delivered_with_a_known_defect(tmp_path, monkeypatch, shown, gaps):
    locked(tmp_path, {"test_page.py": f"def {TEST}(page):\n    assert page\n"})
    page = f'- main:\n  - region "Open orders": {shown}\n  - heading "Add"'

    def run(root, **_):
        measured(root, {TEST: "passed"}, shows=page)
        return ran({TEST: "passed"})

    monkeypatch.setattr(suite, "run", run)
    monkeypatch.setattr("app.graph.workflow._stop_if_cancelled", lambda run_id: None)

    update = delivery.release(
        {"repository": SimpleNamespace(root_path=str(tmp_path)), "product_intake": SimpleNamespace(product_name="Shop"),
         "technical_specification": {"interface_design": [SAYS]}}, {"configurable": {"thread_id": "t"}}, None)

    found = [gap for gap in map(str, update.get("completion_gaps") or []) if '"Open orders"' in gap]
    assert len(found) == gaps
    assert (verdict(found) == DELIVERED_WITH_KNOWN_DEFECTS) is bool(gaps)
