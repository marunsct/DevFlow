"""A specification that says there is no "too long" refusal sets no limit on the field (LF.2612).

Measured on a page product: "There is no maximum length on `title` ... there is no "title too long" ... entry" was read as
a ceiling on `title`. The design review sent the specification back for a limit it did not hold, and the release named it.
"""
from __future__ import annotations

import pytest

from app.acceptance.interface_contract import limits_only_the_specification_sets

BRIEF = ["Each note has a title and a description. A note cannot be added without a title."]
BODIES = [{"title": "milk", "description": "two litres"}]


def _held(specification: str) -> list[str]:
    return [name for name, _ in limits_only_the_specification_sets([specification], BODIES, BRIEF)]


@pytest.mark.parametrize("said", [
    'There is no maximum length on `title` or on `description`, no count limit and no rate limit — there is no "title too '
    'long" and no "too many notes" entry, and no section of this specification sets one.',
    "The form shows no title too long message.",
    "There is no `title` too long error.",
])
def test_a_refusal_said_not_to_exist_holds_no_field(said):
    assert _held(said) == []


@pytest.mark.parametrize("said", [
    "A `title` that is too long is refused with 422.",
    "The `title` must not be too long.",
    "`title` has no default and is at most 200 characters.",
    'There is no draft state. A `title` too long answers "title too long".',
])
def test_a_limit_that_is_set_is_still_found(said):
    assert _held(said) == ["title"]
