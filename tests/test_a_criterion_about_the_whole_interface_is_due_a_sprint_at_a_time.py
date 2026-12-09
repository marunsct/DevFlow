"""A criterion about every endpoint is due in each sprint only for what that sprint builds
(CROSS_CUTTING_CRITERIA_BY_SPRINT).

Measured on a medium brief: "All endpoints have proper error handling" was planned into sprint 1; its sprint 1 tests
also called the routes sprint 2 builds, they failed, and the criterion was deferred with sprint 1 for work no sprint had
built yet - one of three such deferrals in that sprint. With the switch on, a test of such a criterion that calls a path
only later criteria name waits on them, and a criterion every test of which waits is not yet due. Off, as before.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from app.acceptance import junit, sprint_scope, suite
from app.acceptance.criteria import Criterion, is_cross_cutting

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
PROJECT = "ledger"

CRITERIA = [
    Criterion("AC-1", "Users can sign up and sign in", "brief"),
    Criterion("AC-2", "All endpoints answer an error as JSON with a code", "brief"),
    Criterion("AC-3", "Create, change and delete invoices", "brief"),
]

SUITE = """import { test, expect } from '@playwright/test';
test('[AC-1] signs up', async ({ request }) => {
  expect((await request.post('/api/signup', { data: { name: 'a', password: 'b' } })).status()).toBe(201);
});
test('[AC-2] a sign-up with no password answers a JSON error', async ({ request }) => {
  expect((await request.post('/api/signup', { data: { name: 'a' } })).status()).toBe(422);
});
test('[AC-2] an unknown invoice answers a JSON error', async ({ request }) => {
  expect((await request.get(`/api/invoices/${0}`)).status()).toBe(404);
});
"""

SIGNS_UP = "[AC-1] signs up"
REFUSED_SIGN_UP = "[AC-2] a sign-up with no password answers a JSON error"
UNKNOWN_INVOICE = "[AC-2] an unknown invoice answers a JSON error"


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / ".project-directory").write_text(f"{PROJECT}\n")
    (tmp_path / ".harness").mkdir()
    (tmp_path / ".harness" / "stack-pack.json").write_text(json.dumps({
        "pack": "any", "project": PROJECT, "acceptance_dir": "acceptance",
        "unit_report": "test-results/unit.xml", "acceptance_report": "test-results/acceptance.xml",
    }))
    folder = tmp_path / PROJECT / "acceptance"
    folder.mkdir(parents=True)
    (folder / "api.spec.js").write_text(SUITE)
    suite.save_criteria(tmp_path, CRITERIA)
    suite.lock(tmp_path)
    sprint_scope.record(tmp_path, sprint=1, of=2, not_yet_due=["AC-3"], sprints=[["AC-1", "AC-2"], ["AC-3"]])
    return tmp_path


@pytest.fixture
def on(monkeypatch):
    monkeypatch.delenv("SWITCH_OVERRIDES_FROM_SETTINGS", raising=False)
    monkeypatch.setenv("CROSS_CUTTING_CRITERIA_BY_SPRINT", "on")


@pytest.fixture
def off(monkeypatch):
    monkeypatch.delenv("SWITCH_OVERRIDES_FROM_SETTINGS", raising=False)
    monkeypatch.delenv("CROSS_CUTTING_CRITERIA_BY_SPRINT", raising=False)


def _ran(*cases: tuple[str, bool]) -> suite.AcceptanceResult:
    report = junit.Report(found=True, tests=[
        junit.TestResult(name=name, outcome="passed" if passed else "failed", message="" if passed else "no")
        for name, passed in cases
    ])
    return suite.AcceptanceResult(ran=True, exit_code=1, command="npm run test:acceptance", report=report)


#: Sprint 1 as built: sign-up works, invoices do not exist yet.
SPRINT_ONE = ((SIGNS_UP, True), (REFUSED_SIGN_UP, True), (UNKNOWN_INVOICE, False))


@pytest.mark.parametrize("text", [
    "All endpoints have proper error handling",
    "Every route needs a signed-in user",
    "The interface works on a phone",
    "Each page loads in under two seconds",
])
def test_a_criterion_about_the_whole_interface_is_known(text):
    assert is_cross_cutting(text)


@pytest.mark.parametrize("text", ["Delete a note", "Notes persist across restarts", "Users can sign up and sign in"])
def test_a_criterion_about_one_behaviour_is_not(text):
    assert not is_cross_cutting(text)


def test_off_it_is_judged_in_full_in_its_sprint_as_before(root, off):
    judged = suite._judged(root, _ran(*SPRINT_ONE), save=False)

    assert judged.criteria["AC-2"].status == "failed"


def test_on_it_is_judged_by_what_the_sprint_built(root, on):
    judged = suite._judged(root, _ran(*SPRINT_ONE), save=False)

    assert judged.criteria["AC-2"].status == "passed"
    assert [t["name"] for t in judged.criteria["AC-2"].tests] == [REFUSED_SIGN_UP]
    assert sprint_scope.waiting_tests(root) == {UNKNOWN_INVOICE: ["AC-3"]}


def test_on_with_every_test_calling_later_work_it_is_not_yet_due_not_failing(root, on):
    judged = suite._judged(root, _ran((SIGNS_UP, True), (UNKNOWN_INVOICE, False)), save=False)

    assert judged.criteria["AC-2"].status == "not_yet_due"
    assert "AC-2" not in {item.id for item in judged.failing()}


def test_off_with_every_test_calling_later_work_it_fails(root, off):
    judged = suite._judged(root, _ran((SIGNS_UP, True), (UNKNOWN_INVOICE, False)), save=False)

    assert judged.criteria["AC-2"].status == "failed"


def test_on_in_the_sprint_that_builds_the_rest_it_is_judged_on_every_test(root, on):
    sprint_scope.record(root, sprint=2, of=2, not_yet_due=[], sprints=[["AC-1", "AC-2"], ["AC-3"]])

    judged = suite._judged(root, _ran(*SPRINT_ONE), save=False)

    assert judged.criteria["AC-2"].status == "failed"


def test_on_the_builders_are_told_it_is_due_for_what_they_build(root, on):
    said = sprint_scope.brief(root)

    assert "AC-2 is about the whole interface, so due in this sprint only for what this sprint builds" in said
    assert not BANNED.search(said)


def test_off_the_builders_are_told_nothing_of_it(root, off):
    assert "whole interface" not in sprint_scope.brief(root)
