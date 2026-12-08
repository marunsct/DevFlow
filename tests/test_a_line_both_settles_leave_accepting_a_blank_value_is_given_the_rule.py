"""No line accepting a required value of only whitespace reaches the build, whatever the settle calls leave
(LF.2096).

Measured: the settle of LF.2092 ran on the first draft and on both revisions, yet the final specification still said
the opposite of the harness's rule in a step of the build order ("a whitespace-only title passes and is stored
verbatim - never call .trim()"), a test row asserting 201 for a title of spaces, and a whole decision record
("Nothing else is refused: a whitespace-only title ... is accepted with 201"), beside sections that refused it. The
build followed them and the hidden edge was lost. The causes, each tested here:
- the reading call was shown the statements within one budget, in the specification's order; the lines already
  refusing the value spent it, and the decision record, read last, was never shown;
- of the 21 lines it named, the 16 first were shown to the settle call; the rest were never asked for again;
- what both calls left was only logged: the pattern rechecked it, and missed these phrasings ("validation" in a
  test file's name and "never" said of trimming read as refusals, "nothing else is refused" not as a negated one);
- a revision's sections left empty were put back from the previous specification after the settle.
The lines below are the measured specification's, trimmed.
"""
from __future__ import annotations

import json
import re

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from workflow_nodes import a_specification, an_architect, an_architect_state

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

STEP = ('Step 3: `notes-api/src/app.ts` (continued) - Implement the POST /notes handler in full: parse JSON body '
        '(try/catch for SyntaxError -> 400), validate title (absent / not a string / exactly "" -> 400; a '
        'whitespace-only title passes and is stored verbatim - never call .trim()), validate body (present but '
        'non-string -> 400), coerce absent body to "", call store.create, return 201 with the note.')
README_STEP = ('Step 8: `notes-api/README.md` - Write the README documenting: the title rule (a title is refused with '
               '400 only when it is absent, not a string, or exactly the empty string ""; a whitespace-only title is '
               'accepted and stored verbatim, never trimmed); the error body format {"error": "<message>"}.')
TEST_ROW = ('AC-18 (Whitespace-only title accepted and stored verbatim): acceptance/validation.spec.js - capture the '
            'current note count from GET /notes; POST /notes with {"title":" ","body":"x"}; assert status 201 (a '
            'whitespace-only title is neither missing nor empty, so it is not refused); assert GET /notes lists one '
            'more note than the count captured before the request, proving it was stored.')
DECIDED = ('Refuse with 400 {"error":"title must be a non-empty string"} when title is absent from the JSON object, '
           'is not a string (number, boolean, object, array, null), or is the empty string "". Nothing else is '
           'refused: a whitespace-only title such as " " or "\\t" is a non-empty string, is accepted with 201, and '
           'is stored verbatim - the service never trims. No length cap is imposed.')
RATIONALE = ("The brief's rule is exactly 'missing or empty'; refusing whitespace-only or over-long titles would add "
             "a rule the brief does not state and refuse input it allows - a whitespace-only title is neither missing "
             "nor empty, it is a non-empty string, so it is stored as sent.")
TRADE_OFF = ('A title of " " (spaces only) is accepted and stored verbatim, so a caller can store a title that looks '
             "blank to a human reader - accepted: the brief's plain reading of 'missing or empty' is the boundary.")
NOT_CHOSEN = "Trim titles and reject whitespace-only (rejected: adds a rule the brief does not state)"
#: Lines of the same specification that refuse it: never touched.
CRITERION = ('AC-18: POST /notes with a whitespace-only title (e.g. " ") is refused: a whitespace-only title is '
             'treated exactly like a missing or empty one, the response is 400 {"error":"title must be a non-empty '
             'string"} and nothing is stored; GET /notes returns the same note count as before the request.')
CATALOGUE = ('POST /notes: title is absent from the JSON body, is not a string, or is empty or consists only of '
             'whitespace -> 400 {"error":"title must be a non-empty string"}; nothing is stored, note count unchanged.')
ACCEPTING = (STEP, README_STEP, TEST_ROW, DECIDED, RATIONALE, TRADE_OFF)


def _normal(line):
    return " ".join(line.split())


class _Model(BaseChatModel):
    """The model endpoint: the reading call names the statements `accepting` holds; a settle call rewrites nothing
    (or fails, with `fails`). Records every request."""

    asked: list = []
    accepting: list = []
    fails: bool = False

    @property
    def _llm_type(self) -> str:
        return "stand-in"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        text = str(messages[-1].content)
        self.asked.append(text)
        if '"accepting"' in text:
            numbers = [int(found.group(1)) for found in re.finditer(r"^\[(\d+)\] `[a-z_]+`: (.*)$", text, re.M)
                       if any(found.group(2).startswith(_normal(line)[:80]) for line in self.accepting)]
            reply = json.dumps({"accepting": numbers})
        elif "harness rule" in text:
            if self.fails:
                raise RuntimeError("the endpoint is down")
            reply = json.dumps({"lines": []})
        else:
            reply = "{}"
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=reply))])


def _model(*accepting, fails=False):
    model = _Model()
    model.asked, model.accepting, model.fails = [], list(accepting), fails
    return model


def _architect(tmp_path, model, draft, **state):
    update, _, _ = an_architect(an_architect_state(tmp_path, **state), draft, patches={
        "app.models.build_default_chat_model": lambda *args, **kwargs: model,
    })
    return update["technical_specification"]


def _the_measured_draft(**sections):
    from app.agents.principal_architect import ArchitectureDecisionRecord

    record = ArchitectureDecisionRecord(
        title="Title validation", context="The brief refuses a missing or empty title.", alternatives=[NOT_CHOSEN],
        decision=DECIDED, rationale=RATIONALE, trade_offs=[TRADE_OFF])
    return a_specification(**{"implementation_order": [STEP, README_STEP], "test_cases": [TEST_ROW],
                               "acceptance_criteria": [CRITERION], "error_catalogue": [CATALOGUE],
                               "decisions": [record], **sections})


def _stated(line, field_name="title"):
    from app.graph.specification_consistency import rule_stated_for

    return f"{_normal(line)} {rule_stated_for(field_name)}"


def _settling(model):
    return [text for text in model.asked if "harness rule" in text]


def _reading(model):
    return [text for text in model.asked if '"accepting"' in text]


# --- the last resort -------------------------------------------------------------------------------------------------

def test_lines_both_settle_calls_leave_keep_their_words_and_are_followed_by_the_rule(tmp_path):
    from app.graph.specification_consistency import harness_rule_disagreements

    model = _model(*ACCEPTING)

    specification = _architect(tmp_path, model, _the_measured_draft())

    assert len(_settling(model)) == 2
    assert specification.implementation_order == [_stated(STEP), _stated(README_STEP)]
    assert specification.test_cases == [_stated(TEST_ROW)]
    record = specification.decisions[0]
    assert (record.decision, record.rationale, record.trade_offs) == (
        _stated(DECIDED), _stated(RATIONALE), [_stated(TRADE_OFF)])
    assert record.alternatives == [NOT_CHOSEN] and record.title == "Title validation"
    assert specification.acceptance_criteria == [CRITERION] and specification.error_catalogue == [CATALOGUE]
    assert harness_rule_disagreements(specification) == []


def test_the_same_holds_on_a_revision(tmp_path):
    model = _model(*ACCEPTING)

    specification = _architect(tmp_path, model, _the_measured_draft(), technical_specification=a_specification(),
                               revision_comments=["Name the port."])

    assert specification.implementation_order == [_stated(STEP), _stated(README_STEP)]
    assert specification.decisions[0].decision == _stated(DECIDED)


def test_a_settle_call_that_fails_still_leaves_no_line_accepting_the_value(tmp_path):
    model = _model(fails=True)

    specification = _architect(tmp_path, model, a_specification(test_cases=[TEST_ROW, "AC-1: written"]))

    assert specification.test_cases == [_stated(TEST_ROW), "AC-1: written"]


def test_a_line_already_followed_by_the_rule_is_not_given_it_twice():
    from app.agents.principal_architect import TechnicalSpecificationOutput
    from app.graph.specification_consistency import settled

    once = settled(a_specification(implementation_order=[STEP]), _model(STEP), only_the_harness_rule=True)
    twice = settled(TechnicalSpecificationOutput.model_validate(once.model_dump()), _model(STEP),
                    only_the_harness_rule=True)

    assert twice.implementation_order == [_stated(STEP)]


def test_nothing_named_and_nothing_found_leaves_the_draft_as_it_was(tmp_path):
    draft = a_specification(acceptance_criteria=[CRITERION], error_catalogue=[CATALOGUE])

    assert _architect(tmp_path, _model(), draft) == draft


def test_the_rule_the_line_is_given_reads_as_a_refusal_and_avoids_the_banned_words():
    from app.graph.specification_consistency import harness_rule_disagreements, rule_stated_for

    assert harness_rule_disagreements(a_specification(test_cases=[_stated(TEST_ROW)])) == []
    for field_name in ("title", ""):
        stated = rule_stated_for(field_name)
        assert "whitespace-only" in stated and "refused" in stated and "same status and message" in stated
        assert not BANNED.search(stated)


# --- every named line is shown, every statement about whitespace is read ---------------------------------------------

def test_every_line_the_reading_call_names_is_shown_to_the_first_settle_call(tmp_path):
    steps = [STEP.replace("Step 3:", f"Step {number}:") for number in range(21)]
    model = _model(*steps)

    specification = _architect(tmp_path, model, a_specification(implementation_order=steps))

    first = _settling(model)[0]
    assert all(_normal(step)[:200] in first for step in steps)
    assert specification.implementation_order == [_stated(step) for step in steps]


def test_a_decided_line_after_a_long_run_of_refusals_is_still_read(tmp_path):
    from app.agents.principal_architect import ArchitectureDecisionRecord
    from app.graph.specification_meaning import AUDIT_MOST_CHARACTERS

    refusals = [f"{CATALOGUE} (case {number})" for number in range(AUDIT_MOST_CHARACTERS // len(CATALOGUE) + 10)]
    record = ArchitectureDecisionRecord(title="Title validation", context="c", decision="One code, 400.",
                                        rationale=RATIONALE)
    model = _model(RATIONALE)

    specification = _architect(tmp_path, model, a_specification(error_catalogue=refusals, decisions=[record]))

    assert any(_normal(RATIONALE)[:200] in request for request in _reading(model))
    assert all(len(request) < AUDIT_MOST_CHARACTERS + 5_000 for request in _reading(model))
    assert specification.decisions[0].rationale == _stated(RATIONALE)
    assert specification.error_catalogue == refusals


# --- the pattern, on the measured phrasings ---------------------------------------------------------------------------

def test_the_pattern_finds_the_measured_lines_it_took_for_refusals():
    from app.graph.specification_consistency import accepts_a_blank_required_value

    assert [accepts_a_blank_required_value(line) for line in (README_STEP, TEST_ROW, DECIDED)] == ["title"] * 3


def test_the_pattern_still_takes_a_refusal_naming_a_validation_test_file_for_one():
    from app.graph.specification_consistency import accepts_a_blank_required_value

    for line in ("acceptance/validation.spec.js asserts 400 for a whitespace-only title and nothing is stored",
                 "A whitespace-only title is refused with 400 and never stored",
                 "A whitespace-only title is refused; titles are never trimmed before they are stored"):
        assert accepts_a_blank_required_value(line) == ""


# --- a revision's sections put back -----------------------------------------------------------------------------------

def test_a_section_a_revision_left_empty_is_put_back_and_held_to_the_rule(tmp_path):
    accepting_row = "AC-6: a whitespace-only title is accepted and stored verbatim"
    model = _model()

    specification = _architect(tmp_path, model, a_specification(test_cases=[]),
                               technical_specification=a_specification(test_cases=[accepting_row]),
                               revision_comments=["Name the port."])

    assert specification.test_cases == [_stated(accepting_row)]
