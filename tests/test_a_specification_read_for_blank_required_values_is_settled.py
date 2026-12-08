"""A specification is read by one call for lines that accept a required value of only whitespace, and the lines it
names are settled to a refusal - on the first draft and on a revision (LF.2092 follow-up 3).

Measured: after ten phrasings had been added to the mechanical check one by one, a final specification still said
in words it did not match that a title of only spaces is accepted - "A title that contains only whitespace (for
example "   ") is not missing and not empty, so it is accepted and stored exactly as given", a decision record's
"Tests ... assert that a whitespace-only title is stored and returned unchanged" - beside an advice line that refused
it. The build, the locked criteria and the unit tests copied the acceptance, and the product lost the hidden edge.
"""
from __future__ import annotations

import json
import re

import pytest
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from workflow_nodes import a_specification, an_architect, an_architect_state

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

#: Three lines of the measured final specification, none of which the mechanical check finds.
WHOLE_RULE = ('POST /notes - missing title (the field is absent from the JSON object): refused with status 400 and body '
              '{"error": "Title must be a non-empty string"}; nothing is stored. This is the whole title rule and it is '
              'the same for POST and PUT: a title is refused only when it is absent, null, not a string, or a '
              'zero-length string. A title that contains only whitespace (for example "   ") is not missing and not '
              'empty, so it is accepted and stored exactly as given.')
TESTS_ASSERT = ("Tests assert 400 for a missing, null, non-string or empty title on both verbs, and assert that a "
                "whitespace-only title is stored and returned unchanged.")
SPACES_KEPT = ("A title of spaces is stored as spaces, which some readers might expect to be refused; the brief does "
               "not ask for that.")
#: The advice line of the same specification, which refuses it.
ADVICE_REFUSES = ("DB-5: adopted - error_catalogue (a whitespace-only title is refused exactly as a missing or empty "
                  "title is with the same status and message and nothing is stored)")
#: A road not taken, recorded as such: never shown, never rewritten.
NOT_CHOSEN = ("Treating a title that is only whitespace as empty by trimming it before the length check (rejected: the "
              "brief says only 'missing or empty').")

WHOLE_RULE_REFUSED = ('POST /notes - missing, null, non-string, empty or whitespace-only title: refused with status 400 '
                      'and body {"error": "Title must be a non-empty string"}; nothing is stored.')
TESTS_REFUSED = "Tests assert 400 for a missing, null, non-string, empty or whitespace-only title on both verbs."
SPACES_REFUSED = "A title of spaces is refused with 400 exactly as an empty one, and nothing is stored."


class _Reader(BaseChatModel):
    """The model endpoint: answers the reading request with `named`, the settling request with `rewrites`, and
    records every request."""

    asked: list = []
    named: str = '{"accepting": []}'
    rewrites: list = []

    @property
    def _llm_type(self) -> str:
        return "stand-in"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        text = str(messages[-1].content)
        self.asked.append(text)
        if '"accepting"' in text:
            reply = self.named
        elif "harness rule" in text:
            reply = json.dumps({"lines": [{"section": s, "old": o, "new": n} for s, o, n in self.rewrites]})
        else:
            reply = "{}"
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=reply))])


def _reader(named, *rewrites):
    reader = _Reader()
    reader.asked, reader.named, reader.rewrites = [], named, list(rewrites)
    return reader


def _reading(model):
    return [text for text in model.asked if '"accepting"' in text]


def _numbered(request, line):
    """The number the reading request gives `line`."""
    return int(re.search(r"\[(\d+)\] `[a-z_]+`: " + re.escape(line[:80]), request).group(1))


def _measured_draft():
    from app.agents.principal_architect import ArchitectureDecisionRecord

    record = ArchitectureDecisionRecord(
        title="The title rule", context="The brief refuses a missing or empty title.", alternatives=[NOT_CHOSEN],
        decision="One code, 400, for both verbs.", rationale="The brief permits either code.",
        trade_offs=[SPACES_KEPT], consequences=[TESTS_ASSERT])
    return a_specification(error_catalogue=[WHOLE_RULE, "GET /notes/{id} of an unknown id answers 404"],
                           specialist_advice_decisions=[ADVICE_REFUSES], decisions=[record])


def _architect(tmp_path, model, draft, **state):
    update, _, _ = an_architect(an_architect_state(tmp_path, **state), draft, patches={
        "app.models.build_default_chat_model": lambda *args, **kwargs: model,
    })
    return update["technical_specification"]


class _NamesTheMeasuredLines(_Reader):
    """Names the three accepting lines by the numbers the request gives them."""

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        text = str(messages[-1].content)
        if '"accepting"' in text:
            self.named = json.dumps({"accepting": [_numbered(text, line)
                                                   for line in (WHOLE_RULE, TESTS_ASSERT, SPACES_KEPT)]})
        return super()._generate(messages, stop, run_manager, **kwargs)


def _measured_reader():
    reader = _NamesTheMeasuredLines()
    reader.asked = []
    reader.rewrites = [("error_catalogue", WHOLE_RULE, WHOLE_RULE_REFUSED), ("decisions", TESTS_ASSERT, TESTS_REFUSED),
                       ("decisions", SPACES_KEPT, SPACES_REFUSED)]
    return reader


def test_the_mechanical_check_alone_finds_none_of_the_measured_lines():
    from app.graph.specification_consistency import harness_rule_disagreements

    assert harness_rule_disagreements(_measured_draft()) == []


def test_lines_the_reading_call_names_are_settled_to_a_refusal_in_the_first_draft(tmp_path):
    model = _measured_reader()

    specification = _architect(tmp_path, model, _measured_draft())

    assert specification.error_catalogue == [WHOLE_RULE_REFUSED, "GET /notes/{id} of an unknown id answers 404"]
    assert specification.decisions[0].trade_offs == [SPACES_REFUSED]
    assert specification.decisions[0].consequences == [TESTS_REFUSED]
    assert specification.decisions[0].alternatives == [NOT_CHOSEN]
    assert specification.specialist_advice_decisions == [ADVICE_REFUSES]
    assert len(_reading(model)) == 1


def test_lines_the_reading_call_names_are_settled_in_a_revision(tmp_path):
    model = _measured_reader()

    specification = _architect(tmp_path, model, _measured_draft(), technical_specification=a_specification(),
                               revision_comments=["Name the port."])

    assert specification.error_catalogue[0] == WHOLE_RULE_REFUSED
    assert specification.decisions[0].consequences == [TESTS_REFUSED]
    assert len(_reading(model)) == 1


def test_the_reading_request_shows_the_rule_and_the_decided_lines_but_not_a_road_not_taken(tmp_path):
    model = _measured_reader()

    _architect(tmp_path, model, _measured_draft())

    request = _reading(model)[0]
    assert "only whitespace once trimmed" in request and "same status" in request
    assert all(line[:80] in request for line in (WHOLE_RULE, TESTS_ASSERT, SPACES_KEPT, ADVICE_REFUSES))
    assert NOT_CHOSEN not in request


def test_the_reading_request_avoids_the_banned_words():
    from app.graph.specification_meaning import blank_audit_request

    assert not BANNED.search(blank_audit_request([("error_catalogue", "a line")]).replace("a line", ""))


def test_nothing_named_leaves_the_draft_as_it_was(tmp_path):
    model = _reader('{"accepting": []}')

    specification = _architect(tmp_path, model, _measured_draft())

    assert specification == _measured_draft()
    assert not [text for text in model.asked if "harness rule" in text]


def test_a_draft_that_never_speaks_of_whitespace_is_not_read(tmp_path):
    model = _reader('{"accepting": [1]}')

    _architect(tmp_path, model, a_specification(error_catalogue=["A missing title answers 400; nothing is stored"]))

    assert model.asked == []


@pytest.mark.parametrize("reply", [
    "", "not json at all", '{"accepting": "all of them"}', '{"accepting": [0, 999, true]}', "[1, 2]",
])
def test_a_reply_that_names_nothing_usable_leaves_the_draft_as_it_was(tmp_path, reply):
    model = _reader(reply)

    specification = _architect(tmp_path, model, _measured_draft())

    assert specification == _measured_draft()


def test_a_long_draft_is_read_by_its_statements_about_blank_and_required_values():
    from app.graph.specification_meaning import AUDIT_MOST_CHARACTERS, blank_audit_statements

    filler = [f"Component {number} handles one part of the routing with care and logs each request it serves."
              for number in range(400)]
    specification = a_specification(component_boundaries=filler,
                                     error_catalogue=[WHOLE_RULE, "The title is a required string."])

    shown = blank_audit_statements(specification)

    assert ("error_catalogue", " ".join(WHOLE_RULE.split())) in shown
    assert ("error_catalogue", "The title is a required string.") in shown
    assert not any(section == "component_boundaries" for section, _ in shown)
    assert sum(len(line) for _, line in shown) <= AUDIT_MOST_CHARACTERS
