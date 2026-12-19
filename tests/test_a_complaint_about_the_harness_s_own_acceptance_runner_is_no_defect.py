"""A test round's claim that the acceptance suite runs on a runner the stack did not choose.

Measured: a run whose product passed every hidden test failed on this claim. The setup ran the acceptance suite on
Playwright while the stack recorded `node:test`; no fixer may change the suite or the stack document, so two
re-plans ended with nothing changed and the sprint was never accepted.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.workflow_nodes import a_test_round, reported

COMPLAINTS = [
    "The acceptance suite is written for Playwright's request fixture, but this run's stack chose 'node:test'.",
    "The acceptance suite runs on a test runner the stack did not choose: package.json installs '@playwright/test'.",
    "The acceptance suite runs on Playwright although this run's stack chose node:test as the testing framework "
    "for both suites.",
]


def _set_up(root: Path) -> None:
    (root / ".harness").mkdir()
    (root / ".harness" / "stack-pack.json").write_text(
        json.dumps({"pack": "proven-setup", "project": "notes-api", "acceptance_test": ["npm", "run", "test:acceptance"]}))


def _defects_after_a_round(root: Path, description: str) -> list[str]:
    update, _ = a_test_round(root, [reported(description, owner="testing")])
    cycle = update.get("remediation")
    return [defect.description for defect in (cycle.defects if cycle else [])]


@pytest.mark.parametrize("complaint", COMPLAINTS)
def test_the_complaint_becomes_no_defect_where_the_setup_provides_the_runner(tmp_path: Path, complaint: str) -> None:
    _set_up(tmp_path)

    assert _defects_after_a_round(tmp_path, complaint) == []


def test_the_complaint_stands_where_no_setup_of_the_harness_provides_the_runner(tmp_path: Path) -> None:
    assert _defects_after_a_round(tmp_path, COMPLAINTS[0]) == [COMPLAINTS[0]]


@pytest.mark.parametrize("finding", [
    "The acceptance suite is written for a JSON file store although the stack chose SQLite.",
    "The unit tests use Jest, a test runner the stack did not choose.",
    "The acceptance test for AC-3 fails: the test runner prints 404 for GET /notes.",
])
def test_another_finding_stays_a_defect(tmp_path: Path, finding: str) -> None:
    _set_up(tmp_path)

    assert _defects_after_a_round(tmp_path, finding) == [finding]
