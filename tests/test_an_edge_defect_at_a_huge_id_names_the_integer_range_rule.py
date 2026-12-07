"""An edge-probe defect for a request at a huge id says that a number beyond the store's integer range must be checked.

Measured on two Flask runs: `DELETE /items/99999999999999999999` answered 500; where the service's error handler printed
nothing the defect carried only the generic body, and a fixer searched the routing, the handler and the signup route
for hours before the store's integer range came up.
"""
from __future__ import annotations

import re

import pytest

from app.acceptance import edge_probe


def _found(shown: str, what: str = "at an id that is huge"):
    case = {"method": "DELETE", "shown": shown, "what": what, "path": "/items/{id}"}
    return [(case, {"kind": "server_error", "status": 500})]


@pytest.mark.parametrize(("shown", "what"), [
    ("/items/99999999999999999999", "at an id that is huge"),
    ("/items/{id}", "at id `99999999999999999999`"),  # the real shape: the path a template, the id in its words
], ids=["in the path", "in the words"])
def test_a_huge_id_defect_names_the_range_rule(shown, what):
    said = edge_probe.edge_description(_found(shown, what))

    assert "integer type" in said and "fits the store's range" in said
    assert not re.search(r"\b(task|tasks|to-do|todo|button|click|checkbox)\b", said, re.I)


def test_a_defect_at_another_id_does_not_carry_it():
    said = edge_probe.edge_description(_found("/items/not-a-number", "at an id that is not a number"))

    assert "integer type" not in said
