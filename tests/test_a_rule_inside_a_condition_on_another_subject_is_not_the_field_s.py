"""A rule inside a condition on another subject holds that subject, not the field named before it.

Measured on one release candidate: the brief refused only a missing title and called the record's label optional;
the specification's filter line read "Filters where record.label === labelFilter if labelFilter is provided and
non-empty", and the floor reader took the words after `label` - up to the next body field - as its rule, so it held
the free `label` to a floor. The kept-when-empty probe, which never asks a field a rule floors, asked nothing; a code
review then had the create refuse an empty label with 400, every locked test passed (the page sends no label as
null), and a hidden test creating a record with an empty label failed, named nowhere.

Precision: a condition whose subject is the field itself ("when it is given", "if label is present") still holds it,
and a rule before the condition is the field's.
"""
import pytest

from app.acceptance import interface_contract as ic

_FIELDS = ["label", "name", "link"]


@pytest.mark.parametrize("clause", [
    "Filters the array where record.label === labelFilter if labelFilter is provided and non-empty.",
    "Lists the records whose label equals the query when the query is non-empty.",
    "Returns the records with that label when `q` is non-blank.",
])
def test_a_floor_inside_a_condition_on_another_subject_holds_no_field(clause):
    assert ic.fields_held_to_a_floor([clause], _FIELDS) == []


def test_a_ceiling_inside_a_condition_on_another_subject_holds_no_field():
    clause = "Matches records whose label starts with the query if the query is at most 50 characters."

    assert ic.fields_held_to_a_ceiling([clause], _FIELDS) == []


@pytest.mark.parametrize("clause", [
    "label, when it is given, must be non-empty.",
    "label: if label is present, it must be non-empty.",
    "label must be non-empty if the record is shared.",
    "Each record needs a non-empty label.",
])
def test_a_floor_on_the_field_itself_still_holds_it(clause):
    assert ic.fields_held_to_a_floor([clause], _FIELDS) == ["label"]


def test_the_kept_when_empty_probe_asks_a_field_only_a_filter_s_condition_named():
    checks, _ = ic.parse(["AC-12 POST /records -> 201 or 400 or 422"])
    bodies = [{"name": "Soup", "link": "https://soup.example", "label": "dinner"}]
    brief = ["A record without a name, or whose link does not start with http:// or https://, is not saved",
             "Save a record with a name, a link and an optional label"]
    specification = ("- Function: listRecords | Behavior: Reads records.json. Filters array where record.label === "
                     "labelFilter if labelFilter is provided and non-empty. Sorts newest first.")

    asked, _ = ic.kept_empty_checks(checks, bodies, brief, specification)

    assert [(c.method, c.path, c.emptied) for c in asked] == [("POST", "/records", "label")]
