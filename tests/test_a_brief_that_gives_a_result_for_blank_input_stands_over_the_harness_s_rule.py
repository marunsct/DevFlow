"""Where the brief itself gives a result for a call on an empty or whitespace-only text, the brief is the standard and
the harness's rule on required values stands down for that product (LF.2295).

Measured on one run: a string library's brief said `word_count("a  b\\nc")` is 3 and `word_count("")` is 0. The
specification was written and settled to refuse empty text in all four functions; a ruling had `word_count("") -> 0`
give way; the design review's blocking finding that this contradicts the brief was refused as "the harness's rule on
required values holds"; the suite locked the refusal, and the product failed three hidden tests.

Now, where the brief gives such a result: the architect, the section writers and the settling call are told the brief
stands over the rule; no line is read for the rule or rewritten by it; the review's finding stays gating; the design
review is not told the rule; a ruling for the brief's line is recorded as made. A brief that gives no such result -
the web and command-line briefs the rule was built for - behaves as before.
"""
from __future__ import annotations

import json
import re
from types import SimpleNamespace

import pytest
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import BaseModel

from workflow_nodes import a_specification, an_architect, an_architect_state, an_architecture_review

from app.agents import brief_over_spec, specification_rulings
from app.agents.architecture_reviewer import ArchitectureReviewFinding, ArchitectureReviewOutput
from app.agents.principal_architect import THE_BRIEF_GIVES_BLANK_RESULTS
from app.graph import escalation
from app.graph import specification_consistency as consistency
from app.graph.specification_consistency import HARNESS_RULE, blank_results_the_brief_gives

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

#: The measured brief, in its own words.
LIBRARY_BRIEF = (
    "# strings\nA pure string library with four functions.\n"
    "- `strings.word_count(text)` returns the number of words: runs of characters between whitespace. "
    "`word_count(\"a  b\\nc\")` is 3 and `word_count(\"\")` is 0.\n"
    "- `strings.title_case(text)` upper-cases the first letter of each word and leaves the whitespace exactly as it "
    "was.\n")
#: A brief the rule was built for: it refuses an empty value and gives no result for a blank one.
WEB_BRIEF = ("# Items API\n- POST /items with {\"title\": ...} answers 201 with the item. A missing or empty title is "
             "refused with 400 or 422, and nothing is stored.\n")


# --- the one detector ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("brief, calls", [
    pytest.param(LIBRARY_BRIEF, ['word_count("") is 0'], id="the measured brief"),
    pytest.param("`split_words(\"   \")` -> `[]`", ['split_words("   ") -> []'], id="arrow, spaces only"),
    pytest.param("- `slugify(\"\")` returns `\"\"`.", ['slugify("") returns ""'], id="returns an empty text"),
    pytest.param("```\n>>> count_lines('')\n0\n```", ["count_lines('') -> 0"], id="an interactive session"),
    pytest.param("assert pad(\"\", 3) == \"   \"", ['pad("", 3) == "   "'], id="among other arguments"),
    pytest.param("`parse(\"\")` returns None, and `parse(None)` raises TypeError.", ['parse("") returns None'],
                 id="a refusal of another input after it"),
])
def test_a_result_the_brief_gives_for_a_blank_input_is_found(brief, calls):
    assert blank_results_the_brief_gives(brief) == calls


@pytest.mark.parametrize("brief", [
    pytest.param(WEB_BRIEF, id="a web brief refusing an empty value"),
    pytest.param("`word_count(\"\")` raises ValueError.", id="the call raises"),
    pytest.param("`word_count(\"\")` is refused with ValueError(\"text must not be empty\").", id="the call is refused"),
    pytest.param("`word_count(\"\")` -> ValueError", id="the result is an error"),
    pytest.param(">>> word_count('')\nTraceback (most recent call last):", id="a session that fails"),
    pytest.param("POST /notes with {\"title\": \"\"} answers 400.", id="a request body, not a call"),
    pytest.param("`word_count(\"a b\")` is 2.", id="a call on text that is not blank"),
    pytest.param("def word_count(text=\"\"):\n    return 0", id="a default in a definition"),
])
def test_a_brief_that_gives_no_such_result_keeps_the_rule(brief):
    assert blank_results_the_brief_gives(brief) == []


# --- the architect and the settling of its draft ----------------------------------------------------------------------

ACCEPTS_BLANK = ("word_count(text) accepts a text of only whitespace and returns 0 for it: word_count(\"   \") is 0, "
                 "as the brief gives word_count(\"\") as 0.")
REFUSES_BLANK = "word_count(text) refuses a text of only whitespace with ValueError(\"text must not be empty\")."


class _Reader(BaseChatModel):
    """The model endpoint: names every statement of a reading request that speaks of only whitespace, rewrites each
    line a settling request shows to a refusal, and records every request."""

    asked: list = []

    @property
    def _llm_type(self) -> str:
        return "stand-in"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        text = str(messages[-1].content)
        self.asked.append(text)
        if '"accepting"' in text:
            numbers = [int(n) for n, line in re.findall(r"\[(\d+)\] `[a-z_]+`: ([^\n]*)", text) if "whitespace" in line]
            reply = json.dumps({"accepting": numbers})
        elif "harness rule" in text:
            reply = json.dumps({"lines": [{"section": "error_catalogue", "old": ACCEPTS_BLANK, "new": REFUSES_BLANK}]})
        else:
            reply = "{}"
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=reply))])


def _reader():
    reader = _Reader()
    reader.asked = []
    return reader


def _architect(tmp_path, brief, model, draft, **state):
    return an_architect(an_architect_state(tmp_path, document=SimpleNamespace(text=brief), **state), draft, patches={
        "app.models.build_default_chat_model": lambda *args, **kwargs: model,
    })


def test_a_draft_following_the_brief_s_result_for_blank_text_is_kept_as_written(tmp_path):
    model = _reader()
    draft = a_specification(error_catalogue=[ACCEPTS_BLANK, "word_count(None) raises TypeError."])

    update, _, _ = _architect(tmp_path, LIBRARY_BRIEF, model, draft)

    assert update["technical_specification"].error_catalogue == [ACCEPTS_BLANK, "word_count(None) raises TypeError."]
    assert not [text for text in model.asked if '"accepting"' in text or "harness rule" in text]


def test_a_draft_for_a_brief_that_gives_no_such_result_is_still_held_to_the_rule(tmp_path):
    model = _reader()

    update, _, _ = _architect(tmp_path, WEB_BRIEF, model, a_specification(error_catalogue=[ACCEPTS_BLANK]))

    assert update["technical_specification"].error_catalogue == [REFUSES_BLANK]


def test_a_revision_for_such_a_brief_is_not_held_to_the_rule():
    model = _reader()
    revision = a_specification(error_catalogue=[
        "POST /notes with a whitespace-only title answers 201 and the note is stored with the title verbatim."])
    assert consistency.harness_rule_disagreements(revision)  # the mechanical check finds the line

    assert consistency.settled(revision, model, only_the_harness_rule=True, brief=LIBRARY_BRIEF) is revision
    assert model.asked == []


def test_the_architect_is_told_the_brief_stands_over_the_rule(tmp_path):
    _, asked, _ = _architect(tmp_path, LIBRARY_BRIEF, _reader(), a_specification())

    assert "The brief is the standard" in asked[0] and '`word_count("") is 0`' in asked[0]
    assert not BANNED.search(THE_BRIEF_GIVES_BLANK_RESULTS)


def test_the_architect_is_told_nothing_new_for_a_brief_that_gives_no_such_result(tmp_path):
    _, asked, _ = _architect(tmp_path, WEB_BRIEF, _reader(), a_specification())

    assert "The brief is the standard" not in asked[0]


def test_the_section_writers_are_told_the_brief_stands_over_the_rule(tmp_path):
    draft = a_specification(error_catalogue=[], function_contracts=[])

    _, _, written = an_architect(
        an_architect_state(tmp_path, document=SimpleNamespace(text=LIBRARY_BRIEF)), draft, fast=True)

    parts = [text for text in written if "Its keys are exactly" in text]
    assert parts and all('`word_count("") is 0`' in text for text in parts)


# --- the design review -------------------------------------------------------------------------------------------------

#: The measured blocking finding, in other words.
DESCRIPTION = ("The specification refuses empty or whitespace-only text with ValueError(\"text must not be empty\") in "
               "all four functions, but the brief says word_count(\"\") is 0: on the brief's own words a text of only "
               "whitespace is accepted and gives 0 words.")
REMEDIATION = "Drop the refusal of whitespace-only text from error_catalogue; a blank text is accepted and gives 0."


def test_the_review_s_finding_that_the_refusal_contradicts_the_brief_stays_gating(tmp_path):
    finding = ArchitectureReviewFinding(severity="blocking", description=DESCRIPTION, evidence="error_catalogue",
                                        required_remediation=REMEDIATION)
    review = ArchitectureReviewOutput(status="changes_required", findings=[finding])

    update, _ = an_architecture_review(tmp_path, review, state={"document": SimpleNamespace(text=LIBRARY_BRIEF)})

    assert update["stage"] == "principal_architect"
    assert update["architecture_review"].findings[0].severity == "blocking"
    assert not any(d["decision"] == consistency.HELD_TO_THE_RULE for d in update.get("decisions") or [])


def test_the_design_review_is_not_told_the_rule_where_the_brief_gives_such_a_result(monkeypatch):
    monkeypatch.setenv("BRIEF_OVER_SPEC_ADDITIONS", "on")

    assert HARNESS_RULE not in brief_over_spec.review_section(LIBRARY_BRIEF)
    assert HARNESS_RULE in brief_over_spec.review_section(WEB_BRIEF)


# --- the ruling made at the escalation ---------------------------------------------------------------------------------

SPEC_REFUSES = "word_count raises ValueError(\"text must not be empty\") when the text is empty or only whitespace."
BRIEF_SAYS = "`word_count(\"\")` is 0"


class Specification(BaseModel):
    error_catalogue: list[str] = [SPEC_REFUSES]
    function_contracts: list[str] = ["word_count(text: str) -> int: the number of runs of non-whitespace."]


class Model:
    def __init__(self, reply: str):
        self.reply, self.asked = reply, []

    def invoke(self, messages, **kwargs):
        self.asked.append(messages[-1].content)
        return SimpleNamespace(content=self.reply)


def test_a_ruling_for_the_brief_s_result_is_recorded_as_made(tmp_path, monkeypatch):
    monkeypatch.setenv("SETTLE_SPEC_CONTRADICTIONS", "on")
    monkeypatch.delenv("SHARED_FACTS", raising=False)
    monkeypatch.delenv("PREMIUM_PROJECT_INTELLIGENCE", raising=False)
    model = Model(json.dumps({"rulings": [{"finding": 1, "first_statement": SPEC_REFUSES,
                                           "second_statement": BRIEF_SAYS, "stands": "second",
                                           "why": "The brief gives the result for empty text."}]}))
    state = {
        "repository": SimpleNamespace(root_path=str(tmp_path)),
        "document": SimpleNamespace(text=LIBRARY_BRIEF),
        "technical_specification": Specification(),
        "escalation": {"kind": "design", "findings": [f"[blocking] {DESCRIPTION}"], "error": "Still asks for changes."},
    }

    update = escalation.escalation(state, {}, SimpleNamespace(judgement_model=model))

    recorded = [d for d in update["decisions"] if "which statement stands" in d["question"]]
    assert len(recorded) == 1 and recorded[0]["question"] != specification_rulings.HARNESS_RULE_QUESTION
    assert recorded[0]["decision"] == BRIEF_SAYS
    assert HARNESS_RULE not in model.asked[0]


def test_the_ruling_check_stands_down_only_for_such_a_brief():
    assert not specification_rulings.against_the_harness_s_rule(BRIEF_SAYS, SPEC_REFUSES, LIBRARY_BRIEF)
    assert specification_rulings.against_the_harness_s_rule(BRIEF_SAYS, SPEC_REFUSES, WEB_BRIEF)
