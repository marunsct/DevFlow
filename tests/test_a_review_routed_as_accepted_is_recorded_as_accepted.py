"""A review the workflow accepts is filed as accepted.

A `changes_required` review whose findings are all below the gating severities
is routed down the accepted path. The record did not follow: one run's sprint
was accepted while its review document read "Status: changes_required", after
the one gating finding was contradicted by the command record and made minor.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.graph.workflow import _accepted_when_nothing_in_it_gates


class _Review(SimpleNamespace):
    def model_copy(self, update):
        return _Review(**{**self.__dict__, **update})


def _finding(severity: str) -> SimpleNamespace:
    return SimpleNamespace(severity=severity, description="x", category="testing")


def test_changes_required_over_minor_findings_alone_is_accepted() -> None:
    review = _Review(status="changes_required", findings=[_finding("minor"), _finding("suggestion")])

    assert _accepted_when_nothing_in_it_gates(review, "/nowhere").status == "accepted"


@pytest.mark.parametrize("status, severities", [
    ("changes_required", ["minor", "major"]),
    ("changes_required", []),
    ("accepted", ["minor"]),
    ("blocked", ["minor"]),
], ids=["a-gating-finding", "no-findings", "accepted", "blocked"])
def test_any_other_review_is_kept_as_written(status, severities) -> None:
    review = _Review(status=status, findings=[_finding(severity) for severity in severities])

    assert _accepted_when_nothing_in_it_gates(review, "/nowhere") is review
