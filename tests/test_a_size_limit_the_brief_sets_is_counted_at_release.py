"""A limit the brief sets on the product's lines of code is counted at release and named where it is missed (M2.28).

Measured on one run: the brief said "Maximum 500 lines of code", a specialist counted 551 lines and the harness 390
without blank lines and comments, and the delivery read plain "delivered" with only the first number in it.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app import completion_verdict
from app.acceptance import junit, suite
from app.acceptance.criteria import number
from app.graph import delivery, replay_at_release

BRIEF = "# Board\nA small service.\n## Constraints\n- Maximum 20 lines of code\n## Features\n- Add a record\n"


def _released(tmp_path, monkeypatch, product: str, brief: str = BRIEF) -> list[str]:
    """What the release says of the size of a product holding `product`."""
    (tmp_path / ".project-directory").write_text("board\n")
    (tmp_path / "board" / "acceptance").mkdir(parents=True)
    (tmp_path / "board" / "main.py").write_text(product)
    suite.save_criteria(tmp_path, number(brief))
    (tmp_path / "board" / "acceptance" / "board.spec.js").write_text("test('[AC-1] adds', ()=>{});\n")
    suite.lock(tmp_path)
    report = junit.Report(found=True, tests=[junit.TestResult(name="[AC-1] adds")])
    monkeypatch.setattr(suite, "run", lambda root: suite._judged(
        root, suite.AcceptanceResult(ran=True, command="npm run test:acceptance", report=report), True))
    monkeypatch.setattr("app.graph.workflow._stop_if_cancelled", lambda run_id: None)

    update = delivery.release({
        "repository": SimpleNamespace(root_path=str(tmp_path)), "document": SimpleNamespace(text=brief),
        "product_intake": SimpleNamespace(product_name="Board"),
        replay_at_release.HELD_ONCE: True,  # a small product with no start line is held for that once
    }, {"configurable": {"thread_id": "t"}}, None)
    assert update["completion_gaps"]  # released, not held
    return [str(gap) for gap in update["completion_gaps"] if "limit on" in str(gap) and "size" in str(gap)]


def _code(lines: int) -> str:
    return "".join(f"value_{n} = {n}\n" for n in range(lines))


def test_a_product_over_the_limit_is_delivered_with_a_known_defect(tmp_path, monkeypatch):
    [gap] = _released(tmp_path, monkeypatch, _code(25))

    assert "25 lines of code against a maximum of 20, 5 over" in gap
    assert completion_verdict.verdict([gap]) == completion_verdict.DELIVERED_WITH_KNOWN_DEFECTS


def test_a_limit_kept_only_without_blank_lines_and_comments_is_a_note_with_both_counts(tmp_path, monkeypatch):
    [gap] = _released(tmp_path, monkeypatch, _code(15) + "# a comment\n\n" * 5)

    assert "15 lines of code against a maximum of 20" in gap and "with them" in gap
    assert completion_verdict.verdict([gap]) == completion_verdict.DELIVERED


@pytest.mark.parametrize("brief", [
    BRIEF.replace("20", "200"),
    BRIEF.replace("Maximum 20 lines of code", "No function of more than 20 lines"),
    BRIEF.replace("Maximum 20 lines of code", "Maximum 20 lines of code in each file"),
    BRIEF.replace("Maximum 20 lines of code", "The report shows at most 20 lines"),
], ids=["within-it", "a-function-s", "a-file-s", "lines-of-output"])
def test_a_product_within_the_limit_or_another_limit_is_not_named(tmp_path, monkeypatch, brief):
    assert _released(tmp_path, monkeypatch, _code(25), brief) == []


@pytest.mark.parametrize("line, limit", [
    ("No more than 1,200 lines of code.", 1200), ("500 lines of code maximum", 500),
    ("A single page application, at most 300 lines of code", 300), ("Under 80 lines of source code", 80),
    ("Files are at most 80 lines of code", None),
])
def test_the_ways_a_brief_words_the_limit(line, limit):
    from app.analysis.size_limit_at_release import the_brief_s_limit

    assert the_brief_s_limit(line) == limit
