"""The frozen week's arms: a balanced queue, a start that refuses a switch no run can set, and a paired reading per
switch (combined plan 2026-12-22, item 1 and section 4).

Measured: 365 runs over 41 harness versions, "two runs per family on and off", a size that detects nothing; and an off
arm naming a built-in fix was silently ignored, so the arm ran on. The week instead takes each start from a queue in
which every switch is on in half of each family's runs and every pair of switches meets in all four combinations
equally often, and reads each switch on against off within family, with intervals and the must-hold line.
Everything that starts a run here runs a copy of `loop.sh` against stand-ins for `curl` and `docker`.
"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import stat
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LOOP = ROOT / "scripts" / "loop"
#: Two switches a run may set, and a built-in fix (always on; no run setting reaches it).
SETTABLE = ("MILESTONE_EVIDENCE_GATE", "UNIT_TEST_QUARANTINE")
BUILT_IN = "AGENT_LOOP_FIX_LIMITS"


def _script(name: str, path: Path):
    sys.path.insert(0, str(path.parent))
    try:
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(path.parent))


arms = _script("arms", LOOP / "arms.py")

FIVE = ["A_ONE", "B_TWO", "C_THREE", "D_FOUR", "E_FIVE"]
FAMILIES = ["notes-api", "web-todo", "textkit-lib", "hours-cli"]


# --- the queue -------------------------------------------------------------------------------------------------------

def test_every_switch_is_on_in_half_of_each_family_s_runs():
    lines = arms.queue(FAMILIES, FIVE, per_family=8, seed=3)

    held = arms.balance(lines, FIVE)["per_family"]

    assert len(lines) == 32
    assert all(held[name][family] == [4, 4] for name in FIVE for family in FAMILIES)


def test_every_pair_of_switches_meets_in_all_four_combinations_equally_often():
    lines = arms.queue(FAMILIES, FIVE, per_family=8, seed=3)

    combinations = arms.balance(lines, FIVE)["pairs"]

    assert len(combinations) == 10
    assert all(sorted(seen.values()) == [8, 8, 8, 8] for seen in combinations.values())


def test_the_families_are_taken_in_rotation():
    lines = arms.queue(FAMILIES, FIVE, per_family=8, seed=3)

    rounds = [Counter(line["family"] for line in lines[i:i + 4]) for i in range(0, 32, 4)]

    assert all(sorted(seen) == sorted(FAMILIES) for seen in rounds)


def test_an_odd_number_of_runs_a_family_is_refused():
    with pytest.raises(ValueError):
        arms.queue(FAMILIES, FIVE, per_family=5)


# --- the switch check ------------------------------------------------------------------------------------------------

def test_a_built_in_fix_or_an_unknown_name_is_refused_and_a_settable_switch_is_not():
    refused = arms.refusals([SETTABLE[0], "NO_SUCH_SWITCH"], [BUILT_IN])

    assert any("NO_SUCH_SWITCH" in line for line in refused)
    assert any(BUILT_IN in line and "built in" in line for line in refused)
    assert not any(SETTABLE[0] in line for line in refused)


def test_the_two_halves_of_the_old_findings_switch_and_its_old_name_are_switches_a_run_may_set():
    """The old switch is split in two (LF.2445); queue lines and recorded runs still name it."""
    assert arms.refusals(["REVIEW_FINDINGS_JUDGED_BY_THEIR_CHECKS", "WORK_ORDERS_PROVED_BEFORE_THE_REVIEW",
                          "FINDINGS_CLOSE_ON_A_FAILING_CHECK"], []) == []


def test_a_switch_set_both_on_and_off_is_refused():
    assert arms.refusals([SETTABLE[0]], [SETTABLE[0]])


# --- the paired analysis ---------------------------------------------------------------------------------------------

def _run(family: str, on: bool, clean: bool, mutation: float) -> dict:
    measures = {key: None for key, _, _ in arms.COMPARED}
    measures.update(clean=clean, full_pass=clean, mutation=mutation)
    return {"run": f"{family}-{on}-{mutation}", "family": family, "on": {"A_ONE"} if on else set(),
            "measures": measures}


def test_the_difference_is_read_within_family_so_a_hard_family_does_not_pass_for_an_effect():
    """The on arm ran more of the easy family: pooled, it looks better; within each family the switch changed
    nothing."""
    runs = [*(_run("easy", True, True, 0.9) for _ in range(6)), *(_run("easy", False, True, 0.9) for _ in range(2)),
            *(_run("hard", True, False, 0.3) for _ in range(2)), *(_run("hard", False, False, 0.3) for _ in range(6))]

    figures = arms.compare(runs, "A_ONE")

    assert figures["clean"][0] == pytest.approx(0.0)
    assert figures["mutation"][0] == pytest.approx(0.0)


def test_a_switch_that_costs_full_passes_fails_the_must_hold_line():
    runs = [*(_run(f, True, i % 2 == 0, 0.6) for f in ("a", "b") for i in range(10)),
            *(_run(f, False, True, 0.6) for f in ("a", "b") for i in range(10))]

    assert arms.must_hold(arms.compare(runs, "A_ONE")) == "FAILS"


def test_a_mutation_score_that_rose_within_every_family_has_an_interval_clear_of_zero():
    runs = [*(_run(f, True, True, 0.75 + 0.01 * i) for f in ("a", "b", "c") for i in range(8)),
            *(_run(f, False, True, 0.62 + 0.01 * i) for f in ("a", "b", "c") for i in range(8))]

    estimate, low, high, families, on, off = arms.compare(runs, "A_ONE")["mutation"]

    assert estimate == pytest.approx(0.13)
    assert 0 < low < estimate < high
    assert (families, on, off) == (3, 24, 24)


# --- loop.sh ---------------------------------------------------------------------------------------------------------

FAKE_CURL = """#!/bin/sh
echo "$*" >> "$CALLS"
case "$*" in
  *auth/token*) echo '{"access_token": "t"}' ;;
  */start*) printf '{"status": "started"}\\n202\\n' ;;
  *api/runs*) echo '{"run_id": "run-stand-in"}' ;;
esac
"""
FAKE_DOCKER = """#!/bin/sh
case "$*" in
  *exec*) echo "ALL READY" ;;
esac
"""


def _executable(path: Path, text: str) -> None:
    path.write_text(text)
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


@pytest.fixture
def loop(tmp_path):
    (tmp_path / "scripts" / "loop").mkdir(parents=True)
    (tmp_path / "scripts" / "bench").mkdir(parents=True)
    for name in ("loop.sh", "arms.py", "headline.py", "starts.py"):
        shutil.copy(LOOP / name, tmp_path / "scripts" / "loop" / name)
    shutil.copy(ROOT / "scripts" / "bench" / "score.py", tmp_path / "scripts" / "bench" / "score.py")
    for stand_in in ("disk_ready.py", "model_ready.py"):
        _executable(tmp_path / "scripts" / "loop" / stand_in, "")
    (tmp_path / "src").symlink_to(ROOT / "src")
    (tmp_path / ".venv" / "bin").mkdir(parents=True)
    (tmp_path / ".venv" / "bin" / "python").symlink_to(sys.executable)
    (tmp_path / "data" / "loop").mkdir(parents=True)
    family = tmp_path / "benchmarks" / "some-api"
    family.mkdir(parents=True)
    (family / "brief.md").write_text("A product")
    (family / "bench.json").write_text('{"kind": "http_api", "runner": "pytest", "held_out_since": "2026-12-01"}')
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "brief_low.md").write_text("A product")
    stand_ins = tmp_path / "stand-ins"
    stand_ins.mkdir()
    _executable(stand_ins / "curl", FAKE_CURL)
    _executable(stand_ins / "docker", FAKE_DOCKER)
    calls = tmp_path / "calls"
    calls.write_text("")

    def run(*words, **environment):
        done = subprocess.run(
            ["bash", str(tmp_path / "scripts" / "loop" / "loop.sh"), *words], capture_output=True, text=True,
            timeout=120, env={"PATH": f"{stand_ins}{os.pathsep}{os.environ['PATH']}", "CALLS": str(calls),
                              "LOOP_API": "http://stand-in.invalid", "LOOP_USER": "someone", "LOOP_PASSWORD": "x",
                              **environment})
        return done, calls.read_text()

    run.root = tmp_path
    return run


def test_a_start_naming_a_built_in_fix_in_its_off_arm_is_refused_before_any_run_is_made(loop):
    done, calls = loop("start", "tests/brief_low.md", SWITCHES_OFF=BUILT_IN)

    assert done.returncode == 2
    assert BUILT_IN in done.stderr
    assert "api/runs" not in calls


def test_a_start_naming_no_switch_is_refused(loop):
    done, calls = loop("start", "tests/brief_low.md", SWITCHES_ON="NO_SUCH_SWITCH")

    assert done.returncode == 2
    assert "api/runs" not in calls


def test_a_start_from_the_queue_sets_the_line_s_switches_and_names_its_run(loop):
    queue = loop.root / "reports" / "arms" / "arm-queue.json"
    queue.parent.mkdir(parents=True)
    queue.write_text(json.dumps({"switches": list(SETTABLE), "lines": [
        {"line": 1, "family": "some-api", "on": [SETTABLE[0]], "off": [SETTABLE[1]]},
        {"line": 2, "family": "some-api", "on": [SETTABLE[1]], "off": [SETTABLE[0]]}]}))

    done, calls = loop("bench", ARM_QUEUE="1")

    assert done.returncode == 0, done.stderr
    assert f'"{SETTABLE[0]}": true' in calls and f'"{SETTABLE[1]}": false' in calls
    taken = json.loads((loop.root / "data" / "loop" / "arm-queue-taken.json").read_text())
    assert taken["1"]["run"] == "run-stand-in" and "2" not in taken


def test_a_line_whose_start_was_refused_goes_back_to_the_queue(loop):
    queue = loop.root / "reports" / "arms" / "arm-queue.json"
    queue.parent.mkdir(parents=True)
    queue.write_text(json.dumps({"switches": [BUILT_IN], "lines": [
        {"line": 1, "family": "some-api", "on": [], "off": [BUILT_IN]}]}))

    done, _ = loop("bench", ARM_QUEUE="1")

    assert done.returncode != 0
    assert json.loads((loop.root / "data" / "loop" / "arm-queue-taken.json").read_text()) == {}


#: A switch the operator keeps on in every run of the frozen week, beside the arms (owner 12-22: LF.2338 on every run).
KEPT_ON = "UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE"


def _two_line_queue(root):
    queue = root / "reports" / "arms" / "arm-queue.json"
    queue.parent.mkdir(parents=True)
    queue.write_text(json.dumps({"switches": list(SETTABLE), "lines": [
        {"line": 1, "family": "some-api", "on": [SETTABLE[0]], "off": [SETTABLE[1]]},
        {"line": 2, "family": "some-api", "on": [SETTABLE[1]], "off": [SETTABLE[0]]}]}))


def test_a_switch_kept_on_beside_the_arms_is_on_in_a_run_from_the_queue(loop):
    """The queue line set every switch the run had: a switch the owner wants on in every run went off in arm runs."""
    _two_line_queue(loop.root)

    done, calls = loop("bench", ARM_QUEUE="1", ARMS_KEPT_ON=KEPT_ON)

    assert done.returncode == 0, done.stderr
    assert f'"{KEPT_ON}": true' in calls
    assert f'"{SETTABLE[0]}": true' in calls and f'"{SETTABLE[1]}": false' in calls


def test_a_switch_kept_on_that_is_also_an_arm_is_refused(loop):
    """Kept on in every run, an arm switch would have no off half to compare against."""
    _two_line_queue(loop.root)

    done, calls = loop("bench", ARM_QUEUE="1", ARMS_KEPT_ON=SETTABLE[1])

    assert done.returncode != 0
    assert "api/runs" not in calls
    assert json.loads((loop.root / "data" / "loop" / "arm-queue-taken.json").read_text()) == {}
