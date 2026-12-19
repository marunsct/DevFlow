"""A word in a sentence about a record is not one of its fields; the fields a specification lists still are (LF.1549).

Measured on one run: the domain model's line "Token: Opaque string identifier for an authenticated session. Generated
on successful signin (POST /signin). ..." was read as the field `signin` of type `POST`. The gate raised "Token lacks
field(s) signin", and each rewrite that added it to the tokens table broke a unit test that passed, three times, until
the defect went to a person. Read over 146 stored specifications, 13 such words were fields (`len`, `array`, `fails`,
`SQLite`, ...); every listed field is still read.
"""
from __future__ import annotations

import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.analysis.schema_conformance import domain_model_lines, records_in

CAPTURED = Path(__file__).parent / "captured"


def _fields(captured: str) -> dict[str, list[str]]:
    text = (CAPTURED / captured).read_text(encoding="utf-8")
    return {record.name: [f.name for f in record.fields] for record in records_in(domain_model_lines(text))}


def test_a_word_in_a_sentence_after_a_field_list_is_not_a_field():
    found = _fields("technical-specification-domain-model-word-statistics.md")

    assert found["WordStatistics"] == ["word_count", "line_count", "character_count"], "not `len` of `len(text)`"


def test_fields_listed_after_a_label_still_are_fields():
    found = _fields("technical-specification-domain-model-notes.md")

    assert found["Note"] == ["id", "title", "body"], "not `tests` of a sentence about the acceptance tests"
    assert found["NoteError"] == ["title"]


def test_fields_listed_in_braces_still_are_fields():
    found = _fields("technical-specification-domain-model-a-shop.md")

    assert found["Product"] == ["id", "vendorId", "name", "description", "price", "stock", "category", "images", "slug",
                                "createdAt", "updatedAt"]
    assert found["OrderItem"] == ["id", "orderId", "productId", "quantity", "priceAtPurchase"]


def test_a_field_named_in_backticks_is_a_field_and_a_word_about_how_a_record_is_made_is_not():
    found = _fields("technical-specification-a-token-generated-on-signin.md")

    assert found["Account"] == ["username", "password_hash"], "`username` (unique string, non-empty), ..."
    assert found["Item"] == ["title", "done", "account_id"]
    assert "signin" not in found.get("Token", []), "prose is still not read"


def test_the_measured_product_declares_every_field_its_specification_lists(tmp_path):
    from app.graph import engineering

    shutil.copytree(CAPTURED / "projects" / "python-tasks-api", tmp_path, dirs_exist_ok=True)
    (tmp_path / "docs").mkdir()
    shutil.copy(CAPTURED / "technical-specification-a-token-generated-on-signin.md",
                tmp_path / "docs" / "technical_specification.md")

    raised = engineering.schema_differences({"repository": SimpleNamespace(root_path=str(tmp_path))}, str(tmp_path))

    assert raised == [], "its accounts and items tables hold every listed field; the Token line lists none"


def test_a_field_written_with_its_type_in_one_code_span_is_the_field_and_its_type_is_not():
    """Measured on a web run: "`title: string` (required, ...)" was read as a field named `string` of type `required`;
    the record was reported to lack `string`, and none of its real fields was compared."""
    found = _fields("technical-specification-domain-model-types-written-with-the-field.md")

    assert found["Bookmark"] == ["id", "title", "url", "tag"]


@pytest.mark.parametrize("line, fields", [
    ("- Note: title: string (required), done: bool (default false)", ["title", "done"]),
    ("- Note: fields: text (string, required), count (integer)", ["text", "count"]),
])
def test_a_type_word_after_a_field_s_name_is_its_type_and_after_a_list_s_label_is_a_field(line, fields):
    assert [f.name for f in records_in([line])[0].fields] == fields


def test_a_value_word_before_a_list_of_types_is_not_a_field():
    """Measured on one run: "any type other than string or `null` (number, boolean, ...)" was read as a field named
    `null`; the defect it raised cost fix rounds and a re-planned sprint."""
    found = _fields("technical-specification-domain-model-a-value-word-before-a-bracket.md")

    assert found["NoteRequest"] == ["title", "body"]
