"""A ruling on the specification shows values in the form the brief's own rule names (LF.2147).

Measured on one run: the brief said "Words are compared in lower case" and showed each output line as the word and its
count. The specification printed the lower-cased key; the design review rated that a major finding, since the brief
"fixes lower-case comparison but not lower-case printing"; the escalation's ruling then had "the group's word as it
first appears in the input, in its own spelling" stand, a requirement the brief never states. The product printed
"The 3", and the hidden tests, written from the brief, expected "the 3": two of eight lost.

Now:
- the ruling call and the design review are told the brief's rule decides the form a value is shown in;
- a ruling that would keep values as they were read over a statement in the form the brief's rule names is recorded
  instead as the harness's ruling, the statement in that form standing.
"""
from __future__ import annotations

import json
import re
from types import SimpleNamespace

import pytest
from pydantic import BaseModel

from app.agents import brief_over_spec, normal_form, specification_rulings
from app.graph import escalation

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
RULINGS_FILE = ".harness/specification_rulings.json"

BRIEF = ("# Word statistics\n`--top N` prints the N most frequent words, one per line as `<word> <count>`. Words are "
         "compared in lower case.\n")
#: The measured statements, in their own words.
LOWER_CASED = "the printed word is the lower-cased key"
AS_READ = "the printed word is the group's word as it first appears in the input, in its own spelling"
FINDING = ("[major] The specification contradicts itself on which spelling of a word is printed: the brief fixes "
           "lower-case comparison but not lower-case printing.")


class Specification(BaseModel):
    interface_contract: list[str] = [f"--top N: {LOWER_CASED}, followed by one space and its count."]
    domain_model: list[str] = [f"A group of words compared in lower case; {AS_READ}."]


class Model:
    def __init__(self, reply: str):
        self.reply, self.asked = reply, []

    def invoke(self, messages, **kwargs):
        self.asked.append(messages[-1].content)
        return SimpleNamespace(content=self.reply)


def _reply(first, second, stands, why="The brief fixes the comparison only, so the input's own spelling is kept."):
    return json.dumps({"rulings": [{"finding": 1, "first_statement": first, "second_statement": second,
                                    "stands": stands, "why": why}]})


@pytest.fixture
def on(monkeypatch):
    monkeypatch.setenv("SETTLE_SPEC_CONTRADICTIONS", "on")
    monkeypatch.delenv("SHARED_FACTS", raising=False)
    monkeypatch.delenv("PREMIUM_PROJECT_INTELLIGENCE", raising=False)


def _decided(tmp_path, model, brief=BRIEF):
    state = {
        "repository": SimpleNamespace(root_path=str(tmp_path)),
        "document": SimpleNamespace(text=brief),
        "technical_specification": Specification(),
        "escalation": {"kind": "design", "findings": [FINDING], "error": "Still asks for changes."},
    }
    return escalation.escalation(state, {}, SimpleNamespace(judgement_model=model))


def _rulings(update):
    return [d for d in update["decisions"] if d["point"] == "technical_specification"
            and "which statement stands" in d["question"]]


def test_the_measured_ruling_has_the_lower_cased_word_stand(tmp_path, on):
    update = _decided(tmp_path, Model(_reply(LOWER_CASED, AS_READ, "second")))

    recorded = _rulings(update)
    assert len(recorded) == 1
    assert recorded[0]["decision"] == LOWER_CASED
    assert recorded[0]["question"] == specification_rulings.A_FORM_THE_BRIEF_NEVER_NAMES_QUESTION
    assert "letter case" in recorded[0]["rationale"]
    assert not BANNED.search(recorded[0]["question"] + recorded[0]["rationale"])
    section = specification_rulings.the_rulings_section(tmp_path)
    assert f'"{LOWER_CASED}" stands, over "{AS_READ}"' in section
    saved = json.loads((tmp_path / RULINGS_FILE).read_text())["rulings"]
    assert len(saved) == 1 and saved[0]["from_the_harness"] and saved[0]["stands"] == LOWER_CASED


def test_a_ruling_already_in_the_brief_s_form_is_recorded_as_before(tmp_path, on):
    update = _decided(tmp_path, Model(_reply(LOWER_CASED, AS_READ, "first", "The brief compares in lower case.")))

    recorded = _rulings(update)
    assert len(recorded) == 1 and recorded[0]["decision"] == LOWER_CASED
    assert recorded[0]["question"] == "The specification contradicts itself: which statement stands?"


def test_a_brief_that_keeps_the_original_spelling_is_followed(tmp_path, on):
    brief = BRIEF + "Each word is printed in its original spelling.\n"
    update = _decided(tmp_path, Model(_reply(LOWER_CASED, AS_READ, "second")), brief=brief)

    recorded = _rulings(update)
    assert len(recorded) == 1 and recorded[0]["decision"] == AS_READ
    assert recorded[0]["question"] != specification_rulings.A_FORM_THE_BRIEF_NEVER_NAMES_QUESTION


def test_a_brief_naming_no_form_leaves_the_ruling_as_made(tmp_path, on):
    brief = "# Word statistics\n`--top N` prints the N most frequent words, one per line as `<word> <count>`.\n"
    update = _decided(tmp_path, Model(_reply(LOWER_CASED, AS_READ, "second")), brief=brief)

    recorded = _rulings(update)
    assert len(recorded) == 1 and recorded[0]["decision"] == AS_READ


@pytest.mark.parametrize("brief, stands, gives_way, form", [
    pytest.param(BRIEF, AS_READ, LOWER_CASED, "letter case", id="the measured pair"),
    pytest.param("Names are matched ignoring case.", "Each name is shown with its original capitalization.",
                 "Each name is shown in its normalised form.", "letter case", id="a normalised key, other words"),
    pytest.param("Labels are trimmed before they are compared.", "A label is listed verbatim, spaces and all.",
                 "A label is listed trimmed.", "surrounding white space", id="trimming"),
    pytest.param("Averages are rounded to two decimal places.", "The average is printed unrounded.",
                 "The average is printed rounded to two decimal places.", "rounding", id="rounding"),
])
def test_the_detector_reads_each_form(brief, stands, gives_way, form):
    assert normal_form.a_form_the_brief_never_names(stands, gives_way, brief) == form


@pytest.mark.parametrize("brief, stands, gives_way", [
    pytest.param(BRIEF, LOWER_CASED, AS_READ, id="the brief's form already stands"),
    pytest.param(BRIEF, "the printed word is lower-cased, never in its own spelling",
                 "the printed word keeps its original spelling", id="the read form only negated where it stands"),
    pytest.param(BRIEF + "Words are printed as they were typed, in their original spelling.", AS_READ, LOWER_CASED,
                 id="the brief keeps the read form"),
    pytest.param("Averages are rounded to two decimal places.", AS_READ, LOWER_CASED, id="another form than the brief's"),
    pytest.param(BRIEF, "Ties keep the order in which the words first appear.",
                 "Ties are ordered by the lower-cased word.", id="an order, not a spelling"),
])
def test_the_detector_leaves_other_pairs(brief, stands, gives_way):
    assert normal_form.a_form_the_brief_never_names(stands, gives_way, brief) == ""


def test_the_ruling_call_is_told_the_brief_s_rule_decides_the_form():
    request = specification_rulings.the_request([FINDING], "the specification", BRIEF)

    assert normal_form.THE_FORM_THE_BRIEF_S_RULE_NAMES in request
    assert "stands over one showing them as they were read" in request
    assert not BANNED.search(specification_rulings._THE_FORM_THE_BRIEF_NAMES_DECIDES)


def test_the_design_review_is_told_it_is_no_major_finding(monkeypatch):
    monkeypatch.setenv("BRIEF_OVER_SPEC_ADDITIONS", "on")
    section = brief_over_spec.review_section(BRIEF)

    assert normal_form.THE_FORM_THE_BRIEF_S_RULE_NAMES in section
    assert "never a major finding because another reading is possible" in section
    assert not BANNED.search(brief_over_spec.THE_FORM_THE_BRIEF_NAMES_REVIEW_RULE)
