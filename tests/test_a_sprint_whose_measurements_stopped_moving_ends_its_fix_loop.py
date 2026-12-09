"""A sprint whose measurements stop moving ends its fix loop (review 2026-12-09 item 9, `FLAT_MEASUREMENTS_END_THE_SPRINT`).

Measured on one medium run: 44 fix stages fixed 2; over its last 36 measurements the product changed 25 times and never
passed more than 36 of 73 acceptance tests, and no rule ended the loop - the attempt rules count flat re-plans or need
an unchanged product, and every fix changed the product.
"""
from __future__ import annotations

import json
import re

from app.graph import end_of_attempt, flat_sprint

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


def _measured(product: str, passed: int, tests: int = 73) -> dict:
    return {"at": "2026-12-01T00:00:00+00:00", "product": product, "ran": True, "tests": tests, "passed": passed}


def _the_measured_loop(after_the_best: int) -> list[dict]:
    """A smaller suite of an earlier sprint, then this suite climbing to 36 and `after_the_best` product states that
    never beat it (one of them the best product measured again, as a best attempt put back is)."""
    earlier = [_measured("s2-a", 30, tests=41), _measured("s2-b", 36, tests=41)]
    climb = [_measured("p1", 20), _measured("p2", 31), _measured("best", 36)]
    flat = [_measured(f"q{n}", 36 - n % 4) for n in range(after_the_best)]
    return [*earlier, *climb, *flat[: after_the_best // 2], _measured("best", 36), *flat[after_the_best // 2:]]


def _write_history(root, entries) -> None:
    path = root / ".harness" / "acceptance-history.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(entry) + "\n" for entry in entries), encoding="utf-8")


def test_product_states_since_the_best_are_counted_on_the_suite_as_it_now_stands():
    assert flat_sprint.states_without_gain(_the_measured_loop(25)) == (25, 36, 73)


def test_a_gain_starts_the_count_again():
    history = [*_the_measured_loop(12), _measured("better", 37), _measured("after", 35)]

    assert flat_sprint.states_without_gain(history) == (1, 37, 73)


def test_a_suite_that_grew_is_counted_from_its_first_measurement():
    history = [*_the_measured_loop(25), _measured("next-sprint", 36, tests=90)]

    assert flat_sprint.states_without_gain(history) == (0, 36, 90)


def test_the_flat_loop_ends_with_the_switch_on_and_runs_on_with_it_off(tmp_path, monkeypatch):
    _write_history(tmp_path, _the_measured_loop(flat_sprint.AFTER_FLAT_STATES))
    monkeypatch.setenv("FLAT_MEASUREMENTS_END_THE_SPRINT", "on")
    assert flat_sprint.flat(tmp_path)
    monkeypatch.setenv("FLAT_MEASUREMENTS_END_THE_SPRINT", "off")
    assert not flat_sprint.flat(tmp_path)


def test_a_loop_still_short_of_the_count_runs_on(tmp_path, monkeypatch):
    monkeypatch.setenv("FLAT_MEASUREMENTS_END_THE_SPRINT", "on")
    _write_history(tmp_path, _the_measured_loop(flat_sprint.AFTER_FLAT_STATES - 1))

    assert not flat_sprint.flat(tmp_path)


def test_the_test_round_sends_a_flat_sprint_to_its_end_not_to_a_fix_round(tmp_path, monkeypatch):
    from workflow_node_stubs import a_reported_defect, run_a_test_round

    monkeypatch.setenv("FLAT_MEASUREMENTS_END_THE_SPRINT", "on")
    _write_history(tmp_path, _the_measured_loop(25))

    seen = run_a_test_round(monkeypatch, tmp_path, found=[a_reported_defect()], failing_due=["AC-2"])

    assert seen.update["stage"] == "escalation"
    assert flat_sprint.SAID in str(seen.update)


def test_the_test_round_sends_a_moving_sprint_to_its_fix_round(tmp_path, monkeypatch):
    from workflow_node_stubs import a_reported_defect, run_a_test_round

    monkeypatch.setenv("FLAT_MEASUREMENTS_END_THE_SPRINT", "on")
    _write_history(tmp_path, [*_the_measured_loop(25), _measured("better", 40)])

    seen = run_a_test_round(monkeypatch, tmp_path, found=[a_reported_defect()], failing_due=["AC-2"])

    assert seen.update["stage"] == "defect_remediation"


def test_a_flat_sprint_s_attempt_stops_with_its_failing_criteria_named(tmp_path, monkeypatch):
    from app.acceptance import suite

    monkeypatch.setenv("FLAT_MEASUREMENTS_END_THE_SPRINT", "on")
    _write_history(tmp_path, _the_measured_loop(25))
    monkeypatch.setattr(suite, "last_result", lambda root: {"ran": True, "criteria": {
        "AC-2": {"status": "failed"}, "AC-13": {"status": "failed"}, "AC-1": {"status": "passed"}}})

    decision = end_of_attempt.decide(str(tmp_path), [], replans=0, best_history=[])

    assert decision.outcome == end_of_attempt.STOP
    assert "still failing: AC-2, AC-13" in decision.why and "36 of 73" in decision.why


def test_its_words_use_none_of_the_banned_ones(tmp_path, monkeypatch):
    monkeypatch.setenv("FLAT_MEASUREMENTS_END_THE_SPRINT", "on")
    _write_history(tmp_path, _the_measured_loop(25))

    assert not BANNED.search(flat_sprint.why(tmp_path))
