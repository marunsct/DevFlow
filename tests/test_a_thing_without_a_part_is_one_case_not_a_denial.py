"""A thing described as lacking a part is one case of the product, not the product denying the part (LF.2028).

Measured on one command-line run: "A last line without <part> still counts" and "Files without <part> still count the
last line" (what the product does with input lacking the part) were each paired with "Each line ends with <the part>"
(what the product prints) as "the specification says opposite things". Neither was a contradiction; both were carried
to the release as open design points, and the real departure from the brief went unnamed beside them.

"<a thing> without X <still / is / must ...>" names the thing a case is about; "<the product> runs without X." still
denies X of the product.
"""
from __future__ import annotations

import pytest
from pydantic import BaseModel

from app.graph import design_revision_cross_checked as cross
from app.graph import one_design_review


class _Spec(BaseModel):
    product_scope: str = ""
    acceptance_criteria: list[str] = []
    data_contracts: list[str] = []


def test_input_lacking_a_part_and_output_having_it_are_no_contradiction():
    spec = _Spec(
        product_scope="A record without a closing marker still counts as a record (the reader adds one).",
        acceptance_criteria=["AC-3: Files without a closing marker still count their last record."],
        data_contracts=["Each record the report writes ends with a closing marker (the writer adds it)."],
    )

    assert one_design_review.contradictions(spec) == []


@pytest.mark.parametrize("statement, subject", [
    ("An entry without a due date still appears in the list.", "due date"),
    ("A row without a unit price must show a dash.", "unit price"),
    ("A record without a closing marker is read to the end of the file.", "closing marker"),
])
def test_a_thing_said_to_lack_a_part_does_not_deny_the_part(statement, subject):
    assert not cross.denies(statement, subject)


@pytest.mark.parametrize("statement, subject", [
    ("The service runs without a database.", "database"),
    ("The tool works without a network connection and stores nothing.", "network connection"),
])
def test_the_product_said_to_run_without_a_part_still_denies_it(statement, subject):
    assert cross.denies(statement, subject)
