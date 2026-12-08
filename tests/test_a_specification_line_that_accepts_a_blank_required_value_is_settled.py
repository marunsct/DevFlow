"""A specification line that accepts a required value of only whitespace is found mechanically and settled to a
refusal before the design review (LF.2092).

The harness's rule: a value the product requires is refused when it is empty or only whitespace once trimmed, exactly
as when it is missing. Measured: on four runs of one family and a run of another, the first draft said the opposite -
"POST /notes with a whitespace-only title answers 201 and the note is stored with the title verbatim (no trimming)" -
the review accepted it, the acceptance author locked it and the unit tests copied it. The release probe then found a
title of only spaces accepted, every fix contradicted the locked suite, and the release was not deliverable. Two
later runs said it as a refusal that does not happen ("no refusal of whitespace-only titles", "no whitespace
rejection") or as a title kept untrimmed, which the first check took for refusals or missed.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from workflow_nodes import a_specification, an_architect, an_architect_state

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

NO_TRIMMING = ("AC-4 - No rule beyond the brief's: POST /notes with a whitespace-only title answers 201 and the note "
               "is stored with the title verbatim (no trimming)")
DECLINED = ("Accepting whitespace-only titles ... the brief states only the missing-or-empty-title rule; the spec "
            "explicitly declines to add")
LOCKED = "a whitespace-only title is accepted and stored verbatim"
CRITERION = "AC-6: a whitespace-only title is accepted and stored verbatim"
REFUSED = "AC-6: a whitespace-only title is refused with 400, exactly as a missing or empty one, and nothing is stored"
#: Lines two later runs wrote, each saying a refusal does not happen or the value is kept untrimmed.
NOT_REFUSED = ("Validation rules the brief does not state: no title length limit, no refusal of whitespace-only titles, "
               "no body length limit, no refusal of empty body")
ADOPTED = ("SR-8: adopted - decisions (title rule is exactly the brief's: refuse missing or empty; no trimming, no "
           "whitespace rejection, no length cap, no body requirement)")
UNTRIMMED = "title ... Per DB-3/BE-3/SR-8 the title is not trimmed"


def _harness_rule_lines(specification):
    from app.graph.specification_consistency import disagreements

    return [line for entry in disagreements(specification) if entry.kind == "harness rule" for line in entry.lines]


@pytest.mark.parametrize("section, line", [
    ("acceptance_criteria", NO_TRIMMING),
    ("open_questions", DECLINED),
    ("test_cases", LOCKED),
    ("acceptance_criteria", CRITERION),
    ("interface_contract", "POST /notes with a title of '   ' answers 201 with the stored note"),
    ("error_catalogue", "A name consisting only of spaces is stored as is."),
    ("data_contracts", NOT_REFUSED),
    ("specialist_advice_decisions", ADOPTED),
    ("domain_model", UNTRIMMED),
    ("error_catalogue", "The service does not refuse a whitespace-only title."),
    ("acceptance_criteria", "A whitespace-only name is not rejected."),
])
def test_a_line_accepting_a_required_value_of_only_whitespace_is_found(section, line):
    assert _harness_rule_lines(a_specification(**{section: [line]})) == [(section, " ".join(line.split()))]


@pytest.mark.parametrize("line", [
    "A whitespace-only title is refused with 400, exactly as a missing one is.",
    "POST /notes -> 201 with the note; 400 when the title is missing, empty or whitespace-only",
    "The body may be empty or whitespace-only and is stored as given.",
    "GET /notes answers 200 with every note, newest first",
    "Leading and trailing spaces are trimmed before storing",
    "Blank lines in the input are kept in the output",
    "A whitespace-only search query answers 200 with every note",
    "Alternatives: accept whitespace-only titles; trim and accept them if anything is left",
    "Whitespace-only titles are refused",
    "No title length limit",
    "A whitespace-only title is never accepted, and is not stored",
    "A whitespace-only title is not stored and rejected with 400",
])
def test_a_refusal_an_optional_value_or_an_unrelated_line_is_not_found(line):
    assert _harness_rule_lines(a_specification(acceptance_criteria=[line])) == []


def test_a_field_another_section_marks_optional_is_not_found():
    specification = a_specification(
        data_contracts=["Note: {id: integer, title: string (required), body: string (optional, default '')}"],
        acceptance_criteria=["a whitespace-only body is stored verbatim", LOCKED],
    )

    assert _harness_rule_lines(specification) == [("acceptance_criteria", LOCKED)]


def test_an_empty_body_marked_optional_is_judged_apart_from_the_title_in_one_list():
    specification = a_specification(
        data_contracts=["Note: {id: integer, title: string (required), body: string (optional, default '')}"],
        acceptance_criteria=["No refusal of an empty body", NOT_REFUSED],
    )

    assert _harness_rule_lines(specification) == [("acceptance_criteria", NOT_REFUSED)]


def test_a_title_kept_untrimmed_is_not_found_where_another_line_refuses_it_blank():
    specification = a_specification(domain_model=[UNTRIMMED],
                                    error_catalogue=["A whitespace-only title is refused with 400 and nothing is stored"])

    assert _harness_rule_lines(specification) == []


def test_the_real_draft_that_refuses_blank_titles_in_many_lines_is_not_found():
    """A stored first draft that names whitespace-only titles in a dozen lines, every one a refusal."""
    from app.agents.principal_architect import TechnicalSpecificationOutput

    captured = (Path(__file__).parent / "captured"
                / "technical-specification-a-malformed-file-stops-it-and-starts-it-empty.md").read_text("utf-8")
    sections: dict[str, list[str]] = {}
    name = ""
    for line in captured.splitlines():
        if line.startswith("## "):
            name = re.sub(r"\W+", "_", line[3:].strip().lower()).strip("_")
        elif name in TechnicalSpecificationOutput.model_fields and line.startswith("- "):
            sections.setdefault(name, []).append(line[2:].strip())
    sections.pop("product_scope", None)
    sections.pop("specialist_advice_and_decisions", None)
    assert sum("whitespace-only" in line for lines in sections.values() for line in lines) >= 4

    assert _harness_rule_lines(a_specification(**sections)) == []


def test_the_settling_request_states_the_rule_and_names_the_line():
    from app.graph.specification_consistency import disagreements, settle_request

    request = settle_request(disagreements(a_specification(acceptance_criteria=[CRITERION])))

    assert CRITERION in request
    assert "only whitespace once trimmed" in request and "as when it is missing" in request
    assert "same status" in request
    assert not BANNED.search(request.replace(CRITERION, ""))


class _Settler(BaseChatModel):
    """The model endpoint: rewrites the lines it is shown as `rewrites` says, and records what it is asked."""

    asked: list = []
    rewrites: list = []

    @property
    def _llm_type(self) -> str:
        return "stand-in"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        text = str(messages[-1].content)
        self.asked.append(text)
        reply = {"lines": self.rewrites} if "harness rule" in text else {}
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=json.dumps(reply)))])


def _settler(*rewrites):
    settler = _Settler()
    settler.asked, settler.rewrites = [], list(rewrites)
    return settler


def _architect(tmp_path, settler, draft, **state):
    update, _, _ = an_architect(an_architect_state(tmp_path, **state), draft, patches={
        "app.models.build_default_chat_model": lambda *args, **kwargs: settler,
    })
    return update["technical_specification"]


def test_the_first_draft_s_line_is_rewritten_to_a_refusal_before_its_review(tmp_path):
    settler = _settler({"section": "acceptance_criteria", "old": CRITERION, "new": REFUSED})

    specification = _architect(tmp_path, settler, a_specification(acceptance_criteria=[CRITERION, "AC-1: written"]))

    assert specification.acceptance_criteria == [REFUSED, "AC-1: written"]
    assert len([text for text in settler.asked if "harness rule" in text]) == 1


def test_a_decision_record_that_accepts_the_value_is_rewritten(tmp_path):
    from app.agents.principal_architect import ArchitectureDecisionRecord

    record = ArchitectureDecisionRecord(
        title="Titles", context="The brief refuses a missing or empty title.",
        alternatives=["Accept whitespace-only titles"], decision="Whitespace-only titles are accepted verbatim.",
        rationale="Nothing beyond the brief.")
    refused = "Whitespace-only titles are refused exactly as empty ones."
    settler = _settler({"section": "decisions", "old": record.decision, "new": refused})

    specification = _architect(tmp_path, settler, a_specification(decisions=[record]))

    assert specification.decisions[0].decision == refused
    assert specification.decisions[0].alternatives == ["Accept whitespace-only titles"]


def test_a_rewrite_that_still_accepts_the_value_is_not_taken(tmp_path):
    settler = _settler({"section": "acceptance_criteria", "old": CRITERION,
                        "new": "AC-6: a whitespace-only title answers 201 and is stored as given"})

    specification = _architect(tmp_path, settler, a_specification(acceptance_criteria=[CRITERION]))

    # Not taken: the line keeps its words, and is followed by the rule as the last resort (LF.2096).
    from app.graph.specification_consistency import rule_stated_for

    assert specification.acceptance_criteria == [f"{CRITERION} {rule_stated_for('title')}"]


def test_the_settling_request_keeps_an_advice_decision_s_id_and_decision():
    from app.graph.specification_consistency import disagreements, settle_request

    request = settle_request(disagreements(a_specification(specialist_advice_decisions=[ADOPTED])))

    assert ADOPTED in request
    assert "keeps its id, its decision" in request and "refused as a missing one" in request
    assert not BANNED.search(request.replace(ADOPTED, ""))


def test_a_revision_is_held_to_the_rule_too(tmp_path):
    settler = _settler({"section": "acceptance_criteria", "old": CRITERION, "new": REFUSED})
    draft = a_specification(acceptance_criteria=[CRITERION])

    specification = _architect(tmp_path, settler, draft, technical_specification=a_specification(),
                               revision_comments=["Name the port."])

    assert specification.acceptance_criteria == [REFUSED]
    settling = [text for text in settler.asked if "harness rule" in text]
    assert len(settling) == 1 and CRITERION in settling[0]


# --- a reply that rewrites only some of the lines ---------------------------------------------------------------------
#
# Measured on a later run: the settle calls ran, yet the final specification still accepted a title of only spaces in
# a criterion, two test-case rows, two decision records and a component line, and the locked criteria came from them.
# Of the first draft's eight such lines six were shown; the reply quoted JSON with its double quotes left bare, so none
# of it was read; the revision's reply put each line's "`section`: " before it, and quoted only the start of a long
# decision line, so none of its rewrites named a line shown.

UNIT_ROW = "AC-6 | Unit: parseInput keeps a whitespace-only title as-is | Steps: parse a title of spaces"
ACCEPTANCE_ROW = "AC-6 | Acceptance: POST /notes with a whitespace-only title answers 201 and stores it"
UNIT_REFUSED = "AC-6 | Unit: parseInput refuses a whitespace-only title as a missing one | Steps: parse a title of spaces"
ACCEPTANCE_REFUSED = "AC-6 | Acceptance: POST /notes with a whitespace-only title answers 400 and stores nothing"
SPACES_NAME = "A name consisting only of spaces is stored as is."
SPACES_NAME_REFUSED = "A name consisting only of spaces is refused with 400, as a missing one."
DECIDED = ("Invalid title (missing, not a string, or exactly \"\") -> 400, nothing stored. Titles are NOT trimmed (a "
           "whitespace-only title is valid; trimming would add a refusal the brief does not state) and no length "
           "limit exists, as the brief sets none.")
DECIDED_REFUSED = "Invalid title (missing, not a string, empty, or whitespace-only once trimmed) -> 400, nothing stored."


class _Replies(BaseChatModel):
    """The model endpoint: answers each settling request with the next reply, as written, and records the request."""

    asked: list = []
    replies: list = []

    @property
    def _llm_type(self) -> str:
        return "stand-in"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        text = str(messages[-1].content)
        self.asked.append(text)
        reply = self.replies.pop(0) if "harness rule" in text and self.replies else "{}"
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=reply))])


def _replies(*replies):
    model = _Replies()
    model.asked, model.replies = [], list(replies)
    return model


def _lines(*rewrites):
    return json.dumps({"lines": [{"section": section, "old": old, "new": new} for section, old, new in rewrites]})


def _a_draft_with_five_lines_that_accept():
    from app.agents.principal_architect import ArchitectureDecisionRecord

    return a_specification(
        acceptance_criteria=[CRITERION, "AC-1: written"], test_cases=[UNIT_ROW, ACCEPTANCE_ROW],
        error_catalogue=[SPACES_NAME],
        decisions=[ArchitectureDecisionRecord(title="Titles", context="The brief.", decision=DECIDED, rationale="r")])


def _settling(model):
    return [text for text in model.asked if "harness rule" in text]


def test_lines_the_first_rewrite_leaves_are_asked_for_once_more_and_settled(tmp_path):
    model = _replies(
        _lines(("acceptance_criteria", CRITERION, REFUSED), ("error_catalogue", SPACES_NAME, SPACES_NAME_REFUSED)),
        _lines(("test_cases", UNIT_ROW, UNIT_REFUSED), ("test_cases", ACCEPTANCE_ROW, ACCEPTANCE_REFUSED),
               ("decisions", DECIDED, DECIDED_REFUSED)),
    )

    specification = _architect(tmp_path, model, _a_draft_with_five_lines_that_accept())

    assert _harness_rule_lines(specification) == []
    assert specification.acceptance_criteria == [REFUSED, "AC-1: written"]
    assert specification.test_cases == [UNIT_REFUSED, ACCEPTANCE_REFUSED]
    assert specification.decisions[0].decision == DECIDED_REFUSED
    first, again = _settling(model)
    assert "left unchanged by the first rewrite" in again and "leaving none out" in again
    assert UNIT_ROW in again and CRITERION not in again
    assert not BANNED.search(again.split("--- The lines that disagree ---")[0])


def test_lines_still_left_after_the_second_call_are_not_asked_for_a_third_time(tmp_path):
    model = _replies(_lines(), _lines(), _lines())

    specification = _architect(tmp_path, model, _a_draft_with_five_lines_that_accept())

    from app.graph.specification_consistency import rule_stated_for

    assert len(_settling(model)) == 2
    # Left as written by both calls: each keeps its words and is followed by the rule (LF.2096).
    assert specification.test_cases == [f"{UNIT_ROW} {rule_stated_for('title')}",
                                        f"{ACCEPTANCE_ROW} {rule_stated_for('title')}"]
    assert _harness_rule_lines(specification) == []


def test_a_reply_with_bare_double_quotes_and_section_names_before_its_lines_is_still_taken(tmp_path):
    refused = 'AC-6: a whitespace-only title is refused with 400 {"error": "title must be a non-empty string"}'
    reply = ('```json\n{"lines": [{"section": "acceptance_criteria", "old": "`acceptance_criteria`: ' + CRITERION
             + '", "new": "`acceptance_criteria`: ' + refused + '"}]}\n```')
    model = _replies(reply)

    specification = _architect(tmp_path, model, a_specification(acceptance_criteria=[CRITERION]))

    assert specification.acceptance_criteria == [refused]
    assert len(_settling(model)) == 1


def test_a_reply_quoting_only_the_start_of_a_long_line_rewrites_that_line(tmp_path):
    model = _replies(_lines(("decisions", DECIDED[:120], DECIDED_REFUSED)))

    specification = _architect(tmp_path, model, _a_draft_with_five_lines_that_accept())

    assert specification.decisions[0].decision == DECIDED_REFUSED


def test_every_line_that_accepts_the_value_is_shown_in_the_first_request(tmp_path):
    rows = [f"AC-{number} | Acceptance: a whitespace-only title answers 201 (case {number})" for number in range(9)]
    model = _replies(_lines(), _lines())

    _architect(tmp_path, model, a_specification(test_cases=rows))

    assert all(row in _settling(model)[0] for row in rows)
