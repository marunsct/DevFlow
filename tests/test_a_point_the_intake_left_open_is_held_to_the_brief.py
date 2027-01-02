"""A point the intake left open may not be decided by the specification with a rule the brief does not state (LF.2451,
behind `OPEN_POINTS_HELD_TO_THE_BRIEF`; frozen-week review 2026-12-30, section 6 item 7).

Measured over a week of runs: the intake asked whether a person who cancelled may sign up again for the same
workshop, answered "as the brief states it, nothing added", and the specification then refused it ("signing up again
after cancelling is refused with 409"); every locked test followed, and the hidden test that signs the person up again
failed. The design review called it "follows the brief's plain words". The texts below are cut from those runs. The
judgement model is the edge stood in for.
"""
from __future__ import annotations

import json
import re
from types import SimpleNamespace

from langchain_core.messages import AIMessage

from app.agents.assumptions import MARK
from app.graph import open_points, workflow
from workflow_nodes import a_specification, an_architecture_review

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

BRIEF = """# Workshop sign-ups

People sign up for a workshop with their name. While there are places left they get one; once it is full they go on a
waiting list, first come, first served. Anyone can cancel. When someone with a place cancels, the first person on the
waiting list gets that place straight away.

The same person can't sign up twice for one workshop, but they can sign up for different ones.
"""
QUESTION = "May someone who cancelled later sign up again for the same workshop?"
REFUSED = "AC-4 Signing up again after cancelling is refused with 409 and the cancelled sign-up is kept."
DECISIONS = [
    {"id": "DR-3", "point": "product_intake", "question": QUESTION,
     "decision": "as the brief states it, nothing added",
     "rationale": f"{MARK}: the brief does not say, and the specification needs an answer to build to."},
    {"id": "DR-6", "point": "stack", "question": "Which stack?", "decision": "Python", "rationale": "the brief"},
]
SPECIFICATION = a_specification(
    acceptance_criteria=["AC-1 A sign-up gets a place while places are left.", REFUSED],
    error_catalogue=["409 already signed up for this workshop: the name has a sign-up for it, cancelled or not."])
GIVES = "People sign up for a workshop with their name. While there are places left they get one"
HELD = {"statements": [{"quote": REFUSED, "kind": "refusal", "brief": GIVES,
                        "why": "refuses a second sign-up after a cancellation the brief does not refuse"}]}


class Model:
    """The judgement model at its edge: answers each request with `reply`, and records the requests."""

    def __init__(self, reply):
        self.reply = reply if isinstance(reply, str) else json.dumps(reply)
        self.requests: list[str] = []

    def invoke(self, messages, **_):
        self.requests.append("\n".join(str(m.content) for m in messages))
        return AIMessage(content=self.reply)


def _reviewed(tmp_path, monkeypatch, model, *, switch="on", decisions=DECISIONS):
    monkeypatch.setenv("OPEN_POINTS_HELD_TO_THE_BRIEF", switch)
    update, _ = an_architecture_review(
        tmp_path, workflow.ArchitectureReviewOutput(status="approved", findings=[]),
        state={"technical_specification": SPECIFICATION, "document": SimpleNamespace(text=BRIEF),
               "decisions": decisions},
        patches={"app.graph.workflow._an_open_point_the_specification_decides":
                 workflow._an_open_point_the_specification_decides,
                 "app.graph.context.a_model_to_call": lambda ctx, preferred=None: model})
    return update


def test_a_refusal_the_specification_adds_on_an_open_point_is_sent_back_at_the_design_review(tmp_path, monkeypatch):
    update = _reviewed(tmp_path, monkeypatch, Model(HELD))

    finding = update["architecture_review"].findings[-1]
    assert update["stage"] == "principal_architect" and update["specification_open_points_checked"] is True
    assert finding.severity == "major" and REFUSED in finding.description and QUESTION in finding.description
    assert "no refusal the brief does not state" in finding.required_remediation


def test_the_point_is_read_with_the_specification_s_statements_on_it(tmp_path, monkeypatch):
    model = Model(HELD)

    _reviewed(tmp_path, monkeypatch, model)

    asked = model.requests[0]
    assert QUESTION in asked and "Anyone can cancel" in asked
    assert REFUSED in asked and "cancelled or not" in asked
    assert "Which stack?" not in asked and "AC-1 A sign-up gets a place" not in asked


def test_with_the_switch_off_the_model_is_not_asked_and_the_review_stands(tmp_path, monkeypatch):
    model = Model(HELD)

    update = _reviewed(tmp_path, monkeypatch, model, switch="off")

    assert update["architecture_review"].findings == [] and model.requests == []


def test_a_quote_found_nowhere_in_the_specification_is_not_held(tmp_path, monkeypatch):
    made_up = {"statements": [{**HELD["statements"][0], "quote": "A cancelled person can never sign up again anywhere."}]}

    update = _reviewed(tmp_path, monkeypatch, Model(made_up))

    assert update["architecture_review"].findings == []


def test_a_quote_of_the_brief_s_own_words_is_not_held(tmp_path, monkeypatch):
    the_brief_s = "The same person can't sign up twice for one workshop, but they can sign up for different ones."
    specification = a_specification(acceptance_criteria=[the_brief_s])
    monkeypatch.setenv("OPEN_POINTS_HELD_TO_THE_BRIEF", "on")
    reply = {"statements": [{"quote": the_brief_s, "kind": "refusal", "brief": "", "why": ""}]}

    held = open_points.held_at_the_review(None, BRIEF, specification, DECISIONS,
                                          open_points.ask_with(lambda: Model(reply)))

    assert held == []


def test_a_quote_the_reply_repeats_is_held_once():
    point = open_points.open_points(DECISIONS)[0]
    repeated = open_points.Reading.model_validate({"statements": HELD["statements"] * 3})

    held = open_points.held_from(point, repeated, BRIEF, [REFUSED])

    assert [h.quote for h in held] == [REFUSED]


def test_an_answer_the_brief_gives_is_no_open_point():
    answered = [{**DECISIONS[0], "rationale": "The brief says so."}, DECISIONS[1]]

    assert open_points.open_points(answered) == []
    assert [p.id for p in open_points.open_points(DECISIONS)] == ["DR-3"]


def test_an_unchanged_specification_is_not_asked_about_twice(tmp_path, monkeypatch):
    monkeypatch.setenv("OPEN_POINTS_HELD_TO_THE_BRIEF", "on")
    model = Model(HELD)
    ask = open_points.ask_with(lambda: model)
    first = open_points.held_at_the_review(tmp_path, BRIEF, SPECIFICATION, DECISIONS, ask)

    again = open_points.held_at_the_review(tmp_path, BRIEF, SPECIFICATION, DECISIONS, ask)

    assert again == first and len(first) == 1 and len(model.requests) == 1


def test_it_is_not_raised_twice_nor_on_the_last_revision(monkeypatch):
    monkeypatch.setenv("OPEN_POINTS_HELD_TO_THE_BRIEF", "on")
    spent = workflow.MAX_ARCHITECTURE_REVISIONS - 1
    state = {"technical_specification": SPECIFICATION, "document": SimpleNamespace(text=BRIEF), "decisions": DECISIONS}

    assert workflow._an_open_point_the_specification_decides({**state, "specification_open_points_checked": True},
                                                             "") is None
    assert workflow._an_open_point_the_specification_decides({**state, "architecture_revision_count": spent}, "") is None


def test_the_model_is_told_what_the_specification_may_not_add():
    asked = open_points.request(BRIEF, open_points.open_points(DECISIONS)[0], [REFUSED])

    assert "refuses or forbids something the brief does not refuse" in asked
    assert "adds a rule or a limit the brief does not state" in asked
    assert "changes a value or result the brief defines" in asked
    assert "Copy each quote word for word" in asked
    assert "how a line of output is written or laid out" in asked
    assert "goes beyond the brief even where a sentence of the brief can be argued to imply it" in asked
    assert "even by one unit through rounding or a remainder handed to some and not others" in asked


def test_what_the_model_and_the_architect_are_told_avoids_the_banned_words():
    point = open_points.open_points(DECISIONS)[0]
    held = open_points.held_from(point, open_points.Reading.model_validate(HELD), BRIEF, [REFUSED])
    description, remediation = open_points.finding_text(held)
    told = [open_points.SYSTEM, open_points.request(BRIEF, point, [REFUSED]), description, remediation]

    assert [text for text in told if BANNED.search(text)] == []
