"""A statement about one file says what that file does without, not what the product does without.

Measured over four days of runs: 46 of 358 "the specification says opposite things" findings paired a file's own
description ("`app/storage.py` - the only module that touches the database ... no FastAPI import") with a section
naming the library the product uses. Each was carried to the design review and listed at release as left open.
"""
from __future__ import annotations

import pytest

from app.graph.design_revision_cross_checked import opposite_statements

USED = {"library_usage": ["The service needs a FastAPI import for every route it serves."]}


@pytest.mark.parametrize("denial", [
    "`app/models.py` - the request models. It has no FastAPI import.",
    "app/models.py — the request models; no FastAPI import.",
    "Code generation: `app/codes.py`. It has no FastAPI import.",
    "- `models.py` - the request models. It has no FastAPI import.",
])
def test_what_one_file_does_without_does_not_contradict_what_the_product_uses(denial):
    assert opposite_statements({"file_plan": [denial]}, USED) == []


@pytest.mark.parametrize("denial", ["The service has no FastAPI import.", "The service is plain: no FastAPI import."])
def test_what_the_product_does_without_still_does(denial):
    assert len(opposite_statements({"file_plan": [denial]}, USED)) == 1


def test_a_file_named_beside_a_denial_outside_the_file_plan_is_still_the_product_s():
    denial = "`app/models.py` - the request models. It has no FastAPI import."

    assert len(opposite_statements({"decisions": [denial]}, USED)) == 1


def test_a_statement_naming_the_same_file_still_contradicts_it():
    denial = "`app/models.py` - the request models. It has no FastAPI import."
    other = {"data_contracts": ["The types in models.py need a FastAPI import for every field."]}

    assert len(opposite_statements({"file_plan": [denial]}, other)) == 1


def test_a_component_s_entry_is_one_file_s_too():
    denial = "app/storage.py - the only module that opens the database. It has no FastAPI import."

    assert opposite_statements({"component_boundaries": [denial]}, USED) == []
