"""A stuck sprint's undelivered share is counted by its tests too, a criterion by this run's own tests, and a chain can go
on from a part that is nearly done (M2.26)."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.acceptance import junit, suite
from app.acceptance.criteria import number
from app.acceptance.regression_contract import mark_seeded
from app.graph import chained_parts, escalation
from app.tools.version_control import commit_all, initialise_repository

BANNED = re.compile(r"\b(task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
BRIEF = "# Brief\n## Features\n- List prices at `GET /prices`\n- Filter prices\n- Delete a price\n"
CONFIG = {"configurable": {"thread_id": "t"}}


def _measured(root: Path, outcomes: dict[str, tuple[int, int]]) -> None:
    """The locked suite's last run: (passed, failed) tests of each criterion."""
    (root / ".project-directory").write_text("prices\n")
    suite.save_criteria(root, number(BRIEF))
    spec = root / "prices" / "acceptance" / "prices.spec.js"
    spec.parent.mkdir(parents=True, exist_ok=True)
    tests = [(f"[{item}] t{k}", "passed" if k < passed else "failed")
             for item, (passed, failed) in outcomes.items() for k in range(passed + failed)]
    spec.write_text("".join(f"test('{name}', ()=>{{}});\n" for name, _ in tests))
    suite.lock(root)
    report = junit.Report(found=True, tests=[junit.TestResult(name=name, outcome=outcome) for name, outcome in tests])
    suite._judged(root, suite.AcceptanceResult(ran=True, command="npm test", report=report), True)


def _stuck(root: Path, **extra) -> dict:
    return {"repository": SimpleNamespace(root_path=str(root)), "current_sprint_index": 0, "sprint_replan_count": 3,
            "sprint_plan": SimpleNamespace(sprints=[SimpleNamespace(goal="Prices", criteria=["AC-1", "AC-2", "AC-3"],
                                                                    dependencies=[])]),
            "escalation": {"error": "stuck"}, **extra}


def test_a_few_failing_tests_of_wide_criteria_do_not_stop_the_run_as_half_undelivered(tmp_path):
    _measured(tmp_path, {"AC-1": (33, 2), "AC-2": (5, 2), "AC-3": (6, 0)})

    update = escalation.escalation(_stuck(tmp_path), CONFIG, None)

    assert update["stage"] != "failed"
    assert set(suite.deferred(tmp_path)) == {"AC-1", "AC-2"}


def test_criteria_most_of_whose_tests_fail_still_stop_it(tmp_path):
    _measured(tmp_path, {"AC-1": (1, 9), "AC-2": (0, 7), "AC-3": (6, 0)})

    update = escalation.escalation(_stuck(tmp_path), CONFIG, None)

    assert update["stage"] == "failed" and "more than half the product" in update["decisions"][-1]["rationale"]


# --- A later part's criteria are its own ------------------------------------------------------------------------------

def _a_later_part(tmp_path: Path, earlier: str, own: str) -> Path:
    folder = tmp_path / "prices" / "acceptance"
    folder.mkdir(parents=True)
    (tmp_path / ".project-directory").write_text("prices\n")
    (folder / "first.spec.js").write_text(f"test('{earlier}', () => {{}});\n")
    initialise_repository(tmp_path)
    commit_all(tmp_path, "The part before")
    head = subprocess.run(["git", "-C", str(tmp_path), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    mark_seeded(tmp_path, {"type": "run", "run_id": "r", "commit": head})
    (folder / "second.spec.js").write_text(f"test('{own}', () => {{}});\n")
    suite.save_criteria(tmp_path, number(BRIEF))
    return tmp_path


def _status(root: Path, outcomes: dict[str, str]) -> str:
    report = junit.Report(found=True, tests=[junit.TestResult(name=n, outcome=o) for n, o in outcomes.items()])
    return suite._judged(root, suite.AcceptanceResult(ran=True, report=report), False).criteria["AC-1"].status


def test_a_failing_test_of_the_part_before_does_not_fail_the_criterion_of_the_same_number(tmp_path):
    root = _a_later_part(tmp_path, "[AC-1] signs up", "[AC-1] lists prices")

    assert _status(root, {"[AC-1] signs up": "failed", "[AC-1] lists prices": "passed"}) == "passed"
    assert _status(root, {"[AC-1] signs up": "passed", "[AC-1] lists prices": "failed"}) == "failed"


def test_a_criterion_with_no_test_of_this_run_keeps_the_one_it_has(tmp_path):
    root = _a_later_part(tmp_path, "[AC-1] signs up", "[AC-2] filters")

    assert _status(root, {"[AC-1] signs up": "failed", "[AC-2] filters": "passed"}) == "failed"


# --- The chain goes on from a part that is nearly done ------------------------------------------------------------------

@pytest.fixture
def chained(monkeypatch):
    monkeypatch.setenv("MEDIUM_BRIEF_AS_CHAINED_PARTS", "on")


PARTS = {"parts": [{"title": "Prices", "run_id": "run-a", "freezes": "GET /prices", "brief": "b1"},
                   {"title": "Page", "run_id": "", "freezes": "", "brief": "# Page\n\nA page.\n"}], "this_part": 0}


def _a_part_stuck(root: Path, measured: dict) -> dict:
    _measured(root, measured)
    chained_parts.write(root, {"parts": PARTS["parts"]})
    return _stuck(root, chained_parts=PARTS, foundation_replanned_sprints=[0], sprint_replan_count=1)


@pytest.mark.parametrize("on, goes_on", [(True, True), (False, False)])
def test_a_part_all_but_a_few_of_whose_tests_pass_hands_what_is_open_to_the_next(
        tmp_path, chained, monkeypatch, on, goes_on):
    monkeypatch.setenv("CHAIN_GOES_ON_FROM_A_NEARLY_DONE_PART", "on" if on else "off")
    state = _a_part_stuck(tmp_path, {"AC-1": (18, 1), "AC-2": (9, 0), "AC-3": (9, 0)})

    update = escalation.escalation(state, CONFIG, None)

    assert (update["stage"] != "failed") is goes_on
    if not goes_on:
        return
    _measured(tmp_path, {"AC-1": (18, 1), "AC-2": (9, 0), "AC-3": (9, 0)})  # the release's own run of the suite
    plan = chained_parts.settle(tmp_path, "run-a", delivered=True)
    following = chained_parts.next_part(plan)
    assert following is not None and following["part"] == 2
    told = following["brief"].split("# Page", 1)[1]
    assert "List prices" in told and "[AC-1] t18" in told and not BANNED.search(told)
    assert "AC-1" in "".join(chained_parts.said(plan)), "the part's own page says what it left open"


def test_a_part_with_more_open_stops_as_before(tmp_path, chained, monkeypatch):
    monkeypatch.setenv("CHAIN_GOES_ON_FROM_A_NEARLY_DONE_PART", "on")

    update = escalation.escalation(_a_part_stuck(tmp_path, {"AC-1": (9, 6), "AC-2": (9, 0), "AC-3": (9, 0)}), CONFIG, None)

    assert update["stage"] == "failed"
