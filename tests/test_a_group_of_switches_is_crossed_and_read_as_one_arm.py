"""The arm queue crosses groups of switches, each group on or off as one (next Measure run of the deep review's order of
work): two groups of three and four switches, four runs a family.

Crossed switch by switch, seven switches need far more runs than there are; and with two factors the queue gave some
families only "both on" and "both off", where neither's effect can be told from the other's.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from collections import Counter
from pathlib import Path

import pytest

LOOP = Path(__file__).resolve().parents[1] / "scripts" / "loop"
FAMILIES = ["notes-api", "web-todo", "textkit-lib", "hours-cli", "polls-api"]
#: Three switches a run may set.
FIRST, SECOND, THIRD = "MILESTONE_EVIDENCE_GATE", "UNIT_TEST_QUARANTINE", "GREEN_PRODUCT_IN_ONE_PASS"


def _arms():
    sys.path.insert(0, str(LOOP))
    try:
        spec = importlib.util.spec_from_file_location("arms_in_groups", LOOP / "arms.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(LOOP))


arms = _arms()


def _queue(tmp_path, switches: str) -> dict:
    out = tmp_path / "queue.json"
    assert arms.main(["queue", "--switches", switches, "--families", ",".join(FAMILIES), "--per-family", "4",
                      "--out", str(out)]) == 0
    return json.loads(out.read_text())


def test_two_factors_meet_in_all_four_combinations_within_each_family_of_four_runs():
    lines = arms.queue(FAMILIES, ["A", "B"], per_family=4, seed=3)

    for family in FAMILIES:
        met = Counter(("A" in line["on"], "B" in line["on"]) for line in lines if line["family"] == family)
        assert met == {(True, True): 1, (True, False): 1, (False, True): 1, (False, False): 1}


def test_the_switches_of_a_group_are_set_together_on_every_line(tmp_path):
    written = _queue(tmp_path, f"Judging={FIRST}+{SECOND},{THIRD}")

    assert written["groups"] == {"Judging": [FIRST, SECOND]}
    assert all((FIRST in line["on"]) == (SECOND in line["on"]) for line in written["lines"])
    assert all(sorted(line["on"] + line["off"]) == sorted([FIRST, SECOND, THIRD]) for line in written["lines"])
    assert sum(FIRST in line["on"] for line in written["lines"]) == 10


@pytest.mark.parametrize("switches", [f"Judging={FIRST}+{SECOND},Pass={SECOND}", f"Judging={FIRST},Judging={SECOND}",
                                      "Judging=", f"Judging={FIRST}+NO_SUCH_SWITCH"])
def test_a_group_that_cannot_be_set_is_refused_before_a_queue_is_written(tmp_path, switches, capsys):
    out = tmp_path / "queue.json"

    assert arms.main(["queue", "--switches", switches, "--families", "notes-api", "--per-family", "4",
                      "--out", str(out)]) == 2
    assert "refused:" in capsys.readouterr().err and not out.exists()


def _run(on: set[str], minutes: float, acted: set[str]) -> dict:
    return {"run": "r", "family": "notes-api", "on": on, "block": "one", "acted": acted, "reached": acted,
            "recorded": True, "measures": {**dict.fromkeys((key for key, _, _ in arms.COMPARED), None),
                                           "clean": True, "active": minutes}}


def test_a_group_is_compared_as_one_arm_and_says_which_of_its_switches_acted():
    runs = [_run({FIRST, SECOND}, 60, {FIRST}), _run({FIRST, SECOND}, 62, {FIRST}), _run(set(), 90, set()),
            _run(set(), 92, set())]

    report = "\n".join(arms.analysis(runs, ["Judging"], groups={"Judging": [FIRST, SECOND]}))

    assert "## `Judging`" in report and "active minutes: -30.00" in report
    assert "Acted in 2 of 2 on-runs" in report
    assert f"`{FIRST}`, in this group: acted in 2" in report and f"`{SECOND}`, in this group: acted in 0" in report
