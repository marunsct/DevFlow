"""A rule that a record is not made *without* a field refuses that field empty, and only spaces too.

Measured on one release candidate: the brief said "a <record> without a title ... is not saved"; the
emptied-field probe read only rules worded "empty" or "blank" ("a title that is missing or empty is
refused"), so it asked nothing at every round and at release, the product took a title of only spaces with
201, and the run shipped with that loss named nowhere. In plain words a record "without a title" has none
whether the title is "" or "   "; every brief worded so refuses both.

Precision (the kept-when-empty rule): a field no such rule names stays free to be empty, and a sentence that
keeps a record without a field, or answers a request without a header, refuses nothing.
"""
import types

import pytest

from app.acceptance import interface_contract as ic


@pytest.mark.parametrize(("rule", "field"), [
    ("A recipe without a name, or whose link does not start with `http://` or `https://`, is not saved.", "name"),
    ("A contact cannot be added without an email.", "email"),
    ("An amount of zero makes no sense, so refuse it, and the same for an invoice without a customer.", "customer"),
    ("A note with no title is refused with 400 or 422.", "title"),
    ("A song needs a title, so don't add empty ones.", "title"),
    ("A note is never stored without a heading.", "heading"),
])
def test_a_record_made_without_a_field_is_read_as_refusing_it_empty(rule, field):
    assert ic.fields_refused_when_empty([rule]) == [field]


@pytest.mark.parametrize("sentence", [
    "A note without a tag is kept, and one with a date that does not exist is refused.",
    "A last line without a newline still counts.",
    "Every request without a valid token answers 401.",
    "Items stored before the change without a due date have `due: null`.",
    "Without a filter, all notes are listed.",
    "Invalid input is refused without storing anything.",
    "A request with no body is refused with 400.",
])
def test_a_sentence_that_keeps_or_answers_a_record_without_a_field_refuses_nothing(sentence):
    assert ic.fields_refused_when_empty([sentence]) == []


def test_the_emptied_field_probe_asks_a_field_a_record_cannot_be_made_without_and_finds_only_spaces_accepted(
        tmp_path, monkeypatch):
    from app.acceptance import suite
    from app.acceptance.criteria import Criterion
    from app.stacks import contract

    checks, _ = ic.parse(["AC-12 POST /recipes -> 201 or 400 or 422"])
    monkeypatch.setattr(ic, "the_locked_contract", lambda root: checks)
    monkeypatch.setattr(suite, "criteria", lambda root: [Criterion(
        "AC-8", "A recipe without a name, or whose link does not start with http:// or https://, is not saved", "brief")])
    monkeypatch.setattr(suite, "_state", lambda root: {
        "interface_contract_bodies": [{"name": "Soup", "link": "https://soup.example", "label": "dinner"}]})
    monkeypatch.setattr(contract, "the_pack", lambda root: (types.SimpleNamespace(probe_runner="playwright"), {"project": "r"}))
    sent: list = []

    def report(root, project, probe, asked, run, kind):
        sent.extend((c.emptied, c.blank) for c in asked)
        return types.SimpleNamespace(found=True, tests=[
            types.SimpleNamespace(name="[AC-12] contract 1: AC-12 POST /recipes with an empty name", outcome="passed", message=""),
            types.SimpleNamespace(name="[AC-12] contract 2: AC-12 POST /recipes with a blank name",
                                  outcome="failed", message="Expected: >= 400\nReceived: 201"),
        ])
    monkeypatch.setattr(ic, "_the_probe_s_report", report)

    accepted = ic.emptied_field_errors(tmp_path, runner=object())

    assert sent == [("name", False), ("name", True)]
    assert [(c.emptied, c.blank, status) for c, status in accepted] == [("name", True, 201)]
    assert "only spaces in `name`" in ic.emptied_field_description(accepted)


def test_a_field_the_rule_does_not_name_is_still_kept_when_empty():
    checks, _ = ic.parse(["AC-12 POST /recipes -> 201 or 400 or 422"])
    bodies = [{"name": "Soup", "link": "https://soup.example", "label": "dinner"}]
    brief = ["A recipe without a name, or whose link does not start with http:// or https://, is not saved"]

    asked, _ = ic.kept_empty_checks(checks, bodies, brief)

    assert sorted({c.emptied for c in asked}) == ["label"]
