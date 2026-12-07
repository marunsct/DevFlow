"""A defect closes on its own tests passing after the fix, not on the fixer naming one.

A fix that broke nothing was settled as "fixed" when the fixer named a test
and reported no blocker; what the execution ledger confirmed was an info log.
The harness had already measured the fix: `engineering.after_a_fix` runs the
unit and acceptance suites and keeps the snapshot. Nothing read the defect's
own tests in it, so a fix whose criterion still failed was closed, found
again by the next test round, and charged as another failed attempt a round
late.

So settlement reads the defect's tests in the snapshot its fix just took: green
closes it, red leaves it open and counts the failed attempt now, and a
snapshot that cannot say leaves it open, unverified, for the next test round
to decide: a defect is not closed on the fixer's claim (LF.1260).
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app import ci
from app.agents.specialists import SpecialistOutput
from app.ci import WHERE
from app.graph.workflow import _settle_the_fix
from app.sprint import Defect, RemediationCycle

LABEL = "after defect_fix_1_0"


def _defect(description: str = "AC-3: adding a note does not show it in the list") -> Defect:
    return Defect(
        description=description,
        severity="major",
        reproduction_steps="add a note",
        expected_behavior="it is listed",
        actual_behavior="it is not",
        owner="backend",
        regression_test_required=False,
    )


def _settle(tmp_path, acceptance: dict[str, str], *, label: str = LABEL, defect: Defect | None = None, unit=None):
    ci.save(
        tmp_path,
        ci.Snapshot(
            label=label, acceptance=acceptance, acceptance_ran=bool(acceptance),
            unit=unit or {}, unit_ran=bool(unit),
        ),
    )
    cycle = RemediationCycle(sprint_goal="g", defects=[defect or _defect()])
    state = {"repository": SimpleNamespace(root_path=str(tmp_path)), "specialist_outputs": {}}
    fix = SpecialistOutput(changed_files=["src/notes.ts"], tests=["notes list test"])
    update, _ = _settle_the_fix(state, cycle, 0, "defect_fix_1_0", fix, measured=LABEL)
    return update["remediation"].defects[0]


def _about(files, description="The note store loses the last note on save"):
    # Raised from the failing unit tests about its file, which are what answer for it (LF.1443).
    return _defect(description).model_copy(update={
        "affected_files": files, "kind": "failing_test",
        "evidence": [{"test": "keeps every note"}]})


LISTS = "tests/acceptance/ac-3.spec.ts::AC-3 lists a new note"
AC3 = f"tests/acceptance/ac-3.spec.ts{WHERE}AC-3 lists a new note"
ON_A_PHONE = f"tests/acceptance/ac-3.spec.ts{WHERE}AC-3 on a phone"
STORE = f"tests/store.test.ts{WHERE}keeps every note"
RENDER = f"tests/render.test.ts{WHERE}draws the list"


@pytest.mark.parametrize(("acceptance", "unit", "defect", "label", "status"), [
    pytest.param({LISTS: "failed"}, None, None, LABEL, "open", id="its own test still fails"),
    pytest.param({LISTS: "passed", "tests/acceptance/ac-4.spec.ts::AC-4 deletes a note": "failed"}, None, None, LABEL,
                 "fixed", id="its own tests pass"),
    # A stale snapshot measured some other change: it neither fails the fix nor closes it.
    pytest.param({LISTS: "failed"}, None, None, "before defect_fix_1_0", "open", id="a snapshot of another moment"),
    pytest.param({}, {"tests/store.test.ts::keeps every note": "failed"},
                 _defect("The note store loses the last note on save"), LABEL, "open",
                 id="naming no criterion it is measured by the unit tests"),
    # Only skipped tests name the criterion: the snapshot cannot say, so the fix is not closed on it.
    pytest.param({AC3: "skipped"}, None, None, LABEL, "open", id="a skipped test is neither failure nor proof"),
    pytest.param({AC3: "passed", ON_A_PHONE: "skipped"}, None, None, LABEL, "fixed",
                 id="a skipped test beside a passing one does not hold it open"),
    pytest.param({AC3: "failed", ON_A_PHONE: "skipped"}, None, None, LABEL, "open",
                 id="a failing test beside a skipped one still fails"),
    pytest.param({}, {STORE: "passed", RENDER: "failed"}, _about(["src/store.ts"]), LABEL, "fixed",
                 id="another file s failing unit test does not hold it open"),
    pytest.param({}, {STORE: "failed"}, _about(["src/store.ts"]), LABEL, "open",
                 id="a failing unit test about its file holds it open"),
    pytest.param({}, {RENDER: "failed"}, _about(["src/store.ts"]), LABEL, "open",
                 id="no unit test about its files means the snapshot cannot say"),
    pytest.param({}, {RENDER: "failed"}, _about([]), LABEL, "open", id="naming no file every unit test measures it"),
])
def test_a_fix_is_closed_only_by_its_own_tests_passing_after_it(tmp_path, acceptance, unit, defect, label, status):
    assert _settle(tmp_path, acceptance, label=label, defect=defect, unit=unit).status == status


def test_the_failed_attempt_is_counted_at_once(tmp_path) -> None:
    assert _settle(tmp_path, {LISTS: "failed"}).fix_attempts == 1


def test_a_fix_whose_own_tests_still_fail_is_recorded_as_that_even_naming_no_test(tmp_path, monkeypatch) -> None:
    """Measured live: three fixes of "the unit tests fail" were each recorded as
    "the fix named no regression test" while the measurement after each showed its
    unit tests still failing - the record named the lesser reason."""
    from app.graph.workflow import UNIT_TESTS_FAIL
    from app.observability import defect_ledger

    noted = []
    monkeypatch.setattr(defect_ledger, "note", lambda event, stage, **kw: noted.append((event, kw.get("detail"))))
    ci.save(tmp_path, ci.Snapshot(label=LABEL, unit={"tests/test_auth.py::test_login": "failed"}, unit_ran=True))
    defect = _defect(f"{UNIT_TESTS_FAIL} The runner's output ends: 1 failed")
    defect.regression_test_required = True
    cycle = RemediationCycle(sprint_goal="g", defects=[defect])
    state = {"repository": SimpleNamespace(root_path=str(tmp_path)), "specialist_outputs": {}}
    fix = SpecialistOutput(changed_files=["app/schemas.py"], tests=[])

    _settle_the_fix(state, cycle, 0, "defect_fix_1_0", fix, measured=LABEL)

    assert noted == [("left open", "its own tests still fail, measured after the fix")]


def test_a_finding_the_language_service_still_reports_is_left_open(tmp_path, monkeypatch) -> None:
    """Measured on one gate run: a settings module's rewrite fixed its own finding, was recorded as fixed
    unmeasured, and the routers' missing name it should have defined stopped the product a round later."""
    from app.graph import engineering

    (tmp_path / "shop" / "routers").mkdir(parents=True)
    (tmp_path / "shop" / "database.py").write_text("engine = 1\n")
    (tmp_path / "shop" / "routers" / "a.py").write_text("from shop.database import get_db\n")
    monkeypatch.setattr("app.tools.repository.pinned_project_directory", lambda root: "")
    still = [{"message": '"get_db" is unknown import symbol'}]
    # The language service is the edge: the routers' missing name is reported in the routers' own file.
    monkeypatch.setattr("app.analysis.language_service.underlined_any",
                        lambda root, target, content, project=None:
                        SimpleNamespace(here=still if target.name == "a.py" else []))
    finding = Defect(
        description=f'shop/database.py line 1: Cannot access attribute "URL"{engineering.FAILS_WHEN_IT_RUNS}'
                    f'{engineering.SAME_PROBLEM_ELSEWHERE}- [language service] shop/routers/a.py line 3: "get_db" is unknown',
        severity="major", reproduction_steps="read it", expected_behavior="it resolves", actual_behavior="no",
        owner="backend", regression_test_required=False, source="language service",
    )

    assert _settle(tmp_path, {}, defect=finding).status != "fixed"

    still.clear()
    assert _settle(tmp_path, {}, defect=finding).status == "fixed"


def test_a_merged_defect_keeps_what_each_check_expected() -> None:
    from app.agents.specialists import ReportedDefect
    from app.graph.workflow import _one_defect_per_cause

    def finding(message, expected):
        return ReportedDefect(description=f'shop/db.py line 1: "{message}" is unknown - this fails when the code runs.',
                              severity="major", reproduction_steps="r", expected_behavior=expected,
                              actual_behavior="a", affected_files=["shop/db.py"], owner="backend",
                              source="language service")

    merged = _one_defect_per_cause([finding("url_of", "It resolves."),
                                    finding("get_db", "`shop/db.py` defines `engine`; define `get_db` there.")])

    assert len(merged) == 1
    assert "It resolves." in merged[0].expected_behavior and "define `get_db` there" in merged[0].expected_behavior
