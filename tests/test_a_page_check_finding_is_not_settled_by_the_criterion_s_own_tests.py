"""A page-check finding that names a criterion is measured by the page check, not by that criterion's tests.

Measured on one run: the page check found a list the interface contract names missing from the page in some states,
naming the criterion it belongs to. At dispatch the harness ran that criterion's acceptance tests, which passed (they
do not look at the empty state), and closed the finding with no fixer. The next round raised it again, in three rounds
running, until the attempts were exhausted: no fixer ever saw it.
"""

from __future__ import annotations

from types import SimpleNamespace

from app import ci
from app.analysis.page_regions import REGIONS_NOT_KEPT
from app.graph import workflow
from app.sprint import Defect, RemediationCycle
from app.stacks import contract, pack_named

FINDING = f'{REGIONS_NOT_KEPT} list "Entries" (AC-4).'


def _defect(source: str) -> Defect:
    return Defect(
        description=FINDING, severity="major", reproduction_steps="r",
        expected_behavior="e", actual_behavior="a", owner="ui_ux", source=source,
    )


def _state(root) -> dict:
    return {"repository": SimpleNamespace(root_path=str(root)), "test_round": 2}


def _the_criterion_s_tests_pass(tmp_path, monkeypatch) -> None:
    contract.write(tmp_path, pack_named("node-hono-native-api"), "entries", "Entries")
    folder = tmp_path / "entries" / "acceptance"
    folder.mkdir(parents=True)
    (folder / "a.spec.js").write_text("test('[AC-4] lists', () => {});\n")
    monkeypatch.setattr("app.acceptance.per_file.each_file", lambda *a, **k: [{"outcome": "finished"}])


def test_at_dispatch_it_reaches_a_fixer_though_the_criterion_s_tests_pass(tmp_path, monkeypatch):
    _the_criterion_s_tests_pass(tmp_path, monkeypatch)
    cycle = RemediationCycle(sprint_goal="s", defects=[_defect("page check")])

    assert workflow._closed_if_an_earlier_fix_resolved_it(_state(tmp_path), cycle, 0) is None


def test_a_test_round_s_finding_naming_the_criterion_is_still_closed_by_its_tests(tmp_path, monkeypatch):
    _the_criterion_s_tests_pass(tmp_path, monkeypatch)
    cycle = RemediationCycle(sprint_goal="s", defects=[_defect("test round")])

    update = workflow._closed_if_an_earlier_fix_resolved_it(_state(tmp_path), cycle, 0)

    assert update is not None and update["remediation"].defects[0].status == "fixed"


def test_after_a_fix_the_criterion_s_passing_tests_do_not_say_the_finding_is_gone(tmp_path):
    ci.save(tmp_path, ci.Snapshot(
        label="after defect_fix_2_0", acceptance={"a.spec.js › [AC-4] lists": "passed"}, acceptance_ran=True,
    ))

    assert workflow._the_defect_s_tests_in(str(tmp_path), "after defect_fix_2_0", _defect("page check")) is None
    assert workflow._the_defect_s_tests_in(str(tmp_path), "after defect_fix_2_0", _defect("test round")) is True
