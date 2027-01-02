"""A locked test a fixer declared impossible is the first a dispute shows, and the whole of it is judged (LF.2472, LF.2473).

Measured on a medium run: the dispute held for such a test showed six others, its most at once, took it as ruled for,
and it was never judged. On another, the dispute corrected the line that failed and left the same mistake two lines
below it, and the sprint was planned again for a right product.
"""
from __future__ import annotations

import json
import re
from types import SimpleNamespace

import pytest

from a_locked_suite import locked

from app.agents import suite_dispute
from app.agents.specialists import SpecialistOutput
from app.graph import dispute_outcomes, locked_test_judged_first, workflow
from app.graph.nodes import reviews

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
NAMES = [f"test_ac{n}_case_number_{n}" for n in range(1, 10)]
BODY = "    stock = shop.order_one('tea')\n    assert shop.product('tea') == {before}_{n}\n"


@pytest.fixture
def dispute(tmp_path, monkeypatch):
    """Hold a dispute over nine failing tests with what the fixers said; (what the judge was asked, its record)."""
    locked(tmp_path, {"test_shop.py": "\n\n".join(
        f"def {name}(shop):\n" + BODY.format(before="before", n=n) for n, name in enumerate(NAMES, 1))},
        {name: "failed" for name in NAMES}, criteria=tuple(f"AC-{n}" for n in range(1, 10)))
    monkeypatch.setattr(workflow, "create_suite_dispute_agent", lambda **_: object())
    monkeypatch.setattr(workflow, "_the_locked_tests_still_failing",
                        lambda state: [(name, f"AC-{n}: it works", f"10 is not 9 in {name}") for n, name in enumerate(NAMES, 1)])

    def hold(outputs, attempt=0):
        asked = []
        monkeypatch.setattr(workflow, "_run_gated_agent", lambda state, config, *, initial_request, **_: (
            asked.append(initial_request["messages"][-1]["content"]),
            {"__suite_dispute__": suite_dispute.SuiteDispute(cannot_pass=[])})[1])
        state = {"repository": SimpleNamespace(root_path=str(tmp_path)), "document": SimpleNamespace(text="A shop."),
                 "specialist_outputs": outputs, "current_sprint_index": attempt}
        reviews.acceptance_dispute_node(state, {"configurable": {}}, SimpleNamespace(
            judgement_model=None, checkpointer=None, repo_root=str(tmp_path), allow_subdirectories=True))
        return asked[0], json.loads((tmp_path / dispute_outcomes.OUTCOMES_FILE).read_text().splitlines()[-1])

    return hold


@pytest.mark.parametrize("output", [
    SpecialistOutput(changed_files=[], blockers=[f"{NAMES[7]} orders one and expects the stock unchanged"]),
    SpecialistOutput(changed_files=[], decisions=["No change: `assert shop.product('tea') == before_8` cannot hold"]),
], ids=["named by its title", "named by its line"])
def test_the_declared_test_is_shown_first_with_what_was_said(dispute, output):
    asked, record = dispute({"defect_fix_1_0": output})

    assert record["shown"][0] == NAMES[7] and len(record["shown"]) == 6
    said = asked.split("What a builder or fixer said of these tests ---")[1].split("\n\n")[0]
    assert (output.blockers or output.decisions)[0] in said and "claim, not proof" in said
    assert not BANNED.search(said)


def test_one_with_no_room_is_recorded_and_first_at_the_next_dispute(dispute):
    outputs = {f"defect_fix_1_{n}": SpecialistOutput(changed_files=[], blockers=[f"{name} cannot pass"])
               for n, name in enumerate(NAMES[:7])}

    _, record = dispute(outputs)
    assert record["declared_not_shown"] == [NAMES[6]]

    _, after = dispute({}, attempt=1)
    assert after["shown"][0] == NAMES[6] and after["declared_not_shown"] == []


def test_a_test_the_judge_was_not_shown_is_not_taken_as_ruled_on(tmp_path, dispute):
    why = {name: ["a blocker names it"] for name in NAMES[:7]}
    locked_test_judged_first._awaiting(tmp_path, NAMES[:7], why, [])

    dispute({})

    assert locked_test_judged_first.ruling_on(tmp_path, NAMES[0])["supports"] == "the locked test"
    assert locked_test_judged_first.ruling_on(tmp_path, NAMES[6]) is None


def test_the_judge_is_told_to_read_every_line_of_a_test(monkeypatch):
    made = {}
    monkeypatch.setattr(suite_dispute, "create_role_agent", lambda **kwargs: made.update(kwargs))

    suite_dispute.create_suite_dispute_agent()

    told = " ".join(made["system_prompt"].split())
    assert "Judge the whole test, not only the line that failed" in told
    assert "give every line of it that is wrong and what each should be" in told
    assert "leaves out an input the interface requires" in told
    assert not BANNED.search(suite_dispute.EVERY_LINE_OF_THE_TEST)
