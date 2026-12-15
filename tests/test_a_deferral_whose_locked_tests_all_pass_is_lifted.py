"""A criterion the harness deferred is no longer deferred once every locked test carrying it ran and passed.

Measured on one run: two criteria were deferred as "its locked test cannot pass whatever is built, and it may not be
repaired again in this run"; the release's run of the suite passed all nine tests, both of theirs among them, and the
release still shipped both as deferred, saying only "was deferred during the run; its own locked tests pass at
release". Nothing measured a deferral again once it was made.
"""
import json
from pathlib import Path
from types import SimpleNamespace

from app.acceptance import junit, suite
from app.acceptance.criteria import from_records
from app.graph import delivery

CAPTURED = Path(__file__).parent / "captured" / "an-acceptance-suite-naming-each-person-by-a-run-time-helper"
THE_STORED_SUITE = (CAPTURED / "test_workshops_api.py.txt").read_text(encoding="utf-8")
STORED = json.loads((CAPTURED / "acceptance-criteria-and-deferrals.json").read_text(encoding="utf-8"))
TESTS = [
    "test_ac1_created_workshop_appears_in_list_with_that_many_free_places",
    "test_ac2_free_places_decrease_with_each_placed_sign_up_and_never_below_zero",
    "test_ac3_when_full_further_sign_ups_join_waiting_list_behind_everyone",
    "test_ac4_first_waiter_gets_the_place_immediately_when_a_holder_cancels",
    "test_ac5_roster_lists_place_holders_and_waiting_people_each_in_order",
    "test_ac6_second_sign_up_by_same_person_for_same_workshop_is_refused_and_nothing_stored",
    "test_ac7_invalid_workshop_and_sign_up_inputs_are_refused_and_nothing_saved",
    "test_ac8_unknown_workshop_and_cancelling_when_not_signed_up_are_reported",
    "test_ac9_all_state_survives_a_restart",
]


def _the_run_s_suite(root: Path, deferred: dict[str, str]) -> None:
    """The run's locked suite and criteria, with `deferred` as the harness deferred them."""
    (root / ".project-directory").write_text("workshop-sign-ups\n")
    suite.save_criteria(root, from_records(STORED["criteria"]))
    target = root / "workshop-sign-ups" / "acceptance" / "test_workshops_api.py"
    target.parent.mkdir(parents=True)
    target.write_text(THE_STORED_SUITE, encoding="utf-8")
    suite.lock(root)
    suite.defer(root, deferred)


def _released(root: Path, monkeypatch, *, failed: tuple[str, ...] = ()) -> dict:
    monkeypatch.setattr("app.graph.workflow._stop_if_cancelled", lambda run_id: None)
    report = junit.Report(found=True, tests=[
        junit.TestResult(name=name, outcome="failed" if name in failed else "passed",
                         message="assert 409 == 201" if name in failed else "") for name in TESTS])
    monkeypatch.setattr(suite, "run", lambda *a, **k: suite._judged(
        root, suite.AcceptanceResult(ran=True, command="pytest acceptance", report=report), True))
    return delivery.release(
        {
            "repository": SimpleNamespace(root_path=str(root)),
            "product_intake": SimpleNamespace(product_name="Workshop sign-ups"),
            "sprint_plan": SimpleNamespace(sprints=[SimpleNamespace(goal="Workshop sign-ups", criteria=[])]),
        },
        {"configurable": {"thread_id": "t"}}, None,
    )


def test_a_deferral_the_release_s_run_disproves_is_lifted_with_a_decision(tmp_path, monkeypatch):
    _the_run_s_suite(tmp_path, STORED["deferred"])

    update = _released(tmp_path, monkeypatch)

    assert suite.deferred(tmp_path) == {}
    assert delivery.what_the_deferred_criteria_ship_as(tmp_path) == []
    [lifted] = [d for d in update["decisions"] if d["affects"] == ["AC-2", "AC-6"]]
    assert lifted["decision"] == "AC-2, AC-6 no longer deferred"
    assert "every locked test carrying it ran and passed" in lifted["rationale"]
    assert "its locked test cannot pass whatever is built" in lifted["rationale"]
    saved = suite.last_result(tmp_path)["criteria"]
    assert (saved["AC-2"]["status"], saved["AC-6"]["status"]) == ("passed", "passed")


def test_a_deferral_one_of_whose_tests_still_fails_stays(tmp_path, monkeypatch):
    _the_run_s_suite(tmp_path, STORED["deferred"])

    update = _released(tmp_path, monkeypatch, failed=(TESTS[5],))

    assert sorted(suite.deferred(tmp_path)) == ["AC-6"]
    assert not any(d.get("affects") == ["AC-6"] and "no longer deferred" in d["decision"] for d in update["decisions"])


def test_a_deferral_a_test_carrying_it_never_ran_in_stays(tmp_path):
    _the_run_s_suite(tmp_path, {"AC-2": STORED["deferred"]["AC-2"]})
    (tmp_path / "workshop-sign-ups" / "acceptance" / "test_more.py").write_text(
        "def test_ac2_free_places_never_below_zero_after_a_cancellation(base_url):\n    assert True\n")
    measured = {"ran": True, "criteria": {"AC-2": {"status": "deferred", "tests": [
        {"name": TESTS[1], "outcome": "passed", "message": ""}]}}}

    assert suite.deferrals_a_measurement_disproves(tmp_path, measured) == {}


def test_mid_run_only_a_test_judged_unable_to_pass_is_disproved_by_one_pass(tmp_path):
    product_s = "could not be made to pass after fixes and re-planning (exhausted remediation attempts)"
    _the_run_s_suite(tmp_path, {"AC-2": STORED["deferred"]["AC-2"], "AC-6": product_s})
    measured = {"ran": True, "criteria": {
        cid: {"status": "deferred", "tests": [{"name": name, "outcome": "passed", "message": ""}]}
        for cid, name in (("AC-2", TESTS[1]), ("AC-6", TESTS[5]))}}

    at_the_lock = suite.deferrals_a_measurement_disproves(tmp_path, measured, kinds=(suite.JUDGED_A_FAULTY_TEST,))
    at_release = suite.deferrals_a_measurement_disproves(tmp_path, measured)

    assert (sorted(at_the_lock), sorted(at_release)) == (["AC-2"], ["AC-2", "AC-6"])
