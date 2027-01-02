"""A repaired test that asks one control for another text than a passing test does goes back once (LF.2469).

Measured on a page product: a repair made one test expect a region to read a word and the number, while the passing
tests hold the same region to the number alone. It was locked unread, and no page could pass the suite.
"""
from __future__ import annotations

import re

import pytest

from a_locked_suite import locked, ran, sent_for_repair

from app.acceptance import repaired_against_the_suite as against
from app.acceptance import suite

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
REGION = "await expect(page.getByRole('region', { name: 'Open orders', exact: true }))"
HOLDS = f"test('[AC-1] the count falls', async ({{ page }}) => {{\n  {REGION}.toHaveText(String(before));\n}});\n"
MENDED = f"test('[AC-2] the count stays', async ({{ page }}) => {{\n  {REGION}.toHaveText(%s);\n}});\n"
WRONG = MENDED % "'0'"


def _repaired(root, expects: str) -> None:
    folder = locked(root, {"a.spec.js": HOLDS, "b.spec.js": WRONG}, pattern="*.spec.js")
    sent_for_repair(root, ["[AC-2] the count stays"])
    (folder / "b.spec.js").write_text(MENDED % expects)


FAILS = ran({"[AC-1] the count falls": "passed", "[AC-2] the count stays": "failed"})


def test_it_goes_back_once_with_both_lines_and_the_passing_test_may_be_changed(tmp_path):
    _repaired(tmp_path, "`Open orders: ${before}`")

    found = against.findings(tmp_path, FAILS)

    assert len(found) == 1
    assert "`Open orders: ${before}`" in found[0] and "toHaveText(String(before))" in found[0]
    assert "`[AC-1] the count falls`" in found[0] and "Decide from the brief" in found[0]
    assert not BANNED.search(found[0])
    assert against.findings(tmp_path, FAILS) == [], "sent back once"
    # The writers may settle it in the passing test too: its change is then not put back.
    spec = tmp_path / "shop" / "acceptance" / "a.spec.js"
    spec.write_text(HOLDS.replace("String(before)", "`Open orders: ${before}`"))
    assert suite.put_back_tests_the_repair_was_not_sent_for(tmp_path) == []


@pytest.mark.parametrize("expects, result", [
    ("String(after)", FAILS),
    ("`Open orders: ${before}`", ran({"[AC-1] the count falls": "passed", "[AC-2] the count stays": "passed"})),
    ("`Open orders: ${before}`", ran({"[AC-1] the count falls": "failed", "[AC-2] the count stays": "failed"})),
], ids=["another value of the same kind", "the repaired test passes", "the other test does not pass"])
def test_what_is_no_contradiction_is_not_sent_back(tmp_path, expects, result):
    _repaired(tmp_path, expects)

    assert against.findings(tmp_path, result) == []


def test_the_repaired_suite_is_not_locked_with_the_contradiction_unread(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from app.graph import acceptance_nodes

    _repaired(tmp_path, "`Open orders: ${before}`")
    monkeypatch.setattr(suite, "run", lambda *_, **__: FAILS)
    monkeypatch.setattr("app.agents.acceptance_reviewer.create_acceptance_reviewer_agent", lambda *_, **__: object())
    monkeypatch.setattr("app.graph.workflow._run_gated_agent", lambda state, config, *, output_key, next_stage, **_: {
        output_key: SimpleNamespace(approved=True, findings=[]), "stage": next_stage})

    update = acceptance_nodes.acceptance_review(
        {"repository": SimpleNamespace(root_path=str(tmp_path)), "acceptance_round": 1}, {"configurable": {}},
        acceptance_nodes.Context(model=None, judgement_model=None, checkpointer=None, repo_root=None))

    assert not suite.is_locked(tmp_path)
    assert any("toHaveText(String(before))" in str(line) for line in update["acceptance_feedback"])
