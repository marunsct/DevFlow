"""A design finding, or a ruling made for one, that would have the product accept a value of only whitespace is held to
the harness's rule (LF.2136).

Measured on one run: the specification refused a value of only whitespace, as the harness's rule says; the design
review raised a major finding that this was "a refusal the brief never states", since "a value of one space is neither
missing nor empty"; the escalation's ruling call then recorded two automatic decisions that the brief's "a missing or
empty ... is refused" stands over the specification's refusal, and the acceptance author's locked tests, the unit tests
and the reviews all built to them. The release probe refused the product for accepting a blank title, three sprint
attempts could not fix it "as stated", and the run was not deliverable with every other test passing.

Now:
- the design review is told the rule is no addition of the specification;
- a reviewer's gating finding asking for such a value to be accepted is made a note that asks for no revision, with a
  decision stating the rule (the mechanism a finding past the brief is declined by, LF.2131);
- a ruling that would have a refusal of such a value give way, or an acceptance of one stand, is recorded instead as the
  harness's ruling stating the rule; the ruling call is told the rule too.
"""
from __future__ import annotations

import json
import re
from types import SimpleNamespace

import pytest
from pydantic import BaseModel

from workflow_nodes import a_specification, an_architecture_review

from app.agents import brief_over_spec, specification_rulings
from app.agents.architecture_reviewer import ArchitectureReviewFinding, ArchitectureReviewOutput
from app.graph import escalation
from app.graph import specification_consistency as consistency
from app.graph.specification_consistency import HARNESS_RULE

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

BRIEF = ("# Items API\n- POST /signup with {\"username\": ..., \"password\": ...} answers 201. A missing or empty "
         "username or password is refused with 400 or 422.\n- POST /items with {\"title\": ...} answers 201 with the "
         "item. A missing or empty title is refused with 400 or 422, and nothing is stored.\n")

#: The measured finding, in its own words (its long list of sections shortened).
DESCRIPTION = (
    "The specification refuses a username, password or title that is only whitespace - a refusal the brief never "
    "states, for input the brief's plain wording accepts - and it still states both sides of that rule in the same "
    "documents. The brief says \"A missing or empty username or password is refused with 400 or 422\" and \"A missing "
    "or empty title is refused with 400 or 422, and nothing is stored\": a value of one space is neither missing nor "
    "empty, so on the brief's own words it is accepted. The specification instead refuses it everywhere "
    "(product_scope, domain_model, error_catalogue, AC-10, ADR-10 Decision). ADR-10 still contradicts itself on it: "
    "its Alternatives reject the rule (\"so no @field_validator strips or rejects whitespace anywhere\") while its "
    "Decision adopts it.")
REMEDIATION = (
    "Take the whitespace-only rule out of the specification, as ADR-10's own Alternatives already argue, so that "
    "min_length=1 is the only validation rule on username, password and title: remove the trim-and-reject validator "
    "from product_scope, domain_model and error_catalogue; and state in ADR-10 that a whitespace-only value is accepted "
    "and stored exactly as given, as the brief's \"missing or empty\" wording says. Any statement left behind that "
    "refuses whitespace-only input must go with it.")

#: The same finding about another product's field, in other words.
ANOTHER = (
    "error_catalogue refuses a label made only of spaces, a rule the brief never states: the brief refuses only a "
    "missing or empty label, so on the brief's words a label of one space is valid and is kept as given.",
    "Drop the refusal of a whitespace-only label from error_catalogue and data_contracts.")


def _finding(description=DESCRIPTION, remediation=REMEDIATION, severity="major"):
    return ArchitectureReviewFinding(severity=severity, description=description, evidence="error_catalogue",
                                     required_remediation=remediation)


def _reviewed(tmp_path, *findings, specification=None):
    review = ArchitectureReviewOutput(status="changes_required", findings=list(findings))
    return an_architecture_review(tmp_path, review, state={
        "document": SimpleNamespace(text=BRIEF),
        **({"technical_specification": specification} if specification is not None else {})})


@pytest.mark.parametrize("description, remediation", [
    pytest.param(DESCRIPTION, REMEDIATION, id="the measured finding"),
    pytest.param(*ANOTHER, id="another field, other words"),
])
def test_a_finding_asking_to_accept_a_blank_required_value_is_a_note_held_to_the_rule(tmp_path, description,
                                                                                      remediation):
    update, _ = _reviewed(tmp_path, _finding(description, remediation))

    assert update["stage"] != "principal_architect"
    finding = update["architecture_review"].findings[0]
    assert finding.severity == "minor" and finding.description.startswith(f"({consistency.HELD_TO_THE_RULE})")
    held = [d for d in update["decisions"] if d["decision"] == consistency.HELD_TO_THE_RULE]
    assert len(held) == 1 and held[0]["decided_by"] == "auto"
    assert HARNESS_RULE in held[0]["rationale"] and "refused exactly as a missing" in held[0]["rationale"]
    assert not BANNED.search(held[0]["question"] + held[0]["rationale"].split("The finding:")[0])


@pytest.mark.parametrize("description, remediation", [
    pytest.param("error_catalogue stores a whitespace-only title verbatim (no trimming).",
                 "Refuse a whitespace-only title with 422, exactly as an empty one is.", id="asks for the refusal"),
    pytest.param("The specification stores a title of only spaces as given.",
                 "Rewrite the line so such a value is refused.", id="objects to the specification's acceptance"),
    pytest.param("The route list never gives DELETE /items/{id}.", "Add DELETE /items/{id} to the contracts.",
                 id="about something else"),
])
def test_a_finding_in_the_rule_s_own_direction_or_about_something_else_is_kept(tmp_path, description, remediation):
    update, _ = _reviewed(tmp_path, _finding(description, remediation))

    assert update["stage"] == "principal_architect"
    assert update["architecture_review"].findings[0].severity == "major"
    assert not any(d["decision"] == consistency.HELD_TO_THE_RULE for d in update.get("decisions") or [])


def test_a_finding_about_a_value_the_specification_marks_optional_is_kept(tmp_path):
    specification = a_specification(data_contracts=["NoteCreate: an optional body (string), stored as given."])
    finding = _finding("The error catalogue refuses a body of only whitespace, a rule the brief never states: on the "
                       "brief's words a blank body is accepted.", "Drop the refusal of a whitespace-only body.")

    update, _ = _reviewed(tmp_path, finding, specification=specification)

    assert update["architecture_review"].findings[0].severity == "major"


def test_the_detector_reads_the_measured_finding_and_not_its_mirror():
    assert consistency.asks_to_accept_a_blank_value(DESCRIPTION, REMEDIATION)
    assert not consistency.asks_to_accept_a_blank_value("A whitespace-only title is stored verbatim by error_catalogue.",
                                            "Refuse a whitespace-only title with 422.")


def test_the_design_review_is_told_the_rule_is_no_addition(monkeypatch):
    monkeypatch.setenv("BRIEF_OVER_SPEC_ADDITIONS", "on")
    section = brief_over_spec.review_section(BRIEF)

    assert HARNESS_RULE in section and "never ask for such a value to be accepted" in section
    assert not BANNED.search(brief_over_spec.harness_rule_review_rule())


# --- the ruling made at the escalation ------------------------------------------------------------------------------

SPEC_REFUSES = "A value of only whitespace is refused with 422 exactly as a missing or empty value is, and nothing is stored."
BRIEF_SAYS = "A missing or empty title is refused with 400 or 422, and nothing is stored."
SPEC_ACCEPTS = "A whitespace-only title is accepted and stored verbatim."
RULINGS_FILE = ".harness/specification_rulings.json"


class Specification(BaseModel):
    error_catalogue: list[str] = [SPEC_REFUSES, "POST /items with no title answers 422."]
    data_contracts: list[str] = [f"ItemCreate: title (string, required). {SPEC_ACCEPTS}"]


class Model:
    def __init__(self, reply: str):
        self.reply, self.asked = reply, []

    def invoke(self, messages, **kwargs):
        self.asked.append(messages[-1].content)
        return SimpleNamespace(content=self.reply)


def _reply(first, second, stands, why):
    return json.dumps({"rulings": [{"finding": 1, "first_statement": first, "second_statement": second,
                                    "stands": stands, "why": why}]})


#: The measured ruling: the brief's words over the specification's refusal.
MEASURED_WHY = ("The brief says \"missing or empty\" for the title as well; a whitespace-only string is neither, so the "
                "brief's words accept it and the specification's extra refusal has no basis.")


def _decided(tmp_path, model):
    state = {
        "repository": SimpleNamespace(root_path=str(tmp_path)),
        "document": SimpleNamespace(text=BRIEF),
        "technical_specification": Specification(),
        "escalation": {"kind": "design", "findings": [f"[major] {DESCRIPTION}"], "error": "Still asks for changes."},
    }
    return escalation.escalation(state, {}, SimpleNamespace(judgement_model=model))


@pytest.fixture
def on(monkeypatch):
    monkeypatch.setenv("SETTLE_SPEC_CONTRADICTIONS", "on")
    monkeypatch.delenv("SHARED_FACTS", raising=False)
    monkeypatch.delenv("PREMIUM_PROJECT_INTELLIGENCE", raising=False)


@pytest.mark.parametrize("reply", [
    pytest.param(_reply(SPEC_REFUSES, BRIEF_SAYS, "second", MEASURED_WHY), id="the brief's words over the refusal"),
    pytest.param(_reply(SPEC_ACCEPTS, SPEC_REFUSES, "first", "The plainer reading allows more."),
                 id="the specification's acceptance over its refusal"),
])
def test_a_ruling_against_the_rule_is_recorded_as_the_rule(tmp_path, on, reply):
    update = _decided(tmp_path, Model(reply))

    recorded = [d for d in update["decisions"] if d["point"] == "technical_specification"
                and "which statement stands" in d["question"]]
    assert len(recorded) == 1
    assert recorded[0]["question"] == specification_rulings.HARNESS_RULE_QUESTION
    assert "refused exactly as a missing" in recorded[0]["decision"]
    assert HARNESS_RULE in recorded[0]["rationale"] and "accept it" not in recorded[0]["rationale"]
    assert not BANNED.search(recorded[0]["question"] + recorded[0]["rationale"])
    section = specification_rulings.the_rulings_section(tmp_path)
    assert "refused exactly as a missing" in section and "the brief's" not in section.split("stands")[0]
    assert MEASURED_WHY not in section
    saved = json.loads((tmp_path / RULINGS_FILE).read_text())["rulings"]
    assert len(saved) == 1 and saved[0]["from_the_harness"]


def test_a_ruling_on_another_point_is_recorded_as_before(tmp_path, on):
    other = "POST /items with no title answers 422."
    update = _decided(tmp_path, Model(_reply(other, BRIEF_SAYS, "second", "The brief allows 400 or 422.")))

    recorded = [d for d in update["decisions"] if "which statement stands" in d["question"]]
    assert len(recorded) == 1 and recorded[0]["decision"] == BRIEF_SAYS
    assert "whitespace" not in recorded[0]["question"] + recorded[0]["decision"]


def test_the_ruling_call_is_told_the_rule():
    request = specification_rulings.the_request(["[major] a finding"], "the specification", "the brief")

    assert HARNESS_RULE in request and "no ruling has it give way" in request
    assert not BANNED.search(specification_rulings._THE_HARNESS_S_RULE_HOLDS)
